FROM python:3.14-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/worker

WORKDIR /app

RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends chromium chromium-driver \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system worker \
    && useradd --system --gid worker --create-home --home-dir /home/worker worker

COPY src/worker/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=worker:worker src/worker/*.py ./
COPY --chown=worker:worker src/db/ ./db/
COPY --chown=worker:worker src/data/ ./data/
RUN chown worker:worker /app

USER worker

# Compose runs database initialization before this continuous consumer.
CMD ["python", "consumer.py"]
