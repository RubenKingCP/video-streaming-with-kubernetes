# Imports
from fastapi import APIRouter, HTTPException

from video_server.config import VIDEOS_DIR

import json

router = APIRouter(prefix="/api/videos", tags=["videos"])


# Get all videos data
@router.get("")
def list_videos():
    videos = []
    for manifest_path in sorted(VIDEOS_DIR.glob("*/manifest.json")):
        data = json.loads(manifest_path.read_text())
        # Create url for each video adn append to json
        data["url"] = f"/rendered/{data["id"]}/index.m3u8"
        videos.append(data)
    return videos

# Get video
@router.get("/{video_id}")
def get_video(video_id: str):
    manifest_path = VIDEOS_DIR / video_id / "manifest.json"
    if not manifest_path.is_file():
        raise HTTPException(status_code=404, detail="Video not found")
    data = json.loads(manifest_path.read_text())
    data["url"] = f"/rendered/{video_id}/index.m3u8"
    return data