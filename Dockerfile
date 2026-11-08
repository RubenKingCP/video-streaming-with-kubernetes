# Get image for the container
FROM python:3.15-slim

# Image for uv commands
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

# WORKING FOLDER INSIDE THE IMAGE
WORKDIR /app

# Environment for uv and Python
# UV_COMPILE_BYTECODE: compile the python files during build
# UV_LINK_MODE: copy the packages into the venv instead of linking them
# PYTHONUNBUFFERED: logs show up immediately in docker/kubectl logs
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

# COPY THE PYPROJECT.TOML AND UV.LOCK
COPY pyproject.toml uv.lock ./

# INSTALL ONLY THE DEPENDENCIES (cached unless pyproject.toml/uv.lock change)
RUN uv sync --locked --no-dev --no-install-project

# COPY CODE FROM MY SYSTEM (see .dockerignore for what is left out)
COPY . .
RUN uv sync --locked --no-dev

# Run as an unprivileged user, not root
RUN useradd --create-home --uid 1000 appuser
USER appuser

# VENV ENV PATH
ENV PATH="/app/.venv/bin:$PATH"

# The server listens on 8000
EXPOSE 8000

# HOW IT STARTS CMD ON RUN TIME
CMD ["uvicorn", "main:app", "--app-dir", "app", "--host", "0.0.0.0", "--port", "8000"]
