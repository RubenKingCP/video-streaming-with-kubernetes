import subprocess
import shutil
import json
import sys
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


def make_hls(src):
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(src)
    print(f"Found input: {src}")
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