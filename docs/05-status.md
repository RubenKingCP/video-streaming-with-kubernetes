# 05 – Status

*Τελευταία ενημέρωση: 2026-12-13*

## Milestones

- [x] Μέρος 1 – Encoding HLS, FastAPI app, tests
- [x] Μέρος 2 – Deploy σε k3d (Deployment, Service, Ingress, PV/PVC)
- [x] Μέρος 3 – Metrics, Prometheus, Grafana, Kustomize, pre-commit
- [x] Μέρος 4 – HPA σε CPU (scale-up και scale-down επιβεβαιωμένα)
- [x] Μέρος 5 – Locust με StepLoadShape, Run 1 (CPU)
- [x] Μέρος 6 – Prometheus Adapter + HPA σε RPS, Run 2
- [x] Kickoff: `docs/`, ADRs, `CLAUDE.md` (11/12)
- [x] Μέρος 8a – ServiceMonitor στο `kustomization.yaml` (#4)
- [x] Μέρος 8b – README: setup, deploy, monitoring, load test, αποτελέσματα (#5)
- [x] Μέρος 8c – CI (GitHub Actions: pytest, ruff, mypy) (#6)
- [x] Μέρος 8d – Non-root container (#7), topology spread (#8)
- [x] Μέρος 7 – Scripts γραφημάτων (#9)· μένει να τρέξουν με τα πραγματικά CSV
- [x] Μέρος 9 – Draft αναφοράς: `docs/report/report.md`
- [x] Μέρος 10 – Draft παρουσίασης (εκτός repo), με διαφάνειες 5G
- [ ] Review όλων των PRs, quiz, πρόβα παρουσίασης
- [ ] Zip στο e-class

## Χρονοδιάγραμμα (re-plan 11/12)
| Πότε | Τι |
| --- | --- |
| Πέμ 11/12 βράδυ | Kickoff docs, Μέρος 8 (ServiceMonitor, README, CI) |
| Παρ 12/12 έως απόγευμα | Μέρος 7 γραφήματα, Μέρος 9 draft αναφοράς, Μέρος 10 draft παρουσίασης |
| Τρ 15/12 – Τετ 16/12 | Review PRs, merge, συνολικό quiz |
| Πέμ 17/12 | Πρόβα παρουσίασης, τελικές διορθώσεις |
| Παρ 18/12 | Παράδοση zip |

## Αποτελέσματα πειραμάτων (σύνοψη)
| | Run 1 – CPU 70% | Run 2 – RPS 10/pod |
| --- | --- | --- |
| Max pods (600 users) | 7 | 10 (max) |
| p95 segment στις ανόδους | ~40–43 ms | ~25 ms |
| p95 steady | ~5 ms | ~5 ms |
| CPU/pod steady στην κορυφή | ~60% | ~40% |
| Scale-down σε 2 | ~10' μετά την πτώση | ~9' μετά την πτώση |

Screenshots Grafana: `results/run1-grafana-30min.png`, `results/run2-rps-grafana-1h.png` (εκτός repo).

## TODO before production
- Caching headers / CDN για τα segments (τώρα κάθε αίτημα φτάνει στο pod).
- Image tag ανά version αντί για `video-server:dev`.
- Grafana password από Secret, όχι από values.
- `maxReplicas` και HPA `behavior` ρυθμισμένα στο πραγματικό φορτίο (το Run 2 χτύπησε το max).
- Storage: hostPath → ReadWriteMany/object storage.

## Test results
- 2026-12-11: `uv run pytest` → 29 passed. `ruff check .` → καθαρό. mypy: δεν έτρεξε ακόμα σε CI.
- Success criteria χωρίς αυτόματο test: fresh-clone deploy, αναπαραγωγή γραφημάτων.
