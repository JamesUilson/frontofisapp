# Yoshlar Front-Ofislari — 2.0

Tizim ikki qismdan iborat:

| Papka      | Texnologiya                              | Vazifasi                          |
|------------|------------------------------------------|-----------------------------------|
| `backend/` | FastAPI + SQLAlchemy + SQLite            | REST API, autentifikatsiya, CMS   |
| `frontend/`| React 18 + TypeScript + Vite + Tailwind  | Sayt va shaxsiy kabinet interfeysi|

Eski Flask ilovasi (`app.py`, `templates/`) hozircha o'z joyida qoldirildi —
yangi tizim to'liq tayyor bo'lgach o'chirish mumkin. Ma'lumotlar bazasi
(`database.db`) **o'zgarmadi**: yangi jadval va ustunlar qo'shildi, mavjud
142 ta foydalanuvchi va ularning parollari (Werkzeug scrypt) ishlaydi.

---

## 1. Backendni ishga tushirish

```bash
cd backend
./run.sh          # virtualenv yaratadi, kutubxonalarni o'rnatadi, .env va SECRET_KEY ni generatsiya qiladi
```

Skript har bir qadamni tekshiradi va xatolik bo'lsa aniq xabar beradi.

**Agar oldin xatolik bo'lgan bo'lsa** (`.venv/bin/uvicorn: No such file or directory`),
buzuq muhitni o'chirib qayta ishga tushiring:

```bash
cd backend && rm -rf .venv && ./run.sh
```

**Python 3.13 da muammo bo'lsa** — 3.12 bilan ishlating:

```bash
brew install python@3.12
PYTHON=python3.12 ./run.sh
```

Excel import/eksport 2-bosqichda kerak bo'ladi, o'shanda:
`./.venv/bin/pip install -r requirements-extra.txt`

Server: <http://127.0.0.1:8000> · API hujjatlari: <http://127.0.0.1:8000/api/docs>

## 2. Frontendni ishga tushirish

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

Vite dev-server `/api` va `/static` so'rovlarini avtomatik `127.0.0.1:8000` ga
uzatadi, shuning uchun qo'shimcha sozlash shart emas.

Ishlab chiqarish uchun: `npm run build` → `frontend/dist/`

---

## Loyiha tuzilmasi

```
backend/app/
├── core/         konfiguratsiya, xavfsizlik (JWT, parol hash)
├── db/           SQLAlchemy sessiyasi va init_db (migratsiya + boshlang'ich kontent)
├── models/       jadvallar: user, report, task, cms
├── schemas/      Pydantic sxemalari (kirish/chiqish validatsiyasi)
├── services/     biznes-logika (CMS, loglar)
├── api/v1/       endpointlar: auth, public, files, admin/cms
└── utils/        hududlar ma'lumotnomasi, i18n yordamchilari

frontend/src/
├── components/   layout (header/nav/footer), site (slider, kartalar), ui (tugma, skeleton)
├── pages/        Home, News, NewsDetail, Reception, Offices, Login, 404
├── hooks/        React Query hooklari
├── lib/          API klienti (token refresh bilan), yordamchi funksiyalar
├── store/        auth va interfeys (a11y) holati — Zustand
└── i18n/         uz / ru / en tarjimalari
```

## Muhim endpointlar

