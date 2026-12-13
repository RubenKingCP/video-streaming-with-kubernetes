# Video streaming with Kubernetes

Κλιμάκωση υπηρεσίας ροής βίντεο **HLS** σε τοπικό multi-node Kubernetes cluster (k3d), με **Horizontal Pod Autoscaler** σε CPU και σε custom metric (αιτήματα segments/s ανά pod), monitoring με Prometheus/Grafana και load testing με Locust.

Εργασία για το μάθημα «Αρχιτεκτονικές Δικτύων». Σχέδιο, αρχιτεκτονική και αποφάσεις: [`docs/`](docs/).

```
Locust / browser ─► Traefik Ingress :8081 ─► Service ─► video-server pods (2–10) ─► PV (media/hls)
                                                         ▲ scrape /metrics/
Prometheus ◄─ ServiceMonitor        HPA ◄─ Prometheus Adapter / metrics-server
```

## Απαιτήσεις

- Docker, [k3d](https://k3d.io), `kubectl`, `helm`
- [uv](https://docs.astral.sh/uv/) (Python 3.15 από `.python-version`)
- `ffmpeg` / `ffprobe` στο PATH (σε Fedora από RPM Fusion)

## 1. Τοπική ανάπτυξη

```bash
uv sync                                   # deps + dev tools
cp .env.example .env                      # VIDEOS_DIR=media/hls
uv run uvicorn video_server.main:app --reload
# http://localhost:8000
```

Ποιότητα κώδικα:

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy src
```

## 2. Κωδικοποίηση βίντεο (HLS)

Το `media/` είναι στο `.gitignore`, οπότε μετά από fresh clone ξαναφτιάχνεις τα βίντεο:

```bash
uv run python scripts/encode_hls.py media/originals/my-video.mp4
# επιλογές: --out media/hls  --id <video_id>  --seg-seconds 6
```

Έξοδος ανά βίντεο:

```
media/hls/<id>/
├── master.m3u8        # λίστα ποιοτήτων (ABR)
├── 240p/ 360p/ 720p/ 1080p/   # index.m3u8 + segments .ts (6s)
└── manifest.json      # διάρκεια, ποιότητες, segments
```

Ladder: 240p 400k, 360p 800k, 720p 2800k, 1080p 5000k (H.264, AAC). Η κωδικοποίηση γράφει πρώτα σε προσωρινό φάκελο και τον μετονομάζει μόνο αν πετύχει, ώστε να μη σερβιριστεί ποτέ μισό βίντεο.

## 3. Cluster και deploy

```bash
# cluster: 1 server + 2 agents, Ingress στο :8081, τα βίντεο σε όλους τους κόμβους
k3d cluster create video --agents 2 -p "8081:80@loadbalancer" \
  -v "$PWD/media/hls:/mnt/videos@all"

# image
docker build -t video-server:dev .
k3d image import video-server:dev -c video
```

**Πρώτα το monitoring** (εγκαθιστά το CRD `ServiceMonitor` που χρειάζεται το app):

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f k8s/monitoring/values.yaml
kubectl apply -k k8s/monitoring             # Grafana dashboard (as code)
```

**Μετά το app**, με μία από τις δύο πολιτικές HPA:

```bash
kubectl apply -k k8s/overlays/hpa-cpu       # HPA σε CPU 70%
# ή
helm install prometheus-adapter prometheus-community/prometheus-adapter \
  -n monitoring -f k8s/monitoring/prometheus-adapter-values.yaml
kubectl apply -k k8s/overlays/hpa-rps       # HPA σε 10 segment req/s ανά pod
```

Τα δύο overlays δίνουν το ίδιο όνομα HPA (`video-server`), οπότε η εναλλαγή αντικαθιστά το HPA αντί να φτιάξει δεύτερο.

Έλεγχος:

```bash
kubectl -n video get pods,hpa
kubectl get --raw "/apis/custom.metrics.k8s.io/v1beta1/namespaces/video/pods/*/video_segment_requests_per_second"
```

| URL | Τι |
| --- | --- |
| http://localhost:8081 | Player (hls.js, επιλογή ποιότητας) |
| http://localhost:8081/videos | API: λίστα βίντεο |
| http://grafana.localhost:8081 | Grafana (admin / password στο `values.yaml`, μόνο για τοπική χρήση) |

## 4. Load test (Locust)

Κάθε εικονικός θεατής κάνει ό,τι ένας HLS player: `master.m3u8` → variant playlist → segments στη σειρά, ένα κάθε 6s (`constant_pacing`). Το `StepLoadShape` τρέχει φάσεις 50 → 300 → 600 → 300 → 50 χρήστες (~22').

```bash
# smoke test: 60s, 10 χρήστες
LOAD_PROFILE=smoke HLS_VIDEO_IDS=<id> uv run locust \
  -f loadtest/locustfile.py --host http://localhost:8081

# πλήρες πείραμα
HLS_VIDEO_IDS=<id1>,<id2> uv run locust -f loadtest/locustfile.py \
  --host http://localhost:8081 --headless \
  --csv results/run1 --csv-full-history
```

Τα `results/` είναι στο `.gitignore`.

### Γραφήματα από τα αποτελέσματα

```bash
# στη διάρκεια του πειράματος, σε άλλο terminal: καταγραφή αποφάσεων HPA
scripts/record_hpa.sh results/run1

# μετά το πείραμα: replicas/CPU/latency από το Prometheus για το ίδιο παράθυρο
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090 &
uv run python scripts/export_prometheus.py \
  --locust-csv results/run1_stats_history.csv --out results/run1_prometheus.csv

# γραφήματα + πίνακας σύνοψης στο docs/report/figures/
uv sync --group analysis
uv run --group analysis python scripts/plot_results.py
```

## 5. Αποτελέσματα (σύνοψη)

| | Run 1: CPU 70% | Run 2: RPS 10/pod |
| --- | --- | --- |
| Max pods (600 χρήστες) | 7 | 10 (maxReplicas) |
| p95 segment στις ανόδους | ~40–43 ms | ~25 ms |
| CPU/pod στην κορυφή | ~60% | ~40% |

Το HPA σε RPS είναι αναλογικό (pods ≈ χρήστες/60) και αντιδρά νωρίτερα, με χαμηλότερη καθυστέρηση, αλλά χρησιμοποιεί περισσότερα pods. Το HPA σε CPU είναι φθηνότερο, αλλά έχει spikes καθυστέρησης όσο τα νέα pods δεν είναι ακόμα έτοιμα. Λεπτομέρειες: [`docs/decisions/0004-hpa-cpu-vs-custom-metric.md`](docs/decisions/0004-hpa-cpu-vs-custom-metric.md).

## Δομή

```
src/video_server/   FastAPI app (API, HLS, player, /healthz, /readyz, /metrics/)
scripts/            encode_hls.py, export_prometheus.py, plot_results.py, record_hpa.sh
k8s/base/           Deployment, Service, Ingress, PV/PVC, ConfigMap, ServiceMonitor
k8s/overlays/       hpa-cpu, hpa-rps
k8s/monitoring/     Helm values, Grafana dashboard
loadtest/           locustfile.py
tests/              pytest
docs/               σχέδιο, αρχιτεκτονική, ADRs, status
```
