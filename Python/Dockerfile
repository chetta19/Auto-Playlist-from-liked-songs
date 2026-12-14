FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CACHE_DIR=/data

WORKDIR /app

RUN mkdir -p /data \
    && chown 10001:10001 /data

COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install --upgrade pip \
    && python -m pip install .

USER 10001:10001
ENTRYPOINT ["python", "-m", "auto_playlist"]
