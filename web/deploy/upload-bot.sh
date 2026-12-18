#!/usr/bin/env bash
# ============================================================
#  Telegram bot kodini serverga yuklash
#
#  Ishlatish:
#      ./deploy/upload-bot.sh LOGIN@SERVER [PORT]
#
#  Bot kodi serverda ~/frontofis-bot papkasiga tushadi —
#  docker-compose.bot.yml aynan shu papkadan qurilma yasaydi.
# ============================================================
set -euo pipefail

TARGET="${1:-}"
PORT="${2:-22}"
BOT_DIR="${BOT_DIR:-$HOME/Desktop/frontofis-bot}"

if [[ -z "$TARGET" ]]; then
    echo "Ishlatish:  ./deploy/upload-bot.sh LOGIN@SERVER [PORT]"
    exit 1
fi
if [[ ! -d "$BOT_DIR" ]]; then
    echo "❌ Bot papkasi topilmadi: $BOT_DIR"
    echo "   Boshqa joyda bo'lsa:  BOT_DIR=/yo'l/frontofis-bot ./deploy/upload-bot.sh …"
    exit 1
fi

echo "→ Bot: $BOT_DIR  →  $TARGET:~/frontofis-bot  (port $PORT)"

rsync -avz --delete \
  -e "ssh -p ${PORT}" \
  --exclude "/.git" \
  --exclude "__pycache__" \
  --exclude "*.pyc" \
  --exclude "*.db" \
  --exclude "*.db-shm" \
  --exclude "*.db-wal" \
  --exclude "/moderation_data" \
  --exclude ".DS_Store" \
  --exclude "front 2.py" \
  "$BOT_DIR/" "$TARGET:~/frontofis-bot/"

echo
echo "✅ Bot kodi yuklandi."
echo
echo "Serverda ishga tushirish:"
echo "  cd ~/frontofis"
echo "  docker compose -f docker-compose.yml -f docker-compose.bot.yml up -d --build bot"
echo "  docker compose logs -f bot"
