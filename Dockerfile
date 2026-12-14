# Duo: one image that runs the FastAPI backend, which also serves the frontend in public/.
#   Build:  docker build -t duo .
#   Run:    docker compose --profile app up -d --build   (see compose.yaml)
# Settings and secrets come from environment variables at run time, never from the image.

FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install dependencies first, so this layer is reused when only the code changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

# The backend and the frontend.
COPY app.py chatbot.py seed.py schema.sql ./
COPY public ./public

# Don't run as root.
RUN useradd --system --no-create-home duo
USER duo

EXPOSE 8000

# Healthy once the home page loads.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/', timeout=4)"

# Listens on $PORT when the host sets one (Render uses 10000), otherwise 8000.
# --proxy-headers: trust X-Forwarded-* from the host's https proxy.
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]
