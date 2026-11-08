# Hosts all paths tha main and routers will need
from pathlib import Path

# STATIC AND VIDEOS LOCATIONS
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
VIDEOS_DIR = STATIC_DIR / "media/rendered"