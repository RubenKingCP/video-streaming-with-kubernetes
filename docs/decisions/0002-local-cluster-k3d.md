# 0002 – Τοπικό cluster με k3d και Traefik

- **Date:** 2026-11-28 (καταγραφή 2026-12-11)
- **Status:** accepted

## Context
Η εργασία ζητά multi-node cluster, χωρίς κόστος, που να τρέχει στο laptop (Fedora 45).

## Options considered
1. minikube (αρχικά manifests σε minikube-style).
2. kind.
3. k3d (k3s σε Docker).
4. Managed cloud (GKE/EKS).

## Decision
k3d με 1 server + 2 agents (`k3d cluster create video --agents 2 -p "8081:80@loadbalancer" -v "$PWD/media/hls:/mnt/videos@all"`), με το ενσωματωμένο Traefik Ingress και metrics-server.

## Consequences
- Multi-node σε λίγα δευτερόλεπτα, με Ingress και metrics-server έτοιμα.
- Τα images μπαίνουν με `k3d image import` και `imagePullPolicy: IfNotPresent` (με `Always` αποτυγχάνει με ErrImagePull).
- Το volume είναι hostPath σε κάθε node (`@all`)· σε Fedora χρειάζεται προσοχή στο SELinux.
- Όλοι οι κόμβοι μοιράζονται το ίδιο CPU του laptop, άρα τα αποτελέσματα δεν είναι απόλυτα.
