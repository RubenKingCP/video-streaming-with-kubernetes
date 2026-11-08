# Hosts all paths tha main and routers will need
import os
from pathlib import Path

# STATIC AND VIDEOS LOCATIONS
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# Where the rendered HLS videos live.
# Locally this defaults to app/static/media/rendered.
# In Docker/Kubernetes it is set with the VIDEOS_DIR environment variable
# (the ConfigMap sets VIDEOS_DIR=/videos, where the PersistentVolume is mounted).
VIDEOS_DIR = Path(os.getenv("VIDEOS_DIR", STATIC_DIR / "media" / "rendered"))
