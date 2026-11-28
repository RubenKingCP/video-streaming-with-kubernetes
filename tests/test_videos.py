from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from video_server import config
from video_server.videos import get_video, list_videos

# ---------- service ----------


def test_list_videos_empty(videos_dir):
    assert list_videos() == []


def test_list_videos_sorted_by_id(make_video):
    make_video("bbb")
    make_video("aaa")

    ids = [v.id for v in list_videos()]

    assert ids == ["aaa", "bbb"]


def test_list_videos_skips_invalid_manifest(make_video, videos_dir):
    make_video("good")
    broken = videos_dir / "broken"
    broken.mkdir()
    (broken / "manifest.json").write_text("{not json")

    ids = [v.id for v in list_videos()]

    assert ids == ["good"]


def test_list_videos_skips_dir_without_manifest(make_video, videos_dir):
    make_video("good")
    (videos_dir / "encoding.tmp").mkdir()

    ids = [v.id for v in list_videos()]

    assert ids == ["good"]


def test_list_videos_missing_root_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(config, "VIDEOS_DIR", tmp_path / "missing")

    assert list_videos() == []


def test_get_video_found(make_video):
    make_video("aaa")

    video = get_video("aaa")

    assert video is not None
    assert video.id == "aaa"
    assert video.renditions[0].height == 360


def test_get_video_not_found(videos_dir):
    assert get_video("nope") is None


# ---------- API ----------


def test_api_list_videos(client: TestClient, make_video):
    make_video("aaa")

    response = client.get("/videos")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["url"] == "/hls/aaa/master.m3u8"


def test_api_get_video(client: TestClient, make_video):
    make_video("aaa")

    response = client.get("/videos/aaa")

    assert response.status_code == 200
    assert response.json()["id"] == "aaa"


def test_api_get_video_not_found(client: TestClient, videos_dir):
    response = client.get("/videos/nope")

    assert response.status_code == 404


def test_api_get_video_invalid_id(client: TestClient, videos_dir):
    response = client.get("/videos/ab.cd")

    assert response.status_code == 422


def test_api_hides_fields_not_in_model(client: TestClient, make_video):
    make_video("aaa", maxrate="856k")

    response = client.get("/videos/aaa")

    assert "maxrate" not in response.json()
