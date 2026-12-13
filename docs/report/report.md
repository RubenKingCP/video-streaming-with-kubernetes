---
title: "Κλιμάκωση Ροής Βίντεο σε Kubernetes"
course: "Αρχιτεκτονικές Δικτύων Επόμενης Γενιάς, Τεχνολογίες και Εφαρμογές"
author: "[Ονοματεπώνυμο]"
am: "[ΑΜ]"
department: "Τμήμα Μηχανικών Η/Υ και Πληροφορικής (CEID), Πανεπιστήμιο Πατρών"
date: "Δεκέμβριος 2026"
academic_year: "2026–2027"
repo: "https://github.com/RubenKingCP/video-streaming-with-kubernetes"
---

# Κλιμάκωση Ροής Βίντεο σε Kubernetes

**[Ονοματεπώνυμο]** · ΑΜ **[ΑΜ]** · CEID, Πανεπιστήμιο Πατρών · Δεκέμβριος 2026

**Κώδικας:** <https://github.com/RubenKingCP/video-streaming-with-kubernetes>

## Περίληψη

Η εργασία υλοποιεί μια containerized υπηρεσία video streaming (HLS) και την αξιολογεί πειραματικά σε τοπικό multi-node Kubernetes cluster (k3d, 3 κόμβοι). Ένας workload generator (Locust) προσομοιώνει έως 600 ταυτόχρονους θεατές σε φάσεις ανόδου και καθόδου. Συγκρίνονται δύο πολιτικές Horizontal Pod Autoscaling: (α) με βάση τη χρήση CPU (στόχος 70%) και (β) με βάση μια μετρική εφαρμογής, τα αιτήματα segments ανά δευτερόλεπτο ανά pod (στόχος 10), που εκτίθεται στο Kubernetes μέσω Prometheus Adapter. Με το ίδιο φορτίο, το HPA σε CPU έφτασε τα 7 pods με αιχμές p95 latency ~43 ms στις ράμπες, ενώ το HPA σε req/s έφτασε τα 10 pods (το όριο `maxReplicas`) με αιχμές ~25 ms. Η CPU είναι έμμεσο και καθυστερημένο σήμα για μια υπηρεσία που κυρίως μεταφέρει αρχεία· η μετρική εφαρμογής είναι ανάλογη των θεατών και προβλέψιμη, αλλά κοστίζει περισσότερους πόρους. Το αποτέλεσμα συνδέεται με το πρόβλημα του παρόχου 5G: χωρητικότητα σε edge sites με περιορισμένους πόρους και ανταλλαγή μεταξύ κόστους και ποιότητας εμπειρίας (QoE).

## 1. Εισαγωγή και πρόβλημα

Οι υπηρεσίες video streaming δεν έχουν σταθερή ζήτηση. Οι θεατές αυξάνονται το βράδυ, σε ζωντανές μεταδόσεις ή όταν ένα περιεχόμενο γίνεται δημοφιλές, και μειώνονται απότομα μετά. Ένας πάροχος με σταθερό αριθμό servers έχει δύο κακές επιλογές: να διαστασιολογήσει για την αιχμή και να πληρώνει πόρους που μένουν αδρανείς τον περισσότερο χρόνο, ή να διαστασιολογήσει για τον μέσο όρο και να χαλάει η εμπειρία στην αιχμή (αργή εκκίνηση, κολλήματα, πτώση ποιότητας).

Το Kubernetes λύνει το πρόβλημα σε επίπεδο εφαρμογής: η υπηρεσία τρέχει ως πολλά πανομοιότυπα pods πίσω από ένα Service, και ο **Horizontal Pod Autoscaler (HPA)** αλλάζει αυτόματα τον αριθμό τους με βάση μια μετρική. Το ερώτημα της εργασίας δεν είναι αν το autoscaling «δουλεύει», αλλά **ποια μετρική εκφράζει σωστά το φορτίο ενός video server** και τι κοστίζει η κάθε επιλογή σε πόρους και σε ποιότητα υπηρεσίας.

Στόχοι:

1. Υπηρεσία video streaming με endpoint από το οποίο ένας client ζητά και λαμβάνει video.
2. Containerization, ώστε το ίδιο image να τρέχει τοπικά και στο Kubernetes χωρίς αλλαγές.
3. Ανάπτυξη σε multi-node cluster με αιτιολογημένους μηχανισμούς resource management, service discovery, health checking και workload placement.
4. Workload generator με ελεγχόμενο αριθμό ταυτόχρονων θεατών και φάσεις ανόδου και καθόδου.
5. HPA σε CPU και σε μετρική εφαρμογής, με σύγκριση.
6. Monitoring και γραφική συσχέτιση φορτίου, αποφάσεων scaling και απόδοσης.

Η σύνδεση με τα δίκτυα 5G (eMBB, MEC, network slicing, cloud-native core) αναλύεται στην Ενότητα 10.

## 2. Αρχιτεκτονική

```
Locust (θεατές) / Browser (hls.js)
        │  HTTP :8081
        ▼
Traefik Ingress ──► Service video-server (ClusterIP) ──► Pods video-server (2..10)
                                                          │  read-only
                                                          ▼
                                              PV hostPath /mnt/videos (HLS αρχεία)

Prometheus ──scrape /metrics/ κάθε 15 s (ServiceMonitor)──► Pods
Grafana ──► Prometheus
Prometheus Adapter ──PromQL rate[1m]──► Prometheus
HPA ──custom.metrics.k8s.io──► Adapter     HPA ──metrics.k8s.io (CPU)──► metrics-server
HPA ──scale──► Deployment video-server
```

*Σχήμα 1: Συνολική αρχιτεκτονική. Το διάγραμμα σε μορφή Mermaid υπάρχει στο `docs/03-architecture.md`.*

Η ροή ενός αιτήματος: ο client στέλνει HTTP αίτημα στη θύρα 8081 του host, που το k3d προωθεί στον Traefik Ingress Controller. Ο Traefik δρομολογεί με βάση τον κανόνα του Ingress στο Service `video-server`, και το Service μοιράζει τα αιτήματα στα έτοιμα (ready) pods. Κάθε pod διαβάζει τα αρχεία HLS από ένα κοινόχρηστο read-only volume.

Η ροή του ελέγχου: το Prometheus συλλέγει τις μετρικές της εφαρμογής κάθε 15 s. Ο Prometheus Adapter μετατρέπει ένα PromQL query σε μετρική του Kubernetes API (`custom.metrics.k8s.io`). Ο HPA διαβάζει είτε τη CPU (από το metrics-server) είτε αυτή τη μετρική και αλλάζει το `replicas` του Deployment.

