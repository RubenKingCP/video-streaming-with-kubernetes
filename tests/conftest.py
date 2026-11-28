import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from video_server import config
from video_server.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def videos_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VIDEOS_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def make_video(videos_dir: Path) -> Callable[..., Path]:
    def _make(video_id: str, **extra: Any) -> Path:
        video_dir = videos_dir / video_id
        video_dir.mkdir()
        manifest = {
            "id": video_id,
            "source": f"{video_id}.mp4",
            "duration": 10.0,
            "playlist": "master.m3u8",
            "renditions": [
                {"name": "360p", "height": 360, "playlist": "360p/index.m3u8"},
            ],
        }
        manifest.update(extra)
        (video_dir / "manifest.json").write_text(json.dumps(manifest))
        return video_dir

    return _make
