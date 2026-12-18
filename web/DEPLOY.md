# Oracle Cloud'ga joylashtirish (bepul, doimiy)

Bu qo'llanma tizimni **Oracle Cloud Always Free** serverida ishga tushirish uchun.
Server bepul va doimiy ishlaydi (uyquga ketmaydi), o'z domeningiz va bepul SSL bilan.

**Nima ishlatiladi:** Ubuntu 24.04 (ARM) · Docker · PostgreSQL 16 · FastAPI · Nginx · Let's Encrypt

---

## 1. Server yaratish (~15 daqiqa)

1. <https://cloud.oracle.com> — ro'yxatdan o'ting (karta faqat shaxsni tasdiqlash uchun, pul yechilmaydi).
   Region sifatida **Germany Central (Frankfurt)** yoki **UAE (Dubai)** ni tanlang — O'zbekistonga eng yaqinlari.
2. **Compute → Instances → Create Instance**:
   - Image: **Ubuntu 24.04**
   - Shape: **Ampere VM.Standard.A1.Flex** → **2 OCPU, 12 GB RAM** (bepul chegara)
   - Boot volume: **100 GB**
   - SSH kalit: o'zingiznikini yuklang yoki yangisini yarating va saqlang
3. Server yaratilgach **Public IP** manzilini yozib oling.

> «Out of capacity» xatosi chiqsa — boshqa Availability Domain yoki region tanlang,
> yoki bir necha soatdan keyin qayta urinib ko'ring.

### Portlarni ochish

**Networking → Virtual Cloud Networks → (VCN) → Security Lists → Default** →
**Add Ingress Rules**, ikkita qoida qo'shing:

| Source CIDR | Protokol | Port |
|-------------|----------|------|
| `0.0.0.0/0` | TCP      | 80   |
| `0.0.0.0/0` | TCP      | 443  |

Keyin serverga ulanib, ichki devorni ham oching:

```bash
ssh -i kalit.key ubuntu@SERVER_IP

sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

---

## 2. Docker o'rnatish

```bash
sudo apt update && sudo apt upgrade -y
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker          # yoki qaytadan SSH bilan kiring

docker --version && docker compose version
```

---

## 3. Loyihani joylashtirish

```bash
# Kodni serverga olib chiqish
git clone <sizning-repo-manzilingiz> frontofis
cd frontofis

# Sozlamalar faylini tayyorlash
cp .env.example .env
nano .env
```

`.env` ichini to'ldiring:

```ini
DOMAIN=frontofis.uz
CORS_ORIGINS=https://frontofis.uz,https://www.frontofis.uz
POSTGRES_PASSWORD=<openssl rand -base64 32 natijasi>
SECRET_KEY=<openssl rand -hex 48 natijasi>
LETSENCRYPT_EMAIL=admin@frontofis.uz

# Bot bilan sayt o'rtasidagi ichki API (guvohnoma va sertifikat rasmi)
INTERNAL_TOKEN=<openssl rand -hex 32 natijasi>
SITE_URL=https://frontofis.uz
```

Kalitlarni shu yerda yaratib olishingiz mumkin:

```bash
echo "POSTGRES_PASSWORD=$(openssl rand -base64 32)"
echo "SECRET_KEY=$(openssl rand -hex 48)"
echo "INTERNAL_TOKEN=$(openssl rand -hex 32)"
```

> `INTERNAL_TOKEN` bot va sayt uchun **bir xil** bo'lishi shart: bot guvohnoma
> va sertifikat rasmini shu kalit bilan saytdan oladi. Kalit bo'sh bo'lsa,
> bot eski (mustaqil) tartibda ishlaydi.

Ishga tushirish:

```bash
docker compose up -d --build
docker compose ps          # hammasi "healthy"/"running" bo'lishi kerak
docker compose logs -f backend
```

Endi `http://SERVER_IP` manzilida sayt ochilishi kerak.

---

## 4. Mavjud ma'lumotlarni ko'chirish (142 foydalanuvchi, hisobotlar)

