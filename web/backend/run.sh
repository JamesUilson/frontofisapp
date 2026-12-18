#!/usr/bin/env bash
# Backendni ishga tushirish. Har bir qadam tekshiriladi — xatolik bo'lsa aniq xabar chiqadi.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "❌ python3 topilmadi. https://www.python.org dan o'rnating yoki: brew install python"
  exit 1
fi

PY_VERSION="$($PYTHON -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
echo "🐍 Python $PY_VERSION"

# --- virtualenv ---
if [ ! -x ".venv/bin/python" ]; then
  echo "📦 Virtual muhit yaratilmoqda (.venv)..."
  rm -rf .venv
  "$PYTHON" -m venv .venv || {
    echo "❌ venv yaratilmadi. Quyidagini bajaring:  $PYTHON -m pip install --user virtualenv"
    exit 1
  }
fi

VENV_PY=".venv/bin/python"

# --- kutubxonalar ---
if [ ! -x ".venv/bin/uvicorn" ]; then
  echo "📥 Kutubxonalar o'rnatilmoqda (bir necha daqiqa olishi mumkin)..."
  "$VENV_PY" -m pip install --upgrade pip setuptools wheel
  if ! "$VENV_PY" -m pip install -r requirements.txt; then
    echo ""
    echo "❌ Kutubxonalarni o'rnatishda xatolik. Yuqoridagi xabarni ko'ring."
    echo "   Ko'p uchraydigan sabab: Python versiyasi juda yangi (3.13+)."
    echo "   Yechim:  brew install python@3.12  &&  PYTHON=python3.12 ./run.sh"
    exit 1
  fi
fi

# --- .env ---
if [ ! -f .env ]; then
  cp .env.example .env
  # Xavfsiz tasodifiy SECRET_KEY yaratamiz
  SECRET="$("$VENV_PY" -c 'import secrets; print(secrets.token_urlsafe(48))')"
  "$VENV_PY" - "$SECRET" <<'PYEOF'
import pathlib, sys
path = pathlib.Path(".env")
text = path.read_text()
path.write_text(text.replace("change-this-to-a-long-random-string", sys.argv[1]))
PYEOF
  echo "🔐 .env yaratildi va SECRET_KEY avtomatik generatsiya qilindi"
fi

# --- yakuniy tekshiruv ---
if [ ! -x ".venv/bin/uvicorn" ]; then
  echo "❌ uvicorn hali ham topilmadi. Qo'lda bajarib ko'ring:"
  echo "   rm -rf .venv && python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt"
  exit 1
fi

echo ""
echo "✅ Server ishga tushmoqda:  http://127.0.0.1:8000"
echo "📖 API hujjatlari:          http://127.0.0.1:8000/api/docs"
echo "   (to'xtatish uchun Ctrl+C)"
echo ""
exec ./.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
