# UshuruLens backend image.
#
# Multi-stage-free, slim, non-root runtime. The image is intentionally simple: the app is a
# modular monolith, so a single process serves the API. Database schema is applied with
# Alembic at container start (see docker-compose.yml / RUNBOOK.md).

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so layer caching survives source edits.
COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy the application and migration environment.
COPY alembic.ini ./
COPY app ./app
COPY migrations ./migrations

# Run as an unprivileged user.
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Default command: apply migrations, prepare demo data (idempotent), then serve the API.
# PORT is honoured so the image also works on hosts that inject one (e.g. Render); it falls
# back to 8000 for plain Docker and Compose.
CMD ["sh", "-c", "python -m alembic upgrade head && python -m app.cli bootstrap && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
