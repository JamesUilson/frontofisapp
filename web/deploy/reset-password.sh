#!/usr/bin/env bash
# ============================================================
#  Foydalanuvchi parolini tiklash (serverda ishga tushiriladi)
#
#  Ishlatish:
#     ./deploy/reset-password.sh debug001              # tasodifiy parol
#     ./deploy/reset-password.sh debug001 MeningParolim2026
#
#  Foydalanuvchilar ro'yxatini ko'rish:
#     ./deploy/reset-password.sh --list
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "--list" ]; then
  docker compose exec -T backend python - <<'PYEOF'
from app.db.session import SessionLocal
from app.models import User

db = SessionLocal()
rows = db.query(User).filter(User.role != "user").order_by(User.role, User.user_id).all()
print(f"\nBoshqaruv hisoblari ({len(rows)} ta):\n")
print(f"{'ID':<16} {'Rol':<12} {'Hudud':<8} {'F.I.Sh.'}")
print("-" * 70)
for row in rows:
    print(f"{row.user_id:<16} {row.role:<12} {(row.district or '-'):<8} {(row.full_name or '')[:34]}")
print(f"\nJami foydalanuvchilar: {db.query(User).count()} ta\n")
db.close()
PYEOF
  exit 0
fi

USER_ID="${1:?Foydalanish: ./deploy/reset-password.sh <user_id> [yangi_parol]}"
NEW_PASSWORD="${2:-}"

if [ -z "$NEW_PASSWORD" ]; then
  NEW_PASSWORD=$(openssl rand -base64 18 | tr -d '/+=' | head -c 14)
fi

docker compose exec -T -e RESET_USER="$USER_ID" -e RESET_PASS="$NEW_PASSWORD" backend python - <<'PYEOF'
import os

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User

user_id = os.environ["RESET_USER"]
password = os.environ["RESET_PASS"]

db = SessionLocal()
user = db.query(User).filter(User.user_id == user_id).first()

if not user:
    print(f"❌ Foydalanuvchi topilmadi: {user_id}")
    print("   Ro'yxatni ko'rish uchun:  ./deploy/reset-password.sh --list")
    raise SystemExit(1)

user.password = hash_password(password)
user.must_change_password = False
user.is_active = True
user.failed_attempts = 0
user.locked_until = None
db.commit()

print(f"✅ Parol yangilandi")
print(f"   ID:    {user.user_id}")
print(f"   Rol:   {user.role}")
print(f"   Ism:   {user.full_name or '-'}")
db.close()
PYEOF

echo ""
echo "   Yangi parol:  $NEW_PASSWORD"
echo ""
echo "   ⚠️  Parolni xavfsiz joyda saqlang va kirgandan keyin o'zgartiring."
