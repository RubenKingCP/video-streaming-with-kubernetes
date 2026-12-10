"""Locust workload generator: προσομοίωση θεατών HLS σε φάσεις φόρτου.

Κάθε simulated user ακολουθεί τη ροή ενός HLS player (π.χ. hls.js):
master playlist -> variant playlist -> segments στη σειρά, με ρυθμό
ένα segment ανά διάρκεια segment.

Τρέξιμο:
    # γρήγορο smoke test (60s, 10 users):
    LOAD_PROFILE=smoke HLS_VIDEO_IDS=030fd83a uv run locust \
        -f loadtest/locustfile.py --host http://localhost:8081

    # πλήρες πείραμα (~22 λεπτά, φάσεις φόρτου):
    HLS_VIDEO_IDS=030fd83a uv run locust -f loadtest/locustfile.py \
        --host http://localhost:8081 --headless \
        --csv results/run1 --csv-full-history
"""

from __future__ import annotations

import os
import random
from urllib.parse import urljoin

from locust import HttpUser, LoadTestShape, constant_pacing, events, task
from locust.env import Environment

# --- Ρυθμίσεις από env vars, ώστε να μην αλλάζουμε κώδικα ανά πείραμα ---
HLS_PREFIX = os.getenv("HLS_PREFIX", "/hls")
VIDEO_IDS = [v.strip() for v in os.getenv("HLS_VIDEO_IDS", "").split(",") if v.strip()]
SEGMENT_SECONDS = float(os.getenv("HLS_SEGMENT_SECONDS", "6"))

# Φάσεις φόρτου: (διάρκεια σε s, users, spawn rate users/s)
FULL_STAGES: list[tuple[int, int, float]] = [
    (120, 50, 5),  # warm-up / baseline
    (240, 300, 10),  # ramp-up
    (300, 600, 10),  # peak -> αναμένεται scale-up
    (240, 300, 10),  # μείωση ζήτησης
    (420, 50, 10),  # χαμηλό φορτίο -> scale-down (HPA stabilization 300s)
]
SMOKE_STAGES: list[tuple[int, int, float]] = [(60, 10, 2)]

STAGES = SMOKE_STAGES if os.getenv("LOAD_PROFILE") == "smoke" else FULL_STAGES


def master_path(video_id: str) -> str:
    """URL του master playlist για ένα βίντεο."""
    return f"{HLS_PREFIX}/{video_id}/master.m3u8"


def parse_playlist(text: str) -> list[str]:
    """Επιστρέφει τις URI γραμμές (όχι σχόλια/tags) ενός m3u8."""
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.startswith("#")
    ]


class HlsViewer(HttpUser):
    """Ένας θεατής: master -> variant playlist -> segments στη σειρά."""

    wait_time = constant_pacing(SEGMENT_SECONDS)

    def on_start(self) -> None:
        self.segments: list[str] = []
        self.index = 0
        self._load_stream()

    def _load_stream(self) -> None:
        """Διαλέγει τυχαίο βίντεο και ποιότητα και φορτώνει τη λίστα segments."""
        self.segments = []
        self.index = 0

        master = master_path(random.choice(VIDEO_IDS))
        with self.client.get(master, name="master.m3u8", catch_response=True) as resp:
            variants = parse_playlist(resp.text) if resp.ok else []
            if not variants:
                resp.failure("master playlist χωρίς variants")
                return

        # Τυχαία ποιότητα, σαν θεατές με διαφορετικό εύρος ζώνης
        variant_url = urljoin(master, random.choice(variants))
        with self.client.get(
            variant_url, name="variant.m3u8", catch_response=True
        ) as resp:
            uris = parse_playlist(resp.text) if resp.ok else []
            if not uris:
                resp.failure("variant playlist χωρίς segments")
                return
            self.segments = [urljoin(variant_url, uri) for uri in uris]

    @task
    def watch_segment(self) -> None:
        if not self.segments:
            self._load_stream()
            return
        # name= ομαδοποιεί όλα τα segments σε μία γραμμή στα stats
        self.client.get(self.segments[self.index], name="segment.ts")
        self.index += 1
        if self.index >= len(self.segments):  # τέλος βίντεο: ξαναρχίζει
            self._load_stream()


class StepLoadShape(LoadTestShape):
    """Φάσεις φόρτου: άνοδος, κορυφή, κάθοδος. Ορίζει users ανά χρονική στιγμή."""

    def tick(self) -> tuple[int, float] | None:
        elapsed = self.get_run_time()
        for duration, users, rate in STAGES:
            if elapsed < duration:
                return users, rate
            elapsed -= duration
        return None  # τέλος πειράματος


@events.test_start.add_listener
def on_test_start(environment: Environment, **_: object) -> None:
    if not VIDEO_IDS:
        raise RuntimeError("Όρισε HLS_VIDEO_IDS, π.χ. HLS_VIDEO_IDS=030fd83a")
    total = sum(d for d, _, _ in STAGES)
    print(
        f"HLS test: prefix={HLS_PREFIX}, videos={VIDEO_IDS}, "
        f"segment={SEGMENT_SECONDS}s, host={environment.host}, duration={total}s"
    )
