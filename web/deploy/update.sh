#!/usr/bin/env bash
# ============================================================
#  Saytni yangilash: kodni tortib olish va qayta ishga tushirish
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

echo "→ Zaxira nusxa olinmoqda..."
./deploy/backup.sh || echo "⚠️  Zaxira o'tkazib yuborildi"

# Kod git orqali kelayotgan bo'lsa — tortib olamiz.
# Agar kod `deploy/upload.sh` (rsync) bilan yuklangan bo'lsa, bu qadam o'tkazib yuboriladi.
if git rev-parse --git-dir >/dev/null 2>&1 && git remote | grep -q .; then
    echo "→ Yangi kod tortib olinmoqda (git)..."
    git pull --ff-only
else
    echo "→ Kod rsync orqali yuklangan — git pull o'tkazib yuborildi"
fi

# Yuklangan fayllar `data/uploads` papkasida saqlanadi va konteynerga
# `/app/static/uploads` sifatida ulanadi. Repozitoriydagi `static/uploads`
# esa shu ulanish bilan berkitiladi — shuning uchun yangi fayllarni
# ko'chirib qo'yamiz (mavjudlarini o'zgartirmaymiz).
if [ -d static/uploads ]; then
    echo "→ Yuklangan fayllar sinxronlanmoqda (static/uploads → data/uploads)..."
    mkdir -p data/uploads
    cp -rn static/uploads/. data/uploads/ 2>/dev/null || true
    echo "   data/uploads: $(find data/uploads -type f | wc -l) ta fayl"
fi

echo "→ Konteynerlar qayta qurilmoqda..."
docker compose up -d --build

echo "→ Eski image'lar tozalanmoqda..."
docker image prune -f

echo ""
docker compose ps
echo ""
echo "✅ Yangilandi."
