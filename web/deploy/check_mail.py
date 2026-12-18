"""Pochta (SMTP) sozlamasini bosqichma-bosqich tekshirish.
Xat YUBORMAYDI, parolni ko'rsatmaydi.

Serverda:
    docker compose exec -T backend python - < deploy/check_mail.py
"""
import smtplib
import socket
import sys
import time

sys.path.insert(0, "/app")
from app.core.config import settings as s  # noqa: E402

try:
    from app.services.mail_service import _helo_name
    helo = _helo_name()
except Exception:  # noqa: BLE001
    helo = "frontofis.uz"

print("SMTP_HOST:", s.SMTP_HOST or "— YO'Q", "| PORT:", s.SMTP_PORT, "| USER:", s.SMTP_USER or "— YO'Q",
      "| PAROL:", f"{len(s.SMTP_PASSWORD)} belgi" if s.SMTP_PASSWORD else "YO'Q")
t = time.time()
fqdn = socket.getfqdn()
print(f"Konteyner nomi (getfqdn): {fqdn!r} — {time.time() - t:.1f} s")
print("EHLO nomi:", helo)


def attempt(port, name):
    step = "ulanish"
    t0 = time.time()
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(s.SMTP_HOST, port, local_hostname=name, timeout=20)
        else:
            server = smtplib.SMTP(s.SMTP_HOST, port, local_hostname=name, timeout=20)
        with server:
            step = "EHLO"
            server.ehlo()
            if port != 465:
                step = "STARTTLS"
                server.starttls()
                step = "EHLO (TLS)"
                server.ehlo()
            step = "login"
            server.login(s.SMTP_USER, s.SMTP_PASSWORD)
        print(f"✅ {port}-port, EHLO={name!r}: hammasi joyida ({time.time() - t0:.1f} s)")
        return True
    except smtplib.SMTPAuthenticationError as exc:
        print(f"❌ {port}-port: login/parol qabul qilinmadi ({exc.smtp_code}) — yangi App password kerak")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"✗ {port}-port, EHLO={name!r}: «{step}» bosqichida uzildi "
              f"({time.time() - t0:.1f} s): {type(exc).__name__}: {exc}")
        return False


print()
for port in (587, 465):
    if attempt(port, helo):
        break
