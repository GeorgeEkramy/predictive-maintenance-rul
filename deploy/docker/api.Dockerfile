FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS build
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY ml ml
COPY backend backend
RUN python -m venv /venv \
    && /venv/bin/pip install --no-cache-dir . \
    && /venv/bin/pip uninstall --yes pip

FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
# libgomp: OpenMP runtime used by the gradient boosting libraries.
# pip is removed: a running service installs nothing, and pip bundles its own copies of several libraries.
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall --yes pip
COPY --from=build /venv /venv
COPY artifacts /srv/artifacts
ENV PATH=/venv/bin:$PATH \
    FORESIGHT_ARTIFACTS_DIR=/srv/artifacts \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# Numeric id so orchestrators can verify the container does not run as root.
USER 10001:10001
WORKDIR /srv
VOLUME ["/tmp"]
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=4)"]
# One worker per container: scale with replicas so every process is visible to metrics and health checks.
# Idle connections are kept longer than the proxy keeps them (60 s), or it can send a request on one just closed.
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--no-server-header", "--no-access-log", "--timeout-graceful-shutdown", "20", \
     "--timeout-keep-alive", "75"]
