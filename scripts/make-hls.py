import subprocess
import shutil
import json
import re
import sys
import tempfile
import uuid
from pathlib import Path
import argparse

# STATIC

# Paths are relative to the project root, so the script works from any folder
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = PROJECT_ROOT / "app" / "static" / "media" / "rendered"

# Same rule the server uses: letters, digits, _ and -
VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")
# Safety check for ffmpeg exist
def find_tool(name):
    path = shutil.which(name)
    if not path:
        sys.exit(f"Error: '{name}' not found. Install FFmpeg and add it to PATH")
    return path

FFMPEG = find_tool("ffmpeg")
FFPROBE = find_tool("ffprobe")

# Get information about the video
def probe(path):
    result = subprocess.run(
        [FFPROBE,
         "-v", "error",
         "-print_format", "json",
         "-show_format",
         "-show_streams",
         str(path)],
        capture_output=True,
        text=True,
        )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed:\n{result.stderr}")
    return json.loads(result.stdout)


def make_hls(src, out_root=OUT_ROOT, seg_seconds = 6, crf=21, preset="veryfast", audio_bitrate="128k", video_id=None):
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(src)

    # Get video info from prob and chkec if it has sound
    info = probe(src)
    duration = float(info["format"].get("duration", 0))
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise ValueError(f"{src} has no video stream")

    # Get folder path
    video_id = video_id or uuid.uuid4().hex[:8]
    if not VIDEO_ID_PATTERN.fullmatch(video_id):
        raise ValueError(f"Invalid video id '{video_id}': use only letters, digits, _ and -")
    final_dir = Path(out_root) / video_id
    tmp_dir = Path(out_root) / f"{video_id}.tmp"
    if final_dir.exists():
        raise FileExistsError(final_dir)
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True)

    # Command to encode the video 
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(src),
        "-map", "0:v:0",
        "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
        "-pix_fmt", "yuv420p",
        "-force_key_frames", f"expr:gte(t,n_forced*{seg_seconds})",
    ]

    # Command to encode the audio only runs if the video has
    if has_audio:                                  # only add audio if there is some
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", audio_bitrate]
    cmd += [
        "-f", "hls",
        "-hls_time", str(seg_seconds),
        "-hls_playlist_type", "vod",
        "-hls_segment_filename", str(tmp_dir / "seg_%03d.ts"),
        str(tmp_dir / "index.m3u8"),
    ]


    # Prepeare to  Encode video clean folder if it has failed runs inside it
    print(f"Encoding {src.name} ({duration:.1f}s) -> {tmp_dir} ...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise RuntimeError(f"FFmpeg Failed:\n{result.stderr}")

    # Encode
    segments = sorted(p.name for p in tmp_dir.glob("seg_*.ts"))
    manifest = {
        "id": video_id,
        "source": src.name,
        "duration": round(duration, 3),
        "has_audio": has_audio,
        "segment_seconds": seg_seconds,
        "playlist": "index.m3u8",
        "segments": segments,
    }
    (tmp_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    tmp_dir.rename(final_dir)
    print(f"Done: {len(segments)} segments, playlist at {final_dir / 'index.m3u8'}")
    return final_dir


# Generate a synthetic test video (moving colour bars + a sine tone) with ffmpeg
def make_test_source(duration, path):
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc=duration={duration}:size=1280x720:rate=25",
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}",
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg Failed:\n{result.stderr}")


def main():
    ap = argparse.ArgumentParser(description="Split a video into HLS segments for streaming.")
    ap.add_argument("input", nargs="?", help="source video file")
    ap.add_argument("--id", dest="video_id", help="folder name / id in the URL (default: random)")
    ap.add_argument("--segment", type=int, default=6, help="segment length in seconds (default: 6)")
    ap.add_argument("--out", default=str(OUT_ROOT), help=f"output folder (default: {OUT_ROOT})")
    ap.add_argument("--test", action="store_true", help="generate a test pattern instead of using an input file")
    ap.add_argument("--duration", type=int, default=60, help="length of the --test video in seconds (default: 60)")
    args = ap.parse_args()

    if not args.test and not args.input:
        ap.error("give an input video, or use --test")

    try:
        if args.test:
            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / f"test-pattern-{args.duration}s.mp4"
                print(f"Generating a {args.duration}s test pattern ...")
                make_test_source(args.duration, src)
                make_hls(src, out_root=args.out, seg_seconds=args.segment, video_id=args.video_id)
        else:
            make_hls(args.input, out_root=args.out, seg_seconds=args.segment, video_id=args.video_id)
    except Exception as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
