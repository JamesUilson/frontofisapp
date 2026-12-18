"""Yuklangan faylni **mazmuni** bo'yicha tekshirish (faqat nomiga qarab emas).

Xavfsizlik tekshiruvida oddiy matn `.jpg` nomi bilan yuklanib, «rasm» sifatida
qabul qilingan edi. Endi:

  • rasmlar (jpg/png/webp/gif) Pillow bilan ochiladi va **qayta kodlanadi** —
    rasm ichiga yoki oxiriga qo'shilgan begona ma'lumot (skript, arxiv) va
    metama'lumot olib tashlanadi; rasm bo'lmasa — rad etiladi;
  • hujjat va arxivlar fayl boshidagi imzo (magic bytes) bo'yicha tekshiriladi,
    Office (docx/xlsx/pptx) fayllarining ichki tuzilmasi ham ko'riladi;
  • matn (txt/csv) — haqiqatan matn bo'lishi kerak;
  • audio/video — konteyner imzosi bo'yicha.

Kengaytma va mazmun mos kelmasa — 400 xato.
"""
from __future__ import annotations

import io
import zipfile

from fastapi import HTTPException, status

IMAGE_FORMATS = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "gif": "GIF"}
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP_HEADS = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
OOXML_PARTS = {"docx": "word/", "xlsx": "xl/", "pptx": "ppt/"}


def _reject(message: str = "Fayl mazmuni uning turiga mos emas") -> None:
    raise HTTPException(status.HTTP_400_BAD_REQUEST, message)


def _image(content: bytes, ext: str) -> bytes:
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        probe = Image.open(io.BytesIO(content))
        probe.verify()
        image = Image.open(io.BytesIO(content))
        image.load()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        _reject("Fayl rasm emas yoki buzilgan — JPG, PNG, WEBP yoki GIF rasm yuklang")
    target = IMAGE_FORMATS[ext]
    out = io.BytesIO()
    if target == "GIF":
        frames = getattr(image, "n_frames", 1)
        image.save(out, format="GIF", save_all=frames > 1)
        return out.getvalue()
    image = ImageOps.exif_transpose(image)
    if target == "JPEG":
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        image.save(out, format="JPEG", quality=90, optimize=True)
    elif target == "PNG":
        image.save(out, format="PNG", optimize=True)
    else:
        image.save(out, format="WEBP", quality=90)
    return out.getvalue()


def _office_zip(content: bytes, ext: str) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
    except zipfile.BadZipFile:
        _reject()
    if ext in OOXML_PARTS:
        if "[Content_Types].xml" not in names or not any(n.startswith(OOXML_PARTS[ext]) for n in names):
            _reject()


def _text(content: bytes) -> None:
    if b"\x00" in content[:65536]:
        _reject("Matn fayli emas")
    for encoding in ("utf-8", "cp1251"):
        try:
            content[:65536].decode(encoding)
            return
        except UnicodeDecodeError:
            continue
    _reject("Matn fayli emas")


def _media(content: bytes, ext: str) -> None:
    head = content[:16]
    ok = {
        "mp4": head[4:8] == b"ftyp",
        "m4a": head[4:8] == b"ftyp",
        "mov": head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free"),
        "webm": head.startswith(b"\x1a\x45\xdf\xa3"),
        "ogg": head.startswith(b"OggS"),
        "mp3": head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0),
    }.get(ext, False)
    if not ok:
        _reject()


def check(content: bytes, ext: str) -> bytes:
    """Fayl mazmunini tekshiradi. Rasm bo'lsa — tozalangan (qayta kodlangan) baytlarni qaytaradi."""
    ext = (ext or "").lower().lstrip(".")
    if not content:
        _reject("Fayl bo'sh")
    if ext in IMAGE_FORMATS:
        return _image(content, ext)
    if ext == "pdf":
        if not content[:1024].lstrip().startswith(b"%PDF-"):
            _reject()
        return content
    if ext in ("doc", "xls", "ppt"):
        if not content.startswith(OLE):
            _reject()
        return content
    if ext in ("docx", "xlsx", "pptx", "zip"):
        if not content.startswith(ZIP_HEADS):
            _reject()
        _office_zip(content, ext)
        return content
    if ext == "rar":
        if not content.startswith(b"Rar!\x1a\x07"):
            _reject()
        return content
    if ext in ("txt", "csv"):
        _text(content)
        return content
    if ext in ("mp4", "m4a", "mov", "webm", "ogg", "mp3"):
        _media(content, ext)
        return content
    _reject("Ruxsat etilmagan fayl turi")
    return content
