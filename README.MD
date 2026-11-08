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
7. [Kubernetes design choices](#kubernetes-design-choices)
8. [API](#api)

---

## Architecture

```
 client (browser / load generator)
        │  HTTP GET  /rendered/<id>/index.m3u8, seg_000.ts, seg_001.ts ...
        ▼
 NodePort Service :30080  ──►  video-server Pods (FastAPI/Uvicorn, 2–6 replicas, HPA)
                                        │ read-only
                                        ▼
                               /videos  (PersistentVolume, hostPath /data/videos on each worker)
```

- **Protocol: HLS over HTTP.** Videos are split ahead of time into 6-second
  `.ts` segments plus an `index.m3u8` playlist. The server only serves static
  files, so every request is stateless: any replica can serve any segment, which
  makes load balancing and horizontal scaling straightforward.
- **Server: FastAPI + Uvicorn.** Serves the playlist/segments, a small JSON API
  that lists the videos, a `/health` endpoint for Kubernetes probes, and a web
  player (hls.js) at `/`.
- **Videos are data, not code.** They are not baked into the image; the app reads
  them from the directory given by the `VIDEOS_DIR` environment variable. The same
  image therefore runs unchanged locally, in Docker and in Kubernetes.

## Project layout

```
app/
  main.py            FastAPI app, static mounts, HLS MIME types
  config.py          paths; VIDEOS_DIR comes from the environment
  routers/videos.py  /api/videos endpoints
  routers/health.py  /health endpoint
  static/            web player (index.html, app.js, style.css)
  static/media/originals/  sample source videos
  static/media/rendered/   HLS output (git-ignored)
scripts/make-hls.py  encodes a video to HLS with ffmpeg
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

| Setting | Value |
| --- | --- |
| Output folder | `app/static/media/rendered` |
| Segment length | 6 seconds |
| Video | H.264, CRF 21, `veryfast` preset |
| Audio | AAC, 128 kbps (skipped if the video has no audio) |

Each video gets its own folder, named with a random ID:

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
curl http://localhost:8000/health
```

```bash
curl http://localhost:8000/api/videos
```

```bash
curl -I http://localhost:8000/rendered/<id>/index.m3u8
```

The playlist must return `200` with `Content-Type: application/vnd.apple.mpegurl`
and segments `video/mp2t`. Open http://localhost:8000 to play a video in the browser.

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

**2. Enable metrics-server** (the HorizontalPodAutoscaler needs CPU metrics):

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

**7. Check the deployment** — Pods should be `Running`/`Ready` and spread across
both workers:

```bash
kubectl -n video-streaming get pods -o wide
```

```bash
kubectl -n video-streaming get svc,hpa,pdb
```

**8. Open the service:**

```bash
minikube service video-server -n video-streaming --url
```

## Kubernetes design choices

| Concern | Mechanism | Why |
| --- | --- | --- |
| Isolation | `Namespace` `video-streaming` | Groups all resources; quotas and policies apply to it only. |
| Configuration | `ConfigMap` (`VIDEOS_DIR=/videos`) | Configuration outside the image, so the same image runs everywhere. |
| Storage | `PersistentVolume` (hostPath) + `PersistentVolumeClaim`, `ReadOnlyMany` | Videos are shared read-only by all replicas; `Retain` never deletes them. |
| Replicas & updates | `Deployment`, 3 replicas, `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) | Zero-downtime updates; `revisionHistoryLimit` allows rollbacks. |
| Service discovery / access | `Service` type `NodePort` (30080) selecting `app.kubernetes.io/name: video-server` | Stable virtual IP/DNS name; load-balances requests across ready Pods; reachable from outside the cluster on any node. |
| Health checking | `readinessProbe` + `livenessProbe` on `/health` | Readiness removes a Pod from the Service until it can serve; liveness restarts a hung container. |
| Resource management | requests 100m CPU / 128Mi, limits 500m / 256Mi; `ResourceQuota`; `LimitRange` | Requests drive scheduling and the HPA's utilization; limits protect the node; quota caps the namespace. |
| Autoscaling | `HorizontalPodAutoscaler` 2–6 replicas, target 70% CPU, 120 s scale-down window | Adds Pods as the number of streams grows, avoids flapping when load drops. |
| Placement | `nodeAffinity` (`videos=available`) + `topologySpreadConstraints` (`maxSkew: 1` per host) | Pods run only where the videos exist, and are spread evenly over workers for load distribution and fault tolerance. |
| Availability | `PodDisruptionBudget` (`maxUnavailable: 1`) | Node drains/maintenance never take down more than one Pod at a time. |
| Security | `NetworkPolicy` allowing only TCP 8000 | Only the application port is reachable (requires a CNI that enforces policies, e.g. Calico). |

## API

| Method & path | Description |
| --- | --- |
| `GET /` | Web player |
| `GET /api/videos` | List all videos (manifest data + playlist URL) |
| `GET /api/videos/{id}` | One video's data, `404` if missing |
| `GET /rendered/{id}/index.m3u8` | HLS playlist |
| `GET /rendered/{id}/seg_NNN.ts` | HLS segment |
| `GET /health` | `{"status": "ok"}` – used by Kubernetes probes |
