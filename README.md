# Video streaming with Kubernetes

Κλιμάκωση υπηρεσίας ροής βίντεο **HLS** σε τοπικό Kubernetes cluster (k3d) με **Horizontal Pod Autoscaler**, monitoring με Prometheus/Grafana και load testing με Locust. Εργασία για το μάθημα «Αρχιτεκτονικές Δικτύων».

## Εγκατάσταση από το μηδέν

Μόνο εντολές, με μία γραμμή εξήγηση η καθεμία: εργαλεία, clone, κωδικοποίηση βίντεο, cluster, monitoring, εφαρμογή με HPA, έλεγχος, Locust, καθάρισμα.

- [Windows (PowerShell)](docs/guides/odigos-ekkinisis-windows.pdf)
- [Ubuntu (bash)](docs/guides/odigos-ekkinisis-ubuntu.pdf)

## Demo (~5 λεπτά)

Αναλυτικά βήματα: [demo-parousiasis.pdf](docs/guides/demo-parousiasis.pdf). Προϋπόθεση: έχεις κάνει την εγκατάσταση και τρέχει το overlay `hpa-cpu`.

```bash
kubectl get nodes                      # 3 κόμβοι: 1 server + 2 agents
kubectl -n video get pods -o wide      # 2 pods σε διαφορετικούς κόμβους
# browser: http://localhost:8081       # player, αλλαγή ποιότητας
kubectl -n video get hpa -w            # 2ο terminal: replicas ζωντανά

# 3ο terminal: θεατές με Locust (50 -> 300 χρήστες)
HLS_VIDEO_IDS=$(ls media/hls | paste -sd, -) uv run locust \
  -f loadtest/locustfile.py --host http://localhost:8081 --headless

# browser: http://grafana.localhost:8081  # dashboard "Video Streaming"
# Ctrl+C στο Locust -> scale-in μετά από ~5' (stabilization 300s)
kubectl -n video describe hpa video-server   # events των αποφάσεων
```

Σε PowerShell, πριν από το `uv run locust`: `$env:HLS_VIDEO_IDS = (Get-ChildItem media\hls -Directory).Name -join ","`.

Σχέδιο, αρχιτεκτονική και αποφάσεις: [`docs/`](docs/).
