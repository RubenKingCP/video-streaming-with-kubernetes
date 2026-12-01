

#########################   HLS VIDEO EINCODING #########################

## Pre-rendering videos for HLS streaming

`scripts/make-hls-mine.py` converts a video into HLS format: short `.ts` segments plus an `index.m3u8` playlist that a video player streams from. FFmpeg does the encoding; the script wraps it with checks, a per-video output folder and a manifest.

### Requirements

- Python 3.8+
- FFmpeg (includes `ffprobe`), available on your PATH. Check with `ffmpeg -version`.

### Usage

Run from the project root:

```bash
python scripts/make-hls-mine.py media/originals/my-video.mp4
```

The script uses these settings, which you can change in the `make_hls` function:

| Setting | Value |
| --- | --- |
| Output folder | `media/videos` |
| Segment length | 6 seconds |
| Video | H.264, CRF 21, `veryfast` preset |
| Audio | AAC, 128 kbps (skipped if the video has no audio) |

### Output

Each video gets its own folder, named with a random ID:

```
media/videos/<id>/
├── index.m3u8      # playlist the player loads
├── seg_000.ts      # video segments, in order
├── seg_001.ts
├── ...
└── manifest.json   # duration, resolution, quality, segment list
```

While encoding, output goes to `<id>.tmp/`. The folder is renamed to `<id>/` only after encoding succeeds, so an incomplete video is never served. If encoding fails, the temporary folder is deleted.

### Notes

- Encoding takes a while for long videos, and the terminal stays quiet until it finishes. Watch the `.tmp` folder to see segments appear.
- Run `python scripts/make-hls-mine.py --help` for usage.
