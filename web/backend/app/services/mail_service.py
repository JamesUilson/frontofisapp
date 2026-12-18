"""Elektron pochta xabarnomalari.

Murojaat qabul qilinganda va javob berilganda fuqaroga xat yuboriladi.
SMTP sozlanmagan bo'lsa (`.env` da `SMTP_HOST` yo'q), funksiyalar jimgina
`False` qaytaradi — saytning ishiga ta'sir qilmaydi.

Xat yuborish tarmoqqa bog'liq, shuning uchun u **alohida oqimda** bajariladi:
fuqaro «yuborildi» javobini kutib qolmaydi.
"""
from __future__ import annotations

import logging
import re
import smtplib
import threading
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import urlparse

from app.core.config import settings

log = logging.getLogger("mail")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def valid_email(value: str | None) -> bool:
    return bool(value and EMAIL_RE.match(value.strip()))


def _helo_name() -> str:
    """EHLO uchun nom. Konteyner ichida `socket.getfqdn()` sekin (teskari DNS) va
    noto'g'ri nom qaytaradi — Gmail bunday ulanishni uzib qo'yishi mumkin."""
    return urlparse(settings.public_url).hostname or "frontofis.uz"


def _send(to: str, subject: str, body: str) -> bool:
    """Xatni haqiqatda yuboradi (fon oqimida chaqiriladi)."""
    message = EmailMessage()
    sender = settings.SMTP_FROM or settings.SMTP_USER
    message["From"] = formataddr((settings.SMTP_FROM_NAME, sender))
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    # Ba'zi serverlarda 587-port yopiq bo'ladi — unda 465 (SSL) bilan qayta urinib ko'riladi
    ports = [settings.SMTP_PORT] + ([465] if settings.SMTP_PORT != 465 else [])
    last_error: Exception | None = None
    for port in ports:
        try:
            if port == 465:
                server = smtplib.SMTP_SSL(settings.SMTP_HOST, port, local_hostname=_helo_name(), timeout=20)
            else:
                server = smtplib.SMTP(settings.SMTP_HOST, port, local_hostname=_helo_name(), timeout=20)
            with server:
                if settings.SMTP_TLS and port != 465:
                    server.starttls()
                if settings.SMTP_USER:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(message)
            log.info("Xat yuborildi (%s-port): %s — %s", port, to, subject)
            return True
        except smtplib.SMTPAuthenticationError as exc:
            # Login/parol xato — boshqa port yordam bermaydi
            log.error("Xat yuborilmadi (%s): Gmail login/parolni qabul qilmadi — %s", to, exc)
            return False
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            log.warning("Xat %s-port orqali yuborilmadi (%s): %s", port, to, exc)
    log.error("Xat yuborilmadi (%s): %s", to, last_error)
    return False


def send(to: str | None, subject: str, body: str) -> bool:
    """Xatni fon oqimida yuborishga qo'yadi.

    Qaytaradi: yuborishga qo'yildimi (SMTP sozlangan va manzil to'g'ri bo'lsa).
    """
    if not settings.mail_enabled or not valid_email(to):
        return False
    threading.Thread(target=_send, args=(to.strip(), subject, body), daemon=True).start()
    return True


# ------------------------------------------------------------------ matnlar
def reception_received(to: str | None, full_name: str, ticket: str, subject_line: str) -> bool:
    """Murojaat qabul qilingani haqida xabar."""
    return send(
        to,
        f"Murojaatingiz qabul qilindi — {ticket}",
        f"Hurmatli {full_name}!\n\n"
        f"Murojaatingiz qabul qilindi va ro'yxatga olindi.\n\n"
        f"Murojaat raqami: {ticket}\n"
        f"Mavzu: {subject_line}\n\n"
        f"Javob 15 kun ichida beriladi. Holatini shu manzilda kuzatishingiz mumkin:\n"
        f"{settings.public_url}/reception\n\n"
        f"Hurmat bilan,\n{settings.SMTP_FROM_NAME}",
    )


def reception_answered(to: str | None, full_name: str, ticket: str, answer: str) -> bool:
    """Murojaatga javob berilgani haqida xabar (javob matni bilan)."""
    return send(
        to,
        f"Murojaatingizga javob berildi — {ticket}",
        f"Hurmatli {full_name}!\n\n"
        f"{ticket} raqamli murojaatingizga javob berildi:\n\n"
        f"{answer}\n\n"
        f"Murojaat holatini saytda ham ko'rishingiz mumkin:\n"
        f"{settings.public_url}/reception\n\n"
        f"Hurmat bilan,\n{settings.SMTP_FROM_NAME}",
    )