| Επίπεδο | Τεχνολογία | Γιατί |
| --- | --- | --- |
| Πρωτόκολλο | HLS (RFC 8216) | Απλό HTTP, multi-bitrate, υποστήριξη από browsers μέσω hls.js |
| Εφαρμογή | Python, FastAPI, uvicorn | Δικός μας κώδικας για custom metrics, ασύγχρονο I/O |
| Encoding | ffmpeg, offline | Το encoding γίνεται μία φορά· τα pods σερβίρουν μόνο αρχεία |
| Cluster | k3d (k3s σε Docker), 1 server + 2 agents | Πραγματικό multi-node σε laptop, δωρεάν |
| Ingress | Traefik (ενσωματωμένο στο k3s) | Έρχεται έτοιμο, χωρίς extra εγκατάσταση |
| Manifests | Kustomize (base + overlays) | Εναλλαγή HPA χωρίς διπλά αρχεία |
| Monitoring | kube-prometheus-stack (Helm), Grafana | Prometheus Operator, ServiceMonitor, dashboards as code |
| Custom metrics | Prometheus Adapter (Helm) | Γέφυρα Prometheus → HPA |
| Φορτίο | Locust | Python, custom load shapes, CSV αποτελέσματα |
| Ποιότητα κώδικα | uv, ruff, mypy, pytest, pre-commit, GitHub Actions | Αναπαραγώγιμο περιβάλλον, έλεγχοι σε κάθε PR |

*Πίνακας 1: Τεχνολογίες και αιτιολόγηση. Οι μεγάλες αποφάσεις καταγράφονται ως ADRs στο `docs/decisions/`.*

## 3. Υπηρεσία video streaming

### 3.1 Επιλογή πρωτοκόλλου: HLS

Εξετάστηκαν τρεις οικογένειες πρωτοκόλλων:

- **RTMP / RTSP:** μόνιμη σύνδεση και κατάσταση στον server. Δύσκολο load balancing (ο θεατής «κολλάει» σε ένα pod) και δεν παίζει απευθείας σε browser.
- **WebRTC:** πολύ χαμηλή καθυστέρηση, για βιντεοκλήσεις. Πολύπλοκο (ICE, STUN/TURN) και περιττό για video on demand.
- **HTTP adaptive streaming (HLS, MPEG-DASH):** το video κόβεται σε μικρά αρχεία (segments) σε πολλές ποιότητες. Ο client κατεβάζει με απλά HTTP GET.

Επιλέχθηκε το **HLS** γιατί κάθε αίτημα είναι ανεξάρτητο (stateless). Αυτό είναι το κλειδί για το horizontal scaling: οποιοδήποτε pod μπορεί να εξυπηρετήσει οποιοδήποτε segment, άρα το Service μπορεί να μοιράζει ελεύθερα και ένα νέο pod είναι αμέσως χρήσιμο. Το DASH θα είχε την ίδια συμπεριφορά· το HLS προτιμήθηκε για την ευρύτερη υποστήριξη και το απλούστερο format των playlists.

### 3.2 Encoding

Το `scripts/encode_hls.py` καλεί το ffmpeg μία φορά ανά βίντεο και παράγει ένα **bitrate ladder** τεσσάρων ποιοτήτων:

| Ποιότητα | Ανάλυση | Video bitrate |
| --- | --- | --- |
| 240p | 426×240 | 400 kb/s |
| 360p | 640×360 | 800 kb/s |
| 720p | 1280×720 | 2800 kb/s |
| 1080p | 1920×1080 | 5000 kb/s |

*Πίνακας 2: Bitrate ladder.*

Κάθε ποιότητα κόβεται σε segments των 6 s (`.ts`) με δικό της variant playlist. Ένα `master.m3u8` δείχνει τις τέσσερις ποιότητες και ένα `manifest.json` κρατά τα μεταδεδομένα (τίτλος, διάρκεια, ποιότητες) για το API. Κάθε βίντεο αποθηκεύεται σε φάκελο με τυχαίο αναγνωριστικό. Το encoding γίνεται **offline**: τα pods δεν κάνουν transcoding, μόνο σερβίρουν αρχεία. Αυτή η επιλογή είναι κρίσιμη για την ερμηνεία των αποτελεσμάτων: το κόστος CPU ανά αίτημα είναι το κόστος του HTTP και της ανάγνωσης αρχείου, όχι της κωδικοποίησης.

### 3.3 Εφαρμογή (FastAPI)

Η εφαρμογή (`src/video_server/`) εκθέτει:

| Endpoint | Περιγραφή |
| --- | --- |
| `GET /` | Σελίδα με player (hls.js) και επιλογή ποιότητας |
| `GET /videos`, `GET /videos/{id}` | Λίστα και μεταδεδομένα βίντεο (JSON) |
| `GET /hls/{id}/master.m3u8` και `/hls/{id}/{q}/...` | Playlists και segments (StaticFiles) |
| `GET /healthz` | Liveness: η διεργασία απαντά |
| `GET /readyz` | Readiness: υπάρχει ο φάκελος βίντεο και τουλάχιστον ένα `manifest.json` |
| `GET /metrics/` | Μετρικές σε format Prometheus |

*Πίνακας 3: Endpoints της υπηρεσίας.*

Το endpoint μέσω του οποίου ο client λαμβάνει video content είναι το `/hls/{id}/master.m3u8`· από εκεί ο player βρίσκει τα variant playlists και τα segments.

**Μετρικές.** Ένα HTTP middleware μετρά κάθε αίτημα σε δύο μετρικές του `prometheus_client`:

- `video_server_requests_total{method, route, http_status}` (Counter)
- `video_server_request_duration_seconds{method, route}` (Histogram)

Το `route` δεν είναι το πλήρες path αλλά μια **ομάδα** (`/hls/segment`, `/hls/playlist`, `/videos`, `/static`, ...). Αν χρησιμοποιούσαμε το πλήρες path, κάθε segment θα δημιουργούσε νέα χρονοσειρά (high cardinality) και το Prometheus θα γέμιζε με χιλιάδες σειρές. Τα `/healthz`, `/readyz` και `/metrics` εξαιρούνται ώστε οι probes και το scraping να μη φαίνονται ως φορτίο.

**Ασφάλεια.** Το `video_id` του API επικυρώνεται με regex (`^[a-zA-Z0-9_-]+$`), ώστε να μη γίνεται path traversal (`../`). Τα αρχεία βίντεο είναι read-only.

**Ποιότητα κώδικα.** 29 tests με pytest (health, metrics, API, path traversal), ruff για lint και format, mypy για type checking, pre-commit hooks και GitHub Actions που τρέχουν όλα τα παραπάνω σε κάθε pull request.

## 4. Containerization

Το `Dockerfile` χτίζει ένα image με βάση το `python:3.15-slim`:

1. Αντιγράφει το `uv` από το επίσημο image (pinned version).
2. Αντιγράφει **πρώτα** μόνο τα `pyproject.toml` και `uv.lock` και εγκαθιστά τα dependencies. Έτσι το layer των dependencies μένει στο cache του Docker όσο δεν αλλάζουν, και μια αλλαγή στον κώδικα ξαναχτίζει μόνο τα τελευταία layers.
3. Αντιγράφει τον κώδικα και εγκαθιστά το ίδιο το project (`--no-dev`: χωρίς pytest, ruff κ.λπ. στο runtime).
4. Τρέχει ως **non-root** χρήστης (UID 10001).
5. `CMD uvicorn video_server.main:app --host 0.0.0.0 --port 8000`.