| Metod | Manzil                        | Tavsif                                 |
|-------|-------------------------------|----------------------------------------|
| GET   | `/api/v1/landing?lang=uz`     | Bosh sahifa uchun barcha ma'lumot      |
| GET   | `/api/v1/news`                | Yangiliklar (filtr, qidiruv, sahifalash)|
| GET   | `/api/v1/offices`             | Hududiy front-ofislar                  |
| POST  | `/api/v1/reception`           | Virtual qabulxona murojaati            |
| POST  | `/api/v1/auth/login`          | Kirish (JWT access + refresh)          |
| GET   | `/api/v1/auth/me`             | Joriy foydalanuvchi                    |
| CRUD  | `/api/v1/admin/cms/*`         | Yangilik, slayd, e'lon, menyu, sozlama |
| GET   | `/api/v1/dashboard`           | Kabinet: ko'rsatkichlar, grafiklar, faoliyat |
| CRUD  | `/api/v1/reports`             | Oylik hisobotlar (bir oyga bitta)      |
| GET   | `/api/v1/tasks`               | Topshiriqlar + shaxsiy holat           |
| POST  | `/api/v1/tasks/{id}/start\|submit\|cancel` | Topshiriq oqimi           |
| GET   | `/api/v1/rating`              | Reyting, tarix, jadval                 |
| POST  | `/api/v1/files/upload`        | Fayl yuklash (tur va hajm nazorati)    |
| GET   | `/api/v1/admin/dashboard`     | Admin: ko'rsatkichlar va grafiklar     |
| CRUD  | `/api/v1/admin/users`         | Xodimlar, parol tiklash, blok, Excel   |
| POST  | `/api/v1/admin/reports/{id}/review` | Hisobotni 4 mezon bo'yicha baholash |
| CRUD  | `/api/v1/admin/tasks`         | Topshiriq berish va javoblarni baholash|
| GET   | `/api/v1/admin/logs`          | Tizim loglari (faqat bosh administrator)|

## Reyting tizimi

Ball faqat **administrator baholaganidan keyin** qo'shiladi (eski tizimda foydalanuvchi
o'ziga ball qo'ya olardi — bu tuzatildi). Formula `backend/app/services/rating_service.py`
da bir joyga jamlangan:

| Joriy reyting | Ball qo'shish omili | Jarima omili |
|---------------|---------------------|--------------|
| 0 – 5         | ×1.5                | ×0.2         |
| 5 – 10        | ×1.0                | ×0.3         |
| 10 – 15       | ×0.7                | ×0.5         |
| 15 – 20       | ×0.5                | ×0.7         |

Hisobot uchun olingan ball qo'shimcha ×1.2 koeffitsient bilan hisoblanadi.
Har bir o'zgarish `rating_history` jadvaliga yoziladi — foydalanuvchi o'z
kabinetida to'liq tarixni ko'radi.

Topshiriq «all» yoki «district:NOM» ga biriktirilgan bo'lsa, bajarilish holati
har bir xodim uchun alohida (`task_submissions`) saqlanadi — bir kishi bajarsa,
boshqalarning topshirig'i yopilib qolmaydi (eski tizimdagi xato).

## Rollar va huquqlar

