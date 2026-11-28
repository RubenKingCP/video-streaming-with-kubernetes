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