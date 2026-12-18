"""Botdagi testga alohida sertifikat shabloni.

Shablon saytda saqlanadi (sertifikatni sayt chizadi), shu sababli bot ham,
sayt ham aynan o'sha shablonni ishlatadi. Testga shablon yuklanmagan bo'lsa —
umumiy shablon qoladi.

Ishga tushirish:  python backend/tests/test_bot_test_template.py
"""
import io, os, shutil, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"backend"))
WORK = Path(tempfile.mkdtemp()); DB = WORK/"t.db"
shutil.copy(ROOT/"database.db", DB)
TOKEN="tpl-token-123456"
os.environ.update(DATABASE_URL=f"sqlite:///{DB}", SECRET_KEY="x"*32, INTERNAL_TOKEN=TOKEN,
                  DEBUG="true", UPLOAD_DIR=str(WORK/"static/uploads"), STATIC_DIR=str(WORK/"static"))
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app
from app.db.init_db import init_db
from app.db.session import SessionLocal
from app.models import CertificateTemplate
from app.api.v1 import certificates as certs
from app.services import event_certificate

init_db()
client = TestClient(app); HEAD={"X-Internal-Token":TOKEN}
ok=0; fail=[]
def check(name, cond, extra=""):
    global ok
    if cond: ok+=1; print(f"  ✅ {name}")
    else: fail.append(name); print(f"  ❌ {name} {extra}")

def png(color):
    buf=io.BytesIO(); Image.new("RGB",(1400,990),color).save(buf,format="PNG"); return buf.getvalue()

# Umumiy "test" shabloni
general = event_certificate.template_dir()/"general_test.png"
general.write_bytes(png((250,250,250)))
db=SessionLocal()
db.add(CertificateTemplate(name="Umumiy test shabloni", file_path=str(general),
                           kind="test", source="site", is_active=True))
db.commit(); db.close()

print("\n=== 1. Shablon yuklash ===")
res = client.get("/api/v1/internal/test-template/7", headers=HEAD)
check("Boshida o'z shabloni yo'q", res.json().get("has_own") is False, res.text[:120])

res = client.post("/api/v1/internal/test-template/7", headers=HEAD,
                  files={"file": ("tpl.png", png((10,90,180)), "image/png")},
                  params={"title":"Volontyorlik testi"})
check("Shablon yuklandi", res.status_code==200 and res.json()["has_own"], res.text[:150])
tpl_id = res.json().get("template_id")

res = client.get("/api/v1/internal/test-template/7", headers=HEAD)
check("Holat yangilandi", res.json().get("has_own") is True, res.text[:120])
check("Nomi saqlandi", res.json().get("name")=="Volontyorlik testi", res.text[:120])

res = client.post("/api/v1/internal/test-template/7", headers=HEAD,
                  files={"file": ("tpl.txt", b"matn", "text/plain")})
check("Rasm bo'lmasa rad etiladi (400)", res.status_code==400, str(res.status_code))
res = client.post("/api/v1/internal/test-template/7",
                  files={"file": ("tpl.png", png((1,2,3)), "image/png")})
check("Kalitsiz yopiq (401)", res.status_code==401, str(res.status_code))

print("\n=== 2. Shablon tanlash mantig'i ===")
mk = lambda code, tid=None: certs.CertificateInfo(code=code, kind="test", source="bot", test_id=tid,
                                                  image_url="", verify_url="")
info7 = mk("AAA111", 7)
info9 = mk("BBB222", 9)
info0 = mk("CCC333")
db=SessionLocal()
path7,row7 = certs._template_for(db, info7)
path9,row9 = certs._template_for(db, info9)
path0,row0 = certs._template_for(db, info0)
db.close()
check("7-test o'z shablonini oldi", row7 is not None and row7.bot_test_id==7, str(path7))
check("9-test umumiysini oldi", row9 is not None and row9.bot_test_id is None, str(path9))
check("Testsiz sertifikat umumiysini oldi", row0 is not None and row0.bot_test_id is None, str(path0))

print("\n=== 3. O'chirish ===")
res = client.delete("/api/v1/internal/test-template/7", headers=HEAD)
check("O'chirildi", res.status_code==200 and res.json()["has_own"] is False, res.text[:120])
db=SessionLocal()
path7b,row7b = certs._template_for(db, info7)
left = db.query(CertificateTemplate).filter(CertificateTemplate.id==tpl_id).count()
db.close()
check("Endi umumiysi ishlatiladi", row7b is not None and row7b.bot_test_id is None, str(path7b))
check("Yozuv bazadan olib tashlandi", left==0, str(left))

print("\n"+"="*50)
print(f"Natija: {ok} ta o'tdi, {len(fail)} ta xato")
for f in fail: print("  ✗", f)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if fail else 0)
