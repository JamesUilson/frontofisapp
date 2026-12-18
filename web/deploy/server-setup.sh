#!/usr/bin/env bash
# ============================================================
#  Serverni tayyorlash va tizimni ishga tushirish
#  (serverning o'zida bir marta ishga tushiriladi)
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

echo "════════════════════════════════════════════════"
echo "  Yoshlar Front-Ofislari — serverni tayyorlash"
echo "════════════════════════════════════════════════"
echo ""

# ---------- 1. Tizim ma'lumoti ----------
echo "→ Server:"
. /etc/os-release 2>/dev/null && echo "   OS:     $PRETTY_NAME"
echo "   Yadro:  $(nproc) ta"
echo "   Xotira: $(free -h | awk '/^Mem:/ {print $2}')"
echo "   Disk:   $(df -h / | awk 'NR==2 {print $4}') bo'sh"
echo ""

# ---------- 2. Huquqlar va Docker ----------
SUDO=""
if [ "$(id -u)" -eq 0 ]; then
  SUDO=""
elif sudo -n true 2>/dev/null; then
  SUDO="sudo"
fi

DOCKER_READY=0
if command -v docker >/dev/null 2>&1 && docker ps >/dev/null 2>&1; then
  DOCKER_READY=1
  echo "→ Docker tayyor: $(docker --version)"
fi

if [ "$DOCKER_READY" -eq 0 ]; then
  if command -v docker >/dev/null 2>&1; then
    echo "⚠️  Docker o'rnatilgan, lekin foydalanuvchiga ruxsat yo'q."
    if [ -n "$SUDO" ]; then
      echo "→ Foydalanuvchi docker guruhiga qo'shilmoqda..."
      $SUDO usermod -aG docker "$USER" && echo "   ✓ Bajarildi — chiqib qayta kiring (exit → ssh) va skriptni qayta ishlating"
      exit 0
    fi
    echo ""
    echo "   Provayderdan so'rang:  sudo usermod -aG docker $USER"
    exit 1
  fi

  if [ -z "$SUDO" ]; then
    echo ""
    echo "❌ Docker o'rnatilmagan va root huquqi yo'q."
    echo ""
    echo "   Provayderga shu xabarni yuboring:"
    echo "   ─────────────────────────────────────────────"
    echo "   Serverga Docker o'rnatib bering va foydalanuvchini docker guruhiga qo'shing:"
    echo "     curl -fsSL https://get.docker.com | sh"
    echo "     apt-get install -y docker-compose-plugin"
    echo "     usermod -aG docker $USER"
    echo "   Yoki shu foydalanuvchiga sudo huquqini bering."
    echo "   Bundan tashqari 80 va 443 portlar tashqaridan ochiq bo'lsin."
    echo "   ─────────────────────────────────────────────"
    exit 1
  fi

  echo "→ Docker o'rnatilmoqda (2-3 daqiqa)..."
  curl -fsSL https://get.docker.com | $SUDO sh
  $SUDO usermod -aG docker "$USER" || true
  echo "   ✓ Docker o'rnatildi — chiqib qayta kiring (exit → ssh) va skriptni qayta ishlating"
  exit 0
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "→ Docker Compose plagini o'rnatilmoqda..."
  if [ -n "$SUDO" ]; then
    $SUDO apt-get update -qq && $SUDO apt-get install -y -qq docker-compose-plugin
  else
    echo "❌ Compose plagini yo'q va root huquqi yo'q."
    echo "   Provayderdan so'rang:  apt-get install -y docker-compose-plugin"
    exit 1
  fi
fi

# ---------- 3. Devor (portlar) ----------
if [ -n "$SUDO" ] && command -v ufw >/dev/null 2>&1 && $SUDO ufw status 2>/dev/null | grep -q "active"; then
  echo "→ Portlar ochilmoqda (80, 443)..."
  $SUDO ufw allow 80/tcp  >/dev/null 2>&1 || true
  $SUDO ufw allow 443/tcp >/dev/null 2>&1 || true
  echo "   ✓ Tayyor"
