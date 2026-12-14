FROM python:3.14-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system web \
    && useradd --system --gid web --home-dir /app web

COPY app.py publisher.py database.py models.py orm_queries.py query_limits.py run.py ./
COPY templates/ ./templates/
COPY static/ ./static/

USER web

EXPOSE 8080

CMD ["python", "run.py"]
