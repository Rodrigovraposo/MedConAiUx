# MedConAI web UI — small image for the Raspberry Pi 4 (linux/arm64).
# Only pure-Python dependencies, so Alpine needs no compiler.
FROM python:3.14-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_DEBUG=0 \
    MEDCONAI_DATA_DIR=/data \
    TZ=Europe/Berlin

WORKDIR /app

# tzdata so TZ=Europe/Berlin works; unprivileged user that owns /data.
RUN apk add --no-cache tzdata \
 && addgroup -S -g 1000 app && adduser -S -u 1000 -G app -h /app app \
 && mkdir -p /data && chown app:app /data

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=app:app . .

# Static files are built once into the image and served by WhiteNoise.
RUN python manage.py collectstatic --noinput -v0 \
 && chmod +x docker/entrypoint.sh

USER app
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/', timeout=4).status == 200 else 1)"

ENTRYPOINT ["docker/entrypoint.sh"]
# Fewer than 10 users at a time: 2 workers x 2 threads is plenty and keeps RAM low.
CMD ["gunicorn", "MedConAi.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "2", "--threads", "2", \
     "--timeout", "60", \
     "--worker-tmp-dir", "/dev/shm", \
     "--max-requests", "1000", "--max-requests-jitter", "100", \
     "--access-logfile", "-"]
