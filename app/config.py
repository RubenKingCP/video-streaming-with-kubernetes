# Hosts all paths and settings that main and the routers need
import os
import socket
from pathlib import Path

# STATIC AND VIDEOS LOCATIONS
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# Where the rendered HLS videos live.
# Locally this defaults to app/static/media/rendered.
# In Docker/Kubernetes it is set with the VIDEOS_DIR environment variable
# (the ConfigMap sets VIDEOS_DIR=/videos, where the PersistentVolume is mounted).
VIDEOS_DIR = Path(os.getenv("VIDEOS_DIR", STATIC_DIR / "media" / "rendered"))

# Name of this instance, sent in the X-Served-By header.
# In Kubernetes the hostname is the Pod name, in Docker the container ID.
INSTANCE_NAME = os.getenv("INSTANCE_NAME", socket.gethostname())
