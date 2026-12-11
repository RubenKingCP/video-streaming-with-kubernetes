# 0004 – HPA σε CPU και σε custom metric (σύγκριση)

- **Date:** 2026-12-10
- **Status:** accepted

## Context
Η εργασία συγκρίνει πολιτικές autoscaling. Η CPU είναι έμμεση ένδειξη φορτίου· τα αιτήματα segments ανά δευτερόλεπτο είναι άμεση.

## Options considered
1. Μόνο CPU (Resource metric, 70%).
2. Custom metric `video_segment_requests_per_second` (Pods, AverageValue) μέσω Prometheus Adapter.
3. External metric / KEDA.

## Decision
Υλοποιούνται τα 1 και 2 και συγκρίνονται με το ίδιο φορτίο Locust. Το target 10 req/s/pod επιλέχθηκε από το Run 1 (~20 req/s ≈ 100% του request 250m, άρα 10 ≈ 50%). Το KEDA μένει εκτός για να μη προστεθεί άλλο component.

## Consequences
- Run 1 (CPU): 2→7 pods, p95 έως ~43 ms στις ανόδους, ~60% CPU σε steady state.
- Run 2 (RPS): 2→10 pods (χτύπησε max), p95 έως ~25 ms, ~40% CPU.
- Trade-off: το RPS HPA είναι αναλογικό και αντιδρά νωρίτερα (καλύτερο QoS) αλλά χρησιμοποιεί περισσότερα pods (κόστος). Με target 15 θα έφτανε περίπου στα 7.
