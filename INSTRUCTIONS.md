# Instructions

## 1. Encode a video to HLS

```bash
python scripts/make-hls.py app/static/media/originals/black-720p-30s.mp4
```

```bash
python scripts/make-hls.py --test --id test
```

## 2. Run locally

```bash
uv sync
```

```bash
uv run uvicorn main:app --app-dir app --reload
```

```bash
curl http://localhost:8000/health/ready
```

## 3. Run in Docker

```bash
docker build -t video-server:1.0 .
```

```bash
docker run --rm -p 8000:8000 -e VIDEOS_DIR=/videos -v "$(pwd)/app/static/media/rendered:/videos:ro" video-server:1.0
```

```bash
curl http://localhost:8000/api/videos
```

## 4. Deploy to Kubernetes (minikube)

```bash
minikube start --nodes 3 --cni=calico
```

```bash
minikube addons enable metrics-server
```

```bash
minikube image load video-server:1.0
```

```bash
for node in minikube-m02 minikube-m03; do
  minikube ssh -n "$node" "sudo mkdir -p /data/videos && sudo chmod 777 /data/videos"
  (cd app/static/media/rendered && find . -type f) | while read -r f; do
    minikube ssh -n "$node" "mkdir -p /data/videos/$(dirname "$f")"
    minikube cp "app/static/media/rendered/$f" "$node:/data/videos/$f"
  done
done
```

```bash
kubectl label node minikube-m02 minikube-m03 videos=available
```

```bash
kubectl apply -f k8s/
```

```bash
kubectl -n video-streaming get pods -o wide
```

```bash
minikube service video-server -n video-streaming --url
```

## 5. Load test with Locust

```bash
pip install -r loadtest/requirements.txt
```

```bash
locust -f loadtest/locustfile.py --host http://$(minikube ip):30080
```

```bash
mkdir -p loadtest/results
```

```bash
locust -f loadtest/step_load.py --headless --host http://$(minikube ip):30080 --csv loadtest/results/run1 --html loadtest/results/run1.html
```

```bash
kubectl -n video-streaming top pods
```

## 6. Metrics

```bash
kubectl -n video-streaming port-forward deploy/video-server 8000:8000
```

```bash
curl http://localhost:8000/metrics
```

## 7. Clean up

```bash
kubectl delete -f k8s/
```

```bash
minikube stop
```

```bash
minikube delete
```
