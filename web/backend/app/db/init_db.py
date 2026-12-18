"""Bazani tayyorlash: yangi jadvallar, yetishmayotgan ustunlar va boshlang'ich kontent.

Eski Flask ilovasi bazasi bilan to'liq mos ishlaydi — hech qanday ma'lumot
o'chirilmaydi, faqat yetishmayotgan ustun/jadvallar qo'shiladi.
"""
from __future__ import annotations

from pathlib import Path

import logging
from contextlib import contextmanager
from datetime import datetime, timedelta

from sqlalchemy import func, inspect, text
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.config import settings
from app.db.session import Base, SessionLocal, engine
from app.models import (  # noqa: F401  (modellar Base metadata uchun import qilinadi)
    Announcement,
    AttendanceEvent,
    AttendanceRecord,
    CertificateRequest,
    CertificateTemplate,
    ContentLike,
    PageView,
    Promo,
    Document,
    Event,
    Faq,
    MediaItem,
    Member,
    ContactMessage,
    FrontOffice,
    MenuItem,
    News,
    Notification,
    Page,
    Rating,
    RatingHistory,
    Report,
    Role,
    SiteSetting,
    SiteStat,
    Slide,
    SystemLog,
    TaskSubmission,
    UsefulLink,
    User,
    UserRating,
    UserTask,
)
from app.utils.regions import REGIONS

log = logging.getLogger("init_db")

# Eski bazada bo'lmagan, lekin modelda mavjud ustunlar
EXTRA_COLUMNS: dict[str, list[tuple[str, str]]] = {
    # Bedjik shabloni (buklama / yo'riqnomasiz / ikki tomonlama)
    "event_forms": [
        ("badge_layout", "VARCHAR(16) DEFAULT 'fold'"),
    ],
    # Tarqatma material (flayer) muqovasi — kartada rasm ko'rinishi uchun
    "cms_documents": [
        ("cover_image", "TEXT"),
    ],
    "cms_news": [
        ("author_member_id", "INTEGER"),
        ("file_path", "TEXT"),
        ("file_name", "TEXT"),
        ("likes", "INTEGER DEFAULT 0"),
        ("author_user_id", "TEXT"),
    ],
    "cms_members": [
        ("phone_public", "INTEGER DEFAULT 0"),
    ],
    "cms_contact_messages": [
        ("due_at", "TIMESTAMP"),
        ("assigned_to", "TEXT"),
        ("member_id", "INTEGER"),
        ("reminded_at", "TIMESTAMP"),
    ],
    "users": [
        ("region_code", "TEXT"),
        ("email", "TEXT"),
        ("position", "TEXT"),
        ("organization", "TEXT"),
        ("telegram", "TEXT"),
        ("avatar", "TEXT"),
        ("is_active", "INTEGER DEFAULT 1"),
        ("must_change_password", "INTEGER DEFAULT 0"),
        ("failed_attempts", "INTEGER DEFAULT 0"),
        ("locked_until", "TIMESTAMP"),
        ("updated_at", "TIMESTAMP"),
        ("phone", "TEXT"),
        ("registered_date", "TEXT"),
        ("supervised_regions", "TEXT"),
        ("sort_order", "INTEGER DEFAULT 0"),
        ("mentor_id", "TEXT"),
        ("telegram_id", "INTEGER"),
        ("approval_status", "TEXT DEFAULT 'approved'"),
        ("approved_by", "TEXT"),
        ("approved_at", "TIMESTAMP"),
        ("is_frozen", "INTEGER DEFAULT 0"),
        ("frozen_at", "TIMESTAMP"),
        ("frozen_reason", "TEXT"),
        ("sector", "TEXT"),
        ("sector_level", "TEXT"),
        ("is_hidden", "INTEGER DEFAULT 0"),
        ("deleted_at", "TIMESTAMP"),
        ("unit_id", "INTEGER"),
        ("unit_note", "TEXT"),
    ],
    "reports": [
        ("reviewed_by", "TEXT"),
        ("reviewed_at", "TIMESTAMP"),
    ],
    "ratings": [
        ("rated_by", "TEXT"),
    ],
    "rating_history": [
        ("period", "TEXT"),
    ],
    "top_awards": [
        ("template", "TEXT"),
    ],
    "user_tasks": [
        ("attachment", "TEXT"),
        ("task_type", "TEXT DEFAULT 'regular'"),
        ("quiz_id", "INTEGER"),
        ("quiz_min_percent", "INTEGER"),
        ("category", "TEXT DEFAULT 'other'"),
        ("completed_by", "TEXT"),
        ("completed_at", "TIMESTAMP"),
        ("feedback", "TEXT"),
        ("rating_given", "INTEGER"),
    ],
    "task_submissions": [
        ("reviewed_by", "TEXT"),
        ("faollik", "INTEGER DEFAULT 0"),
        ("tashabbus", "INTEGER DEFAULT 0"),
        ("intizom", "INTEGER DEFAULT 0"),
        ("tasir", "INTEGER DEFAULT 0"),
    ],
    "user_sessions": [
        ("refresh_jti", "TEXT"),
    ],
    "system_logs": [
        ("ip_address", "TEXT"),
        ("level", "TEXT"),
        ("user_agent", "TEXT"),
        ("device", "TEXT"),
        ("country", "TEXT"),
        ("city", "TEXT"),
        ("endpoint", "TEXT"),
    ],
    "certificate_templates": [
        ("layout", "TEXT"),
        ("bot_test_id", "INTEGER"),
    ],
}


# PostgreSQL'da allaqachon yaratilgan jadvallarga keyinchalik qo'shilgan ustunlar.
# (`create_all` mavjud jadvalga ustun qo'shmaydi — shuning uchun aniq ro'yxat)
PG_EXTRA_COLUMNS: list[tuple[str, str, str]] = [
    ("cms_documents", "cover_image", "VARCHAR(500)"),
    ("event_forms", "badge_layout", "VARCHAR(16) DEFAULT 'fold'"),
    ("users", "supervised_regions", "VARCHAR(128)"),
    ("users", "sort_order", "INTEGER DEFAULT 0"),
    ("users", "mentor_id", "VARCHAR(64)"),
    ("users", "telegram_id", "BIGINT"),
    ("users", "approval_status", "VARCHAR(16) DEFAULT 'approved'"),
    ("users", "approved_by", "VARCHAR(64)"),
    ("users", "approved_at", "TIMESTAMP"),
    ("users", "is_frozen", "BOOLEAN DEFAULT FALSE"),
    ("users", "frozen_at", "TIMESTAMP"),
    ("users", "frozen_reason", "TEXT"),
    ("users", "sector", "VARCHAR(1)"),
    ("system_logs", "level", "VARCHAR(16)"),
    ("system_logs", "user_agent", "VARCHAR(400)"),
    ("system_logs", "device", "VARCHAR(120)"),
    ("system_logs", "country", "VARCHAR(8)"),
    ("system_logs", "city", "VARCHAR(128)"),
    ("system_logs", "endpoint", "VARCHAR(255)"),
    ("users", "sector_level", "VARCHAR(16)"),
    ("users", "is_hidden", "BOOLEAN DEFAULT FALSE"),
    ("users", "deleted_at", "TIMESTAMP"),
    ("user_sessions", "refresh_jti", "VARCHAR(64)"),
    ("users", "unit_id", "INTEGER"),
    ("users", "unit_note", "VARCHAR(255)"),
    ("cms_news", "author_user_id", "VARCHAR(64)"),
    ("attendance_events", "has_certificate", "BOOLEAN DEFAULT FALSE"),
    ("attendance_events", "certificate_template", "VARCHAR(500)"),
    ("attendance_events", "certificate_allowed", "BOOLEAN DEFAULT FALSE"),
    ("attendance_records", "cert_code", "VARCHAR(32)"),
    ("attendance_records", "cert_issued_at", "TIMESTAMP"),
    ("attendance_records", "guest_name", "VARCHAR(255)"),
    ("attendance_records", "guest_telegram_id", "BIGINT"),
    ("certificate_requests", "template_id", "INTEGER"),
    ("certificate_templates", "layout", "TEXT"),
    ("certificate_templates", "bot_test_id", "INTEGER"),
    ("cms_members", "phone_public", "BOOLEAN DEFAULT FALSE"),
    # Topshiriq javoblari hisobotdagi kabi 4 mezon bo'yicha baholanadi
    ("task_submissions", "faollik", "INTEGER DEFAULT 0"),
    ("task_submissions", "tashabbus", "INTEGER DEFAULT 0"),
    ("task_submissions", "intizom", "INTEGER DEFAULT 0"),
    ("task_submissions", "tasir", "INTEGER DEFAULT 0"),
    ("user_tasks", "task_type", "VARCHAR(32) DEFAULT 'regular'"),
    ("user_tasks", "quiz_id", "INTEGER"),
    ("user_tasks", "quiz_min_percent", "INTEGER"),
    ("user_tasks", "category", "VARCHAR(32) DEFAULT 'other'"),
    ("rating_history", "period", "VARCHAR(7)"),
    ("top_awards", "template", "TEXT"),
]


