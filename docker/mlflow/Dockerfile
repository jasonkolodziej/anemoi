# syntax=docker/dockerfile:1
# MLflow tracking server, built from scratch rather than a pre-built image
# so exactly what's installed is known: mlflow itself, psycopg2 for the
# Postgres backend store, and boto3 for the S3-compatible (Cloudflare R2)
# artifact store. Pinned to match this repo's own client requirement
# (pyproject.toml's "tracking" extra: mlflow>=2.12) -- server and client
# don't need to match exactly, but staying in the same major line avoids
# surprises.
FROM python:3.12-slim

# sqlalchemy <2.1: MLflow 2.x imports sqlalchemy.pool.FallbackAsyncAdaptedQueuePool,
# which 2.1 removed, so the server died at start (found by the HEALTHCHECK
# below). The repo's own lock is on 2.0 too.
RUN pip install --no-cache-dir \
    "mlflow>=2.12,<3" \
    "sqlalchemy>=2.0,<2.1" \
    psycopg2-binary \
    boto3

# Run as an unprivileged user (Corgea DS-0002). The server keeps no local
# state: runs live in Postgres and artifacts in R2 (docker-compose.yml).
RUN useradd --create-home --uid 10001 mlflow
USER mlflow
WORKDIR /home/mlflow

EXPOSE 5000

# MLflow serves GET /health once the tracking server is up (DS-0026).
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=4).status == 200 else 1)"