Το `--host 0.0.0.0` είναι απαραίτητο: με `127.0.0.1` ο server θα άκουγε μόνο στο loopback του container, και ούτε το kubelet (για τις probes, που χτυπούν το IP του pod) ούτε το Service θα έφταναν σε αυτόν.

Το `.dockerignore` εξαιρεί τα βίντεο, τα tests, τα manifests, τα αποτελέσματα και τα docs. Τα βίντεο **δεν** μπαίνουν στο image: φορτώνονται από volume, ώστε το ίδιο image να σερβίρει οποιοδήποτε περιεχόμενο.

**Επαλήθευση τοπικά:** `docker run -p 8000:8000 -v ./media/hls:/videos:ro -e VIDEOS_DIR=/videos video-server:dev`, και στο `http://localhost:8000` το video παίζει στον browser σε όλες τις ποιότητες. Το ίδιο image (`video-server:dev`) εισάγεται στο cluster με `k3d image import`, χωρίς καμία αλλαγή στην εφαρμογή· η διαφορά περιβάλλοντος (π.χ. `VIDEOS_DIR=/videos`) δίνεται από ConfigMap. Στο Kubernetes ορίζεται `imagePullPolicy: IfNotPresent`, γιατί το image υπάρχει μόνο τοπικά στους κόμβους και ένα `Always` θα αποτύγχανε με `ErrImagePull`.

## 5. Ανάπτυξη σε multi-node Kubernetes

### 5.1 Cluster

Το cluster δημιουργείται με k3d: 1 server (control plane, επίσης schedulable) και 2 agents (workers), δηλαδή τρεις κόμβοι ως ξεχωριστά Docker containers. Η θύρα 80 του load balancer του k3d αντιστοιχίζεται στη θύρα 8081 του host, και ο φάκελος `media/hls` του host γίνεται mount στο `/mnt/videos` **σε όλους τους κόμβους**, ώστε κάθε pod να βρίσκει τα αρχεία όπου κι αν τοποθετηθεί.

```bash
k3d cluster create video --servers 1 --agents 2 -p "8081:80@loadbalancer" \
  -v "$PWD/media/hls:/mnt/videos@all"
```

### 5.2 Manifests (Kustomize)

Τα manifests οργανώνονται με Kustomize:

- `k8s/base/`: Namespace `video`, ConfigMap, PersistentVolume + PersistentVolumeClaim, Deployment, Service, Ingress, ServiceMonitor.
- `k8s/overlays/hpa-cpu/` και `k8s/overlays/hpa-rps/`: το base συν ένα HPA. Τα δύο HPA έχουν **το ίδιο όνομα**, γιατί ένα Deployment πρέπει να ελέγχεται από ένα μόνο HPA· η εναλλαγή γίνεται με `kubectl apply -k k8s/overlays/<όνομα>` και αντικαθιστά το προηγούμενο αντί να δημιουργεί δεύτερο.
- `k8s/monitoring/`: Helm values και το Grafana dashboard ως ConfigMap (configMapGenerator).

Το Deployment **δεν** ορίζει `replicas`. Αν το όριζε, κάθε `kubectl apply` θα επανέφερε τα pods στον σταθερό αριθμό και θα «πάλευε» με τον HPA. Τον αριθμό τον ελέγχει μόνο ο HPA (`minReplicas: 2`).

### 5.3 Resource management: requests και limits

```yaml
resources:
  requests: { cpu: 250m, memory: 256Mi }
  limits:   { cpu: 500m, memory: 512Mi }
```

- **requests** είναι η δέσμευση: ο scheduler τοποθετεί ένα pod μόνο σε κόμβο που έχει διαθέσιμα 250 millicores και 256 MiB. Επιπλέον, το request είναι ο **παρονομαστής του HPA σε CPU**: «70% utilization» σημαίνει 70% των 250m, δηλαδή 175m ανά pod. Ένα μικρό request κάνει το scaling ορατό με το φορτίο που μπορεί να παράγει ένα laptop.
- **limits** είναι το ανώτατο όριο. Για τη CPU, όταν ένα pod φτάσει τα 500m γίνεται **throttling** (περιμένει), δεν τερματίζεται. Το όριο είναι διπλάσιο του request ώστε ένα pod να αντέχει τις αιχμές στις ράμπες, μέχρι να ετοιμαστούν τα νέα pods. Για τη μνήμη, η υπέρβαση του limit οδηγεί σε **OOMKilled** και επανεκκίνηση· τα 512 MiB αφήνουν μεγάλο περιθώριο, γιατί ο server διαβάζει αρχεία σε κομμάτια (streaming) και δεν τα κρατά στη μνήμη.
- Με requests < limits, το pod ανήκει στην QoS κλάση **Burstable**: εγγυημένο το request, επιτρεπτό το burst.

### 5.4 Health checking: readiness και liveness

| Probe | Endpoint | Τι ελέγχει | Τι γίνεται αν αποτύχει |
| --- | --- | --- | --- |
| readiness | `/readyz` | Ότι το volume είναι mounted και υπάρχει τουλάχιστον ένα βίντεο | Το pod βγαίνει από τα endpoints του Service: δεν παίρνει κίνηση, **δεν** κάνει restart |
| liveness | `/healthz` | Ότι η διεργασία απαντά | Το kubelet κάνει **restart** το container |

*Πίνακας 4: Probes.*

Η readiness αποτρέπει ένα νέο pod να δεχτεί αιτήματα πριν μπορεί να τα εξυπηρετήσει. Αυτό έχει σημασία στο scale-out: χωρίς readiness, ένα pod χωρίς βίντεο θα έδινε 404 σε θεατές.

Η liveness είναι σκόπιμα **ελαστική** (`periodSeconds: 10`, `timeoutSeconds: 5`, 3 αποτυχίες πριν το restart) και φθηνή (δεν αγγίζει το δίσκο). Μια αυστηρή liveness κάτω από φορτίο είναι επικίνδυνη: αν ένα υπερφορτωμένο pod αργήσει να απαντήσει, το restart του ρίχνει το φορτίο του στα υπόλοιπα, που υπερφορτώνονται κι αυτά και κάνουν restart. Αυτό είναι το φαινόμενο του **cascading failure**. Το `/healthz` απαντά μόνο ότι η διεργασία ζει.

### 5.5 Service discovery και δικτυακή πρόσβαση

