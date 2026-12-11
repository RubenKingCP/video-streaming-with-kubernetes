# 04 – Workflow

## Repo layout
```
src/video_server/     app (FastAPI, routers, static player)
scripts/              encode_hls.py (ffmpeg)
k8s/base/             Kustomize base (app)
k8s/overlays/         hpa-cpu, hpa-rps
k8s/monitoring/       Helm values, dashboards as code
loadtest/             Locust
tests/                pytest
docs/                 σχέδιο, ADRs, status
media/, results/      gitignored (βίντεο, CSV)
```

## Branching και commits
- `main` προστατευμένο στην πράξη: αλλαγές μόνο μέσω `feature/<name>` και PR.
- Conventional Commits, ένα θέμα ανά commit (π.χ. το locustfile ανήκει σε `test(loadtest)`, όχι σε `feat(k8s)`).
- Δεν ξαναγράφουμε ιστορικό στο `main`.

## Dev environment
- `uv sync` (Python 3.15 από `.python-version`), `.env` από `.env.example`.
- k3d cluster `video` (ADR 0002). Fedora 45, bash.

## Tooling
- ruff (lint + format), mypy, pytest, pre-commit (`uv run pre-commit install`).
- CI: GitHub Actions με τα ίδια checks σε κάθε push/PR (Μέρος 8).

## Πώς δουλεύουμε μαζί
1. Plan: ποια αρχεία αλλάζουν και γιατί.
2. Ο Claude γράφει μικρό PR σε `feature/<name>`, με «τι άλλαξε, γιατί, τι να κοιτάξεις, πώς το τεστάρεις».
3. Ο χρήστης κάνει review το diff και ρωτά ό,τι δεν καταλαβαίνει.
4. Τρέχουν tests, ruff, mypy (τοπικά και CI).
5. Merge.

## Milestones μέχρι την παράδοση
Δες `docs/05-status.md`.
