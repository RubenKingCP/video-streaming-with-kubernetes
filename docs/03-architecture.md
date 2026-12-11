# 03 – Αρχιτεκτονική

*Οι επιλογές έγιναν στις 25–28/11 και καταγράφονται εδώ αναδρομικά (11/12). Κάθε μεγάλη απόφαση έχει ADR στο `docs/decisions/`.*

## Επιλογές που εξετάστηκαν

### Α. Static HLS από Python app σε k3d (επιλέχθηκε)
Το ffmpeg κωδικοποιεί offline τα βίντεο σε 4 ποιότητες. Ένα FastAPI app σερβίρει τα playlists/segments από κοινόχρηστο volume και εκθέτει metrics. Όλα σε τοπικό k3d, με kube-prometheus-stack και Prometheus Adapter.
- **Pros:** ο κώδικας που μετριέται είναι δικός μας (custom metrics, middleware). Ρεαλιστικό CPU κόστος ανά αίτημα. Δωρεάν. Τρέχει σε laptop.
- **Cons:** η Python είναι πιο αργή από nginx για static αρχεία (αλλά αυτό κάνει το scaling ορατό σε μικρό φορτίο).
- **Ασφάλεια:** επικύρωση `video_id`, read-only volume, μόνο τοπικό port.

### Β. nginx (ή nginx-rtmp) για static HLS + ξεχωριστό API
- **Pros:** πολύ γρήγορο, βιομηχανικό πρότυπο για static segments.
- **Cons:** χρειάζεται exporter για metrics, λιγότερος δικός μας κώδικας. Δύσκολα φτάνει σε CPU κορεσμό σε laptop, άρα δύσκολα φαίνεται το HPA.

### Γ. Managed cloud (GKE/EKS + CDN)
- **Pros:** πραγματικό multi-node, Cluster Autoscaler, CDN.
- **Cons:** κόστος (το free tier δεν καλύπτει cluster για εβδομάδες), εξάρτηση από λογαριασμό, το CDN κρύβει το φορτίο από τα pods.

## Σύγκριση

| Κριτήριο | Α. FastAPI + k3d | Β. nginx + API | Γ. Managed cloud |
| --- | --- | --- | --- |
| Κόστος | Δωρεάν | Δωρεάν | Πληρωμένο |
| Ορατότητα scaling | Υψηλή | Χαμηλή | Μέτρια (CDN) |
| Custom metrics | Εύκολα (δικός μας κώδικας) | Χρειάζεται exporter | Εύκολα |
| Πολυπλοκότητα | Μέτρια | Μέτρια | Υψηλή |
| Μαθησιακή αξία | Υψηλή | Μέτρια | Υψηλή αλλά ακριβή |
| Αναπαραγωγιμότητα | `k3d` + README | `k3d` + README | Λογαριασμός cloud |

**Απόφαση:** Α (ADR 0001, 0002).

## Τελική αρχιτεκτονική

```mermaid
flowchart LR
  L[Locust / Browser hls.js] -->|HTTP :8081| T[Traefik Ingress]
  T --> S[Service video-server]
  S --> P1[Pod video-server]
  S --> P2[Pod video-server ... 2-10]
  P1 & P2 -->|read-only| V[(PV hostPath /mnt/videos<br/>media/hls)]
  PR[Prometheus] -->|ServiceMonitor scrape /metrics/ 15s| P1 & P2
  G[Grafana] --> PR
  A[Prometheus Adapter] -->|PromQL rate 1m| PR
  H[HPA] -->|custom.metrics.k8s.io| A
  H -->|metrics.k8s.io CPU| M[metrics-server]
  H -->|scale 2..10| D[Deployment video-server]
```

### Components
- **App** (`src/video_server`): FastAPI· `/videos` API, `/hls` StaticFiles, `/static` player, `/healthz`, `/readyz` (ελέγχει ότι υπάρχει `manifest.json`), `/metrics/` (Counter `video_server_requests_total{method,route,http_status}`, Histogram `video_server_request_duration_seconds{method,route}`). Οι διαδρομές ομαδοποιούνται (`/hls/segment`, `/hls/playlist`, ...) για χαμηλό cardinality.
- **Encoding** (`scripts/encode_hls.py`): ladder 240p/360p/720p/1080p, segments 6s, `master.m3u8` + `manifest.json`.
- **k8s** (`k8s/base`): namespace `video`, Deployment (requests 250m/256Mi, limits 500m/512Mi, probes), Service, Traefik Ingress, PV/PVC (`ReadOnlyMany`, hostPath), ConfigMap.
- **Overlays**: `hpa-cpu` (70% utilization) και `hpa-rps` (Pods metric, AverageValue 10). Ίδιο όνομα HPA ώστε η εναλλαγή να αντικαθιστά (ADR 0004, 0005).
- **Monitoring** (`k8s/monitoring`): Helm values για kube-prometheus-stack και prometheus-adapter, dashboard ως ConfigMap (configMapGenerator, label `grafana_dashboard=1`).
- **Load** (`loadtest/locustfile.py`): `HlsViewer` (master → variant → segments με `constant_pacing(6s)`), `StepLoadShape` ~22'.

## Πηγές
- HLS: RFC 8216 — https://datatracker.ietf.org/doc/html/rfc8216
- HPA (αλγόριθμος, behavior, custom metrics) — https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/
- Prometheus Adapter — https://github.com/kubernetes-sigs/prometheus-adapter
- kube-prometheus-stack — https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack
- k3d — https://k3d.io
- Kustomize — https://kubectl.docs.kubernetes.io/references/kustomize/
- Locust custom load shapes — https://docs.locust.io/en/stable/custom-load-shape.html