- **Service (ClusterIP)** με selector `app.kubernetes.io/name: video-server`. Το Kubernetes κρατά ενημερωμένη τη λίστα των IP των ready pods (EndpointSlices) και ο kube-proxy μοιράζει τις συνδέσεις. Τα pods που προσθέτει ο HPA μπαίνουν αυτόματα στη λίστα μόλις περάσουν τη readiness.
- **DNS (CoreDNS):** το Service είναι προσβάσιμο εσωτερικά ως `video-server.video.svc.cluster.local`, οπότε κανένα component δεν χρειάζεται IP pods.
- **Ingress (Traefik):** ένας κανόνας `/` → Service `video-server:80` εκθέτει την υπηρεσία έξω από το cluster στη θύρα 8081.
- **ServiceMonitor:** το Prometheus ανακαλύπτει τα pods μέσω του ίδιου Service (port `http`, path `/metrics/`, κάθε 15 s), άρα κάθε νέο pod παρακολουθείται χωρίς ρύθμιση.

### 5.6 Workload placement

Ο default scheduler συνήθως μοιράζει τα pods στους κόμβους, αλλά δεν το εγγυάται. Ορίσαμε **topologySpreadConstraints**:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
```

Κάθε κόμβος είναι ένα domain και η διαφορά pods μεταξύ του πιο γεμάτου και του πιο άδειου κόμβου πρέπει να είναι το πολύ 1 (π.χ. 7 pods → 3/2/2). Το `ScheduleAnyway` το κάνει προτίμηση και όχι αυστηρό κανόνα, ώστε ο HPA να φτάνει πάντα τα 10 replicas χωρίς pods σε `Pending`. Το podAntiAffinity απορρίφθηκε: σε αυστηρή μορφή («όχι δύο pods στον ίδιο κόμβο») δεν επιτρέπει πάνω από 3 replicas σε 3 κόμβους, και σε χαλαρή μορφή δεν ελέγχει την ισορροπία. Το όφελος: αν χαθεί ένας κόμβος, χάνεται περίπου το 1/3 της χωρητικότητας και όχι όλη, και το φορτίο CPU μοιράζεται.

### 5.7 Αποθήκευση

Ένα PersistentVolume τύπου `hostPath` (`/mnt/videos`, `ReadOnlyMany`) και ένα PVC που δένεται σε αυτό. Επειδή ο ίδιος φάκελος του host είναι mounted σε όλους τους κόμβους του k3d, κάθε pod βλέπει τα ίδια αρχεία. Σε πραγματικό cluster θα χρησιμοποιούσαμε κοινόχρηστο storage (NFS, CSI driver) ή object storage με CDN.

### 5.8 Ασφάλεια container

Το pod τρέχει με `runAsNonRoot: true` (UID 10001), `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false` και χωρίς Linux capabilities. Ένα container είναι διεργασία στον kernel του κόμβου· αν η εφαρμογή παραβιαστεί, ο επιτιθέμενος δεν έχει δικαιώματα root ούτε δυνατότητα εγγραφής.

## 6. Monitoring

Το **kube-prometheus-stack** (Helm) εγκαθιστά Prometheus Operator, Prometheus, Grafana, kube-state-metrics και node-exporter. Οι σημαντικές ρυθμίσεις (`k8s/monitoring/values.yaml`): scrape κάθε 15 s, `serviceMonitorSelectorNilUsesHelmValues: false` ώστε το Prometheus να βρίσκει και ServiceMonitors εκτός του Helm release, και απενεργοποίηση των components που το k3s δεν εκθέτει ξεχωριστά.

Η αλυσίδα ανακάλυψης: **ServiceMonitor** (ποιο Service, ποιο port, ποιο path) → Prometheus Operator → ρύθμιση scrape του Prometheus → endpoints του Service → κάθε pod.

| Μετρική | Πηγή | Τι δείχνει |
| --- | --- | --- |
| Αιτήματα/s ανά route | `rate(video_server_requests_total[1m])` | Workload |
| Segment αιτήματα/s ανά pod | ίδιο, `sum by (pod)` | Κατανομή φορτίου, σήμα HPA |
| p95 latency segments | `histogram_quantile(0.95, ...duration_seconds_bucket)` | Απόδοση, QoE |
| Σφάλματα 5xx | `http_status=~"5.."` | Αξιοπιστία |
| Replicas desired/available | kube-state-metrics | Αποφάσεις HPA |
| CPU ανά pod | `container_cpu_usage_seconds_total` (cAdvisor) | Χρήση πόρων |

*Πίνακας 5: Μετρικές που συλλέγονται.*

Το Grafana dashboard «Video Streaming» είναι JSON στο repo και φορτώνεται αυτόματα ως ConfigMap με label `grafana_dashboard=1` (dashboards as code). Για την αναφορά, το `scripts/export_prometheus.py` εξάγει τις ίδιες μετρικές σε CSV για το χρονικό παράθυρο κάθε πειράματος, και το `scripts/plot_results.py` τις συνδυάζει με τα CSV του Locust.

## 7. Workload generator

### 7.1 Πώς προσομοιώνεται ένας θεατής

Το `loadtest/locustfile.py` ορίζει την κλάση `HlsViewer`. Κάθε simulated user κάνει ό,τι ένας HLS player:

1. Κατεβάζει το `master.m3u8` ενός τυχαίου βίντεο.
2. Διαλέγει τυχαία μία από τις τέσσερις ποιότητες και κατεβάζει το variant playlist της.
3. Κατεβάζει τα segments **στη σειρά**, ένα κάθε 6 s (`wait_time = constant_pacing(6)`), δηλαδή με τον ρυθμό αναπαραγωγής.
4. Στο τέλος του βίντεο ξαναρχίζει από το βήμα 1.

Κάθε αίτημα είναι πραγματικό HTTP GET που κατεβάζει ολόκληρο το αρχείο. Τα αιτήματα ομαδοποιούνται στα στατιστικά ως `master.m3u8`, `variant.m3u8` και `segment.ts`, και ένα playlist χωρίς περιεχόμενο καταγράφεται ως αποτυχία.

Το `constant_pacing` (και όχι `constant`) σημαίνει ότι το διάστημα μετριέται από την αρχή του ενός αιτήματος στην αρχή του επόμενου: αν ένα segment αργήσει 50 ms, η αναμονή μικραίνει κατά 50 ms. Έτσι κάθε θεατής ζητά σταθερά **1/6 ≈ 0,17 segments/s**, όπως ένας player σε σταθερή κατάσταση που κρατά το buffer γεμάτο.

### 7.2 Φάσεις φόρτου

Μια `StepLoadShape` ορίζει πέντε φάσεις (~22 λεπτά):

| Φάση | Διάρκεια | Θεατές | Σκοπός |
| --- | --- | --- | --- |
| Baseline | 2' | 50 | Ηρεμία, `minReplicas` |
| Άνοδος | 4' | 300 | Πρώτο scale-out |
| Αιχμή | 5' | 600 | Μέγιστο scale-out |
| Κάθοδος | 4' | 300 | Scale-in |
| Χαμηλό | 7' | 50 | Πλήρες scale-in (μετά το stabilization window 300 s) |

*Πίνακας 6: Φάσεις του πειράματος.*

Η τελευταία φάση είναι σκόπιμα μεγάλη, ώστε να φανεί όλο το scale-in. Υπάρχει και προφίλ `LOAD_PROFILE=smoke` (60 s, 10 θεατές) για γρήγορο έλεγχο.

### 7.3 Γιατί το workload είναι αντιπροσωπευτικό

- **Ίδια ακολουθία αιτημάτων με πραγματικό player.** Ο κώδικας ακολουθεί τη ροή του hls.js (master → variant → segments). Στο Grafana η συνολική κίνηση segments ήταν ~8, ~50 και ~100 req/s για 50, 300 και 600 θεατές, δηλαδή ακριβώς θεατές/6, που επιβεβαιώνει το μοντέλο.
- **Μίγμα ποιοτήτων.** Η τυχαία επιλογή ποιότητας μοιάζει με θεατές με διαφορετικό εύρος ζώνης και δίνει ρεαλιστικό μίγμα μεγεθών αρχείων.
- **Ρυθμός ίσος με την αναπαραγωγή.** Ο server βλέπει το φορτίο που θα έβλεπε από πραγματικούς θεατές, όχι ένα benchmark που στέλνει όσο πιο γρήγορα μπορεί.
- **Χειρότερη περίπτωση για τον server.** Το Locust δεν κάνει cache: κάθε segment φτάνει στο pod (στον browser τα επαναλαμβανόμενα αιτήματα μπορεί να γίνουν 304). Δεν υπάρχει CDN. Άρα το φορτίο είναι το ανώτερο όριο για τον origin server.

Περιορισμοί: δεν προσομοιώνεται η εναλλαγή ποιότητας (ABR) κατά την αναπαραγωγή, ούτε το αρχικό «γέμισμα» του buffer (ο hls.js κατεβάζει μερικά segments μαζί στην αρχή), ούτε καθυστέρηση ή απώλειες ραδιοσυνδέσμου. Το Locust τρέχει στο ίδιο μηχάνημα με το cluster, άρα οι χρόνοι απόκρισης δεν περιέχουν δίκτυο πρόσβασης.

## 8. Horizontal Pod Autoscaling

### 8.1 Ο αλγόριθμος του HPA

Κάθε 15 s ο HPA υπολογίζει:

$$\text{desiredReplicas} = \left\lceil \text{currentReplicas} \times \frac{\text{currentMetricValue}}{\text{targetValue}} \right\rceil$$

με ανοχή 10% (αν ο λόγος είναι μεταξύ 0,9 και 1,1 δεν αλλάζει τίποτα) και όρια `minReplicas`/`maxReplicas`. Η default συμπεριφορά (`behavior`) είναι **ασύμμετρη**:

- **scale-up:** χωρίς stabilization window· έως +100% ή +4 pods ανά 15 s (το μεγαλύτερο).
- **scale-down:** stabilization window **300 s**: ο HPA κρατά τη μέγιστη πρόταση των τελευταίων 5 λεπτών, για να μην αφαιρεί pods σε μια σύντομη πτώση (flapping).

### 8.2 HPA σε CPU (Run 1)

```yaml
minReplicas: 2
maxReplicas: 10
metrics:
  - type: Resource
    resource: { name: cpu, target: { type: Utilization, averageUtilization: 70 } }
