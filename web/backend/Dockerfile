# ---------- Backend: FastAPI (Python 3.12, ARM va x86 uchun) ----------
# Build konteksti — loyiha ildizi (docker-compose'da context: .)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Kutubxonalar alohida qatlamda — kod o'zgarganda qayta o'rnatilmaydi
COPY backend/requirements.txt .
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --upgrade pip \
 && pip install -r requirements.txt

COPY backend/app ./app
COPY deploy/migrate_sqlite_to_postgres.py ./deploy/migrate_sqlite_to_postgres.py
COPY deploy/migrate_bot_to_postgres.py ./deploy/migrate_bot_to_postgres.py
COPY deploy/fetch_card_photos.py ./deploy/fetch_card_photos.py
COPY deploy/import_sector_b.py ./deploy/import_sector_b.py
COPY deploy/import_sectors.py ./deploy/import_sectors.py
COPY deploy/data ./deploy/data

# Logotip, favicon, interaktiv xarita va boshqa statik fayllar
COPY static ./static

# Yuklangan fayllar shu papkada saqlanadi (compose orqali volume ulanadi)
RUN mkdir -p /app/static/uploads /app/static/images /app/chat_files

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/api/v1/health || exit 1

# Gunicorn + uvicorn worker. Worker soni WORKERS muhit o'zgaruvchisidan olinadi.
ENV WORKERS=3
CMD gunicorn app.main:app \
    --worker-class uvicorn.workers.UvicornWorker \
    --workers ${WORKERS} \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --max-requests 2000 \
    --max-requests-jitter 200 \
    --access-logfile - \
    --error-logfile -
