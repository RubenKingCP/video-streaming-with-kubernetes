#!/usr/bin/env bash
# Καταγραφή των αποφάσεων του HPA κατά τη διάρκεια ενός πειράματος.
# Τρέξε το σε ξεχωριστό terminal πριν ξεκινήσει το Locust και σταμάτα το με Ctrl+C.
#
#   scripts/record_hpa.sh results/run3
#
# Γράφει:
#   <prefix>_hpa_watch.log  : κάθε αλλαγή του HPA (targets, replicas) με timestamp
#   <prefix>_hpa_events.txt : τα Kubernetes events του HPA (SuccessfulRescale κ.λπ.)
#                             στο τέλος, γιατί τα events σβήνονται μετά από ~1 ώρα
set -euo pipefail

prefix="${1:?χρήση: $0 results/<run>}"
ns="${NAMESPACE:-video}"
mkdir -p "$(dirname "$prefix")"

save_events() {
  kubectl -n "$ns" describe hpa video-server >"${prefix}_hpa_events.txt"
  echo "Αποθηκεύτηκαν: ${prefix}_hpa_watch.log, ${prefix}_hpa_events.txt"
}
trap save_events EXIT

kubectl -n "$ns" get hpa video-server --watch --no-headers \
  | while IFS= read -r line; do
      printf '%s %s\n' "$(date -Is)" "$line"
    done | tee "${prefix}_hpa_watch.log"
