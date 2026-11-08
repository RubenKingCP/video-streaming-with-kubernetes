import os
import random
import time

import gevent
from locust import HttpUser, task, between

# How many segments each user watches before picking a new video
# (the 1-hour sample video would otherwise keep one user busy for an hour).
MAX_SEGMENTS = int(os.getenv("MAX_SEGMENTS", "10"))
# Segments a real player downloads immediately to fill its buffer.
INITIAL_BUFFER = int(os.getenv("INITIAL_BUFFER", "3"))


class VideoStreamingUser(HttpUser):
    # Pause 1-2 s between videos (browsing the list)
    wait_time = between(1, 2)

    @task
    def watch_video(self):
        # 1. Video list: GET /api/videos returns a JSON list
        response = self.client.get("/api/videos", name="/api/videos")
        if response.status_code != 200:
            return
        videos = response.json()
        if not videos:
            return

        # Random video, so load is spread over all content
        video = random.choice(videos)
        playlist_url = video["url"]                  # /rendered/<id>/index.m3u8
        base_url = playlist_url.rsplit("/", 1)[0]    # /rendered/<id>

        # 2. Playlist
        playlist = self.client.get(playlist_url, name="/rendered/[id]/index.m3u8")
        if playlist.status_code != 200:
            return

        # 3. Parse segment names and durations (#EXTINF:<seconds>,)
        segments = []
        duration = 6.0
        for line in playlist.text.splitlines():
            line = line.strip()
            if line.startswith("#EXTINF:"):
                duration = float(line[len("#EXTINF:"):].split(",")[0])
            elif line and not line.startswith("#"):
                segments.append((line, duration))

        # 4. Play like an HLS player:
        #    - first INITIAL_BUFFER segments are downloaded back-to-back (start-up buffer)
        #    - then one segment per segment duration (steady playback)
        #    - video keeps playing while we download; if a download takes longer than
        #      what is left in the buffer, playback stalls -> reported as "rebuffer"
        buffered = 0.0  # seconds of video downloaded but not yet played
        for i, (name, seg_duration) in enumerate(segments[:MAX_SEGMENTS]):
            start = time.monotonic()
            with self.client.get(f"{base_url}/{name}", name="/rendered/[id]/seg_NNN.ts",
                                 catch_response=True) as r:
                if r.status_code != 200:
                    r.failure(f"HTTP {r.status_code}")
                    return
            elapsed = time.monotonic() - start

            if i >= INITIAL_BUFFER:              # playback has started
                buffered -= elapsed
                if buffered < 0:                 # buffer ran dry: viewer saw a stall
                    self.environment.events.request.fire(
                        request_type="QoE", name="rebuffer",
                        response_time=-buffered * 1000,   # stall length in ms
                        response_length=0, exception=None, context={})
                    buffered = 0.0
            buffered += seg_duration

            if i >= INITIAL_BUFFER - 1:          # steady state: one segment per duration
                pause = max(0.0, seg_duration - elapsed)
                gevent.sleep(pause)
                buffered -= pause
