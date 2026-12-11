# 02 – Στόχοι

## Δήλωση
Μια υπηρεσία ροής βίντεο HLS (FastAPI) τρέχει σε τοπικό multi-node Kubernetes cluster (k3d) και κλιμακώνεται αυτόματα με τον Horizontal Pod Autoscaler. Μετράμε με Prometheus/Grafana και συγκρίνουμε δύο πολιτικές κλιμάκωσης, μία σε CPU και μία σε custom metric (αιτήματα segments ανά δευτερόλεπτο ανά pod), κάτω από ελεγχόμενο φορτίο Locust με φάσεις ανόδου και καθόδου.

## MVP (για την παράδοση)
- [x] Offline multi-bitrate encoding (4 ποιότητες, segments 6s)
- [x] FastAPI: API βίντεο, HLS static, player hls.js, `/healthz`, `/readyz`, `/metrics`
- [x] Deployment σε k3d (Deployment, Service, Ingress, PV/PVC, ConfigMap) με Kustomize
- [x] Prometheus + Grafana, ServiceMonitor, dashboard as code
- [x] HPA σε CPU (70%)
- [x] HPA σε custom metric μέσω Prometheus Adapter (10 req/s/pod)
- [x] Locust με StepLoadShape (50→300→600→300→50)
- [x] Run 1 (CPU) και Run 2 (RPS) εκτελέστηκαν
- [ ] Γραφήματα σύγκρισης από τα CSV (Μέρος 7)
- [ ] Code polish, README, CI (Μέρος 8)
- [ ] Αναφορά (Μέρος 9)
- [ ] Παρουσίαση (Μέρος 10)

## Later / εκτός MVP
- Τρίτο run με target 15 req/s, ή HPA `behavior` tuning.
- Caching/CDN μπροστά από τα segments.

## Success criteria (ελέγξιμα)
- [x] `uv run pytest` περνάει (29/29 στις 11/12)
- [x] `ruff check` καθαρό
- [ ] CI πράσινο σε κάθε PR
- [ ] Fresh clone + README οδηγίες → λειτουργικό cluster χωρίς χειροκίνητα βήματα εκτός README
- [x] Με 600 χρήστες το HPA κάνει scale-up και επιστρέφει σε 2 pods μετά το φορτίο (Run 1 και Run 2)
- [x] Το custom metric `video_segment_requests_per_second` εμφανίζεται στο `custom.metrics.k8s.io`
- [ ] Τα γραφήματα της αναφοράς αναπαράγονται από script (`results/*.csv` → PNG)

## Non-goals
- Live streaming / transcoding σε πραγματικό χρόνο.
- Αυθεντικοποίηση, DRM, πολλαπλοί χρήστες.
- Δημόσιο cloud / production deployment.
- VPA / Cluster Autoscaler.

## Μαθησιακοί στόχοι
- Να εξηγεί ο φοιτητής: HLS και ABR, requests/limits, probes, ServiceMonitor → Prometheus → Adapter → HPA, τον αλγόριθμο του HPA και τα trade-offs CPU έναντι RPS.