```

- **minReplicas 2:** διαθεσιμότητα· αν πέσει ένα pod ή ένας κόμβος, υπάρχει ακόμα ένα.
- **maxReplicas 10:** όριο χωρητικότητας του cluster (3 κόμβοι, 10 × 250m = 2,5 cores σε requests).
- **70%:** συνηθισμένη τιμή που αφήνει 30% περιθώριο για τις αιχμές, όσο τα νέα pods ξεκινούν.

Η CPU έρχεται από το metrics-server (Resource Metrics API) και υπολογίζεται ως ποσοστό του **request**.

### 8.3 HPA σε μετρική εφαρμογής (Run 2)

Ο Prometheus Adapter (`k8s/monitoring/prometheus-adapter-values.yaml`) ορίζει έναν κανόνα:

```yaml
seriesQuery: 'video_server_requests_total{namespace!="",pod!="",route="/hls/segment"}'
name: { as: "video_segment_requests_per_second" }
metricsQuery: sum(rate(<<.Series>>{<<.LabelMatchers>>,route="/hls/segment"}[1m])) by (<<.GroupBy>>)
```

Ο adapter μεταφράζει τα labels `namespace` και `pod` σε αντικείμενα του Kubernetes, οπότε η μετρική εμφανίζεται στο `custom.metrics.k8s.io` ανά pod. Ο HPA:

```yaml
metrics:
  - type: Pods
    pods:
      metric: { name: video_segment_requests_per_second }
      target: { type: AverageValue, averageValue: "10" }
