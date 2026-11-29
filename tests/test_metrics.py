"""Tests for Prometheus metrics: route grouping and the /metrics endpoint."""

import pytest
from fastapi.testclient import TestClient

from video_server.main import app, path_group


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/hls/de969ff4/720p/seg_042.ts", "/hls/segment"),
        ("/hls/abc/240p/seg_001.ts", "/hls/segment"),
        ("/hls/de969ff4/master.m3u8", "/hls/playlist"),
        ("/hls/de969ff4/720p/index.m3u8", "/hls/playlist"),
        ("/videos", "/videos"),
        ("/videos/de969ff4", "/videos"),
        ("/static/app.js", "/static"),
        ("/", "/"),
        ("/something/else", "other"),
        ("/videos-old", "other"),
    ],
)
def test_path_group(path: str, expected: str) -> None:
    assert path_group(path) == expected


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_metrics_endpoint_exposes_request_counter(client: TestClient) -> None:
    client.get("/")

    response = client.get("/metrics/")

    assert response.status_code == 200
    assert "video_server_requests_total" in response.text
    assert 'endpoint="/"' in response.text


def test_health_probes_are_not_counted(client: TestClient) -> None:
    client.get("/healthz")

    body = client.get("/metrics/").text

    assert 'endpoint="/healthz"' not in body
    assert 'endpoint="other"' not in body