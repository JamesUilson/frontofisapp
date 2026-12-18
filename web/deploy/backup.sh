#!/usr/bin/env bash
# ============================================================
#  Zaxira nusxa: ma'lumotlar bazasi + yuklangan fayllar
#  Kunlik avtomatik ishga tushirish uchun cron'ga qo'shiladi
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

# .env ni xavfsiz o'qish: qiymat ichida bo'sh joy bo'lishi mumkin
# (masalan SMTP_FROM_NAME=Yoshlar front-ofislari), `source` esa bunday
# qatorni buyruq deb o'qib xato beradi.
load_env() {
  [ -f .env ] || return 0
  while IFS='=' read -r key value; do
    case "$key" in
      ''|'#'*) continue ;;
    esac
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    value="${value%$'\r'}"
    value="${value%\"}"; value="${value#\"}"
    value="${value%\'}"; value="${value#\'}"
    export "$key=$value"
  done < .env
}
load_env

STAMP=$(date +%Y%m%d_%H%M%S)
DIR="backups"
KEEP_DB_DAYS=30        # baza nusxalari (kichik, gzip)
KEEP_FILES_DAYS=21     # fayllar arxivi (kattaroq)

mkdir -p "$DIR"

echo "→ Baza zaxiralanmoqda..."
docker compose exec -T postgres pg_dump \
  -U "${POSTGRES_USER:-frontofis}" \
  -d "${POSTGRES_DB:-frontofis}" \
  | gzip > "$DIR/db_$STAMP.sql.gz"

# Fayllar hajmi katta bo'lgani uchun ular haftada bir marta (yakshanba) zaxiralanadi.
# Majburiy zaxira uchun:  ./deploy/backup.sh --with-files
if [ "$(date +%u)" = "7" ] || [ "${1:-}" = "--with-files" ]; then
  echo "→ Yuklangan fayllar zaxiralanmoqda..."
  tar -czf "$DIR/uploads_$STAMP.tar.gz" -C data uploads $( [ -d data/chat_files ] && echo chat_files ) 2>/dev/null || true
else
  echo "→ Fayllar arxivi o'tkazib yuborildi (yakshanba kuni olinadi)"
fi

echo "→ Eski nusxalar tozalanmoqda..."
find "$DIR" -name "db_*.sql.gz" -mtime +$KEEP_DB_DAYS -delete
find "$DIR" -name "uploads_*.tar.gz" -mtime +$KEEP_FILES_DAYS -delete

# Disk to'lib qolmasligi uchun ogohlantirish
USAGE=$(df -h . | awk 'NR==2 {print $5}' | tr -d '%')
if [ "$USAGE" -gt 85 ]; then
  echo "⚠️  DIQQAT: disk ${USAGE}% to'lgan. Eski zaxiralarni boshqa joyga ko'chiring."
fi

echo "✅ Zaxira tayyor:"
ls -lh "$DIR" | tail -4
