FROM python:3.15.3-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

RUN groupadd --gid 10001 mrm && useradd --uid 10001 --gid mrm --no-create-home mrm

COPY requirements.txt ./
COPY ci/db-requirements.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip==26.3.1 \
    && python -m pip install --no-cache-dir -r requirements.txt -r db-requirements.txt

COPY app.py schema.sql schema.postgresql.sql ./
COPY db/ db/
COPY templates/ templates/
COPY static/css/ static/css/
RUN install -d -o mrm -g mrm data static/uploads/covers static/uploads/audio static/uploads/avatars

USER mrm
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/healthz', timeout=3).close()"]
CMD ["gunicorn", "--preload", "--workers", "2", "--bind", "0.0.0.0:8000", "--access-logfile", "-", "app:app"]
