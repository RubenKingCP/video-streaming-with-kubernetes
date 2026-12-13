# Base image: μικρό Python image (Debian slim)
FROM python:3.15-slim

# uv binaries από το επίσημο image (pinned version για αναπαραγώγιμο build)
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

WORKDIR /app

# UV_COMPILE_BYTECODE: μεταγλώττιση .pyc στο build (γρηγορότερο startup)
# UV_LINK_MODE=copy: αντιγραφή πακέτων στο venv αντί για links στο cache του uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# Πρώτα μόνο τα αρχεία dependencies: το layer μένει στο cache όσο δεν αλλάζουν
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Μετά ο κώδικας (αλλάζει συχνά) και εγκατάσταση του ίδιου του project
COPY . .
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH"

# Non-root χρήστης: αν κάποιος «σπάσει» την εφαρμογή, δεν είναι root στο container.
# Αριθμητικό UID ώστε το Kubernetes να μπορεί να ελέγξει το runAsNonRoot.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
USER 10001

EXPOSE 8000

# 0.0.0.0: ακούει σε όλα τα interfaces του pod, όχι μόνο στο loopback
CMD ["uvicorn", "video_server.main:app", "--host", "0.0.0.0", "--port", "8000"]