| Amal                              | Xodim | Hudud admini | Sayt kontenti admini | Bosh administrator |
|-----------------------------------|:-----:|:------------:|:--------------------:|:------------------:|
| Hisobot topshirish, topshiriq bajarish | ✔ | ✔ | — | ✔ |
| O'z hududidagi xodimlarni boshqarish | — | ✔ | — | ✔ |
| Boshqa hudud ma'lumotlarini ko'rish | — | — | — | ✔ |
| Rol o'zgartirish, admin yaratish   | — | — | — | ✔ |
| Hisobot va topshiriqlarni baholash | — | ✔ (o'z hududi) | — | ✔ |
| Analitika                          | — | ✔ (o'z hududi) | — | ✔ (respublika) |
| Virtual qabulxona murojaatlari     | — | ✔ (o'z hududi) | — | ✔ |
| Xodimlarga ommaviy xabar           | — | ✔ | — | ✔ |
| Sayt kontenti: yangilik, sahifa, a'zolar, tadbirlar, hujjatlar, galereya, FAQ | — | — | ✔ | ✔ |
| Sayt sozlamalari, menyu, slaydlar  | — | — | ✔ | ✔ |
| Tizim loglari                      | — | — | — | ✔ |

Rollarning bo'linishi mantiqi: **hudud administratori** faqat o'z xodimlari bilan
ishlaydi, **sayt kontenti administratori** (matbuot xizmati) esa faqat landing
page va uning kontentiga javob beradi — ikkalasining ishi aralashmaydi.
Bosh administrator ikkala yo'nalishni ham to'liq nazorat qiladi.

Hudud cheklovi `backend/app/api/scope.py` da markazlashtirilgan — har bir
so'rovda tekshiriladi, faqat interfeysda yashirish bilan cheklanilmaydi.

## Sayt bo'limlari va kontent

Menyudagi barcha bo'limlar ishlaydi va admin paneldan **uch tilda** tahrirlanadi:

| Bo'lim | Manzil | Boshqaruv |
|--------|--------|-----------|
| Maqsad va vazifalar, tuzilma, yo'nalishlar, loyihalar | `/about/*`, `/activity/*` | Sahifalar |
| Rahbariyat, a'zolar, interaktiv xarita | `/about/leadership`, `/members`, `/map` | A'zolar |
| Normativ hujjatlar | `/documents` | Hujjatlar |
| Tadbirlar va kalendar | `/events` | Tadbirlar |
| Foto galereya, video | `/gallery`, `/video` | Galereya |
| A'zolar maqolalari | `/articles` | Maqolalar |
| Ko'p so'raladigan savollar | `/faq` | Savol-javob |
| Statistika, sayt xaritasi, aloqa, e'lonlar | `/statistics`, `/sitemap`, `/contact`, `/announcements` | Sozlamalar / avtomatik |

**Interaktiv xarita** — O'zbekistonning haqiqiy SVG xaritasi
(`static/maps/uzbekistan.svg`, 14 hudud, har biri `data-code` atributiga ega).
Hudud ustiga borsangiz nomi va soni chiqadi, bosilganda o'sha hududdagi a'zolar
ro'yxati ochiladi. Ko'rsatkichni almashtirish mumkin: a'zolar / xodimlar /
front-ofislar. Xaritani almashtirish uchun shu fayl ustiga yozing — kodga tegish
shart emas. Fayl topilmasa, tizim `frontend/src/data/uzbekistanRegions.ts` dagi
zaxira shakllarga o'tadi.

## Virtual qabulxona (murojaatlar)

Murojaat kelishi bilan tegishli **hudud administratoriga bildirishnoma** boradi
(hudud ko'rsatilmagan bo'lsa — bosh administratorga). Har bir murojaatga
**15 kunlik javob muddati** belgilanadi.

- Muddati o'tganlar «Muddati o'tgan» filtri va qizil belgi bilan ajratiladi
- «Ogohlantirish yuborish» tugmasi javobsiz murojaatlar bo'yicha mas'ullarga xabar yuboradi
- Bosh administrator hududlar kesimida nazorat jadvalini ko'radi: nechta yangi,
  nechta javobsiz, o'rtacha javob muddati va mas'ul admin ismi
- Noto'g'ri hududga tushgan murojaatni bosh administrator boshqa hududga biriktirishi mumkin
- Fuqaro aniq koordinatorga murojaat qilishi mumkin — bunda hudud avtomatik aniqlanadi

## Materiallar: fayl, ko'rishlar, yoqtirishlar

- Maqola yoki yangilikka **PDF/DOCX fayl** biriktirish mumkin. PDF bo'lsa saytdan
  chiqmasdan o'qiladi (to'liq ekran ko'rinishi), istalgan fayl yuklab olinadi.
- Har bir material uchun **ko'rishlar** va **yoqtirishlar** hisoblanadi. Bir mehmon
  bir marta ovoz beradi (brauzerdagi anonim ID orqali), takror bosilsa bekor bo'ladi.
- Ro'yxatlarda ko'rish, like va fayl belgilari ko'rinadi.

## Yuklanish ekrani va reklama oynasi

- Sayt ochilganda logotipli **splash ekran** ko'rsatiladi (kamida 0.7 soniya,
  ma'lumot yuklanishi bilan yo'qoladi)
- Birinchi tashrifda **e'lon oynasi** chiqadi (masalan, Telegram kanaliga obuna).
  Matn, rasm, tugma va havola — admin panelning «Reklama oynasi» bo'limida,
  uch tilda. Sozlanadi: necha soniyadan keyin chiqishi va necha kunda bir marta
  takrorlanishi (0 — har safar). Yopilgani brauzerda eslab qolinadi.

## Sayt tashriflari (`/admin/traffic`)

Har bir sahifa ochilishi anonim tarzda qayd etiladi (shaxsiy ma'lumot saqlanmaydi —
faqat brauzer ID va IP xeshi). Panelda:

- Bugungi / haftalik / tanlangan davr bo'yicha ko'rishlar va noyob mehmonlar
- Kunlik dinamika grafigi (ko'rishlar va mehmonlar alohida)
- Eng ko'p ochilgan sahifalar jadvali
- Eng ko'p o'qilgan materiallar (ko'rish + like)
- Qurilmalar, tillar va o'tish manbalari kesimi

## Analitika

`/admin/analytics` — ikkala admin turi uchun, lekin qamrovi har xil:

- **Hudud administratori** — faqat o'z hududi kesimi
- **Bosh administrator** — respublika kesimi + 14 ta hudud taqqoslamasi

Tarkibi: 8 ta KPI (o'tgan oy bilan solishtirish va mini-trend bilan), faoliyat
dinamikasi (hisobot / topshiriq javobi / kirishlar), holatlar taqsimoti
(halqasimon diagrammalar), hisobot voronkasi, faollik issiqlik xaritasi
(hafta kuni × soat), eng yaxshi xodimlar va «e'tibor talab qiladi» ro'yxati
(muddati o'tgan topshiriq, hisobot topshirmagan, 30+ kun kirmagan, past reyting).

Hududlar taqqoslamasidagi **faollik indeksi**:
`reyting×3 + (hisobot/xodim)×2 + (topshiriq/xodim)×2 + (faol ulush)×3`

## Ishlab chiqarishga chiqarish (deploy)

Serverga joylashtirish uchun to'liq qo'llanma — [DEPLOY.md](DEPLOY.md).
Qisqacha: Oracle Cloud Always Free serverida Docker orqali ishga tushiriladi.

```bash
cp .env.example .env && nano .env      # domen, parollar, SECRET_KEY
docker compose up -d --build           # postgres + backend + nginx + certbot
./deploy/enable-ssl.sh                 # bepul HTTPS (Let's Encrypt)
```

| Fayl | Vazifasi |
|------|----------|
| `docker-compose.yml` | To'liq stek: PostgreSQL, FastAPI, Nginx, Certbot |
| `backend/Dockerfile` | API konteyneri (gunicorn + 3 worker, healthcheck) |
| `frontend/Dockerfile` | React'ni yig'ib, Nginx orqali tarqatadi |
| `frontend/nginx/` | SPA marshrutlari, `/api` proksi, kesh, xavfsizlik sarlavhalari, rate-limit |
| `deploy/migrate_sqlite_to_postgres.py` | Mavjud SQLite ma'lumotlarini PostgreSQL'ga ko'chirish |
| `deploy/enable-ssl.sh` | Sertifikat olish va HTTPS'ni yoqish |
| `deploy/backup.sh` | Baza va fayllarning kunlik zaxira nusxasi |
| `deploy/update.sh` | Kodni yangilash (avval zaxira oladi) |

## Xavfsizlik

- Parollar Werkzeug (pbkdf2/scrypt) bilan hashlanadi — ochiq holda saqlanmaydi.
- JWT access token (2 soat) + refresh token (14 kun), 401 da avtomatik yangilanadi.
- 5 marta noto'g'ri parol → hisob 10 daqiqaga bloklanadi.
- Rollar: `user`, `admin`, `debugger` (superadmin). Har bir endpoint tekshiriladi.
- Fayl yuklashda kengaytma va hajm (25 MB) nazorat qilinadi, fayl nomi tozalanadi.

> `.env` ichidagi `SECRET_KEY` ni ishlab chiqarishga chiqarishdan oldin
> uzun tasodifiy qiymatga almashtirish **majburiy**.
