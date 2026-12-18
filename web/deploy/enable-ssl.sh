#!/usr/bin/env bash
# ============================================================
#  Bepul SSL sertifikat olish va HTTPS'ni yoqish (Let's Encrypt)
#  Ishlatish:  ./deploy/enable-ssl.sh
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "❌ .env fayli topilmadi"; exit 1; }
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

: "${DOMAIN:?DOMAIN .env faylida ko'rsatilishi shart}"
: "${LETSENCRYPT_EMAIL:?LETSENCRYPT_EMAIL .env faylida ko'rsatilishi shart}"

echo "🌐 Domen: $DOMAIN"
mkdir -p data/certbot/conf data/certbot/www

echo "→ Sayt ishga tushirilmoqda (HTTP)..."
docker compose up -d web

echo "→ Sertifikat so'ralmoqda..."
docker compose run --rm certbot certonly \
  --webroot -w /var/www/certbot \
  -d "$DOMAIN" -d "www.$DOMAIN" \
  --email "$LETSENCRYPT_EMAIL" \
  --agree-tos --no-eff-email --non-interactive

echo "→ HTTPS konfiguratsiyasi yoqilmoqda..."
docker compose exec web sh -c \
  "sed 's/DOMAIN_NAME/$DOMAIN/g' /etc/nginx/ssl.conf.template > /etc/nginx/conf.d/default.conf && nginx -t && nginx -s reload"

echo ""
echo "✅ HTTPS yoqildi:  https://$DOMAIN"
echo "   Sertifikat har 12 soatda avtomatik yangilanadi (certbot xizmati)."
echo ""
echo "⚠️  Eslatma: konteyner qayta qurilganda (docker compose up -d --build web)"
echo "   HTTPS konfiguratsiyasini qayta yoqish uchun shu skriptni yana ishlating."
