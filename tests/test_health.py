def test_healthz(client):
    response = client.get("/healthz")

    assert response.status_code == 200


def test_readyz_with_video(client, videos_dir):
    video = videos_dir / "video1"
    video.mkdir()
    (video / "manifest.json").touch()

    response = client.get("/readyz")

    assert response.status_code == 200


def test_readyz_without_video(client, videos_dir):
    response = client.get("/readyz")

    assert response.status_code == 503


def test_readyz_with_video_missing_master(client, videos_dir):
    video = videos_dir / "video1"
    video.mkdir()
    (video / "video.mp4").touch()

    response = client.get("/readyz")

    assert response.status_code == 503


def test_readyz_with_video_directory_empty(client, videos_dir):
    video = videos_dir / "video1"
    video.mkdir()

    response = client.get("/readyz")

    assert response.status_code == 503
