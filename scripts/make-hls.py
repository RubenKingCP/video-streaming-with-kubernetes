
# ---------------------------------------------------------------------------
# Imports: all from Python's standard library, nothing to pip install
# ---------------------------------------------------------------------------
import argparse                         # reads options from the command line
import json                             # reads ffprobe output, writes manifest.json
import shutil                           # finds programs on PATH, deletes folders
import subprocess                       # runs ffmpeg / ffprobe as external programs
import sys                              # exits the script with an error message
import uuid                             # makes a random ID for each video folder
from datetime import datetime, timezone # timestamp for the manifest
from pathlib import Path                # easier, cross-platform file paths


# ---------------------------------------------------------------------------
# Locate ffmpeg and ffprobe before doing anything else
# ---------------------------------------------------------------------------
def find_tool(name):
    # shutil.which searches your PATH, like typing the name in a terminal.
    # It returns the full path, or None if the program isn't installed.
    path = shutil.which(name)
    if not path:
        # Stop now with a clear message instead of a confusing crash later.
        sys.exit(f"Error: '{name}' not found. Install FFmpeg and make sure it is on your PATH.")
    return path


FFMPEG = find_tool("ffmpeg")    # does the conversion and segmenting
FFPROBE = find_tool("ffprobe")  # reads information about a video file


# ---------------------------------------------------------------------------
# Read information about the input video
# ---------------------------------------------------------------------------
def probe(path):
    """Return ffprobe's info for a file as a Python dictionary."""
    result = subprocess.run(
        [FFPROBE,
         "-v", "error",               # only print real errors
         "-print_format", "json",     # output as JSON so Python can parse it
         "-show_format",              # file-level info (duration, size, bitrate)
         "-show_streams",             # per-stream info (codec, width, height...)
         str(path)],
        capture_output=True,          # collect output instead of printing it
        text=True,                    # give us strings, not raw bytes
    )
    if result.returncode != 0:        # non-zero means ffprobe failed
        raise RuntimeError(f"ffprobe failed on {path}:\n{result.stderr}")
    return json.loads(result.stdout)  # turn the JSON text into a dict


# ---------------------------------------------------------------------------
# The main job: turn one video into HLS segments
# ---------------------------------------------------------------------------
def make_hls(src, out_root="media/videos", seg_seconds=6, crf=21, preset="veryfast",
             audio_bitrate="128k", video_id=None):
    src = Path(src)
    if not src.is_file():                 # fail early if the input doesn't exist
        raise FileNotFoundError(src)

    # --- Inspect the source -------------------------------------------------
    info = probe(src)
    duration = float(info["format"].get("duration", 0))   # length in seconds
    # Does the file have an audio track? Screen recordings often don't,
    # and asking ffmpeg to encode missing audio would make it fail.
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    # Grab the first video stream (for width/height in the manifest).
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise ValueError(f"{src} has no video stream")

    # --- Decide where the output goes ----------------------------------------
    # Each video gets its own folder named by a short random ID, so two
    # uploads called "video.mp4" never overwrite each other.
    video_id = video_id or uuid.uuid4().hex[:8]
    final_dir = Path(out_root) / video_id
    # We encode into a ".tmp" folder first and rename it at the end.
    # That way the real folder only appears once everything is finished,
    # so your app never serves a half-written video.
    tmp_dir = Path(out_root) / f"{video_id}.tmp"
    if final_dir.exists():                         # don't overwrite an existing video
        raise FileExistsError(final_dir)
    shutil.rmtree(tmp_dir, ignore_errors=True)     # clear leftovers from a crashed run
    tmp_dir.mkdir(parents=True)                    # create the folder (and parents)

    # --- Build the ffmpeg command --------------------------------------------
    cmd = [
        FFMPEG,
        "-hide_banner",                # skip ffmpeg's version/config header
        "-loglevel", "error",          # only print errors
        "-y",                          # overwrite files without asking (never hangs)
        "-i", str(src),                # the input video
        "-map", "0:v:0",               # use the first video stream of input 0
        "-c:v", "libx264",             # encode video as H.264 (plays everywhere)
        "-crf", str(crf),              # quality: lower = better and bigger (18-28 typical)
        "-preset", preset,             # speed vs. size; "veryfast" is quick
        "-pix_fmt", "yuv420p",         # colour format every browser/phone supports
        # Put a keyframe exactly every seg_seconds so each segment starts
        # on one; this gives clean, evenly sized chunks.
        "-force_key_frames", f"expr:gte(t,n_forced*{seg_seconds})",
    ]
    if has_audio:
        cmd += [
            "-map", "0:a:0",           # use the first audio stream
            "-c:a", "aac",             # encode audio as AAC (standard for HLS/MP4)
            "-b:a", audio_bitrate,     # audio bitrate, e.g. 128k
        ]
    cmd += [
        "-f", "hls",                   # output format: HLS
        "-hls_time", str(seg_seconds), # target length of each segment in seconds
        "-hls_playlist_type", "vod",   # a finished video, not a live stream
        # Name pattern for segments: seg_000.ts, seg_001.ts, ...
        "-hls_segment_filename", str(tmp_dir / "seg_%03d.ts"),
        str(tmp_dir / "index.m3u8"),   # the playlist file
    ]

    # --- Run ffmpeg -----------------------------------------------------------
    print(f"Encoding {src.name} ({duration:.1f}s) -> {final_dir}/ ...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        shutil.rmtree(tmp_dir, ignore_errors=True)   # clean up the failed attempt
        raise RuntimeError(f"FFmpeg failed:\n{result.stderr}")

    # --- Write the manifest ---------------------------------------------------
    # A small JSON file describing the result, so your app can read the
    # details without re-probing the video or listing the folder.
    segments = sorted(p.name for p in tmp_dir.glob("seg_*.ts"))
    manifest = {
        "id": video_id,
        "source": src.name,
        "duration": round(duration, 3),
        "width": video.get("width"),
        "height": video.get("height"),
        "has_audio": has_audio,
        "segment_seconds": seg_seconds,
        "playlist": "index.m3u8",
        "segments": segments,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (tmp_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))

    # --- Publish ---------------------------------------------------------------
    # Renaming a folder is instant, so the finished video appears all at once.
    tmp_dir.rename(final_dir)
    print(f"Done: {len(segments)} segments, playlist at {final_dir / 'index.m3u8'}")
    return final_dir


# ---------------------------------------------------------------------------
# Command-line interface
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Split a video into HLS segments for streaming.")
    ap.add_argument("input", help="source video file")
    ap.add_argument("--out", default="media/videos", help="root output folder")
    ap.add_argument("--seconds", type=int, default=6, help="segment length in seconds")
    ap.add_argument("--crf", type=int, default=21, help="quality: lower = better/larger")
    ap.add_argument("--preset", default="veryfast", help="x264 speed preset")
    ap.add_argument("--audio-bitrate", default="128k")
    ap.add_argument("--id", help="folder name to use instead of a random ID")
    args = ap.parse_args()

    try:
        make_hls(args.input, args.out, args.seconds, args.crf, args.preset,
                 args.audio_bitrate, args.id)
    except Exception as e:
        sys.exit(f"Error: {e}")   # print a short message and exit with an error code


# Only run main() when the file is executed directly, not when imported.
# This lets you also do: from make_hls_full import make_hls
if __name__ == "__main__":
    main()