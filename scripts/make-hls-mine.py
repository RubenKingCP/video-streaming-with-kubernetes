import subprocess
import shutil
import json
import sys
import uuid
from pathlib import Path


# Safety check for ffmpeg exist
def find_tool(name):
    path = shutil.which(name)
    if not path:
        sys.exit("Error: '{name}' not found. Install FFmpeg and add it to PATH")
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


def make_hls(src, out_root="media/orginals"):
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(src)

    info = probe(src)
    duration = float(info["format"].get("duration", 0))
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise ValueError(f"{src} has no video stream")

    video_id = video_id or uuid.uuid4().hex[:8]
    final_dir = Path(out_root) / video_id
    tmp_dir = Path(out_root) / f"{video_id}.tmp"
    if final_dir.exists():
        raise FileExistsError(final_dir)
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True)
    # subprocess.run([
    #     FFMPEG, "-y", "-i", sys.argv[1],
    #     "-c:v", "libx264", "-crf", "21", "-preset", "veryfast",
    #     "-c:a", "aac", "-b:a", "128k",
    #     "-force_key_frames", "expr:gte(t,n_forced*6)",
    #     "-f", "hls", "-hls_time", "6", "-hls_playlist_type", "vod",
    #     "-hls_segment_filename", "seg_%03d.ts",
    #     "index.m3u8",
    # ])
    

if __name__ == "__main__":
    make_hls(sys.argv[1])