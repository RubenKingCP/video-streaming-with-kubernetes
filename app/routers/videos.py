# Imports
import json
import re

from fastapi import APIRouter, HTTPException

from config import VIDEOS_DIR

router = APIRouter(prefix="/api/videos", tags=["videos"])

# Valid video ids: letters, digits, _ and - (blocks "..", slashes and other tricks)
VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def read_manifest(manifest_path):
    data = json.loads(manifest_path.read_text())
    # Add the playlist URL the player loads
    data["url"] = f"/rendered/{data['id']}/index.m3u8"
    return data


# Get all videos data
@router.get("")
def list_videos():
    if not VIDEOS_DIR.is_dir():
        return []
    return [read_manifest(p) for p in sorted(VIDEOS_DIR.glob("*/manifest.json"))]


# Get video
@router.get("/{video_id}")
def get_video(video_id: str):
    if not VIDEO_ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=404, detail="Video not found")
    manifest_path = VIDEOS_DIR / video_id / "manifest.json"
    if not manifest_path.is_file():
        raise HTTPException(status_code=404, detail="Video not found")
    return read_manifest(manifest_path)
