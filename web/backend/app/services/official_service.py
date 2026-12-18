"""Rasmiy hujjat rekvizitlari: raqam, tasdiq kodi va imzo.

Raqam ijro.gov.uz tartibida yasaladi — «4-10-21-6941» ko'rinishida:

    4   — tashkilot indeksi
    10  — bo'lim indeksi
    21  — ish yuritish jildi
    6941— yil davomidagi tartib raqami

Tasdiq kodi «VD» bilan boshlanadi va 8 ta raqamdan iborat: «VD22456641».
"""
from __future__ import annotations

import secrets
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import OfficialDocument, Role, User

#: Hujjat raqamining o'zgarmas qismi
ORG_INDEX = "4"
DEPT_INDEX = "10"

#: Hujjat turiga qarab jild raqami
FOLDER_BY_KIND = {
    "ariza": "21",
    "hisobot": "22",
    "taqdimnoma": "23",
    # HR arizasi (kadr taklifi) — arizalar jildi bilan bir qatorda raqamlanadi
    "kadr": "21",
}

#: Birinchi hujjat shu raqamdan boshlanadi (tashqi ko'rinish uchun)
FIRST_SERIAL = 1001


def next_number(db: Session, kind: str) -> str:
    """Navbatdagi hujjat raqami."""
    folder = FOLDER_BY_KIND.get(kind, "21")
    prefix = f"{ORG_INDEX}-{DEPT_INDEX}-{folder}-"

    serial = FIRST_SERIAL
    rows = (
        db.query(OfficialDocument.doc_number)
        .filter(OfficialDocument.doc_number.like(f"{prefix}%"))
        .all()
    )
    for (value,) in rows:
        tail = str(value or "").rsplit("-", 1)[-1]
        if tail.isdigit():
            serial = max(serial, int(tail) + 1)
    return f"{prefix}{serial}"


def new_verify_code(db: Session) -> str:
    """Takrorlanmas tasdiq kodi — QR kod shu bo'yicha tekshiriladi."""
    while True:
        code = "VD" + "".join(secrets.choice("0123456789") for _ in range(8))
        if not db.query(OfficialDocument).filter(OfficialDocument.verify_code == code).first():
            return code


def signer(db: Session) -> User | None:
    """Hujjatni imzolaydigan rahbar — bosh koordinator."""
    return (
        db.query(User)
        .filter(User.role == Role.SUPERADMIN, User.is_active.is_(True))
        .order_by(User.id)
        .first()
    )


def approve(db: Session, document: OfficialDocument, admin: User) -> OfficialDocument:
    """Hujjatni tasdiqlaydi va unga rasmiy rekvizitlar beradi."""
    if not document.doc_number:
        document.doc_number = next_number(db, document.kind)
    if not document.verify_code:
        document.verify_code = new_verify_code(db)

    document.status = "approved"
    document.signed_by = admin.user_id
    document.signed_name = admin.full_name
    document.signed_position = admin.position or "Bosh koordinator"
    document.signed_phone = admin.phone
    document.signed_at = datetime.utcnow()
    db.commit()
    db.refresh(document)
    return document


#: Blankadagi o'zgarmas rekvizitlar. Aloqa ma'lumotlari sayt
#: sozlamalaridan olinadi, topilmasa shu qiymatlar ishlatiladi.
LETTERHEAD = {
    "org_top": "O'ZBEKISTON RESPUBLIKASI YOSHLAR ISHLARI AGENTLIGI",
    "org_main": "YOSHLAR FRONT-OFISI",
    "address": "Toshkent sh., Alisher Navoiy ko'chasi, 11-uy",
    "phone": "+998 91 689 13 17",
    "email": "yoshlarfrontofisi@gmail.com",
    "website": "frontofis.uz",
}


def letterhead(db: Session) -> dict:
    """Blanka sarlavhasi — sayt sozlamalaridagi aloqa ma'lumotlari bilan."""
    from app.models import SiteSetting

    values = dict(LETTERHEAD)
    rows = {
        row.key: (row.value or "").strip()
        for row in db.query(SiteSetting).filter(
            SiteSetting.key.in_(("address", "phone", "email", "site_name"))
        )
    }
    if rows.get("address"):
        values["address"] = rows["address"]
    if rows.get("phone"):
        values["phone"] = rows["phone"]
    if rows.get("email"):
        values["email"] = rows["email"]
    return values


def to_dict(db: Session, document: OfficialDocument) -> dict:
    """Blankani chizish uchun kerakli barcha ma'lumot."""
    author = db.query(User).filter(User.user_id == document.user_id).first()
    from app.utils.regions import region_name

    head = letterhead(db)
    content = None
    if document.kind == "kadr":
        # HR arizasi: blanka tepasida faqat Yoshlar Front Ofisi (gerb va agentlik nomisiz)
        import json

        from app.models import HrProposal

        head = {**head, "org_top": ""}
        proposal = db.query(HrProposal).filter(HrProposal.document_id == document.id).first()
        if proposal is not None:
            content = json.loads(proposal.content or "{}")
    return {
        "letterhead": head,
        "content": content,
        "id": document.id,
        "kind": document.kind,
        "subject": document.subject,
        "body": document.body,
        "recipient": document.recipient,
        "file_path": document.file_path,
        "report_id": document.report_id,
        "status": document.status,
        "decision_note": document.decision_note,
        "doc_number": document.doc_number,
        "verify_code": document.verify_code,
        "signed_name": document.signed_name,
        "signed_position": document.signed_position,
        "signed_phone": document.signed_phone,
        "signed_at": document.signed_at,
        "created_at": document.created_at,
        "author_id": document.user_id,
        "author_name": author.full_name if author else None,
        "author_position": author.position if author else None,
        "author_region": region_name(author.district) if author else None,
        "author_phone": author.phone if author else None,
        "executor_name": document.executor_name or (author.full_name if author else None),
        "executor_phone": document.executor_phone or (author.phone if author else None),
    }
