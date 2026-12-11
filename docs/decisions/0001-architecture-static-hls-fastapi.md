# 0001 – Static HLS από FastAPI

- **Date:** 2026-11-28 (καταγραφή 2026-12-11)
- **Status:** accepted

## Context
Χρειαζόμαστε υπηρεσία βίντεο όπου το φορτίο ανά pod να είναι μετρήσιμο και να προκαλεί ορατό autoscaling σε laptop.

## Options considered
1. FastAPI σερβίρει pre-encoded HLS (offline ffmpeg).
2. nginx για static + ξεχωριστό API.
3. Live transcoding ανά αίτημα.

## Decision
Επιλογή 1. HLS (RFC 8216) με 4 ποιότητες και segments 6s, κωδικοποιημένα offline.

## Consequences
- Το κόστος CPU είναι I/O και Python overhead ανά segment, άρα κλιμακώνεται γραμμικά με τους θεατές (~users/6 req/s).
- Το live transcoding μένει εκτός (non-goal)· θα έκανε το CPU κόστος πολύ μεγαλύτερο και θορυβώδες.
- Η Python είναι πιο αργή από nginx: αποδεκτό, γιατί βοηθά να φανεί το scaling.