```bash
# Eski SQLite bazani serverga yuklang (kompyuteringizdan):
scp -i kalit.key database.db ubuntu@SERVER_IP:~/frontofis/

# Serverda:
docker compose cp database.db backend:/tmp/database.db
docker compose exec backend python /app/deploy/migrate_sqlite_to_postgres.py --sqlite /tmp/database.db

# Yuklangan fayllarni ham ko'chiring:
scp -i kalit.key -r static/uploads ubuntu@SERVER_IP:~/frontofis/data/
```

Skript bo'sh jadvallarnigina to'ldiradi, shuning uchun uni bir necha marta ishga
tushirish xavfsiz. Ko'chirishdan keyin tekshiring:

```bash
docker compose exec postgres psql -U frontofis -d frontofis -c "SELECT COUNT(*) FROM users;"
```

---

## 5. Domen va HTTPS

1. Domen sozlamalarida (masalan, `frontofis.uz` panelida) ikkita **A-yozuv** qo'shing:

   | Nom  | Turi | Qiymat      |
   |------|------|-------------|
   | `@`  | A    | SERVER_IP   |
   | `www`| A    | SERVER_IP   |

2. DNS tarqalganini tekshiring (`ping frontofis.uz` serverning IP'sini ko'rsatsin), so'ng:

```bash
./deploy/enable-ssl.sh
```

Skript sertifikat oladi va HTTPS'ni yoqadi. Sertifikat har 12 soatda avtomatik yangilanadi.

---

## 6. Birinchi kirish

