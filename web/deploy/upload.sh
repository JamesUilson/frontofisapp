#!/usr/bin/env bash
# ============================================================
#  Loyihani serverga yuklash (kompyuteringizda ishga tushiriladi)
#
#  Oddiy holat:
#     ./deploy/upload.sh foydalanuvchi@93.188.84.217 24719
#
#  Oraliq server (jump host) orqali — whitelist bo'lganda:
#     JUMP=ubuntu@ORACLE_IP ./deploy/upload.sh foydalanuvchi@93.188.84.217 24719
#
#  Keraksiz papkalar (node_modules, .venv, data) yuborilmaydi.
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

TARGET="${1:?Foydalanish: ./deploy/upload.sh user@server_ip [port]}"
PORT="${2:-22}"
REMOTE_DIR="${3:-frontofis}"

SSH_CMD="ssh -p $PORT"
if [ -n "${JUMP:-}" ]; then
  SSH_CMD="ssh -p $PORT -J $JUMP"
  echo "→ Oraliq server orqali: $JUMP"
fi

echo "→ Server: $TARGET (port $PORT), papka: ~/$REMOTE_DIR"

rsync -avz --delete \
  -e "$SSH_CMD" \
  --exclude "/.git" \
  --exclude "node_modules" \
  --exclude "/frontend/dist" \
  --exclude "/.venv" \
  --exclude "/backend/.venv" \
  --exclude "__pycache__" \
  --exclude "*.pyc" \
  --exclude "/data" \
  --exclude "/backups" \
  --exclude "/.env" \
  --exclude "/templates" \
  --exclude "/app.py" \
  --exclude "*.db" \
  --exclude "*.db-journal" \
  ./ "$TARGET:~/$REMOTE_DIR/"

echo ""
echo "✅ Kod yuklandi."
echo ""
echo "Keyingi qadam — serverga kiring va o'rnatishni boshlang:"
if [ -n "${JUMP:-}" ]; then
  echo "   ssh -J $JUMP -p $PORT $TARGET"
else
  echo "   ssh -p $PORT $TARGET"
fi
echo "   cd ~/$REMOTE_DIR && ./deploy/server-setup.sh"
