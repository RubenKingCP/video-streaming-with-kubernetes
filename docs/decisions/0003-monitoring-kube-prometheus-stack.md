# 0003 – Monitoring με kube-prometheus-stack

- **Date:** 2026-12-01 (καταγραφή 2026-12-11)
- **Status:** accepted

## Context
Χρειαζόμαστε metrics εφαρμογής για γραφήματα, live demo και custom-metric HPA.

## Options considered
1. kube-prometheus-stack (Prometheus Operator + Grafana) με Helm.
2. Σκέτο Prometheus + Grafana με χειροκίνητα manifests.
3. Managed (Grafana Cloud free tier).

## Decision
Επιλογή 1, με `serviceMonitorSelectorNilUsesHelmValues: false` ώστε να διαβάζει ServiceMonitor χωρίς label `release`. Dashboard as code μέσω configMapGenerator και του Grafana sidecar.

## Consequences
- Η ανακάλυψη targets γίνεται με ServiceMonitor (`/metrics/`, 15s).
- Το ServiceMonitor CRD πρέπει να υπάρχει πριν το `kubectl apply -k` της εφαρμογής, άρα πρώτα εγκαθίσταται το monitoring.
- Το admin password του Grafana στο values είναι μόνο για τοπική χρήση.