| Rol | Kirish |
|-----|--------|
| Bosh administrator | `debug001` — eski paroli bilan (ko'chirilgan) |
| Yangi superadmin   | `superadmin` / `Admin!2026` — agar baza bo'sh bo'lsa yaratiladi |

**Birinchi ish:** `/admin/users` bo'limidan barcha administrator parollarini yangilang
va sayt sozlamalarida (`/admin/settings`) kontaktlarni to'ldiring.

---

## 7. Kundalik ishlar

```bash
# Holatni ko'rish
docker compose ps
docker compose logs -f backend

# Qayta ishga tushirish
docker compose restart backend

# Kodni yangilash (zaxira nusxa avtomatik olinadi)
./deploy/update.sh

# Qo'lda zaxira nusxa
./deploy/backup.sh
```

### Avtomatik kunlik zaxira

```bash
crontab -e
```

Faylga qo'shing (har kuni soat 03:00 da):

```
0 3 * * * cd /home/ubuntu/frontofis && ./deploy/backup.sh >> backups/cron.log 2>&1
```

Zaxira nusxalar `backups/` papkasida 30 kun saqlanadi. Muhim ma'lumotlarni
vaqti-vaqti bilan boshqa joyga ham ko'chirib turing:

```bash
scp -i kalit.key ubuntu@SERVER_IP:~/frontofis/backups/db_*.sql.gz ./
```

### Bazadan tiklash

```bash
gunzip -c backups/db_20260801_030000.sql.gz | \
  docker compose exec -T postgres psql -U frontofis -d frontofis
```

---

## 8. Muammolarni bartaraf etish

| Belgi | Yechim |
|-------|--------|
| Sayt ochilmaydi | `docker compose ps` — konteynerlar ishlayaptimi? Portlar ochilganmi (Security List + iptables)? |
| 502 xatolik | `docker compose logs backend` — backend ishga tushmagan bo'lishi mumkin |
| Baza ulanmayapti | `.env` dagi `POSTGRES_PASSWORD` to'g'rimi? `docker compose restart` |
| Sertifikat olinmadi | DNS hali tarqalmagan — 10–30 daqiqa kuting va `./deploy/enable-ssl.sh` ni qayta ishlating |
| Disk to'ldi | `docker system prune -a` va eski zaxiralarni o'chiring |

---

## 9. Xavfsizlik bo'yicha eslatmalar

- `.env` faylini hech qachon Git'ga qo'ymang (`.gitignore` da bor)
- SSH parol bilan emas, faqat kalit orqali kirsin (Oracle'da standart shunday)
- Barcha standart parollarni birinchi kunda almashtiring
- Zaxira nusxalarni serverdan tashqarida ham saqlang
- Yangilanishlarni muntazam o'rnating: `sudo apt update && sudo apt upgrade -y`

---

## Resurs sarfi (taxminiy)

| Xizmat | RAM | Disk |
|--------|-----|------|
| PostgreSQL | ~150 MB | baza hajmiga qarab |
| Backend (3 worker) | ~350 MB | — |
| Nginx + frontend | ~30 MB | ~5 MB |
| **Jami** | **~550 MB / 12 GB** | 100 GB dan yuklangan fayllar hajmi |

Ya'ni bepul serverning quvvati bu tizim uchun bemalol yetadi — hatto trafik
bir necha barobar oshsa ham.

---

## 10. Mahalliy serverga o'rnatish (Oracle o'rniga)

Agar mahalliy provayder serveri bo'lsa — bu **yaxshiroq variant**: foydalanuvchilarga
yaqin (sahifa tezroq ochiladi), `.uz` domen talablariga mos va karta bilan
tasdiqlash shart emas. O'rnatish tartibi bir xil (2–7-bo'limlar), faqat 1-bo'lim
(server yaratish) o'rniga provayder bergan serverga SSH orqali ulanasiz.

### Resurs yetadimi?

| Xizmat | RAM | Disk |
|--------|-----|------|
| PostgreSQL | ~250 MB | baza + indekslar |
| Backend (3 worker) | ~400 MB | — |
| Nginx + sayt | ~30 MB | ~10 MB |
| Ubuntu + Docker | ~400 MB | ~6 GB (tizim + image'lar) |
| **Jami** | **≈ 1.1 GB** | **≈ 6 GB** |

**4 yadro / 4 GB RAM / 30 GB disk — yetarli, zaxira bilan.** Xotiraning
uchdan bir qismi ishlatiladi, qolgani kesh va yuk ko'tarilishi uchun qoladi.
Agar RAM 8–16 GB bo'lsa, `.env` da `WORKERS=4` yoki `6` qilib API quvvatini
oshirish mumkin.

### Disk qanday to'ladi?

Baza juda sekin o'sadi (hozir 0.5 MB). Asosiy o'suvchi ikkita narsa:

| Manba | Taxminiy o'sish |
|-------|-----------------|
| Tashriflar statistikasi | kuniga 5 000 ko'rish ≈ 1 MB → yiliga ~0.4 GB |
| Yuklangan rasm/hujjatlar | oyiga 100 ta fayl × 1 MB ≈ 1.2 GB/yil |
| Zaxira nusxalar | baza — bir necha MB; fayllar arxivi haftada bir marta |

Ya'ni 30 GB diskda tizim **kamida 5–7 yil** bemalol ishlaydi. Diskni tejash uchun
allaqachon sozlangan: loglar aylanadi (har biri 10 MB × 3), baza nusxalari 30 kun,
fayllar arxivi 21 kun saqlanadi, disk 85% dan oshsa zaxira skripti ogohlantiradi.

### Nimalarni tekshirib turish kerak

```bash
df -h                    # disk band​ligi
free -h                  # xotira
docker stats --no-stream # konteynerlar sarfi
docker compose ps        # holat
```

Disk 85% dan oshsa: eski zaxiralarni boshqa joyga ko'chiring
(`scp`), keyin `docker system prune -a` bilan keraksiz image'larni tozalang.

### Mahalliy server uchun qo'shimcha maslahatlar

- **Portlar:** provayder devorida 80 va 443 ochilgan bo'lsin
- **Domen:** `.uz` domenlar uchun hosting O'zbekistonda bo'lishi talab qilinishi mumkin — bu holatda mahalliy server afzal
- **Zaxira:** haftada bir marta `backups/` papkasini boshqa kompyuterga yoki bulutga ko'chiring — server ishdan chiqsa ma'lumot saqlanib qoladi
- **Statik IP:** server IP'si o'zgarmasligiga ishonch hosil qiling (DNS shunga bog'lanadi)

---

## 11. Tayyor serverga o'rnatish — qisqa yo'l

Provayder SSH ma'lumotlarini bergan bo'lsa (IP, port, login, parol), quyidagi
tartibda ishlaydi. Buyruqlar **kompyuteringiz terminalida** yoziladi.

### 1-qadam. Ulanishni tekshirish

```bash
ssh -p PORT LOGIN@SERVER_IP
```

Kirgach serverni ko'rib chiqing:

```bash
cat /etc/os-release      # qaysi tizim (Ubuntu/Debian bo'lsa yaxshi)
nproc && free -h && df -h /
sudo -v                  # root huquqi bormi (parol so'rasa — bor)
exit
```

### 2-qadam. Parolni almashtirish va kalit o'rnatish (majburiy)

Provayder bergan parol uchinchi shaxslar qo'lida bo'lishi mumkin:

```bash
ssh -p PORT LOGIN@SERVER_IP
passwd                   # yangi kuchli parol kiriting
exit
```

Kompyuteringizda SSH kalit yarating va serverga ko'chiring — bundan keyin
parol kerak bo'lmaydi:

```bash
ssh-keygen -t ed25519 -C "frontofis"        # Enter, Enter (parol ixtiyoriy)
ssh-copy-id -p PORT LOGIN@SERVER_IP
ssh -p PORT LOGIN@SERVER_IP                  # parolsiz kirishi kerak
```

### 3-qadam. Kodni yuklash

```bash
cd /yo'l/loyiha/papkasiga/web
./deploy/upload.sh LOGIN@SERVER_IP PORT
```

### 4-qadam. Serverni tayyorlash

```bash
ssh -p PORT LOGIN@SERVER_IP
cd ~/frontofis
./deploy/server-setup.sh
```

Skript o'zi bajaradi: Docker o'rnatish, portlarni ochish, `.env` yaratish
(parollar avtomatik generatsiya qilinadi), konteynerlarni qurish va ishga tushirish.

> Docker yangi o'rnatilgan bo'lsa, skript «chiqib qayta kiring» deyishi mumkin —
> `exit` qilib qayta ulanasiz va skriptni yana ishga tushirasiz.

Domenni ko'rsatish uchun:

```bash
nano .env      # DOMAIN, CORS_ORIGINS, LETSENCRYPT_EMAIL
docker compose up -d
```

### 5-qadam. Ma'lumotlarni ko'chirish

Kompyuteringizdan bazani va fayllarni yuboring:

```bash
scp -P PORT database.db LOGIN@SERVER_IP:~/frontofis/
scp -P PORT -r static/uploads LOGIN@SERVER_IP:~/frontofis/data/
```

Serverda:

```bash
cd ~/frontofis
docker compose cp database.db backend:/tmp/database.db
docker compose exec backend python /app/deploy/migrate_sqlite_to_postgres.py --sqlite /tmp/database.db
```

### 6-qadam. Domen va HTTPS

Domen A-yozuvini server IP'siga yo'naltiring, so'ng:

```bash
./deploy/enable-ssl.sh
```

### 7-qadam. Zaxira nusxa jadvali

```bash
crontab -e
```

```
0 3 * * * cd ~/frontofis && ./deploy/backup.sh >> backups/cron.log 2>&1
```

---

### Agar serverda root huquqi bo'lmasa

Ba'zi provayderlar faqat cheklangan hosting beradi (Docker ishlamaydi). Bunday
holatda provayderdan quyidagilarni so'rang:

- **VPS/VDS** (root huquqi bilan) — eng qulayi
- yoki **Docker qo'llab-quvvatlashi**
- yoki **Python 3.12 + PostgreSQL 16 + Nginx** o'rnatilgan muhit

Oxirgi holatda Docker'siz ham ishlatish mumkin: `backend/run.sh` orqali API,
`npm run build` natijasini Nginx orqali tarqatish. Kerak bo'lsa shu variant uchun
alohida qo'llanma tayyorlanadi.

---

## 12. Whitelist bo'lgan serverga ulanish (oraliq server)

Ba'zi provayderlar SSH'ni faqat ma'lum IP'larga ochadi. Uy yoki mobil internetning
IP'si esa o'zgarib turadi — whitelist tez orada ishlamay qoladi. Yechim: **doimiy
IP'ga ega bitta oraliq server** (jump host) va whitelist'ga faqat o'sha IP qo'shiladi.

```
Kompyuteringiz  →  Oraliq server (doimiy IP)  →  Milliy server
   (IP o'zgaraveradi)      (whitelist'da)          (whitelist bilan himoyalangan)
```

Oraliq server sifatida **Oracle Cloud Always Free** (1-bo'limga qarang) juda mos:
bepul, doimiy ishlaydi va o'zgarmas public IP beradi.

### 1. Oraliq serverni tayyorlash

Oracle'da eng kichik bepul mashina (VM.Standard.E2.1.Micro yoki A1.Flex 1 OCPU)
yetadi — u faqat ulanish uchun ishlatiladi. Yaratilgach public IP'sini oling
va milliy server provayderiga bering:

> Iltimos, SSH (port 24719) uchun quyidagi IP'ni whitelist'ga qo'shing: `ORACLE_IP`

### 2. Kompyuterda qulay ulanishni sozlash

`~/.ssh/config` fayliga qo'shing (yo'q bo'lsa yarating):

```
Host jump
    HostName ORACLE_IP
    User ubuntu
    IdentityFile ~/.ssh/oracle_key
    ServerAliveInterval 30

Host frontofis
    HostName 93.188.84.217
    Port 24719
    User SERVER_LOGIN
    ProxyJump jump
    ServerAliveInterval 30
```

Shundan keyin ulanish oddiy bo'ladi:

```bash
ssh frontofis
```

Fayl yuborish ham:

```bash
scp database.db frontofis:~/frontofis/
./deploy/upload.sh SERVER_LOGIN@93.188.84.217 24719     # ~/.ssh/config ni o'zi ishlatadi
```

`~/.ssh/config` ishlatilmasa, to'g'ridan-to'g'ri ham mumkin:

```bash
ssh -J ubuntu@ORACLE_IP -p 24719 SERVER_LOGIN@93.188.84.217
JUMP=ubuntu@ORACLE_IP ./deploy/upload.sh SERVER_LOGIN@93.188.84.217 24719
```

### 3. Keyinchalik: whitelist'ga bog'liqlikni yo'qotish

Milliy serverga birinchi marta kirgach, **Tailscale** (bepul) o'rnatib qo'ying —
u chiquvchi ulanish orqali ishlaydi, ya'ni whitelist umuman kerak bo'lmaydi:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

Shundan keyin serverga istalgan qurilmadan Tailscale IP'si orqali kirasiz —
IP o'zgarishi ham, whitelist ham ahamiyatsiz bo'ladi. Oraliq server esa zaxira
yo'l sifatida qoladi.

> Eslatma: whitelist **faqat SSH uchun** bo'lsin. Saytning 80 va 443 portlari
> hamma uchun ochiq bo'lishi shart, aks holda tashrifchilar kira olmaydi.

---

## 13. Cloudflare Tunnel — port ochmasdan saytni internetga chiqarish

Server NAT ortida (ichki IP `192.168.1.61`) va provayder 80/443 portlarini
yo'naltirmasa ham sayt ishlaydi. Cloudflare Tunnel serverdan **tashqariga**
ulanish ochadi, ya'ni hech qanday kiruvchi port kerak emas. HTTPS sertifikati
ham Cloudflare tomonidan bepul beriladi — Let's Encrypt kerak bo'lmaydi.

```
Tashrifchi → Cloudflare → (chiquvchi tunnel) → server:80 → nginx → sayt
```

### A. Bugun: domensiz vaqtinchalik havola

Domen hali tayyor bo'lmasa ham saytni hoziroq ko'rsatish mumkin:

```bash
cd ~/frontofis
chmod +x deploy/tunnel-quick.sh
./deploy/tunnel-quick.sh
```

Skript oxirida `https://xxxx-xxxx.trycloudflare.com` ko'rinishidagi havola
chiqadi — uni istalgan odamga yuborsa bo'ladi.

```bash
./deploy/tunnel-quick.sh --url     # havolani qayta ko'rish
./deploy/tunnel-quick.sh --stop    # to'xtatish
```

> Bu havola tunnel qayta ishga tushganda o'zgaradi — faqat ko'rsatish va
> sinov uchun. Doimiy manzil B bosqichida beriladi.

### B. Domen kelgach: doimiy manzil

**1. Domenni Cloudflare'ga qo'shish** (kompyuterdan, brauzerda):

1. https://dash.cloudflare.com — bepul hisob oching
2. **Add a site** → domeningizni kiriting → **Free** rejasini tanlang
3. Cloudflare ikkita NS manzil beradi, masalan:
   `alice.ns.cloudflare.com`, `bob.ns.cloudflare.com`
4. Domen ro'yxatdan o'tgan joyda (Eskiz kabinetida) **NS serverlarni**
   `ns1-4.eskiz.uz` o'rniga Cloudflare bergan NS'larga almashtiring
5. Cloudflare panelida domen holati **Active** bo'lishini kuting (odatda
   15 daqiqa – 2 soat)

> Shundan keyin barcha DNS yozuvlari **sizning qo'lingizda** bo'ladi —
> boshqa hech kimdan A-yozuvni o'zgartirishni so'rash kerak emas.
>
> Agar domenda pochta ishlatilsa, eski MX/TXT yozuvlarini Cloudflare'ga
> ko'chirib qo'ying (Cloudflare skanerlashda ko'pini o'zi topadi).

**2. Serverda tunnelni sozlash:**

```bash
cd ~/frontofis
chmod +x deploy/tunnel-setup.sh
./deploy/tunnel-setup.sh SIZNING-DOMEN.uz
```

Skript nima qiladi:

| Qadam | Amal |
|------|------|
| 1 | `cloudflared` o'rnatadi |
| 2 | Cloudflare hisobiga kirish havolasini beradi (brauzerda tasdiqlaysiz) |
| 3 | `frontofis` nomli doimiy tunnel yaratadi |
| 4 | Domen va `www` uchun DNS yozuvlarini avtomatik qo'yadi |
| 5 | `/etc/cloudflared/config.yml` yozadi |
| 6 | Xizmat sifatida o'rnatadi (server qayta yuklansa ham o'zi ishga tushadi) |
| 7 | `.env` dagi `DOMAIN` va `CORS_ORIGINS` ni yangilab, konteynerlarni qayta ishga tushiradi |

**3. Cloudflare panelida tekshirish:**

- **SSL/TLS → Overview** → rejim: **Full**
- **SSL/TLS → Edge Certificates** → **Always Use HTTPS**: yoqilgan
- **Speed → Optimization** → Brotli: yoqilgan (ixtiyoriy, sayt tezlashadi)

### Foydali buyruqlar

```bash
./deploy/tunnel-setup.sh --status      # tunnel holati
sudo journalctl -u cloudflared -n 50   # jurnal
sudo systemctl restart cloudflared     # qayta ishga tushirish
./deploy/tunnel-setup.sh --remove      # o'chirish
```

### Diqqat

- Tunnel ishlatilsa `./deploy/enable-ssl.sh` **kerak emas** — sertifikatni
  Cloudflare beradi. `certbot` konteynerini o'chirib qo'ysa ham bo'ladi.
- Keyinchalik provayder 80/443 portlarini ochib bersa, Cloudflare'da
  domenni to'g'ridan-to'g'ri A-yozuv bilan serverga qaratish va tunneldan
  voz kechish mumkin. Lekin tunnel ham to'liq ishonchli yechim —
  uni o'zgartirmasdan qoldirsa ham bo'ladi.
- Cloudflare qo'shimcha bonus beradi: DDoS himoyasi, keshlash, statistika.

---

## 14. Telegram botni serverga ko'chirish (bitta baza)

Bot va sayt **bitta PostgreSQL bazasidan** ishlaydi: botning jadvallari `bot`
sxemasida, saytniki `public` da. Shu sababli botda ro'yxatdan o'tgan a'zo
saytda darhol ko'rinadi, botda olingan guvohnoma esa saytdagi profilda
chiqadi. Bot kodidagi SQL so'rovlari o'zgarmagan — moslashtiruvchi qatlam
(`bot_pg.py`) ularni PostgreSQL uchun o'giradi.

### 1-qadam. Eski botni to'xtatish

Bitta Telegram tokeni bilan ikkita nusxa ishlasa, xabarlar talashib qoladi.
Shuning uchun avval alwaysdata'dagi botni **to'xtating**.

### 2-qadam. Bazaning oxirgi nusxasini olish

```bash
# Serverda xavfsiz snapshot
ssh frontofis@ssh-frontofis.alwaysdata.net \
  "cd ~/frontofis-bot && sqlite3 yoshlar_fronti.db \".backup /tmp/bot_snapshot.db\""

# Kompyuterga
scp frontofis@ssh-frontofis.alwaysdata.net:/tmp/bot_snapshot.db \
    ~/Desktop/frontofis-bot/yoshlar_fronti_yangi.db
```

### 3-qadam. Bazani ko'chirish

```bash
# Faylni serverga yuboring
scp -P 24719 ~/Desktop/frontofis-bot/yoshlar_fronti_yangi.db LOGIN@SERVER:~/frontofis/

# Serverda — avval quruq yurish (bazaga tegmaydi)
cd ~/frontofis
docker compose exec -T backend python deploy/migrate_bot_to_postgres.py \
  --sqlite /app/yoshlar_fronti_yangi.db --dry-run

# Haqiqiy ko'chirish
docker compose exec -T backend python deploy/migrate_bot_to_postgres.py \
  --sqlite /app/yoshlar_fronti_yangi.db
```

> Qayta ko'chirish kerak bo'lsa `--replace` qo'shiladi — u faqat `bot`
> sxemasidagi ma'lumotni almashtiradi, sayt jadvallariga tegmaydi.

### 4-qadam. Bot kodini yuklash va ishga tushirish

```bash
# Kompyuterda
./deploy/upload-bot.sh LOGIN@SERVER 24719

# Serverda: .env ga token va sayt manzilini qo'shing
cd ~/frontofis
nano .env      # TELEGRAM_BOT_TOKEN=…   WEBAPP_URL=https://frontofis.uz/cabinet

docker compose -f docker-compose.yml -f docker-compose.bot.yml up -d --build
docker compose logs -f bot
```

Bot ishga tushganda jurnalda `Baza: PostgreSQL (sayt bilan umumiy, «bot» sxemasi)`
yozuvi chiqadi. `BOT_DATABASE_URL` berilmasa bot avvalgidek SQLite bilan ishlaydi.

### 5-qadam. Guvohnoma rasmlarini ko'chirish

Guvohnomadagi 3×4 rasm Telegram serverida saqlanadi. Saytda ham chiqishi uchun
bir marta yuklab olinadi:

```bash
docker compose exec -T backend python deploy/fetch_card_photos.py
```

### 6-qadam. Telegram WebApp

1. @BotFather → `/mybots` → botni tanlang → **Bot Settings → Menu Button**
   → **Edit menu button URL** → `https://frontofis.uz/cabinet`
2. `.env` da `WEBAPP_URL` va `TELEGRAM_BOT_TOKEN` to'ldirilgan bo'lsin
3. `docker compose -f docker-compose.yml -f docker-compose.bot.yml up -d`

Endi bot menyusida **«🌐 Sayt (shaxsiy kabinet)»** tugmasi chiqadi. Foydalanuvchi
uni bosganda sayt Telegram ichida ochiladi va **parolsiz** kiradi — Telegram
yuborgan imzo server tomonda bot tokeni bilan tekshiriladi.

### Tekshirish

```bash
# Bot bazaga ulanganmi
docker compose logs bot | grep -i "baza"

# Sayt bot ma'lumotlarini ko'ryaptimi
curl -s https://frontofis.uz/api/v1/verify/010125 | head -5
```
