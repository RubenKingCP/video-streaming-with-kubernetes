# Imports
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from video_server.models import Video
from video_server.videos import get_video, list_videos

router = APIRouter(prefix="/videos", tags=["videos"])


@router.get("", response_model=list[Video])
def get_videos():
    """
    Get a list of all videos.
    """
    return list_videos()


@router.get("/{video_id}", response_model=Video)
def get_video_by_id(video_id: Annotated[str, Path(pattern=r"^[a-zA-Z0-9_-]+$")]):
    """
    Get a video by its ID.
    """
    video = get_video(video_id)
    if video is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Video not found"
        )
    return video
