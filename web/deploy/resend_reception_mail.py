"""Yuborilmay qolgan murojaat xatlarini qayta yuborish.

Pochta paroli ishlamay qolgan davrda fuqarolarga xat ketmagan. Skript
ko'rsatilgan sanadan beri kelgan murojaatlar bo'yicha:
  • javob berilgan bo'lsa — javob matni bilan «Murojaatingizga javob berildi» xati;
  • hali javob berilmagan bo'lsa — «Murojaatingiz qabul qilindi» xati.

Serverda (avval tekshirish — hech narsa yuborilmaydi):
    docker compose exec -T backend python - --since 2026-11-01 < deploy/resend_reception_mail.py
Yuborish:
    docker compose exec -T backend python - --since 2026-11-01 --apply < deploy/resend_reception_mail.py
"""
import argparse
import sys
import time
from collections import Counter
from datetime import datetime

sys.path.insert(0, "/app")
from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import ContactMessage  # noqa: E402
from app.services import mail_service  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--since", required=True, help="YYYY-MM-DD — shu sanadan beri kelgan murojaatlar")
parser.add_argument("--apply", action="store_true", help="xatlarni haqiqatda yuborish")
args = parser.parse_args([a for a in sys.argv[1:] if a != "-"])
since = datetime.strptime(args.since, "%Y-%m-%d")


def mask(email: str) -> str:
    name, _, domain = email.partition("@")
    return (name[:2] + "***@" + domain) if domain else "***"


db = SessionLocal()
rows = (
    db.query(ContactMessage)
    .filter(ContactMessage.created_at >= since)
    .order_by(ContactMessage.created_at)
    .all()
)
plan = []
skipped = 0
for row in rows:
    if not mail_service.valid_email(row.email):
        skipped += 1
        continue
    answered = row.status == "answered" and (row.answer or "").strip()
    plan.append((row, "javob" if answered else "qabul"))

by_day = Counter(row.created_at.strftime("%Y-%m-%d") for row, _ in plan)
print(f"{args.since} dan beri murojaatlar: {len(rows)} ta; pochtasi ko'rsatilgan: {len(plan)} ta; pochtasiz: {skipped} ta")
print("  javob xati:", sum(1 for _, k in plan if k == "javob"), "| qabul xati:", sum(1 for _, k in plan if k == "qabul"))
for day, count in sorted(by_day.items()):
    print(f"  {day}: {count} ta")
for row, kind in plan:
    print(f"  {row.ticket} · {row.created_at:%d.%m.%Y} · {mask(row.email.strip())} · {kind} xati")

if not args.apply:
    print("\nTekshiruv tugadi — hech narsa yuborilmadi. Yuborish uchun:  --apply")
    raise SystemExit(0)
if not settings.mail_enabled:
    print("❌ Pochta sozlanmagan (.env)")
    raise SystemExit(1)

# Xatlar fon oqimida emas, shu yerning o'zida ketma-ket yuboriladi
mail_service.send = lambda to, subject, body: mail_service._send(to.strip(), subject, body)  # noqa: E731
ok = fail = 0
for row, kind in plan:
    if kind == "javob":
        sent = mail_service.reception_answered(row.email, row.full_name, row.ticket, row.answer)
    else:
        sent = mail_service.reception_received(row.email, row.full_name, row.ticket, row.subject)
    ok += bool(sent)
    fail += not sent
    print(f"  {'✓' if sent else '✗'} {row.ticket} → {mask(row.email.strip())}")
    time.sleep(1.5)  # Gmail cheklovlariga tushmaslik uchun
print(f"\n✅ Yuborildi: {ok} ta" + (f" | ❌ yuborilmadi: {fail} ta" if fail else ""))
