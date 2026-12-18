"""Yuklangan fayllar ichidan mazmuni turiga mos kelmaydiganlarini topadi (faqat ko'rsatadi).

Ishga tushirish (serverda):
    docker compose exec -T backend python - < deploy/check_uploads.py
"""
from pathlib import Path

from fastapi import HTTPException

from app.core.config import settings
from app.services import file_check

root = Path(settings.UPLOAD_DIR)
bad = []
for path in sorted(root.rglob("*")):
    if not path.is_file():
        continue
    ext = path.suffix.lower().lstrip(".")
    if ext not in {"jpg", "jpeg", "png", "webp", "gif", "pdf", "doc", "docx", "xls", "xlsx",
                   "ppt", "pptx", "zip", "rar", "txt", "csv", "mp4", "webm"}:
        continue
    try:
        file_check.check(path.read_bytes(), ext)
    except HTTPException as exc:
        bad.append((path, exc.detail))
    except Exception as exc:  # noqa: BLE001
        bad.append((path, str(exc)))

print(f"Tekshirildi: {root}")
for path, reason in bad:
    print(f"  SHUBHALI: {path.relative_to(root)} — {reason}")
print(f"Jami shubhali: {len(bad)}")
