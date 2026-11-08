# Get image for the contianer
FROM python:3.15-slim

# Image for uv commands
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

# WORKING FOLDER INSIDE THE IMAGE
WORKDIR /app


# Environemtnet for uv
# First part compiles the python files during build
# Second part copys the packages to venv instead of linking thme to uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy


# COPY THE PYPORJECT.TOML AD UV.LOCK
COPY pyproject.toml uv.lock ./

# DEPENDENCIES INSTALLATION COMMAND FOR UV ON RUN TIME
RUN uv sync --locked --no-dev --no-install-project

# COPY CODE FROM MY SYSTEM
COPY . .
RUN uv sync --locked --no-dev 

# VENV ENV PATH
ENV PATH="/app/.venv/bin:$PATH"

# HOW IT STARTS CMD ON RUN TIME
CMD ["uvicorn", "main:app", "--app-dir", "app", "--host", "0.0.0.0", "--port", "8000"]