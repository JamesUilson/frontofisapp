"""Fayl yuklash / yuklab olish."""
from __future__ import annotations

import re
import secrets
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser
from app.core.config import settings

router = APIRouter(prefix="/files", tags=["files"])

SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_filename(original: str) -> str:
    name = Path(original).name
    stem, _, ext = name.rpartition(".")
    stem = SAFE_NAME.sub("-", stem or name)[:60] or "file"
    ext = SAFE_NAME.sub("", ext).lower()
    stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    return f"{stem}-{stamp}-{secrets.token_hex(3)}.{ext}" if ext else f"{stem}-{stamp}"


@router.post("/upload", response_model=dict, status_code=status.HTTP_201_CREATED)
async def upload(user: CurrentUser, file: UploadFile = File(...)):
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Ruxsat etilmagan fayl turi. Ruxsat etilganlar: {', '.join(sorted(settings.ALLOWED_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            f"Fayl hajmi {settings.MAX_UPLOAD_MB} MB dan oshmasligi kerak")

    # Mazmuni tekshiriladi: rasm bo'lmasa .jpg qabul qilinmaydi, rasm qayta kodlanadi
    from app.services import file_check

    content = file_check.check(content, ext)

    filename = _safe_filename(file.filename or "file")
    target = settings.UPLOAD_DIR / filename
    target.write_bytes(content)

    return {
        "filename": filename,
        "url": f"/static/uploads/{filename}",
        "size": len(content),
        "uploaded_by": user.user_id,
    }


@router.get("/download/{filename}")
def download(filename: str, user: CurrentUser):
    safe = Path(filename).name
    path = settings.UPLOAD_DIR / safe
    if not path.exists() or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fayl topilmadi")
    # Papkadan chiqib ketishga urinishni bloklash
    if settings.UPLOAD_DIR.resolve() not in path.resolve().parents:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")
    return FileResponse(path, filename=safe)