def ensure_columns() -> None:
    """Bazada yetishmayotgan ustunlarni qo'shadi (SQLite va PostgreSQL uchun)."""
    if engine.dialect.name != "sqlite":
        if engine.dialect.name.startswith("postgres"):
            with engine.begin() as conn:
                for table, column, ddl in PG_EXTRA_COLUMNS:
                    try:
                        conn.execute(
                            text(f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "{column}" {ddl}')
                        )
                    except Exception as exc:  # pragma: no cover
                        log.warning("Ustun qo'shilmadi: %s.%s (%s)", table, column, exc)
        return

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, columns in EXTRA_COLUMNS.items():
            if table not in existing_tables:
                continue
            present = {c["name"] for c in inspector.get_columns(table)}
            for name, ddl in columns:
                if name not in present:
                    conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {ddl}'))
                    log.info("Ustun qo'shildi: %s.%s", table, name)


def ensure_indexes() -> None:
    statements = [
        "CREATE INDEX IF NOT EXISTS ix_reports_user_month ON reports(user_id, month_year)",
        "CREATE INDEX IF NOT EXISTS ix_user_tasks_assigned ON user_tasks(assigned_to, status)",
        "CREATE INDEX IF NOT EXISTS ix_logs_time ON system_logs(timestamp)",
        "CREATE INDEX IF NOT EXISTS ix_logs_action_ip_time ON system_logs(action, ip_address, timestamp)",
        "CREATE INDEX IF NOT EXISTS ix_reqlogs_status_time ON request_logs(status, timestamp)",
    ]
    with engine.begin() as conn:
        for stmt in statements:
            try:
                conn.execute(text(stmt))
            except Exception as exc:  # pragma: no cover
                log.warning("Indeks yaratilmadi: %s (%s)", stmt, exc)


def _seed_menu(db: Session) -> None:
    if db.query(MenuItem).count():
        return
    tree = [
        (("Front-ofis haqida", "О фронт-офисе", "About the front office"), "/about", [
            (("Maqsad va vazifalar", "Цели и задачи", "Goals and objectives"), "/about/mission"),
            (("Tashkiliy tuzilma", "Организационная структура", "Structure"), "/about/structure"),
            (("Rahbariyat", "Руководство", "Leadership"), "/about/leadership"),
            (("Respublika tarkibi", "Республиканский состав", "Republic team"), "/about/republic"),
            (("Hududiy koordinatorlar", "Региональные координаторы", "Regional coordinators"), "/members"),
            (("Normativ hujjatlar", "Нормативные документы", "Legal documents"), "/documents"),
        ]),
        (("Faoliyat", "Деятельность", "Activity"), "/activity", [
            (("Yo'nalishlar", "Направления", "Directions"), "/activity/directions"),
            (("Loyihalar", "Проекты", "Projects"), "/activity/projects"),
            (("Hisobotlar", "Отчёты", "Reports"), "/activity/reports"),
            (("Tadbirlar", "Мероприятия", "Events"), "/events"),
        ]),
        (("Front-ofislar", "Фронт-офисы", "Front offices"), "/offices", [
            (("Hududlar bo'yicha", "По регионам", "By region"), "/offices"),
            (("Interaktiv xarita", "Интерактивная карта", "Interactive map"), "/map"),
        ]),
        (("Matbuot xizmati", "Пресс-служба", "Press service"), "/news", [
            (("Yangiliklar", "Новости", "News"), "/news"),
            (("E'lonlar", "Объявления", "Announcements"), "/announcements"),
            (("Foto galereya", "Фотогалерея", "Photo gallery"), "/gallery"),
            (("Video", "Видео", "Video"), "/video"),
            (("A'zolar maqolalari", "Статьи членов", "Member articles"), "/articles"),
            (("Tadbirlar", "Мероприятия", "Events"), "/events"),
            (("Tarqatma materiallar", "Раздаточные материалы", "Handout materials"), "/materials"),
        ]),
        (("Hujjat tekshirish", "Проверка документа", "Verify document"), "/verify", []),
        (("Aloqa", "Связь", "Contact"), "/contact", [
            (("Virtual qabulxona", "Виртуальная приёмная", "Virtual reception"), "/reception"),
            (("Bog'lanish", "Контакты", "Contacts"), "/contact"),
            (("Ko'p so'raladigan savollar", "Часто задаваемые вопросы", "FAQ"), "/faq"),
        ]),
    ]
    for order, ((uz, ru, en), url, children) in enumerate(tree):
        parent = MenuItem(title_uz=uz, title_ru=ru, title_en=en, url=url, sort_order=order)
        db.add(parent)
        db.flush()
        for child_order, ((cuz, cru, cen), curl) in enumerate(children):
            db.add(MenuItem(parent_id=parent.id, title_uz=cuz, title_ru=cru, title_en=cen,
                            url=curl, sort_order=child_order))
    db.commit()


#: Eski bazadagi menyu yozuvlarini yangi atamalarga keltirish
MENU_RENAMES: dict[str, tuple[str, str, str]] = {
    "/rating": ("Koordinatorlar reytingi", "Рейтинг координаторов", "Coordinator rating"),
    "/offices": ("Hududlar bo'yicha", "По регионам", "By region"),
}

#: Menyuda bo'lishi shart bo'lgan bo'limlar: {ota url: [(url, uz, ru, en)]}
MENU_REQUIRED_CHILDREN: dict[str, list[tuple[str, str, str, str]]] = {
    "/about": [
        (
            "/about/republic",
            "Respublika tarkibi",
            "Республиканский состав",
            "Republic team",
        ),
    ],
    "/offices": [
        ("/map", "Interaktiv xarita", "Интерактивная карта", "Interactive map"),
        ("/rating", "Koordinatorlar reytingi", "Рейтинг координаторов", "Coordinator rating"),
    ],
    "/news": [
        ("/articles", "A'zolar maqolalari", "Статьи членов", "Member articles"),
        ("/events", "Tadbirlar", "Мероприятия", "Events"),
        ("/materials", "Tarqatma materiallar", "Раздаточные материалы", "Handout materials"),
    ],
}

#: Boshqa bo'limga ko'chirilgan sahifalar:
#: {url: (yangi ota url, qaysi bo'limdan keyin turadi, uz, ru, en)}
MENU_MOVES: dict[str, tuple[str, str, str, str, str]] = {
    # «A'zolar» → «Front-ofis haqida» ichida, «Respublika tarkibi»dan keyin
    "/members": (
        "/about",
        "/about/republic",
        "Hududiy koordinatorlar",
        "Региональные координаторы",
        "Regional coordinators",
    ),
}


def _apply_menu_moves(db: Session) -> bool:
    """Ko'chirilgan bo'limlarni yangi joyiga o'tkazadi (takroriy chaqiruv xavfsiz)."""
    changed = False
    for url, (parent_url, after_url, uz, ru, en) in MENU_MOVES.items():
        parent = (
            db.query(MenuItem)
            .filter(MenuItem.url == parent_url, MenuItem.parent_id.is_(None))
            .first()
        )
        if not parent:
            continue
        rows = (
            db.query(MenuItem)
            .filter(MenuItem.url == url, MenuItem.parent_id.isnot(None))
            .order_by(MenuItem.id)
            .all()
        )
        # Yangi joyda turgani afzal, qolgan nusxalar o'chiriladi
        rows.sort(key=lambda row: row.parent_id != parent.id)
        item = rows[0] if rows else None
        for extra in rows[1:]:
            db.delete(extra)
            changed = True
        if item is None:
            item = MenuItem(url=url, parent_id=parent.id, sort_order=0, is_active=True)
            db.add(item)
            changed = True
        if item.parent_id != parent.id:
            item.parent_id = parent.id
            changed = True
        if (item.title_uz, item.title_ru, item.title_en) != (uz, ru, en):
            item.title_uz, item.title_ru, item.title_en = uz, ru, en
            changed = True
        item.is_active = True
        db.flush()

        # Tartib: «after_url» dan keyin
        siblings = (
            db.query(MenuItem)
            .filter(MenuItem.parent_id == parent.id, MenuItem.id != item.id)
            .order_by(MenuItem.sort_order, MenuItem.id)
            .all()
        )
        position = next(
            (index + 1 for index, row in enumerate(siblings) if row.url == after_url),
            len(siblings),
        )
        ordered = siblings[:position] + [item] + siblings[position:]
        for index, row in enumerate(ordered):
            if row.sort_order != index:
                row.sort_order = index
                changed = True
    return changed


#: Menyuning yuqori qatorida bo'lishi shart bo'lgan bo'limlar:
#: {url: (uz, ru, en, qaysi bo'limdan oldin turadi)}
MENU_REQUIRED_TOP: dict[str, tuple[str, str, str, str]] = {
    "/verify": ("Hujjat tekshirish", "Проверка документа", "Verify document", "/contact"),
    # Yo'nalishlar bo'yicha testlar va sertifikat — «Hujjat tekshirish» yonida
    "/tests": ("Testlar", "Тесты", "Tests", "/contact"),
}


def _ensure_top_items(db: Session) -> None:
    """«Hujjat tekshirish» kabi bo'limlarni yuqori qatorga chiqaradi."""
    for url, (uz, ru, en, before) in MENU_REQUIRED_TOP.items():
        # Ilgari boshqa bo'lim ichida bo'lsa — o'sha nusxani olib tashlaymiz
        nested = (
            db.query(MenuItem)
            .filter(MenuItem.url == url, MenuItem.parent_id.isnot(None))
            .all()
        )
        for row in nested:
            db.delete(row)

        anchor = (
            db.query(MenuItem)
            .filter(MenuItem.url == before, MenuItem.parent_id.is_(None))
            .first()
        )
        order = (anchor.sort_order if anchor else 90)

        top = (
            db.query(MenuItem)
            .filter(MenuItem.url == url, MenuItem.parent_id.is_(None))
            .first()
        )
        if not top:
            top = MenuItem(url=url, title_uz=uz, title_ru=ru, title_en=en, sort_order=order)
            db.add(top)
        top.title_uz, top.title_ru, top.title_en = uz, ru, en
        top.parent_id = None
        top.is_active = True
        db.flush()   # id paydo bo'lsin — o'zini pastga surib yubormaslik uchun

        # «Aloqa» va undan keyingilarni bir qadam pastga suramiz —
        # yangi bo'lim aynan o'sha joyga (anchor oldiga) tushadi
        if anchor:
            for row in (
                db.query(MenuItem)
                .filter(MenuItem.parent_id.is_(None), MenuItem.sort_order >= order)
                .all()
            ):
                if row.id != top.id:
                    row.sort_order = (row.sort_order or 0) + 1
        top.sort_order = order
    db.commit()


def _dedupe_menu(db: Session) -> None:
    """Menyuda takrorlangan bo'limlarni o'chiradi.

    Backend bir necha jarayonda ishga tushgani uchun ilgari bir xil bo'lim
    ikki marta qo'shilib qolishi mumkin edi. Bu funksiya har ishga tushishda
    dublikatlarni tozalab turadi: bir xil (ota-bo'lim, havola) juftligidan
    eng eskisi (kichik id) qoldiriladi.
    """
    rows = db.query(MenuItem).order_by(MenuItem.id).all()
    seen: dict[tuple[int | None, str, str], int] = {}
    remap: dict[int, int] = {}
    removed = 0

    for row in rows:
        key = (row.parent_id, (row.url or "").strip(), row.location or "header")
        if key in seen:
            remap[row.id] = seen[key]      # bolalarini asl bo'limga bog'laymiz
            db.delete(row)
            removed += 1
        else:
            seen[key] = row.id

    if remap:
        for child in db.query(MenuItem).filter(MenuItem.parent_id.in_(list(remap))).all():
            child.parent_id = remap[child.parent_id]

    if removed:
        db.commit()
        log.info("Menyudan %s ta takroriy bo'lim o'chirildi", removed)


def _normalize_menu(db: Session) -> None:
    """Menyudagi eski atamalarni yangilaydi va yetishmayotgan bo'limlarni qo'shadi.

    Menyu bir marta seed qilingani uchun keyingi o'zgarishlar shu yerda amalga
    oshiriladi — mavjud bazadagi yozuvlar ham to'g'rilanadi.
    """
    changed = False

    for url, (uz, ru, en) in MENU_RENAMES.items():
        for row in db.query(MenuItem).filter(MenuItem.url == url, MenuItem.parent_id.isnot(None)).all():
            if (row.title_uz, row.title_ru, row.title_en) != (uz, ru, en):
                row.title_uz, row.title_ru, row.title_en = uz, ru, en
                changed = True

    _ensure_top_items(db)

    for parent_url, children in MENU_REQUIRED_CHILDREN.items():
        parent = (
            db.query(MenuItem)
            .filter(MenuItem.url == parent_url, MenuItem.parent_id.is_(None))
            .first()
        )
        if not parent:
            continue
        existing = {
            row.url for row in db.query(MenuItem).filter(MenuItem.parent_id == parent.id).all()
        }
        order = (
            db.query(func.coalesce(func.max(MenuItem.sort_order), 0))
            .filter(MenuItem.parent_id == parent.id)
            .scalar()
            or 0
        )
        for url, uz, ru, en in children:
            if url in existing:
                continue
            order += 1
            db.add(
                MenuItem(
                    parent_id=parent.id, title_uz=uz, title_ru=ru, title_en=en,
                    url=url, sort_order=order, is_active=True,
                )
            )
            changed = True

    # Ko'chirishlar oxirida: «qaysi bo'limdan keyin» turishi uchun u bo'lim
    # avval qo'shilgan bo'lishi kerak
    db.flush()
    if _apply_menu_moves(db):
        changed = True

    if changed:
        db.commit()
        log.info("Menyu yangi atamalarga keltirildi")


def _seed_certificate_templates(db: Session) -> None:
    """Telegram botda ishlatilgan sertifikat shablonlarini kutubxonaga qo'shadi.

    Fayllar `static/certificates/` papkasida turadi — shu sababli botda
    berilgan sertifikatlar bilan bir xil ko'rinishda chiziladi.
    """
    from app.core.config import settings

    presets = [
        ("bot_sertifikat.png", "Test sertifikati (botdagi shablon)", "test"),
        ("bot_volontyor.png", "Volontyorlik sertifikati (botdagi shablon)", "volunteer"),
    ]
    added = 0
    for filename, name, kind in presets:
        path = settings.STATIC_DIR / "certificates" / filename
        if not path.exists():
            continue
        if db.query(CertificateTemplate).filter(CertificateTemplate.file_path == str(path)).first():
            continue
        db.add(
            CertificateTemplate(
                name=name,
                file_path=str(path),
                kind=kind,
                source="bot",
                description="Telegram botdan olingan shablon",
                created_by="system",
                is_active=True,
            )
        )
        added += 1
    if added:
        db.commit()
        log.info("Sertifikat shablonlari qo'shildi: %s ta", added)


def _seed_slides(db: Session) -> None:
    """Slayderni to'ldiradi va hech qachon bo'sh qolmasligini ta'minlaydi.

    Ilgari bu funksiya jadvalda bitta yozuv bo'lsa ham to'xtardi — slaydlar
    o'chirilgan yoki nofaol bo'lsa bosh sahifada ko'k bo'sh maydon qolardi.
    Endi **faol** slayd yo'qligi tekshiriladi va rasmi yo'qolgan slaydlar
    loyiha bilan kelgan rasmga qaytariladi.
    """
    _repair_slide_images(db)
    if db.query(Slide).filter(Slide.is_active.is_(True)).count():
        return
    slides = [
        dict(
            title_uz="Yoshlar uchun yagona darcha — Front-ofis",
            title_ru="Единое окно для молодёжи — Фронт-офис",
            title_en="A single window for youth — Front Office",
            subtitle_uz="Murojaat, yordam va imkoniyatlar bir joyda. Respublikaning barcha hududlarida faoliyat yuritamiz.",
            subtitle_ru="Обращения, помощь и возможности в одном месте. Мы работаем во всех регионах республики.",
            subtitle_en="Applications, support and opportunities in one place. We operate in every region.",
            image="/static/images/slider/slide1.jpeg",
            link="/about",
            button_text_uz="Batafsil", button_text_ru="Подробнее", button_text_en="Learn more",
            sort_order=0,
        ),
        dict(
            title_uz="Murojaatingizni onlayn yuboring",
            title_ru="Отправьте обращение онлайн",
            title_en="Submit your application online",
            subtitle_uz="Virtual qabulxona orqali murojaat qoldiring va uning holatini kuzatib boring.",
            subtitle_ru="Оставьте обращение через виртуальную приёмную и отслеживайте его статус.",
            subtitle_en="Leave a request via the virtual reception and track its status.",
            image="/static/images/slider/slide2.jpeg",
            link="/reception",
            button_text_uz="Murojaat qoldirish", button_text_ru="Оставить обращение", button_text_en="Submit request",
            sort_order=1,
        ),
        dict(
            title_uz="Xodimlar faoliyati — shaffof reyting tizimi",
            title_ru="Деятельность сотрудников — прозрачная система рейтинга",
            title_en="Staff performance — a transparent rating system",
            subtitle_uz="Har oylik hisobotlar, topshiriqlar va baholash tizimi orqali samaradorlik nazorati.",
            subtitle_ru="Контроль эффективности через ежемесячные отчёты, задачи и систему оценки.",
            subtitle_en="Performance control through monthly reports, tasks and evaluation.",
            image="/static/images/slider/slide3.jpeg",
            link="/rating",
            button_text_uz="Reytingni ko'rish", button_text_ru="Смотреть рейтинг", button_text_en="View rating",
            sort_order=2,
        ),
    ]
    # Nofaol qilib qo'yilgan eski slaydlar bo'lsa — ularni qaytaramiz
    existing = {row.image: row for row in db.query(Slide).all()}
    created = 0
    for item in slides:
        row = existing.get(item["image"])
        if row:
            row.is_active = True
        else:
            db.add(Slide(**item))
            created += 1
    db.commit()
    log.info("Slayder tiklandi: %s ta yangi slayd", created)


def _repair_slide_images(db: Session) -> None:
    """Rasmi yo'qolgan slaydni loyiha bilan kelgan rasmga almashtiradi.

    Yuklangan fayllar `static/uploads` papkasida saqlanadi. Server ko'chirilsa
    yoki fayl o'chib ketsa, slayd rasmi 404 beradi va foydalanuvchi bo'sh
    maydon ko'radi. Shu sababli har ishga tushishda tekshiramiz.
    """
    fallbacks = sorted((settings.STATIC_DIR / "images" / "slider").glob("slide*.*"))
    if not fallbacks:
        return

    for index, row in enumerate(db.query(Slide).order_by(Slide.sort_order, Slide.id).all()):
        path = (row.image or "").strip()
        if not path or path.startswith("http"):
            continue
        # «/static/uploads/x.jpg» → STATIC_DIR/uploads/x.jpg
        relative = path.lstrip("/")
        if relative.startswith("static/"):
            relative = relative[len("static/"):]
        if (settings.STATIC_DIR / relative).exists():
            continue

        replacement = fallbacks[index % len(fallbacks)]
        row.image = f"/static/images/slider/{replacement.name}"
        log.warning("Slayd rasmi topilmadi (%s) — %s ga almashtirildi", path, row.image)
    db.commit()


#: Bosh sahifadagi raqamlar — «Koordinatorlar tizimi» tuzilmasi bo'yicha
#: (14 hudud, 205 OTM, 208 tuman, 4 280 koordinator, 28 000+ a'zo, 32 280+ tarmoq).
#: Qiymatlar qo'lda belgilanadi va admin paneldan o'zgartiriladi.
SITE_STATS = [
    dict(key="regions", label_uz="Hudud (viloyat tarkibi)", label_ru="Регионов (областной состав)",
         label_en="Regions", value="14", suffix=None, icon="building", sort_order=0),
    dict(key="otm", label_uz="OTM — Sektor A", label_ru="Вузов — сектор A",
         label_en="Universities — Sector A", value="205", suffix=None, icon="graduation", sort_order=1),
    dict(key="districts", label_uz="Tuman (shahar) — Sektor B", label_ru="Районов (городов) — сектор B",
         label_en="Districts (cities) — Sector B", value="208", suffix=None, icon="map", sort_order=2),
    dict(key="employees", label_uz="Koordinatorlar", label_ru="Координаторов",
         label_en="Coordinators", value="4280", suffix=None, icon="users", sort_order=3),
    dict(key="volunteers", label_uz="A'zo va volontyorlar", label_ru="Членов и волонтёров",
         label_en="Members and volunteers", value="28000", suffix="+", icon="heart", sort_order=4),
    dict(key="network", label_uz="Umumiy tarmoq", label_ru="Общая сеть",
         label_en="Total network", value="32280", suffix="+", icon="network", sort_order=5),
]
STATS_KEY = "site_stats_v2"


def _seed_stats(db: Session) -> None:
    if db.query(SiteStat).count():
        return
    db.add_all(SiteStat(**item, auto_source=None, is_active=True) for item in SITE_STATS)
    db.commit()


def _sync_stats(db: Session) -> None:
    """Bir martalik: raqamlar blokini yangi tuzilma ko'rsatkichlariga o'tkazadi.

    Eski ko'rsatkichlar (hisobotlar, topshiriqlar, front-ofislar) o'chirilmaydi —
    faqat yashiriladi. Keyin admin paneldan qilingan o'zgarishlar saqlanib qoladi.
    """
    if db.query(SiteSetting).filter(SiteSetting.key == STATS_KEY).first():
        return
    wanted = {item["key"]: item for item in SITE_STATS}
    for row in db.query(SiteStat).all():
        if row.key not in wanted:
            row.is_active = False
    for key, item in wanted.items():
        row = db.query(SiteStat).filter(SiteStat.key == key).first() or SiteStat(key=key)
        for field, value in item.items():
            setattr(row, field, value)
        row.auto_source = None
        row.is_active = True
        db.add(row)
    db.add(SiteSetting(key=STATS_KEY, value="1", group="system"))
    db.commit()


def _seed_settings(db: Session) -> None:
    defaults = {
        "site_name_uz": "Yoshlar Front-Ofislari",
        "site_name_ru": "Молодёжные фронт-офисы",
        "site_name_en": "Youth Front Offices",
        "site_tagline_uz": "Yoshlar bilan ishlash bo'yicha yagona axborot tizimi",
        "site_tagline_ru": "Единая информационная система по работе с молодёжью",
        "site_tagline_en": "Unified information system for youth affairs",
        "address_uz": "Toshkent sh., Islom Karimov ko'chasi, 1-uy",
        "address_ru": "г. Ташкент, ул. Ислама Каримова, 1",
        "address_en": "1 Islam Karimov str., Tashkent",
        "phone": "+998 71 000 00 00",
        "hotline": "1174",
        "email": "info@frontofis.uz",
        "work_hours_uz": "Dushanba–Juma, 09:00–18:00",
        "work_hours_ru": "Понедельник–Пятница, 09:00–18:00",
        "work_hours_en": "Monday–Friday, 09:00–18:00",
        "telegram": "https://t.me/",
        "facebook": "https://facebook.com/",
        "instagram": "https://instagram.com/",
        "youtube": "https://youtube.com/",
        # Sayt yaratuvchisi — footerdagi havola (bosh koordinator tahrirlaydi)
        "developer_name": "BaxaTech",
        "developer_url": "",
    }
    existing = {s.key for s in db.query(SiteSetting).all()}
    for key, value in defaults.items():
        if key not in existing:
            db.add(SiteSetting(key=key, value=value, group="general"))
    db.commit()


def _seed_news(db: Session) -> None:
    if db.query(News).count():
        return
    samples = [
        ("yoshlar-front-ofisi-faoliyati-yangi-bosqichda",
         "Yoshlar front-ofislari faoliyati yangi bosqichga o'tdi",
         "Деятельность молодёжных фронт-офисов вышла на новый этап",
         "Youth front offices enter a new stage"),
        ("hududlarda-ochiq-muloqot-kunlari",
         "Hududlarda «Ochiq muloqot» kunlari o'tkazildi",
         "В регионах прошли дни «Открытого диалога»",
         "“Open dialogue” days held across the regions"),
        ("yoshlar-tadbirkorligi-uchun-yangi-imkoniyatlar",
         "Yoshlar tadbirkorligi uchun yangi imkoniyatlar yaratildi",
         "Созданы новые возможности для молодёжного предпринимательства",
         "New opportunities created for youth entrepreneurship"),
        ("front-ofis-xodimlari-uchun-malaka-oshirish",
         "Front-ofis xodimlari uchun malaka oshirish kurslari boshlandi",
         "Начались курсы повышения квалификации для сотрудников фронт-офисов",
         "Professional development courses launched for front office staff"),
        ("onlayn-murojaatlar-soni-ortdi",
         "Onlayn murojaatlar soni 2 baravar ortdi",
         "Количество онлайн-обращений выросло вдвое",
         "The number of online applications has doubled"),
        ("kuz-mavsumida-yoshlar-forumi",
         "Kuzgi mavsumda respublika yoshlar forumi o'tkaziladi",
         "Осенью пройдёт республиканский молодёжный форум",
         "A national youth forum will be held this autumn"),
    ]
    now = datetime.utcnow()
    for i, (slug, uz, ru, en) in enumerate(samples):
        db.add(News(
            slug=slug, category="news" if i % 2 == 0 else "events",
            title_uz=uz, title_ru=ru, title_en=en,
            excerpt_uz="Namunaviy yangilik matni. Ushbu kontentni admin paneldan tahrirlash mumkin.",
            excerpt_ru="Пример текста новости. Этот контент можно редактировать в панели администратора.",
            excerpt_en="Sample news text. This content can be edited from the admin panel.",
            body_uz="<p>Namunaviy yangilik matni. Ushbu kontentni admin paneldan tahrirlash mumkin.</p>",
            body_ru="<p>Пример текста новости.</p>",
            body_en="<p>Sample news text.</p>",
            is_featured=i < 3,
            published_at=now - timedelta(days=i * 2),
        ))
    db.commit()


def _seed_offices(db: Session) -> None:
    if db.query(FrontOffice).count():
        return
    for region in REGIONS:
        db.add(FrontOffice(
            name_uz=f"{region['uz']} yoshlar front-ofisi",
            name_ru=f"Молодёжный фронт-офис — {region['ru']}",
            name_en=f"Youth front office — {region['en']}",
            region_code=region["code"],
        ))
    db.commit()


PAGE_SEEDS: list[tuple[str, str, str, str, str]] = [
    ("about/mission", "Maqsad va vazifalar", "Цели и задачи", "Goals and objectives",
     "<p>Yoshlar front-ofislari yoshlarning huquq va manfaatlarini himoya qilish, ularga davlat "
     "xizmatlarini yagona darcha orqali yetkazish maqsadida tashkil etilgan.</p>"
     "<h2>Asosiy vazifalar</h2><ul>"
     "<li>Yoshlar murojaatlarini qabul qilish va hal etish</li>"
     "<li>Bandlik, ta'lim va tadbirkorlik bo'yicha ko'maklashish</li>"
     "<li>Ijtimoiy himoyaga muhtoj yoshlarni qo'llab-quvvatlash</li>"
     "<li>Hududlardagi yoshlar bilan muntazam muloqot</li></ul>"),
    ("about/structure", "Tashkiliy tuzilma", "Организационная структура", "Organisational structure",
     "<p>Tizim respublika markazi va 14 ta hududiy front-ofisdan iborat. Har bir hududda "
     "koordinator, mutaxassislar va SMM guruhi faoliyat yuritadi.</p>"),
    ("about/leadership", "Rahbariyat", "Руководство", "Leadership",
     "<p>Rahbariyat tarkibi va qabul kunlari quyida keltirilgan.</p>"),
    ("activity/directions", "Faoliyat yo'nalishlari", "Направления деятельности", "Areas of activity",
     "<h2>Yo'nalishlar</h2><ul>"
     "<li>Ta'lim va kasb-hunarga yo'naltirish</li>"
     "<li>Bandlik va tadbirkorlik</li>"
     "<li>Ma'naviy-ma'rifiy ishlar</li>"
     "<li>Sog'lom turmush tarzi va sport</li>"
     "<li>Ijtimoiy himoya va huquqiy yordam</li></ul>"),
    ("activity/projects", "Loyihalar", "Проекты", "Projects",
     "<p>Yoshlar uchun amalga oshirilayotgan loyihalar ro'yxati.</p>"),
    ("activity/reports", "Hisobotlar", "Отчёты", "Reports",
     "<p>Front-ofislar faoliyati bo'yicha davriy hisobotlar shu bo'limda e'lon qilinadi.</p>"),
    ("contact", "Bog'lanish", "Контакты", "Contacts",
     "<p>Murojaatlaringizni virtual qabulxona orqali yoki quyidagi manzil bo'yicha yuborishingiz mumkin.</p>"),
]


def _seed_pages(db: Session) -> None:
    existing = {row.slug for row in db.query(Page).all()}
    for slug, uz, ru, en, body in PAGE_SEEDS:
        if slug in existing:
            continue
        db.add(Page(slug=slug, title_uz=uz, title_ru=ru, title_en=en, body_uz=body, is_published=True))
    db.commit()


QUIZ_CLEANUP_KEY = "quiz_stale_attempts_cleanup_v1"


def _cleanup_stale_quiz_attempts(db: Session) -> None:
    """Bir marta: sahifa qayta ochilganda o'zi 0% bilan yakunlangan urinishlarni o'chirish.

    Avval test sahifasi ochilishi bilan urinish yaratilardi; odam keyin qaytsa,
    vaqt tugagan deb javobsiz yuborilardi. Bunday urinish — javobsiz, 0 ball,
    vaqt chegarasidan ancha keyin yakunlangan. Haqiqiy natijalarga tegilmaydi.
    """
    import json as _json

    from app.models import Quiz, QuizAttempt, SiteSetting

    if db.query(SiteSetting).filter(SiteSetting.key == QUIZ_CLEANUP_KEY).first():
        return
    limits = {q.id: (q.time_limit or 30) for q in db.query(Quiz).all()}
    removed = 0
    now = datetime.utcnow()
    for attempt in db.query(QuizAttempt).filter(QuizAttempt.cert_code.is_(None)).all():
        limit = limits.get(attempt.quiz_id, 30) * 60 + 120
        if attempt.started_at is None:
            continue
        try:
            answers = _json.loads(attempt.answers or "{}")
        except ValueError:
            answers = {"?": "?"}
        empty = not any(str(v).strip() for v in (answers or {}).values())
        if attempt.finished_at is None:
            stale = (now - attempt.started_at).total_seconds() > limit
        else:
            stale = (attempt.score or 0) == 0 and empty and (attempt.finished_at - attempt.started_at).total_seconds() > limit
        if stale:
            db.delete(attempt)
            removed += 1
    db.add(SiteSetting(key=QUIZ_CLEANUP_KEY, value=str(removed), group="system"))
    db.commit()
    if removed:
        log.info("Avtomatik 0%% bilan yopilgan test urinishlari o'chirildi: %s ta", removed)


STRUCTURE_I18N_KEY = "page_structure_i18n_v2"


def _seed_structure_page(db: Session) -> None:
    """«Tashkiliy tuzilma» sahifasini uch tilda to'ldirish (bir marta).

    Matnlar `app/data/structure/{uz,ru,en}.html` da. Tarjima maydoni bo'sh,
    o'zbekcha nusxa bilan bir xil, shu tilga mos kelmasa yoki o'zbekchada
    yangi sxema turib tarjimada eski matn qolgan bo'lsa — yoziladi.
    """
    import re

    from app.models import SiteSetting

    if db.query(SiteSetting).filter(SiteSetting.key == STRUCTURE_I18N_KEY).first():
        return
    page = db.query(Page).filter(Page.slug == "about/structure").first()
    folder = Path(__file__).resolve().parents[1] / "data" / "structure"
    if page is None or not folder.exists():
        return
    texts = {lang: (folder / f"{lang}.html").read_text(encoding="utf-8") for lang in ("uz", "ru", "en")}
    original_uz = (page.body_uz or "").strip()

    def plain(html: str) -> str:
        html = re.sub(r"<style.*?</style>", " ", html or "", flags=re.S)
        return re.sub(r"<[^>]+>", " ", html)

    if not original_uz or original_uz.startswith("<p>Tizim respublika markazi"):
        page.body_uz = texts["uz"]
    # O'zbekchada yangi sxema (fo-doc) turibdi, tarjimada esa yo'q — eski matn, almashtiriladi
    uz_chart = "fo-doc" in (page.body_uz or "")
    ru = (page.body_ru or "").strip()
    if not ru or ru == original_uz or not re.search(r"[А-Яа-яЁё]", plain(ru)) or (uz_chart and "fo-doc" not in ru):
        page.body_ru = texts["ru"]
    en = (page.body_en or "").strip()
    if uz_chart and "fo-doc" not in en:
        en = ""
    uzbek_words = re.compile(r"\b(va|uchun|bo['ʻ‘’]yicha|loyiha\w*|tuzilma\w*|yoshlar)\b", re.I)
    if not en or en == original_uz or len(uzbek_words.findall(plain(en))) >= 3:
        page.body_en = texts["en"]
    db.add(SiteSetting(key=STRUCTURE_I18N_KEY, value="1", group="cms"))
    db.commit()


def _seed_content(db: Session) -> None:
    """Hujjatlar, FAQ, a'zolar, tadbirlar va foydali havolalar uchun boshlang'ich ma'lumot."""
    if not db.query(Document).count():
        db.add_all([
            Document(doc_type="qonun", number="O'RQ-406", adopted_date="2016-09-14",
                     title_uz="«Yoshlarga oid davlat siyosati to'g'risida»gi Qonun",
                     title_ru="Закон «О государственной молодёжной политике»",
                     title_en="Law on State Youth Policy", sort_order=0),
            Document(doc_type="farmon", number="PF-5106", adopted_date="2017-07-05",
                     title_uz="Yoshlarga oid davlat siyosati samaradorligini oshirish chora-tadbirlari",
                     title_ru="О мерах по повышению эффективности государственной молодёжной политики",
                     title_en="Measures to improve the effectiveness of state youth policy", sort_order=1),
            Document(doc_type="qaror", number="PQ-4098", adopted_date="2019-01-18",
                     title_uz="Yoshlar bilan ishlash tizimini takomillashtirish to'g'risida",
                     title_ru="О совершенствовании системы работы с молодёжью",
                     title_en="On improving the youth engagement system", sort_order=2),
        ])
        db.commit()

    if not db.query(Faq).count():
        faqs = [
            ("Front-ofisga qanday murojaat qilsam bo'ladi?",
             "Как обратиться во фронт-офис?",
             "How can I contact the front office?",
             "Murojaatingizni sayt orqali «Virtual qabulxona» bo'limida qoldirishingiz yoki hududingizdagi "
             "front-ofisga bevosita borishingiz mumkin. Har bir murojaatga raqam beriladi."),
            ("Murojaat qancha muddatda ko'rib chiqiladi?",
             "В какой срок рассматривается обращение?",
             "How long does it take to review an application?",
             "Murojaatlar qonun hujjatlariga muvofiq 15 kun ichida ko'rib chiqiladi. Qo'shimcha o'rganish "
             "talab qilinsa, muddat uzaytirilib, bu haqda sizga xabar beriladi."),
            ("Front-ofis qanday yordam ko'rsatadi?",
             "Какую помощь оказывает фронт-офис?",
             "What kind of support does the front office provide?",
             "Bandlik, ta'lim, tadbirkorlik, huquqiy yordam va ijtimoiy qo'llab-quvvatlash yo'nalishlarida "
             "amaliy ko'mak beriladi."),
            ("Xodimlar reytingi qanday hisoblanadi?",
             "Как рассчитывается рейтинг сотрудников?",
             "How is the staff rating calculated?",
             "Reyting oylik hisobotlar va topshiriqlar bo'yicha administrator qo'ygan baholar asosida "
             "shakllanadi. Reyting qanchalik yuqori bo'lsa, keyingi ballarni to'plash shunchalik qiyin."),
        ]
        for index, (q_uz, q_ru, q_en, a_uz) in enumerate(faqs):
            db.add(Faq(question_uz=q_uz, question_ru=q_ru, question_en=q_en, answer_uz=a_uz, sort_order=index))
        db.commit()

    if not db.query(UsefulLink).count():
        links = [
            ("Ustoz AI", "https://ustoz.ai"),
            ("Ibrat FARZANDLARI", "https://ibrat.uz"),
            ("Yoshlar ishlari agentligi", "https://yoshlar.gov.uz"),
            ("Yagona interaktiv davlat xizmatlari portali", "https://my.gov.uz"),
            ("Ochiq ma'lumotlar portali", "https://data.gov.uz"),
            ("Prezident veb-sayti", "https://president.uz"),
            ("Oliy Majlis Qonunchilik palatasi", "https://parliament.gov.uz"),
        ]
        for index, (title, url) in enumerate(links):
            db.add(UsefulLink(title=title, url=url, sort_order=index, is_active=True))
        db.commit()

    if not db.query(Event).count():
        now = datetime.utcnow()
        samples = [
            ("Respublika yoshlar forumi", "Республиканский молодёжный форум", "National youth forum", 7),
            ("«Ochiq muloqot» kuni", "День «Открытого диалога»", "“Open dialogue” day", 3),
            ("Yoshlar tadbirkorligi bo'yicha seminar", "Семинар по молодёжному предпринимательству",
             "Youth entrepreneurship seminar", -5),
            ("Front-ofis xodimlari uchun trening", "Тренинг для сотрудников фронт-офисов",
             "Training for front office staff", 14),
        ]
        for uz, ru, en, offset in samples:
            db.add(Event(
                title_uz=uz, title_ru=ru, title_en=en,
                description_uz="Tadbir tafsilotlari admin panel orqali tahrirlanadi.",
                location_uz="Toshkent shahri", starts_at=now + timedelta(days=offset),
                event_type="event", is_published=True,
            ))
        db.commit()

    if not db.query(Member).count():
        leadership = [
            ("Rahbariyat a'zosi 1", "Yoshlar front-ofislari boshqarmasi boshlig'i", "leadership", "01"),
            ("Rahbariyat a'zosi 2", "Boshliq o'rinbosari", "leadership", "01"),
            ("Rahbariyat a'zosi 3", "Matbuot kotibi", "leadership", "01"),
        ]
        for index, (name, position, group, region) in enumerate(leadership):
            db.add(Member(full_name=name, position_uz=position, group_type=group,
                          region_code=region, sort_order=index, is_active=True))
        for region in REGIONS:
            db.add(Member(
                full_name=f"{region['uz']} koordinatori",
                position_uz=f"{region['uz']} yoshlar front-ofisi koordinatori",
                position_ru=f"Координатор молодёжного фронт-офиса — {region['ru']}",
                group_type="member", region_code=region["code"], is_active=True,
            ))
        db.commit()


def _seed_media_and_articles(db: Session) -> None:
    """Mediateka va a'zolar maqolalari uchun namunaviy yozuvlar."""
    if not db.query(MediaItem).count():
        db.add_all([
            MediaItem(kind="photo", title_uz="Hududlarda «Ochiq muloqot» kunlari",
                      title_ru="Дни «Открытого диалога» в регионах",
                      title_en="“Open dialogue” days in the regions", images="[]", is_published=True),
            MediaItem(kind="photo", title_uz="Yoshlar forumidan lavhalar",
                      title_ru="Кадры с молодёжного форума", title_en="Moments from the youth forum",
                      images="[]", is_published=True),
            MediaItem(kind="video", title_uz="Front-ofis faoliyati haqida videoreportaj",
                      title_ru="Видеорепортаж о работе фронт-офиса",
                      title_en="Video report on the front office", is_published=True),
        ])
        db.commit()

    if not db.query(News).filter(News.category == "article").count():
        authors = db.query(Member).filter(Member.group_type == "leadership").limit(3).all()
        samples = [
            ("yoshlar-siyosati-yangi-bosqichda", "Yoshlar siyosati yangi bosqichda",
             "Молодёжная политика на новом этапе", "Youth policy at a new stage"),
            ("front-ofis-yoshlar-uchun-yagona-darcha", "Front-ofis — yoshlar uchun yagona darcha",
             "Фронт-офис — единое окно для молодёжи", "The front office as a single window for youth"),
            ("hududlarda-yoshlar-bilan-ishlash-samaradorligi",
             "Hududlarda yoshlar bilan ishlash samaradorligi",
             "Эффективность работы с молодёжью в регионах",
             "Effectiveness of youth engagement in the regions"),
        ]
        now = datetime.utcnow()
        for index, (slug, uz, ru, en) in enumerate(samples):
            db.add(News(
                slug=slug, category="article", title_uz=uz, title_ru=ru, title_en=en,
                excerpt_uz="Maqola matni admin panel orqali tahrirlanadi.",
                body_uz="<p>Maqola matni admin panel orqali tahrirlanadi.</p>",
                author_member_id=authors[index % len(authors)].id if authors else None,
                published_at=now - timedelta(days=index * 5),
                is_published=True,
            ))
        db.commit()


def _seed_promo(db: Session) -> None:
    """Birinchi tashrifda chiqadigan namunaviy e'lon."""
    if db.query(Promo).count():
        return
    db.add(Promo(
        title_uz="Yangiliklarni o'tkazib yubormang",
        title_ru="Не пропускайте новости",
        title_en="Don't miss our news",
        body_uz="Telegram kanalimizga obuna bo'ling — barcha yangiliklar, e'lonlar va tadbirlar birinchi bo'lib shu yerda.",
        body_ru="Подпишитесь на наш Telegram-канал — все новости, объявления и мероприятия появляются здесь первыми.",
        body_en="Subscribe to our Telegram channel — all news, announcements and events appear there first.",
        button_text_uz="Obuna bo'lish",
        button_text_ru="Подписаться",
        button_text_en="Subscribe",
        button_url="https://t.me/",
        frequency_days=7,
        delay_seconds=2,
        is_active=True,
    ))
    db.commit()


def _ensure_superadmin(db: Session) -> None:
    if db.query(User).filter(User.role == Role.SUPERADMIN).count():
        return
    db.add(User(
        user_id="superadmin",
        password=hash_password("Admin!2026"),
        full_name="Super Admin",
        district="Toshkent",
        region_code="01",
        role=Role.SUPERADMIN,
        is_active=True,
        joined_date=datetime.utcnow().strftime("%Y-%m-%d"),
    ))
    db.commit()
    log.warning("Standart superadmin yaratildi: superadmin / Admin!2026 — parolni almashtiring!")


#: Bir vaqtda faqat bitta jarayon bazani tayyorlashi uchun qulf raqami
_INIT_LOCK_ID = 918273645


@contextmanager
def _init_lock():
    """Bazani tayyorlashni bitta jarayon bajarishini ta'minlaydi.

    Backend bir necha worker'da ishga tushadi va ularning hammasi bir vaqtda
    boshlang'ich ma'lumotni yozmoqchi bo'ladi — natijada bo'limlar ikki marta
    qo'shilib qolishi mumkin. PostgreSQL'da maslahat qulfi (advisory lock)
    shu holatning oldini oladi.
    """
    if not engine.dialect.name.startswith("postgres"):
        yield
        return

    conn = engine.connect()
    try:
        conn.execute(text(f"SELECT pg_advisory_lock({_INIT_LOCK_ID})"))
        conn.commit()
        yield
    finally:
        try:
            conn.execute(text(f"SELECT pg_advisory_unlock({_INIT_LOCK_ID})"))
            conn.commit()
        except Exception:  # pragma: no cover
            pass
        conn.close()


def _fix_notification_links(db) -> None:
    """Eski bildirishnomalardagi mavjud bo'lmagan havolalarni to'g'rilaydi.

    Avvalroq topshiriq bajarilgani haqidagi xabar `/admin/tasks/<kod>` ga
    ishora qilardi — bunday sahifa yo'q va «Batafsil» 404 qaytarardi.
    Endi u javoblar ro'yxatini shu topshiriq bo'yicha ochadi.
    """
    from app.models import Notification

    try:
        rows = (
            db.query(Notification)
            .filter(Notification.link.like("/admin/tasks/%"))
            .all()
        )
        for row in rows:
            task_id = row.link.split("/admin/tasks/", 1)[1].split("?")[0].strip("/")
            row.link = f"/admin/tasks?task={task_id}" if task_id else "/admin/tasks"
        if rows:
            db.commit()
            log.info("Bildirishnoma havolalari to'g'rilandi: %s ta", len(rows))
    except Exception as exc:  # pragma: no cover
        db.rollback()
        log.warning("Bildirishnoma havolalari to'g'rilanmadi: %s", exc)


#: Boshlang'ich yo'nalishlar — bosh administrator keyin tahrirlashi mumkin
#: (slug, nomi, tavsifi, rangi, ikonka)
DEFAULT_DIRECTIONS = [
    ("kiberjinoyatchilik", "Kiberjinoyatchilik", "Internetdagi jinoyatlar, ularning oldini olish va himoya choralari", "#4f46e5", "shield"),
    ("firibgarlik", "Firibgarlik", "Moliyaviy va raqamli firibgarlik turlari, ogohlik choralari", "#0891b2", "card"),
    ("ogirlik", "O'g'irlik", "O'g'irlikning oldini olish va fuqarolar xavfsizligi", "#ca8a04", "lock"),
    ("bezorilik", "Bezorilik", "Jamoat joylarida tartib va bezorilikka qarshi kurash", "#db2777", "siren"),
    ("odam-savdosi", "Odam savdosi", "Odam savdosi xavfi, belgilari va yordam olish yo'llari", "#dc2626", "users"),
    ("narkotika", "Narkotika", "Giyohvandlikka qarshi kurash va profilaktika", "#16a34a", "pill"),
]


def _seed_quiz_directions(db) -> None:
    """Yo'nalishlar ro'yxatini birinchi ishga tushirishda to'ldiradi."""
    from app.models import QuizDirection

    try:
        for index, (slug, title, description, color, icon) in enumerate(DEFAULT_DIRECTIONS, start=1):
            row = db.query(QuizDirection).filter(QuizDirection.slug == slug).first()
            if row:
                # Eski yozuvlarga ikonka qo'shamiz (kartalar chiroyli chiqishi uchun)
                if not row.icon:
                    row.icon = icon
                continue
            db.add(
                QuizDirection(
                    slug=slug,
                    title=title,
                    description=description,
                    color=color,
                    icon=icon,
                    sort_order=index,
                    is_active=True,
                )
            )
        db.commit()
    except Exception as exc:  # pragma: no cover
        db.rollback()
        log.warning("Yo'nalishlar qo'shilmadi: %s", exc)


def _backfill_rating_periods(db) -> None:
    """Eski reyting yozuvlariga «qaysi oyga tegishli» belgisini qo'yadi (bir marta)."""
    from app.models import RatingHistory, Report

    try:
        rows = db.query(RatingHistory).filter(RatingHistory.period.is_(None)).all()
        if not rows:
            return
        report_ids = [int(r.source_id) for r in rows if r.source_type == "report" and (r.source_id or "").isdigit()]
        months = dict(
            db.query(Report.id, Report.month_year).filter(Report.id.in_(report_ids or [0])).all()
        )
        for row in rows:
            period = None
            if row.source_type == "report" and (row.source_id or "").isdigit():
                period = months.get(int(row.source_id))
            elif row.source_type in ("report_missed", "report_missed_refund"):
                period = row.source_id
            if not period and row.created_at:
                period = row.created_at.strftime("%Y-%m")
            row.period = (period or "")[:7] or None
        db.commit()
    except Exception as exc:  # pragma: no cover
        db.rollback()
        log.warning("Reyting oylari belgilanmadi: %s", exc)


def _refund_invalid_penalties(db) -> None:
    """Hisobot qoidasi joriy etilishidan oldingi oylar uchun yozilgan jarimalarni qaytaradi."""
    from app.services.report_window import refund_invalid_penalties

    try:
        count = refund_invalid_penalties(db)
        if count:
            log.info("Noto'g'ri yozilgan %s ta jarima qaytarildi", count)
    except Exception as exc:  # pragma: no cover
        db.rollback()
        log.warning("Jarimalarni qaytarib bo'lmadi: %s", exc)


def _migrate_sector_heads(db) -> None:
    """Sektor bosh muvofiqlashtiruvchisi alohida rol emas — respublika
    koordinatoriga «yo'nalish» sifatida beriladi. Eski `sector_head` rolidagi
    hisoblar respublika koordinatoriga qaytariladi: sektor (yo'nalish) va
    biriktirilgan viloyatlar saqlanadi, boshqaruv paneli qayta ochiladi."""
    try:
        rows = db.query(User).filter(User.role == "sector_head").all()
        for row in rows:
            row.role = "republic"
            row.district = "00"
            row.region_code = "00"
            row.unit_id = None
        if rows:
            db.commit()
            from app.services import card_service

            for row in rows:
                card_service.ensure_card(db, row)
            log.info("Sektor bosh muvofiqlashtiruvchisi → respublika koordinatori: %s ta", len(rows))
    except Exception as exc:  # pragma: no cover
        db.rollback()
        log.warning("Sektor rahbarlarini ko'chirib bo'lmadi: %s", exc)


def _seed_sector_districts(db) -> None:
    """Sektor B uchun tumanlar ro'yxati — faqat birinchi marta qo'shiladi.

    Keyinchalik tumanlar boshqaruv panelidan tahrirlanadi; o'chirilgan yoki
    qayta nomlangan tuman qayta tiklanmasligi uchun ro'yxat bo'sh bo'lgandagina
    to'ldiriladi.
    """
    from app.models import SectorKind, SectorUnit
    from app.utils.districts import DISTRICTS

    try:
        if db.query(SectorUnit).filter(SectorUnit.kind == SectorKind.DISTRICT).first():
            return
        for code, names in DISTRICTS.items():
            for order, name in enumerate(names, start=1):
                db.add(
                    SectorUnit(
                        kind=SectorKind.DISTRICT,
                        region_code=code,
                        name_uz=name,
                        sort_order=order,
                        is_active=True,
                    )
                )
        db.commit()
        log.info("Sektor B uchun tumanlar ro'yxati qo'shildi")
    except Exception as exc:  # pragma: no cover
        db.rollback()
        log.warning("Tumanlar qo'shilmadi: %s", exc)


def _seed_learn_courses(db) -> None:
    """«Yoshlar huquqlari» interaktiv kurslari (faqat yo'q bo'lganlari)."""
    try:
        from app.services import learn_seed

        learn_seed.seed(db)
    except Exception:  # noqa: BLE001 — kontent ishga tushishga xalaqit bermasin
        db.rollback()
        log.exception("Interaktiv kurslarni yozishda xato")
    try:
        from app.services import learn_certificates

        learn_certificates.seed(db)
    except Exception:  # noqa: BLE001
        db.rollback()
        log.exception("Kurs sertifikati shablonlarini yozishda xato")


def init_db() -> None:
    with _init_lock():
        _init_db_locked()


def _init_db_locked() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_columns()
    ensure_indexes()

    db = SessionLocal()
    try:
        # eski qatorlarda NULL bo'lgan bayroqlarni to'g'rilash (dialektdan qat'i nazar)
        db.query(User).filter(User.is_active.is_(None)).update({User.is_active: True})
        db.query(User).filter(User.must_change_password.is_(None)).update(
            {User.must_change_password: False}
        )
        db.query(User).filter(User.rating.is_(None)).update({User.rating: 0})
        db.query(User).filter(User.is_hidden.is_(None)).update({User.is_hidden: False})
        db.commit()

        _fix_notification_links(db)
        _seed_quiz_directions(db)
        _seed_menu(db)
        _dedupe_menu(db)
        _normalize_menu(db)
        _seed_slides(db)
        _seed_stats(db)
        _sync_stats(db)
        _seed_settings(db)
        _seed_news(db)
        _seed_offices(db)
        _seed_pages(db)
        try:
            from app.services import user_purge

            user_purge.repair_reused_logins(db)
        except Exception:  # noqa: BLE001
            db.rollback()
            log.exception("Qayta berilgan loginlarni tozalashda xato")
        try:
            _cleanup_stale_quiz_attempts(db)
        except Exception:  # noqa: BLE001
            db.rollback()
            log.exception("Eski test urinishlarini tozalashda xato")
        try:
            _seed_structure_page(db)
        except Exception:  # noqa: BLE001 — sahifa matni ishga tushishga xalaqit bermasin
            db.rollback()
            log.exception("Tuzilma sahifasini to'ldirishda xato")
        _seed_content(db)
        _seed_media_and_articles(db)
        _seed_promo(db)
        _seed_certificate_templates(db)
        _seed_learn_courses(db)
        _seed_sector_districts(db)
        _backfill_rating_periods(db)
        _refund_invalid_penalties(db)
        _migrate_sector_heads(db)
        _ensure_superadmin(db)
    finally:
        db.close()
