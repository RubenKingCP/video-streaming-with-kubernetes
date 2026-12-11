# 0005 – Kustomize base + overlays για εναλλαγή HPA

- **Date:** 2026-12-10
- **Status:** accepted

## Context
Δύο HPA στο ίδιο Deployment συγκρούονται. Θέλουμε εύκολη εναλλαγή πολιτικής ανάμεσα στα πειράματα.

## Options considered
1. Δύο αρχεία HPA, χειροκίνητο apply/delete.
2. Helm chart με value για το metric.
3. Kustomize `base` + `overlays/hpa-cpu` και `overlays/hpa-rps`.

## Decision
Επιλογή 3, με ίδιο όνομα HPA (`video-server`) ώστε το `kubectl apply -k` του άλλου overlay να το αντικαθιστά.

## Consequences
- `kubectl apply -k k8s/overlays/hpa-cpu` ή `.../hpa-rps`: μία εντολή ανά πείραμα.
- Το `base` δεν έχει HPA ούτε `replicas` (το ορίζει το HPA, minReplicas 2).
