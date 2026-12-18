from fastapi import APIRouter

from app.api.v1 import (
    admin_analytics,
    attendance,
    admin_broadcast,
    admin_bulk,
    admin_dashboard,
    admin_system,
    admin_reception,
    admin_quizzes,
    admin_reports,
    admin_tasks,
    admin_traffic,
    admin_users,
    agency,
    analytics_public,
    auth,
    bot_profile,
    certificates,
    cms_admin,
    content_admin,
    content_public,
    dashboard,
    event_certificates,
    event_registration,
    files,
    hr,
    learn,
    admin_learn,
    hr_reports,
    hr_proposals,
    curator,
    chat,
    internal,
    membership,
    official,
    quizzes,
    my_reception,
    my_team,
    photo,
    profile,
    public,
    rating,
    reports,
    republic,
    tasks,
    telegram_auth,
    public_reports,
    sectors,
    sector_panel,
    sector_reports,
    top_coordinators,
)

api_router = APIRouter()

# Ochiq (avtorizatsiyasiz)
api_router.include_router(public.router)
api_router.include_router(content_public.router)
api_router.include_router(analytics_public.router)

# Foydalanuvchi kabineti
api_router.include_router(auth.router)
api_router.include_router(telegram_auth.router)
api_router.include_router(profile.router)
api_router.include_router(bot_profile.router)
api_router.include_router(certificates.router)
api_router.include_router(internal.router)
api_router.include_router(dashboard.router)
api_router.include_router(reports.router)
api_router.include_router(tasks.router)
api_router.include_router(rating.router)
api_router.include_router(republic.router)
api_router.include_router(files.router)
api_router.include_router(attendance.router)
api_router.include_router(my_team.router)
api_router.include_router(my_reception.router)
api_router.include_router(event_certificates.router)
api_router.include_router(photo.router)

# Administrator (hudud admini + bosh administrator)
api_router.include_router(admin_dashboard.router)
api_router.include_router(admin_system.router)
api_router.include_router(admin_analytics.router)
api_router.include_router(admin_traffic.router)
api_router.include_router(admin_users.router)
api_router.include_router(membership.router)
api_router.include_router(quizzes.router)
api_router.include_router(official.router)
api_router.include_router(agency.router)
api_router.include_router(agency.admin_router)
api_router.include_router(admin_quizzes.router)
api_router.include_router(admin_reports.router)
api_router.include_router(admin_tasks.router)
api_router.include_router(admin_reception.router)
api_router.include_router(admin_broadcast.router)
api_router.include_router(admin_bulk.router)

# Sayt kontenti: matbuot xizmati (content) va bosh administrator
api_router.include_router(cms_admin.router)
api_router.include_router(content_admin.router)
api_router.include_router(top_coordinators.router)
api_router.include_router(top_coordinators.my_router)
api_router.include_router(public_reports.router)
api_router.include_router(public_reports.admin_router)
api_router.include_router(sectors.router)
api_router.include_router(sector_panel.router)
api_router.include_router(sector_reports.router)
api_router.include_router(event_registration.router)

# Kadrlar (HR) va kabinet ichidagi chat
api_router.include_router(hr_reports.router)
api_router.include_router(hr_proposals.router)
api_router.include_router(hr.router)
api_router.include_router(curator.router)

# Interaktiv kurslar (Duolingo uslubida)
api_router.include_router(learn.router)
api_router.include_router(admin_learn.router)
api_router.include_router(chat.router)
