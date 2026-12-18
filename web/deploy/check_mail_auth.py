"""Gmail login bosqichini batafsil tekshirish: Gmail javoblarini ko'rsatadi,
parol va login ekranga CHIQMAYDI, xat yuborilmaydi.

Serverda:
    docker compose exec -T backend python - < deploy/check_mail_auth.py
"""
import base64
import smtplib
import sys

sys.path.insert(0, "/app")
from app.core.config import settings as s  # noqa: E402

pw = s.SMTP_PASSWORD
user = s.SMTP_USER
print("Parol: uzunligi", len(pw),
      "| harf:", sum(c.isalpha() for c in pw), "| raqam:", sum(c.isdigit() for c in pw),
      "| bo'sh joy:", sum(c.isspace() for c in pw),
      "| boshqa belgi:", sum(not c.isalnum() and not c.isspace() for c in pw),
      "| lotin bo'lmagan:", sum(ord(c) > 127 for c in pw),
      "| qo'shtirnoq bilan o'ralgan:", pw[:1] in "\"'" and pw[-1:] in "\"'" and len(pw) > 1)
print("Login:", user[:3] + "…" + user[user.find("@"):] if "@" in user else "(email emas!)",
      "| bo'sh joy:", any(c.isspace() for c in user))

b64 = lambda v: base64.b64encode(v.encode("utf-8")).decode()  # noqa: E731


def show(label, reply):
    code, msg = reply
    print(f"  {label}: {code} {msg.decode(errors='replace')}")


for method in ("LOGIN", "PLAIN"):
    print(f"\nAUTH {method}:")
    step = "ulanish"
    try:
        server = smtplib.SMTP(s.SMTP_HOST, 587, local_hostname="frontofis.uz", timeout=20)
        step = "STARTTLS"
        server.ehlo()
        server.starttls()
        code, caps = server.ehlo()
        auth_line = [l for l in caps.decode().splitlines() if l.upper().startswith("AUTH")]
        print("  Gmail qo'llaydi:", auth_line[0] if auth_line else "AUTH yo'q!")
        if method == "LOGIN":
            step = "AUTH LOGIN"
            show("AUTH LOGIN", server.docmd("AUTH", "LOGIN"))
            step = "login yuborildi"
            show("login", server.docmd(b64(user)))
            step = "parol yuborildi"
            show("parol", server.docmd(b64(pw)))
        else:
            step = "AUTH PLAIN"
            show("AUTH PLAIN", server.docmd("AUTH", "PLAIN " + b64(f"\0{user}\0{pw}")))
        try:
            server.quit()
        except Exception:  # noqa: BLE001
            pass
    except Exception as exc:  # noqa: BLE001
        print(f"  ✗ «{step}» bosqichida: {type(exc).__name__}: {exc}")
