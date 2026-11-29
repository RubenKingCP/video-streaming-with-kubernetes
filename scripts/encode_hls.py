"""Encode a source video into multi-bitrate HLS (master.m3u8 + one folder per rendition)."""

import argparse
import json
import shutil
import subprocess
import sys
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DEFAULT_OUT_ROOT = Path("media/hls")


@dataclass(frozen=True)
class Rendition:
    name: str
    height: int
    video_bitrate: str
    maxrate: str
    bufsize: str


# Bitrate ladder, lowest to highest quality
LADDER: list[Rendition] = [
    Rendition("240p", 240, "400k", "428k", "600k"),
    Rendition("360p", 360, "800k", "856k", "1200k"),
    Rendition("720p", 720, "2800k", "2996k", "4200k"),
    Rendition("1080p", 1080, "5000k", "5350k", "7500k"),
]


def find_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        sys.exit(f"Error: '{name}' not found. Install FFmpeg and add it to PATH")
    return path


FFMPEG = find_tool("ffmpeg")
FFPROBE = find_tool("ffprobe")


def probe(path: Path) -> dict[str, Any]:
    result = subprocess.run(
        [
            FFPROBE,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed:\n{result.stderr}")
    data: dict[str, Any] = json.loads(result.stdout)
    return data


def pick_renditions(source_height: int) -> list[Rendition]:
    """Keep only renditions that do not upscale the source."""
    chosen = [r for r in LADDER if r.height <= source_height]
    return chosen or [LADDER[0]]


def build_command(
    src: Path,
    out_dir: Path,
    renditions: list[Rendition],
    has_audio: bool,
    seg_seconds: int,
    preset: str,
    audio_bitrate: str,
) -> list[str]:
    n = len(renditions)

    # 1 input -> split into n copies -> scale each one
    splits = "".join(f"[v{i}]" for i in range(n))
    scales = ";".join(
        f"[v{i}]scale=-2:{r.height}[v{i}out]" for i, r in enumerate(renditions)
    )
    filter_complex = f"[0:v]split={n}{splits};{scales}"

    cmd = [
        FFMPEG,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(src),
        "-filter_complex",
        filter_complex,
    ]

    # One video output stream per rendition, with its own bitrate
    for i, r in enumerate(renditions):
        cmd += [
            "-map",
            f"[v{i}out]",
            f"-c:v:{i}",
            "libx264",
            f"-b:v:{i}",
            r.video_bitrate,
            f"-maxrate:v:{i}",
            r.maxrate,
            f"-bufsize:v:{i}",
            r.bufsize,
        ]

    # Same audio track attached to every rendition
    if has_audio:
        for _ in renditions:
            cmd += ["-map", "0:a:0"]
        cmd += ["-c:a", "aac", "-b:a", audio_bitrate, "-ac", "2"]

    # Settings shared by all video streams
    cmd += [
        "-preset",
        preset,
        "-pix_fmt",
        "yuv420p",
        "-force_key_frames",
        f"expr:gte(t,n_forced*{seg_seconds})",
        "-sc_threshold",
        "0",
    ]

    # Tell the HLS muxer which streams belong together
    if has_audio:
        stream_map = " ".join(
            f"v:{i},a:{i},name:{r.name}" for i, r in enumerate(renditions)
        )
    else:
        stream_map = " ".join(f"v:{i},name:{r.name}" for i, r in enumerate(renditions))

    cmd += [
        "-f",
        "hls",
        "-hls_time",
        str(seg_seconds),
        "-hls_playlist_type",
        "vod",
        "-hls_flags",
        "independent_segments",
        "-master_pl_name",
        "master.m3u8",
        "-hls_segment_filename",
        str(out_dir / "%v" / "seg_%03d.ts"),
        "-var_stream_map",
        stream_map,
        (out_dir / "%v" / "index.m3u8").as_posix(),
    ]
    return cmd


def make_hls(
    src: Path,
    out_root: Path = DEFAULT_OUT_ROOT,
    seg_seconds: int = 6,
    preset: str = "veryfast",
    audio_bitrate: str = "128k",
    video_id: str | None = None,
) -> Path:
    if not src.is_file():
        raise FileNotFoundError(src)

    info = probe(src)
    duration = float(info["format"].get("duration", 0))
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise ValueError(f"{src} has no video stream")

    renditions = pick_renditions(int(video["height"]))

    video_id = video_id or uuid.uuid4().hex[:8]
    final_dir = out_root / video_id
    tmp_dir = out_root / f"{video_id}.tmp"
    if final_dir.exists():
        raise FileExistsError(final_dir)
    shutil.rmtree(tmp_dir, ignore_errors=True)
    for r in renditions:
        (tmp_dir / r.name).mkdir(parents=True)

    cmd = build_command(
        src, tmp_dir, renditions, has_audio, seg_seconds, preset, audio_bitrate
    )

    names = ", ".join(r.name for r in renditions)
    print(f"Encoding {src.name} ({duration:.1f}s) as [{names}] -> {tmp_dir} ...")
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    if result.returncode != 0:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise RuntimeError(f"FFmpeg failed:\n{result.stderr}")

    if not (tmp_dir / "master.m3u8").is_file():
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise RuntimeError("FFmpeg finished but master.m3u8 was not created")

    # manifest.json is written last: its presence means "encoding finished"
    manifest = {
        "id": video_id,
        "source": src.name,
        "duration": round(duration, 3),
        "has_audio": has_audio,
        "segment_seconds": seg_seconds,
        "playlist": "master.m3u8",
        "renditions": [
            {
                **asdict(r),
                "playlist": f"{r.name}/index.m3u8",
                "segments": len(list((tmp_dir / r.name).glob("seg_*.ts"))),
            }
            for r in renditions
        ],
    }
    (tmp_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    tmp_dir.rename(final_dir)
    print(f"Done: {final_dir / 'master.m3u8'}")
    return final_dir


def main() -> None:
    ap = argparse.ArgumentParser(description="Encode a video into multi-bitrate HLS.")
    ap.add_argument("input", type=Path, help="source video file")
    ap.add_argument(
        "--out", type=Path, default=DEFAULT_OUT_ROOT, help="output root folder"
    )
    ap.add_argument("--id", dest="video_id", help="video id (default: random)")
    ap.add_argument("--seg-seconds", type=int, default=6, help="HLS segment length")
    args = ap.parse_args()

    try:
        make_hls(
            args.input,
            out_root=args.out,
            seg_seconds=args.seg_seconds,
            video_id=args.video_id,
        )
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
