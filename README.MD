# Video Streaming with Kubernetes

A containerized HLS video streaming service (FastAPI + Uvicorn) deployed on a
multi-node Kubernetes cluster, built to study how the service behaves and scales
under a changing number of concurrent users.

## Contents

1. [Architecture](#architecture)
2. [Project layout](#project-layout)
3. [Step 1 – Encode videos to HLS](#step-1--encode-videos-to-hls)
4. [Step 2 – Run locally (without Docker)](#step-2--run-locally-without-docker)
5. [Step 3 – Run in Docker](#step-3--run-in-docker)
6. [Step 4 – Deploy to a multi-node Kubernetes cluster](#step-4--deploy-to-a-multi-node-kubernetes-cluster)
7. [Step 5 – Generate load with Locust](#step-5--generate-load-with-locust)
8. [Kubernetes design choices](#kubernetes-design-choices)
9. [API](#api)
10. [Metrics](#metrics)
11. [Configuration](#configuration)
12. [Useful commands](#useful-commands)
13. [Troubleshooting](#troubleshooting)

---

## Architecture

```
 client (browser / Locust load generator)
        │  HTTP GET  /rendered/<id>/index.m3u8, seg_000.ts, seg_001.ts ...
        ▼
 NodePort Service :30080  ──►  video-server Pods (FastAPI/Uvicorn, 3 replicas)
                                        │ read-only
                                        ▼
                               /videos  (PersistentVolume, hostPath /data/videos on each worker)
```

- **Protocol: HLS over HTTP.** Videos are split ahead of time into 6-second
  `.ts` segments plus an `index.m3u8` playlist. The server only serves static
  files, so every request is stateless: any replica can serve any segment, which
  makes load balancing and horizontal scaling straightforward.
- **Server: FastAPI + Uvicorn.** Serves the playlist/segments, a small JSON API
  that lists the videos, liveness and readiness endpoints for Kubernetes probes,
  Prometheus metrics at `/metrics`, and a web player (hls.js) at `/`.
- **Every response says who served it.** The `X-Served-By` header carries the
  instance name (the Pod name in Kubernetes). The web player logs it for every
  segment, so you can see requests being spread over the replicas.
- **Videos are data, not code.** They are not baked into the image; the app reads
  them from the directory given by the `VIDEOS_DIR` environment variable. The same
  image therefore runs unchanged locally, in Docker and in Kubernetes.

## Project layout

```
app/
  main.py            FastAPI app, static mounts, HLS MIME types, X-Served-By, /metrics
  config.py          paths and instance name; VIDEOS_DIR comes from the environment
  metrics.py         Prometheus metrics + middleware
  routers/videos.py  /api/videos endpoints
  routers/health.py  /health/live and /health/ready
  static/            web player with a per-segment log (index.html, app.js, style.css)
  static/media/originals/  sample source videos
  static/media/rendered/   HLS output (git-ignored)
scripts/make-hls.py  encodes a video (or a generated test pattern) to HLS with ffmpeg
loadtest/            Locust load generator
Dockerfile
k8s/                 Kubernetes manifests (apply in numeric order)
```

## Step 1 – Encode videos to HLS

Requirements: Python 3.8+ and FFmpeg (with `ffprobe`) on your PATH
(check with `ffmpeg -version`).

Run from the project root:

```bash
python scripts/make-hls.py app/static/media/originals/black-720p-30s.mp4
```

No video at hand? Generate a 60-second test pattern (colour bars + tone):

```bash
python scripts/make-hls.py --test --id test
```

| Option | Meaning |
| --- | --- |
| `--id <name>` | Folder name / id in the URL (letters, digits, `_`, `-`). Default: random 8-character id |
| `--segment <s>` | Segment length in seconds (default 6) |
| `--out <dir>` | Output folder (default `app/static/media/rendered`) |
| `--test`, `--duration <s>` | Generate a test pattern instead of reading a file (default 60 s) |

| Setting | Value |
| --- | --- |
| Output folder | `app/static/media/rendered` |
| Segment length | 6 seconds |
| Video | H.264, CRF 21, `veryfast` preset |
| Audio | AAC, 128 kbps (skipped if the video has no audio) |

Each video gets its own folder, named after its id:

```
app/static/media/rendered/<id>/
├── index.m3u8      # playlist the player loads
├── seg_000.ts      # video segments, in order
├── seg_001.ts
├── ...
└── manifest.json   # id, duration, audio, segment list
```

While encoding, output goes to `<id>.tmp/`. It is renamed to `<id>/` only after
encoding succeeds, so an incomplete video is never served. If encoding fails, the
temporary folder is deleted. Run `python scripts/make-hls.py --help` for usage.

## Step 2 – Run locally (without Docker)

Requires Python 3.15 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

```bash
uv run uvicorn main:app --app-dir app --reload
```

Open http://localhost:8000. Without `VIDEOS_DIR` set, videos are read from
`app/static/media/rendered`.

## Step 3 – Run in Docker

Build the image:

```bash
docker build -t video-server:1.0 .
```

Run it, mounting the rendered videos read-only at `/videos` (the same path
Kubernetes uses):

```bash
docker run --rm -p 8000:8000 -e VIDEOS_DIR=/videos -v "$(pwd)/app/static/media/rendered:/videos:ro" video-server:1.0
```

Verify the service and the stream:

```bash
curl http://localhost:8000/health/ready
```

```bash
curl http://localhost:8000/api/videos
```

```bash
curl -I http://localhost:8000/rendered/<id>/index.m3u8
```

The playlist must return `200` with `Content-Type: application/vnd.apple.mpegurl`
(segments: `video/mp2t`) and an `X-Served-By` header. `/health/ready` returns `503`
if no videos are mounted. Open http://localhost:8000 to play a video in the browser.

On Windows PowerShell use `curl.exe` instead of `curl`.

## Step 4 – Deploy to a multi-node Kubernetes cluster

These steps use [minikube](https://minikube.sigs.k8s.io/) with 1 control-plane
node and 2 workers.

**1. Start the cluster.** Calico is used as the CNI so that the NetworkPolicy is
actually enforced (the default minikube network plugin ignores NetworkPolicies).

```bash
minikube start --nodes 3 --cni=calico
```

```bash
kubectl get nodes
```

**2. Enable metrics-server** (for `kubectl top`):

```bash
minikube addons enable metrics-server
```

**3. Load the image into every node** (no registry needed; the Deployment uses
`imagePullPolicy: IfNotPresent`):

```bash
minikube image load video-server:1.0
```

**4. Copy the rendered videos to `/data/videos` on each worker** (the hostPath
used by the PersistentVolume):

```bash
for node in minikube-m02 minikube-m03; do
  minikube ssh -n "$node" "sudo mkdir -p /data/videos && sudo chmod 777 /data/videos"
  (cd app/static/media/rendered && find . -type f) | while read -r f; do
    minikube ssh -n "$node" "mkdir -p /data/videos/$(dirname "$f")"
    minikube cp "app/static/media/rendered/$f" "$node:/data/videos/$f"
  done
done
```

**5. Label the workers that have the videos** (the Deployment's node affinity
only schedules Pods on nodes with this label):

```bash
kubectl label node minikube-m02 minikube-m03 videos=available
```

**6. Apply the manifests** (files are numbered, so they apply in the right order):

```bash
kubectl apply -f k8s/
```

**7. Check the deployment** — Pods should be `Running`/`Ready` (`1/1`) and spread
across both workers:

```bash
kubectl -n video-streaming get pods -o wide
```

```bash
kubectl -n video-streaming get svc,pdb
```

**8. Open the service:**

```bash
minikube service video-server -n video-streaming --url
```

Keep that terminal open (with the Docker driver on Windows it holds a tunnel),
open the printed URL and play a video. The segment log under the player shows
`served by: <pod name>` for every segment; different Pod names show that the
Service spreads the requests over the replicas.

## Step 5 – Generate load with Locust

The workload is produced by [Locust](https://locust.io/), which simulates a
controlled number of concurrent viewers and sends real HTTP traffic to the
service. Locust runs on your own machine, outside the cluster.

```
loadtest/
  locustfile.py     the simulated viewer (VideoStreamingUser)
  step_load.py      step load profile for the scaling experiments
  requirements.txt
```

Install it (any recent Python; a separate virtual environment is fine):

```bash
pip install -r loadtest/requirements.txt
```

### What one simulated user does

1. `GET /api/videos` and picks a random video.
2. `GET /rendered/<id>/index.m3u8` and reads the segment names and durations
   (`#EXTINF`) from the playlist.
3. Plays the video like a real HLS player: downloads the first `INITIAL_BUFFER`
   segments back-to-back (start-up buffer), then one segment per segment
   duration (6 s), up to `MAX_SEGMENTS` segments.
4. Waits 1–2 s and picks another video.

**Quality of experience (QoE).** The video keeps playing while the next segment
downloads. If a download takes longer than the video left in the buffer, a
real viewer would see the video freeze. The script reports each such stall as a
`QoE rebuffer` entry in the Locust statistics, with the stall length in ms as
its "response time". Under light load there are no stalls; they appear when the
service is overloaded, which is what the scaling experiments look for.

| Variable | Default | Meaning |
| --- | --- | --- |
| `MAX_SEGMENTS` | 10 | Segments watched per video (60 s of video) |
| `INITIAL_BUFFER` | 3 | Segments downloaded at once before playback starts |

### Interactive run (web UI)

```bash
locust -f loadtest/locustfile.py --host http://$(minikube ip):30080
```

Open http://localhost:8089, set the number of users and the spawn rate, and
watch requests/s, response times and failures live.

### Scaling experiment (step load)

`step_load.py` raises the number of users in steps and stops on its own, so
every run is repeatable:

| Variable | Default | Meaning |
| --- | --- | --- |
| `STEP_USERS` | 10 | Users added per step |
| `STEP_TIME` | 60 | Seconds per step |
| `STEPS` | 6 | Number of steps (default: 10 → 60 users over 6 minutes) |

```bash
mkdir -p loadtest/results
```

```bash
locust -f loadtest/step_load.py --headless --host http://$(minikube ip):30080 --csv loadtest/results/run1 --html loadtest/results/run1.html
```

This writes `run1_stats.csv` (totals per endpoint), `run1_stats_history.csv`
(statistics over time, for graphs) and an HTML report. `loadtest/results/` is
git-ignored.

While the test runs, watch the cluster react in other terminals:

```bash
kubectl -n video-streaming get pods -o wide -w
```

```bash
kubectl -n video-streaming top pods
```

Comparing runs with a different number of replicas
(`kubectl -n video-streaming scale deployment video-server --replicas=<n>`)
shows how the replica count affects response time, failures and stalls. The
server-side view of the same run is available from each Pod's `/metrics`
(see [Metrics](#metrics)).

## Kubernetes design choices

| Concern | Mechanism | Why |
| --- | --- | --- |
| Isolation | `Namespace` `video-streaming` | Groups all resources; quotas and policies apply to it only. |
| Configuration | `ConfigMap` (`VIDEOS_DIR=/videos`) | Configuration outside the image, so the same image runs everywhere. |
| Storage | `PersistentVolume` (hostPath) + `PersistentVolumeClaim`, `ReadOnlyMany` | Videos are shared read-only by all replicas; `Retain` never deletes them. |
| Replicas & updates | `Deployment`, 3 replicas, `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) | Zero-downtime updates; `revisionHistoryLimit` allows rollbacks. |
| Service discovery / access | `Service` type `NodePort` (30080) selecting `app.kubernetes.io/name: video-server` | Stable virtual IP/DNS name; load-balances requests across ready Pods; reachable from outside the cluster on any node. |
| Health checking | `readinessProbe` on `/health/ready`, `livenessProbe` on `/health/live` | Readiness returns `503` until videos are found on the volume, so a Pod with a missing or empty volume gets no traffic; liveness restarts a hung container. |
| Resource management | requests 100m CPU / 128Mi, limits 500m / 256Mi; `ResourceQuota`; `LimitRange` | Requests drive scheduling; limits protect the node; quota caps the namespace. |
| Monitoring | `/metrics` + `prometheus.io/*` Pod annotations | A Prometheus server can discover and scrape every Pod. |
| Placement | `nodeAffinity` (`videos=available`) + `topologySpreadConstraints` (`maxSkew: 1` per host) | Pods run only where the videos exist, and are spread evenly over workers for load distribution and fault tolerance. |
| Availability | `PodDisruptionBudget` (`maxUnavailable: 1`) | Node drains/maintenance never take down more than one Pod at a time. |
| Security | `NetworkPolicy` allowing only TCP 8000; container runs as a non-root user | Only the application port is reachable (requires a CNI that enforces policies, e.g. Calico). |

## API

| Method & path | Description |
| --- | --- |
| `GET /` | Web player |
| `GET /api/videos` | List all videos (manifest data + playlist URL) |
| `GET /api/videos/{id}` | One video's data, `404` if missing or invalid |
| `GET /rendered/{id}/index.m3u8` | HLS playlist |
| `GET /rendered/{id}/seg_NNN.ts` | HLS segment |
| `GET /health/live` | Liveness: the process is running |
| `GET /health/ready` | Readiness: at least one video is available (`503` otherwise) |
| `GET /metrics` | Prometheus metrics |
| `GET /docs` | Interactive API documentation |

Every response carries an `X-Served-By` header with the name of the instance
(container or Pod) that served it.

## Metrics

| Metric | Type | Meaning |
| --- | --- | --- |
| `http_requests_total` | Counter | Requests per method, route and status code |
| `http_request_duration_seconds` | Histogram | Time until the last byte of the response is sent |
| `http_requests_in_progress` | Gauge | Concurrent transfers |
| `http_response_bytes_total` | Counter | Bytes sent per route (throughput) |

Segments and playlists are grouped as `/rendered/{id}/seg_NNN.ts` and
`/rendered/{id}/index.m3u8`, so the number of labels stays small. To read one
Pod's metrics without Prometheus:

```bash
kubectl -n video-streaming port-forward deploy/video-server 8000:8000
```

```bash
curl http://localhost:8000/metrics
```

## Configuration

All settings come from environment variables, so the same image runs unchanged everywhere.

| Variable | Default | Description |
| --- | --- | --- |
| `VIDEOS_DIR` | `app/static/media/rendered` locally, `/videos` in Kubernetes (ConfigMap) | Folder with one sub-folder per video |
| `INSTANCE_NAME` | the hostname (container ID / Pod name) | Sent in `X-Served-By` and the health responses |

## Useful commands

| Purpose | Command |
| --- | --- |
| Pods and their nodes | `kubectl -n video-streaming get pods -o wide` |
| Logs of one Pod | `kubectl -n video-streaming logs <pod>` |
| Why a Pod is not starting | `kubectl -n video-streaming describe pod <pod>` |
| Scale manually | `kubectl -n video-streaming scale deployment video-server --replicas=5` |
| Roll out a new image tag | `kubectl -n video-streaming set image deployment/video-server video-server=video-server:1.1` |
| Roll back | `kubectl -n video-streaming rollout undo deployment/video-server` |
| Remove the app | `kubectl delete -f k8s/` |
| Stop / delete the cluster | `minikube stop` / `minikube delete` |

For a new image, build it with a **new tag** and `minikube image load` it first;
the cluster does not see images on your machine.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `failed to connect to the docker API` | Start Docker Desktop and wait for "Engine running" |
| `port is already allocated` | Stop the other server, or use `-p 8001:8000` |
| Pod in `ErrImagePull` / `ImagePullBackOff` | `minikube image load video-server:1.0`; check the tag in `04-deployment.yaml` |
| Pod in `Pending` | `kubectl -n video-streaming describe pod <pod>`: no node labelled `videos=available`, or not enough CPU/memory |
| Pod in `ContainerCreating` with a mount error | `/data/videos` is missing on that node: repeat step 4 |
| Pod stays `READY 0/1` | `/health/ready` fails: no videos in `/data/videos` on that node. Copy them (step 4), then `kubectl -n video-streaming rollout restart deployment video-server` |
| Pod in `CrashLoopBackOff` | `kubectl -n video-streaming logs <pod>` |