fi

# ---------- 4. Sozlamalar fayli ----------
if [ -f .env ]; then
  echo "→ .env fayli mavjud — o'zgartirilmadi"
else
  echo "→ .env fayli yaratilmoqda (parollar avtomatik generatsiya qilinadi)..."
  cp .env.example .env

  DB_PASS=$(openssl rand -base64 32 | tr -d '/+=' | head -c 32)
  APP_KEY=$(openssl rand -hex 48)

  sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$DB_PASS|" .env
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$APP_KEY|" .env

  # Worker soni yadro va xotiraga qarab tanlanadi
  CORES=$(nproc)
  RAM_GB=$(free -g | awk '/^Mem:/ {print $2}')
  WORKERS=$(( CORES < 2 ? 2 : (CORES > 4 ? 5 : CORES + 1) ))
  [ "${RAM_GB:-0}" -lt 4 ] && WORKERS=2
  sed -i "s|^WORKERS=.*|WORKERS=$WORKERS|" .env
  echo "   ✓ WORKERS=$WORKERS (yadro: $CORES, RAM: ${RAM_GB}GB)"

  echo "   ✓ Parollar yaratildi va .env ga yozildi"
  echo ""
  echo "   ⚠️  Domen sozlamalarini to'ldiring:  nano .env"
  echo "      DOMAIN=sizning-domen.uz"
  echo "      CORS_ORIGINS=https://sizning-domen.uz"
  echo "      LETSENCRYPT_EMAIL=pochta@domen.uz"
fi

# ---------- 5. Papkalar ----------
mkdir -p data/uploads data/certbot/conf data/certbot/www backups

# Repozitoriy bilan kelgan rasm va hujjatlarni ko'chiramiz: `data/uploads`
# konteynerga ulanganda `static/uploads` berkitilib qoladi
if [ -d static/uploads ]; then
    cp -rn static/uploads/. data/uploads/ 2>/dev/null || true
fi

# Docker papkalarni root nomidan yaratib qo'ygan bo'lsa — egalikni qaytaramiz,
# aks holda fayllarni scp orqali yuklab bo'lmaydi
if [ -n "$SUDO" ] && [ "$(stat -c %U data 2>/dev/null)" != "$(id -un)" ]; then
  echo "→ data/ papkasi egaligi to'g'rilanmoqda..."
  $SUDO chown -R "$(id -un)":"$(id -gn)" data backups 2>/dev/null || true
fi

# ---------- 6. Ishga tushirish ----------
echo ""
echo "→ Konteynerlar qurilmoqda (birinchi marta 5-8 daqiqa)..."
if docker compose version >/dev/null 2>&1; then
  docker compose up -d --build
else
  echo "⚠️  Docker guruhiga qo'shildingiz, lekin sessiya yangilanmagan."
  echo "   Chiqib qayta kiring (exit → ssh) va shu skriptni qayta ishlating."
  exit 0
fi

echo ""
docker compose ps
echo ""
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
echo "════════════════════════════════════════════════"
echo "  ✅ Tayyor!  Sayt:  http://${IP:-SERVER_IP}"
echo "════════════════════════════════════════════════"
echo ""
echo "Keyingi qadamlar:"
echo "  1. Ma'lumotlarni ko'chirish:"
echo "       docker compose cp database.db backend:/tmp/database.db"
echo "       docker compose exec backend python /app/deploy/migrate_sqlite_to_postgres.py --sqlite /tmp/database.db"
echo "  2. Domen DNS'ini shu IP ga yo'naltiring"
echo "  3. HTTPS yoqing:   ./deploy/enable-ssl.sh"
echo "  4. Kunlik zaxira:  crontab -e  →  0 3 * * * cd $(pwd) && ./deploy/backup.sh >> backups/cron.log 2>&1"