```

**Πώς επιλέχθηκε το 10.** Στο Run 1 παρατηρήσαμε ότι ένα pod φτάνει ~100% του request (250m) στα ~20 segment req/s. Το 10 req/s/pod αντιστοιχεί σε ~50% CPU, πιο συντηρητικό από το 70% του Run 1, σκόπιμα, για να φανεί η διαφορά στο latency. Με 1 θεατή = 1/6 req/s, ο HPA ζητά **pods ≈ θεατές / 60**.

## 9. Πειράματα και αποτελέσματα

### 9.1 Πειραματική διάταξη

- Host: laptop με Fedora Linux, Docker, k3d (3 κόμβοι). [Συμπλήρωσε: CPU, πυρήνες, RAM.]
- Ίδιο image, ίδια manifests, ίδιο φορτίο (Πίνακας 6) στα δύο runs· αλλάζει μόνο το overlay του HPA.
- Πριν από κάθε run το Deployment είχε επιστρέψει στα 2 replicas.
- Run 1: 10/12/2026, 18:13–18:36 (HPA CPU). Run 2: 10/12/2026, ~18:47–19:10 (HPA RPS).
- Δεδομένα: Grafana (Prometheus, scrape 15 s), CSV του Locust (`--csv-full-history`).

### 9.2 Run 1: HPA σε CPU 70%

![Run 1: Grafana dashboard](figures/run1-grafana.png)

*Σχήμα 2: Run 1 (HPA CPU 70%). Αιτήματα/s ανά route, segment req/s ανά pod, p95 latency segments, replicas και CPU ανά pod (η διακεκομμένη γραμμή είναι το request 250m).*

Παρατηρήσεις:

- **Workload:** ~8 → ~50 → ~100 → ~50 → ~8 segment req/s, με μικρές αιχμές στα playlists σε κάθε αλλαγή φάσης (οι νέοι θεατές ζητούν πρώτα master και variant).
- **Scale-out:** 2 → 3 pods ~1 λεπτό μετά την άνοδο στους 300 θεατές· 3 → 5 → 7 στην αιχμή των 600. Δεν χρειάστηκε το `maxReplicas`.
- **CPU:** σε κάθε ράμπα η CPU ανά pod ξεπερνά το request (~0,25–0,27 cores, >100%) πριν ετοιμαστούν τα νέα pods. Με 7 pods σταθεροποιείται ~0,15 cores (~60%, κάτω από το 70%), δηλαδή ~14 req/s ανά pod.
- **Latency:** p95 ~43 ms και ~40 ms στις δύο ράμπες, ~20 ms με 3 pods στους 300 θεατές, ~5 ms με 7 pods και μετά.
- **Scale-in:** η ζήτηση πέφτει στους 300 θεατές στις ~18:24, αλλά τα pods μένουν 7 για ~5 λεπτά (stabilization window 300 s). Μετά 7 → 6 → 3 και τελικά 2.

### 9.3 Run 2: HPA σε 10 segment req/s ανά pod

![Run 2: Grafana dashboard](figures/run2-grafana.png)

*Σχήμα 3: Run 2 (HPA RPS 10/pod). Στο αριστερό μέρος φαίνεται το τέλος του Run 1.*

- **Scale-out:** 2 → 5 pods στους 300 θεατές (50 req/s / 10 = 5, ακριβώς) και 5 → 10 στους 600 (100 / 10 = 10). Ο HPA έφτασε το `maxReplicas`.
- **Αιτήματα ανά pod:** ~10 req/s σε σταθερή κατάσταση, ίσο με τον στόχο· αιχμές ~23 req/s μόνο στη ράμπα.
- **Latency:** p95 έως ~25 ms στις ράμπες, ~5 ms σε σταθερή κατάσταση.
- **CPU:** αιχμή ~0,2 cores, σταθερά ~0,1 cores (~40%) με 10 pods.
- **Scale-in:** 10 → 6 → 5 → 2, πάλι με την καθυστέρηση του stabilization window.

### 9.4 Σύγκριση

| Μέγεθος | Run 1: CPU 70% | Run 2: RPS 10/pod |
| --- | --- | --- |
| Μέγιστα pods (600 θεατές) | 7 | 10 (`maxReplicas`) |
| Pods στους 300 θεατές | 3 | 5 |
| p95 segment στις ράμπες | ~40–43 ms | ~25 ms |
| p95 σε σταθερή κατάσταση | ~5 ms | ~5 ms |
| CPU/pod στην αιχμή (σταθερά) | ~60% του request | ~40% του request |
| Segment req/s ανά pod στην αιχμή | ~14 | ~10 |
| Σφάλματα | 0 | 0 |

*Πίνακας 7: Σύγκριση των δύο πολιτικών. Τιμές από τα Grafana dashboards.*

![Σύγκριση Run 1 και Run 2](figures/compare.png)

*Σχήμα 4: Θεατές, replicas, p95 και CPU ανά pod των δύο runs στον ίδιο άξονα χρόνου. Παράγεται με `scripts/plot_results.py` από τα CSV του Locust και του Prometheus.*

![Run 1: χρονική εξέλιξη](figures/timeline_run1.png)

*Σχήμα 5: Run 1, συσχέτιση φορτίου (θεατές, req/s), απόφασης (replicas) και απόδοσης (p95, CPU). Παράγεται με `scripts/plot_results.py`.*

### 9.5 Συσχέτιση φορτίου, scaling και απόδοσης

Η ακολουθία σε κάθε ράμπα είναι ίδια και στα δύο runs:

1. Οι θεατές αυξάνονται → τα req/s αυξάνονται **αμέσως** (θεατές/6).
2. Τα υπάρχοντα pods παίρνουν όλο το νέο φορτίο: req/s ανά pod και CPU ανεβαίνουν, και το **p95 ανεβαίνει**.
3. Η μετρική φτάνει στον HPA με καθυστέρηση (scrape 15 s, `rate[1m]` ή παράθυρο του metrics-server, κύκλος HPA 15 s).
4. Ο HPA αυξάνει τα replicas· τα νέα pods χρειάζονται λίγα δευτερόλεπτα για να ξεκινήσουν και να περάσουν τη readiness.
5. Το φορτίο μοιράζεται και το **p95 επιστρέφει** στα ~5 ms.

Η αιχμή του latency είναι το κόστος του διαστήματος 2–4. Το Run 2 έχει μικρότερες αιχμές για δύο λόγους: (α) ο στόχος είναι πιο συντηρητικός, άρα κάθε pod έχει μεγαλύτερο περιθώριο όταν έρχεται η ράμπα, και (β) η μετρική είναι **ανάλογη** του φορτίου, οπότε ο HPA υπολογίζει σε ένα βήμα τον σωστό αριθμό pods (5, μετά 10), ενώ με CPU χρειάστηκαν διαδοχικά βήματα (3, 5, 7).

Η ασυμμετρία scale-up/scale-down φαίνεται καθαρά: το scale-out γίνεται σε 1–2 λεπτά, το scale-in αρχίζει ~5 λεπτά μετά την πτώση της ζήτησης. Αυτό είναι σωστό για video: μια σύντομη πτώση θεατών δεν πρέπει να αφαιρεί pods που θα χρειαστούν ξανά, γιατί το κόστος ενός scale-out (αιχμή latency) πέφτει στον θεατή, ενώ το κόστος μερικών λεπτών παραπάνω pods πέφτει στον πάροχο.

## 10. Είναι η CPU κατάλληλο scaling signal για video streaming;

**Σύντομη απάντηση: όχι ως μοναδικό σήμα.** Λειτουργεί, αλλά είναι έμμεσο και καθυστερημένο.

Επιχειρήματα κατά:

- **Ο video server είναι I/O-bound, όχι CPU-bound.** Μεταφέρει έτοιμα αρχεία. Η CPU που καταναλώνει εξαρτάται από την υλοποίηση (Python vs nginx, TLS ή όχι, sendfile) και όχι από το πόσοι βλέπουν. Ένας server σε nginx θα εξυπηρετούσε τους ίδιους θεατές με ελάχιστη CPU, και ο HPA σε CPU δεν θα έκανε ποτέ scale, ενώ το bottleneck θα ήταν το δίκτυο ή ο δίσκος.
- **Η CPU ανεβαίνει αφού το pod έχει ήδη φορτωθεί.** Είναι σύμπτωμα, όχι αιτία. Στο Run 1 ο HPA αντέδρασε όταν η CPU είχε ήδη ξεπεράσει το 100%, και το p95 είχε ήδη ανέβει.
- **Μη γραμμική σχέση με τους θεατές.** Στο Run 1 χρειάστηκαν διαδοχικά βήματα (3 → 5 → 7), γιατί κάθε νέο pod άλλαζε τη μέση CPU και ο HPA ξαναϋπολόγιζε.
- **Εξαρτάται από το request.** Το «70%» είναι ποσοστό του request (250m). Αν αλλάξει το request, αλλάζει η συμπεριφορά του HPA για το ίδιο φορτίο.
- **Δεν βλέπει το bitrate.** Ένας θεατής στα 1080p μεταφέρει ~12 φορές περισσότερα bytes από έναν στα 240p, αλλά στέλνει τον ίδιο αριθμό αιτημάτων και κοστίζει παρόμοια CPU.

Επιχειρήματα υπέρ:

- Είναι διαθέσιμη χωρίς extra components (metrics-server).
- Στη δική μας υλοποίηση (Python), η CPU **συσχετίζεται** με τα req/s (~20 req/s ≈ 100% του request), άρα το HPA σε CPU λειτούργησε και ήταν οικονομικότερο (7 αντί για 10 pods).
- Προστατεύει από υπερφόρτωση που δεν φαίνεται στα req/s (π.χ. ακριβά αιτήματα API).

**Καλύτερα σήματα για video:** αιτήματα segments/s ανά pod (ανάλογο των θεατών, όπως στο Run 2), ενεργοί θεατές/sessions, εξερχόμενο throughput (bytes/s, που βλέπει και το bitrate), ή latency (p95) ως σήμα QoE. Μια πρακτική λύση είναι ο **συνδυασμός**: ο HPA δέχεται πολλές μετρικές και κρατά τη μεγαλύτερη πρόταση, άρα «req/s ανά pod **ή** CPU», όποιο φτάσει πρώτο στον στόχο.

## 11. Η σύνδεση με τα δίκτυα 5G

### 11.1 Το τηλεπικοινωνιακό πρόβλημα

Το video είναι η κίνηση που φορτώνει περισσότερο τα κινητά δίκτυα. Σύμφωνα με το Ericsson Mobility Report (Νοέμβριος 2026), το video αναμένεται να είναι το 77% της κινητής κίνησης δεδομένων στο τέλος του 2026, ενώ η συνολική κίνηση έφτασε τα 229 EB/μήνα το τρίτο τρίμηνο του 2026, με αύξηση 22% σε ένα χρόνο [1].

Το 5G ορίζει τρεις κατηγορίες υπηρεσιών: **eMBB** (enhanced Mobile Broadband, υψηλοί ρυθμοί, όπου ανήκει το video streaming), **URLLC** (πολύ χαμηλή καθυστέρηση και υψηλή αξιοπιστία) και **mMTC** (πολλές μικρές συσκευές IoT). Για τον πάροχο το πρόβλημα έχει δύο μέρη: η ζήτηση μεταβάλλεται μέσα στη μέρα (βράδυ, αθλητικά γεγονότα), και ο χρήστης δεν βλέπει CPU αλλά **ποιότητα εμπειρίας (QoE)**: πόσο γρήγορα ξεκινά το video, αν κολλάει, σε ποια ανάλυση παίζει. Η εργασία λύνει μια μικρή εκδοχή του ίδιου προβλήματος: υπηρεσία που προσθέτει και αφαιρεί πόρους μόνη της ανάλογα με τους θεατές, με μέτρηση του αντίκτυπου στην καθυστέρηση.

### 11.2 Edge computing (MEC)

Το **Multi-access Edge Computing** φέρνει υπολογιστικούς πόρους μέσα στο δίκτυο πρόσβασης, κοντά στους σταθμούς βάσης. Το ETSI το περιγράφει ως βασική τεχνολογία για το 5G, μαζί με NFV και SDN [2]. Τα οφέλη για video: χαμηλότερη καθυστέρηση (το segment ταξιδεύει λίγα χιλιόμετρα), λιγότερη κίνηση στο backhaul και στον πυρήνα (το δημοφιλές περιεχόμενο σερβίρεται τοπικά), και πρόσβαση σε πληροφορία του ραδιοδικτύου. Το ίδιο white paper δίνει ως παράδειγμα το *intelligent video acceleration*: μια εφαρμογή MEC εκτιμά το διαθέσιμο εύρος ζώνης και το δίνει στον video server, ώστε να μειωθούν ο χρόνος εκκίνησης και τα κολλήματα.

Η πλατφόρμα MEC είναι virtualized και μοιράζεται την ίδια υποδομή με τις λειτουργίες δικτύου, σήμερα συνήθως Kubernetes. Ένας edge κόμβος όμως έχει **πολύ λιγότερους πόρους** από ένα data center, και εκεί το autoscaling έχει τη μεγαλύτερη αξία: δίνει pods στο video όταν οι θεατές αυξάνονται και τα ελευθερώνει για άλλες εφαρμογές όταν μειώνονται.

**Αντιστοίχιση με την εργασία:** το k3d cluster (3 κόμβοι, περιορισμένοι πόροι) παίζει τον ρόλο ενός μικρού edge site· το Locust παίζει τους θεατές μιας κυψέλης· ο HPA κάνει ό,τι ένας edge orchestrator· το `maxReplicas` είναι η χωρητικότητα του site.

### 11.3 Network slicing, QoS και cloud-native 5G core

Το **network slicing** χωρίζει ένα φυσικό δίκτυο 5G σε λογικά δίκτυα με δικές τους εγγυήσεις. Το 3GPP TS 23.501 ορίζει τυποποιημένους τύπους slice (SST), με το SST 1 για eMBB, και ένα μοντέλο QoS ανά ροή (5QI) με όρια καθυστέρησης και απωλειών [3].

Το slice εγγυάται τον **δρόμο** (ράδιο και μεταφορά), όχι τον **προορισμό**. Αν ο video server στο τέλος του slice είναι υπερφορτωμένος, το QoE χαλά παρότι το δίκτυο τηρεί τις εγγυήσεις του. Το autoscaling είναι το κομμάτι που κρατά και τον server μέσα στον «προϋπολογισμό» καθυστέρησης.

Επιπλέον, το ίδιο το 5G core είναι cloud-native: η αρχιτεκτονική service-based του 3GPP χωρίζει τον πυρήνα σε λειτουργίες (AMF, SMF, UPF κ.ά.) που επικοινωνούν με HTTP APIs, και οι πάροχοι τις τρέχουν ως containers (CNFs) σε Kubernetes. Άρα οι μηχανισμοί που μελετήσαμε (HPA, probes, requests/limits, μετρικές Prometheus) είναι οι ίδιοι που χρησιμοποιεί ο πάροχος και για το ίδιο του το δίκτυο.

### 11.4 Από τις μετρικές μας στο QoE

| Δείκτης QoE | Τι νιώθει ο θεατής | Η δική μας μετρική |
| --- | --- | --- |
| Startup delay | Αναμονή μέχρι να ξεκινήσει | Latency `master.m3u8`, variant playlist, πρώτου segment |
| Rebuffering | Το video σταματά | p95 latency segments σε σχέση με τη διάρκεια segment (6 s) |
| Ποιότητα εικόνας | Πέφτει σε 240p | Ο hls.js (ABR) χαμηλώνει bitrate όταν τα segments αργούν |
| Αξιοπιστία | Σφάλμα, επανάληψη | Ποσοστό 5xx |
| Κόστος παρόχου | Δεν το βλέπει | Replicas, CPU ανά pod |

*Πίνακας 8: Αντιστοίχιση μετρικών με QoE.*

Ένα segment 6 s δεν προκαλεί κόλλημα όσο κατεβαίνει σε λιγότερο από 6 s. Στο εργαστήριο ο server απαντά σε δεκάδες ms, άρα δεν είδαμε κολλήματα. Σε πραγματικό δίκτυο όμως ο χρόνος του server **προστίθεται** στον χρόνο του ραδιοσυνδέσμου: κάθε ms που χάνεται στον server μικραίνει το περιθώριο για κακό σήμα. Περιορισμός: οι μετρήσεις μας δείχνουν τη συμπεριφορά του server, όχι το end-to-end QoE ενός κινητού.

### 11.5 Συμπεράσματα σε επίπεδο τηλεπικοινωνιακής εφαρμογής

1. **Η μετρική του autoscaler αποφασίζει αν κερδίζεις QoE ή κόστος.** Σε ένα edge site με λίγους πόρους δεν μπορείς να έχεις το μέγιστο και στα δύο.
2. **Η CPU δεν είναι καλό σήμα για video** (Ενότητα 10): ο θεατής πληρώνει την καθυστέρηση της αντίδρασης στις ράμπες.
3. **Τα req/s των segments είναι ανάλογα των θεατών** (~0,17 req/s ανά θεατή), άρα pods ≈ θεατές/60 με στόχο 10. Ο πάροχος μπορεί να προβλέψει τους πόρους που χρειάζεται μια κυψέλη ή ένα event.
4. **Το QoE κοστίζει πόρους:** το Run 2 μείωσε τις αιχμές latency σχεδόν στο μισό, αλλά με 10 αντί για 7 pods και χαμηλότερη αξιοποίηση. Σε edge site, τα 3 επιπλέον pods θα μπορούσαν να εξυπηρετούν άλλη εφαρμογή.
5. **Το `maxReplicas` είναι το όριο χωρητικότητας του site.** Στο Run 2 φτάσαμε το 10· πάνω από 600 θεατές ο πάροχος θα έπρεπε να στείλει κίνηση σε γειτονικό edge ή στο κεντρικό cloud.
6. **Η ασυμμετρία scale-up/scale-down προστατεύει το QoE.**

Για ένα eMBB slice video αυτό σημαίνει autoscaling με μετρική εφαρμογής (θεατές ή req/s), όπου ο στόχος ανά pod είναι η ρύθμιση που ανταλλάσσει κόστος με QoS. Με στόχο 15 req/s αντί για 10 εκτιμούμε ~7 pods, όσα και με CPU (εκτίμηση, δεν μετρήθηκε).

## 12. Συμπεράσματα

Υλοποιήθηκε μια πλήρης, αναπαραγώγιμη αλυσίδα: encoding HLS, containerized server, ανάπτυξη σε multi-node Kubernetes με αιτιολογημένα resources, probes, service discovery και placement, monitoring με Prometheus/Grafana, workload generator με φάσεις φόρτου και δύο πολιτικές autoscaling.

Κύρια ευρήματα:

- Το HPA λειτουργεί και με τις δύο μετρικές: scale-out σε 1–2 λεπτά, scale-in μετά από ~5 λεπτά, χωρίς σφάλματα.
- Το κόστος κάθε scale-out είναι μια σύντομη αιχμή latency, όσο τα υπάρχοντα pods παίρνουν όλο το νέο φορτίο.
- Η μετρική εφαρμογής (segment req/s) είναι ανάλογη, προβλέψιμη και δίνει μικρότερες αιχμές latency· η CPU είναι φθηνότερη σε pods αλλά καθυστερημένο σήμα.
- Η επιλογή μετρικής και στόχου είναι επιχειρησιακή απόφαση κόστους/QoE, όχι μόνο τεχνική.

**Περιορισμοί:** ένα μηχάνημα για cluster και φορτίο (ο Locust και τα pods μοιράζονται CPU), χωρίς πραγματικό δίκτυο πρόσβασης, χωρίς ABR στον simulated client, ένα run ανά πολιτική, `hostPath` storage.

**Μελλοντική εργασία:**

- Συνδυασμός μετρικών στον HPA (req/s **και** CPU) και ρύθμιση του `behavior` (π.χ. ταχύτερο scale-down για το edge).
- Scaling σε throughput (bytes/s) ή ενεργούς θεατές, που βλέπει και το bitrate.
- Predictive scaling ή KEDA (π.χ. cron για γνωστά events).
- CDN/cache μπροστά από τον origin και μέτρηση του hit ratio.
- Εξομοίωση δικτύου πρόσβασης (`tc netem`) για end-to-end QoE· περισσότερα runs για στατιστική σημαντικότητα.
- Cluster Autoscaler για προσθήκη κόμβων όταν γεμίσει το `maxReplicas`.

## 13. Αναπαραγωγή

Όλα τα βήματα είναι στο `README.md` του repository. Σύνοψη:

```bash
uv sync
uv run python scripts/encode_hls.py media/originals/<video>.mp4
k3d cluster create video --servers 1 --agents 2 -p "8081:80@loadbalancer" \
  -v "$PWD/media/hls:/mnt/videos@all"
