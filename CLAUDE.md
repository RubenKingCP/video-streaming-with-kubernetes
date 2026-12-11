# CLAUDE.md

Κλιμάκωση ροής βίντεο (HLS) σε Kubernetes με HPA σε CPU και σε custom metric (εργασία μαθήματος «Αρχιτεκτονικές Δικτύων», παράδοση 18/12/2026).

**Διάβασε πρώτα τον φάκελο `docs/` πριν κάνεις οποιαδήποτε αλλαγή.** Οι αποφάσεις είναι στο `docs/decisions/` (ADRs).

## Current phase

5 – Review gate (re-plan υπάρχοντος project). Μέρη 1–6 υλοποιημένα· μένουν 7 (γραφήματα), 8 (polish), 9 (αναφορά), 10 (παρουσίαση). Δες `docs/05-status.md`.

## Stack

- Python 3.15, FastAPI + uvicorn, `prometheus_client`
- ffmpeg (offline multi-bitrate HLS: 240p/360p/720p/1080p, segments 6s)
- k3d (k3s σε Docker, 1 server + 2 agents), Traefik Ingress, Kustomize (`base` + `overlays`)
- kube-prometheus-stack (Helm), Prometheus Adapter (Helm), Grafana dashboards as code
- Locust (load generator), pandas/matplotlib (γραφήματα αναφοράς)
- uv, ruff, mypy, pytest, pre-commit

## Commands

| Τι | Εντολή |
| --- | --- |
| Εγκατάσταση deps | `uv sync` |
| Τοπικό τρέξιμο | `uv run uvicorn video_server.main:app --reload` |
| Tests | `uv run pytest` |
| Lint / format | `uv run ruff check . && uv run ruff format --check .` |
| Type check | `uv run mypy src` |
| Όλα τα hooks | `uv run pre-commit run --all-files` |
| Encode βίντεο | `uv run python scripts/encode_hls.py media/originals/<file>.mp4` |
| Build + import image | `docker build -t video-server:dev . && k3d image import video-server:dev -c video` |
| Deploy (CPU HPA) | `kubectl apply -k k8s/overlays/hpa-cpu` |
| Deploy (RPS HPA) | `kubectl apply -k k8s/overlays/hpa-rps` |
| Load test | δες docstring του `loadtest/locustfile.py` |

## Conventions

- Conventional Commits (`type(scope): subject`), ένα θέμα ανά commit. Scopes: `k8s`, `monitoring`, `metrics`, `loadtest`, `docs`, `ci`.
- Branches: `main` + `feature/<name>`. Ποτέ απευθείας push στο `main`.
- Manifests: labels `app.kubernetes.io/name`, namespace `video` (app) και `monitoring`.
- Ένα HPA ανά Deployment: η εναλλαγή CPU/RPS γίνεται με overlay, με ίδιο όνομα HPA.

## Security rules

- Κανένα secret στο repo. Το `.env` είναι στο `.gitignore`· μόνο `.env.example` μπαίνει.
- Το `adminPassword` του Grafana στο `k8s/monitoring/values.yaml` είναι μόνο για τοπικό cluster.
- Το cluster είναι τοπικό (k3d, port 8081)· τίποτα δεν εκτίθεται δημόσια.
- Τα `video_id` επικυρώνονται με regex (path traversal)· κράτα το έτσι.

## Working loop

plan → μικρή αλλαγή σε `feature/<name>` → ο χρήστης κάνει review το diff → tests/lint/mypy → commit → PR → merge.

Ο Claude γράφει μικρά PRs· ο χρήστης κάνει review κάθε diff και πρέπει να μπορεί να εξηγήσει κάθε γραμμή (εξετάζεται στην παρουσίαση). Όχι vibe coding: κανένα merge χωρίς review, κανένα test δεν «διορθώνεται» αποδυναμώνοντάς το.
