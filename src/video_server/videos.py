import logging

from pydantic import ValidationError

from video_server import config
from video_server.models import Video

# Create logger
logger = logging.getLogger(__name__)


def list_videos() -> list[Video]:
    # Make video lsit
    videos: list[Video] = []
    # Check configuration for video directory
    if not config.VIDEOS_DIR.is_dir():
        logger.warning("Video directory %s does not exist.", config.VIDEOS_DIR)
        return videos
    # Iterate through the video directories
    for video_dir in config.VIDEOS_DIR.iterdir():
        # Check if the directory is a valid video directory
        if video_dir.is_dir():
            # Get the manifest file path
            manifest = video_dir / "manifest.json"
            # Check if the manifest file exists
            if not manifest.is_file():
                logger.debug("Manifest not found for %s, skipping", video_dir.name)
                continue
            try:
                # Validate the manifest file and add it to the video list
                videos.append(Video.model_validate_json(manifest.read_text()))
            except ValidationError as e:
                logger.error(
                    "Error validating manifest for video %s: %s", video_dir.name, e
                )
    return sorted(videos, key=lambda x: x.id)


def get_video(video_id: str) -> Video | None:
    # Get the video directory path
    video_dir = config.VIDEOS_DIR / video_id
    # Check if the directory exists
    if not video_dir.is_dir():
        logger.debug("Video directory %s does not exist.", video_dir)
        return None
    # Get the manifest file path
    manifest = video_dir / "manifest.json"
    # Check if the manifest file exists
    if not manifest.is_file():
        logger.debug("Manifest not found for %s", video_id)
        return None
    try:
        # Validate the manifest file and return the video object
        return Video.model_validate_json(manifest.read_text())
    except ValidationError as e:
        logger.error("Error validating manifest for video %s: %s", video_id, e)
        return None