docker build -t video-server:dev . && k3d image import video-server:dev -c video
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f k8s/monitoring/values.yaml
kubectl apply -k k8s/monitoring
helm install prometheus-adapter prometheus-community/prometheus-adapter \
  -n monitoring -f k8s/monitoring/prometheus-adapter-values.yaml
kubectl apply -k k8s/overlays/hpa-cpu        # ή hpa-rps
HLS_VIDEO_IDS=<id> uv run locust -f loadtest/locustfile.py \
  --host http://localhost:8081 --headless --csv results/run1 --csv-full-history
```

## Βιβλιογραφία

1. Ericsson, *Ericsson Mobility Report*, Νοέμβριος 2026. <https://www.ericsson.com/4acc91/assets/local/reports-papers/mobility-report/documents/2026/ericsson-mobility-report-november-2026.pdf>
2. ETSI, *Mobile Edge Computing: A key technology towards 5G*, White Paper No. 11, Σεπτέμβριος 2015. <https://www.etsi.org/images/files/ETSIWhitePapers/etsi_wp11_mec_a_key_technology_towards_5g.pdf>
3. 3GPP TS 23.501, *System architecture for the 5G System*, Release 18 (ETSI TS 123 501 V18.12.0). <https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.12.00_60/ts_123501v181200p.pdf>
4. R. Pantos, W. May, *HTTP Live Streaming*, RFC 8216, IETF, 2017. <https://datatracker.ietf.org/doc/html/rfc8216>
5. Kubernetes Documentation, *Horizontal Pod Autoscaling*. <https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/>
6. Kubernetes Documentation, *Pod Topology Spread Constraints*. <https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/>
7. Kubernetes Documentation, *Configure Liveness, Readiness and Startup Probes*. <https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/>
8. Prometheus Adapter for Kubernetes Metrics APIs. <https://github.com/kubernetes-sigs/prometheus-adapter>
9. kube-prometheus-stack Helm chart. <https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack>
10. Locust Documentation, *Custom load shapes*. <https://docs.locust.io/en/stable/custom-load-shape.html>
11. k3d. <https://k3d.io>
