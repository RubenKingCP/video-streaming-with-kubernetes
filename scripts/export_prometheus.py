"""Εξαγωγή μετρικών του Prometheus σε CSV για ένα παράθυρο πειράματος.

Το Locust γράφει μόνο ό,τι βλέπει ο client (users, req/s, latency). Τα
replicas και η CPU ζουν στο Prometheus, οπότε τα τραβάμε με το HTTP API
(/api/v1/query_range) για το ίδιο χρονικό διάστημα με το CSV του Locust.

Τρέξιμο (σε άλλο terminal: port-forward προς το Prometheus):
    kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090
    uv run python scripts/export_prometheus.py \
        --locust-csv results/run1_stats_history.csv --out results/run1_prometheus.csv

Χρησιμοποιεί μόνο τη standard library (urllib, csv), χωρίς extra dependencies.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

NAMESPACE = "video"
DEPLOYMENT = "video-server"

# Στήλη CSV -> PromQL. Κάθε query επιστρέφει μία χρονοσειρά (sum/avg/max).
QUERIES: dict[str, str] = {
    "replicas": (
        f'max(kube_deployment_status_replicas{{namespace="{NAMESPACE}",'
        f'deployment="{DEPLOYMENT}"}})'
    ),
    "ready_replicas": (
        f'max(kube_deployment_status_replicas_ready{{namespace="{NAMESPACE}",'
        f'deployment="{DEPLOYMENT}"}})'
    ),
    "hpa_desired_replicas": (
        f'max(kube_horizontalpodautoscaler_status_desired_replicas{{namespace="{NAMESPACE}"}})'
    ),
    "cpu_cores_per_pod": (
        f'avg(rate(container_cpu_usage_seconds_total{{namespace="{NAMESPACE}",'
        f'container="{DEPLOYMENT}"}}[1m]))'
    ),
    "segment_rps_total": (
        f'sum(rate(video_server_requests_total{{namespace="{NAMESPACE}",'
        f'route="/hls/segment"}}[1m]))'
    ),
    "segment_rps_per_pod": (
        f'avg(sum by (pod) (rate(video_server_requests_total{{namespace="{NAMESPACE}",'
        f'route="/hls/segment"}}[1m])))'
    ),
    "server_p95_segment_seconds": (
        "histogram_quantile(0.95, sum by (le) (rate("
        f'video_server_request_duration_seconds_bucket{{namespace="{NAMESPACE}",'
        f'route="/hls/segment"}}[1m])))'
    ),
    "error_rps": (
        f'sum(rate(video_server_requests_total{{namespace="{NAMESPACE}",'
        f'http_status=~"5.."}}[1m])) or vector(0)'
    ),
}


def locust_window(path: Path) -> tuple[float, float]:
    """Πρώτο και τελευταίο Timestamp (unix seconds) του stats_history CSV."""
    with path.open(newline="") as f:
        stamps = [float(row["Timestamp"]) for row in csv.DictReader(f)]
    if not stamps:
        raise SystemExit(f"Άδειο CSV: {path}")
    return min(stamps), max(stamps)


def query_range(
    base_url: str, promql: str, start: float, end: float, step: int
) -> dict[float, float]:
    """Τρέχει ένα range query και επιστρέφει {timestamp: value}."""
    params = urllib.parse.urlencode(
        {"query": promql, "start": start, "end": end, "step": step}
    )
    url = f"{base_url.rstrip('/')}/api/v1/query_range?{params}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        body = json.load(resp)
    if body.get("status") != "success":
        raise RuntimeError(f"Prometheus error: {body}")
    result = body["data"]["result"]
    if not result:
        return {}
    return {float(t): float(v) for t, v in result[0]["values"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--locust-csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--prometheus", default="http://localhost:9090")
    parser.add_argument("--step", type=int, default=15, help="δευτερόλεπτα")
    parser.add_argument(
        "--pad", type=int, default=60, help="extra δευτερόλεπτα πριν/μετά"
    )
    args = parser.parse_args()

    start, end = locust_window(args.locust_csv)
    start, end = start - args.pad, end + args.pad

    columns: dict[str, dict[float, float]] = {}
    for name, promql in QUERIES.items():
        columns[name] = query_range(args.prometheus, promql, start, end, args.step)
        print(f"{name}: {len(columns[name])} σημεία", file=sys.stderr)

    stamps = sorted({t for series in columns.values() for t in series})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", *QUERIES])
        for t in stamps:
            writer.writerow([int(t), *(columns[n].get(t, "") for n in QUERIES)])
    print(f"Έγραψα {len(stamps)} γραμμές στο {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
