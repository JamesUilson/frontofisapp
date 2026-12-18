import { QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense, useEffect } from "react";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";

import { AdminLayout } from "@/components/admin/AdminLayout";
import { CabinetLayout } from "@/components/cabinet/CabinetLayout";
import { ProtectedRoute } from "@/components/cabinet/ProtectedRoute";
import { ImpersonationBanner } from "@/components/layout/ImpersonationBanner";
import { SiteLayout } from "@/components/layout/SiteLayout";
import { trackPageView } from "@/lib/analytics";
import { queryClient } from "@/lib/queryClient";
import { useAuthStore } from "@/store/auth";

const HomePage = lazy(() => import("@/pages/HomePage"));
const NewsListPage = lazy(() => import("@/pages/NewsListPage"));
const NewsDetailPage = lazy(() => import("@/pages/NewsDetailPage"));
const ReceptionPage = lazy(() => import("@/pages/ReceptionPage"));
const OfficesPage = lazy(() => import("@/pages/OfficesPage"));
const StaticPage = lazy(() => import("@/pages/StaticPage"));
const LoginPage = lazy(() => import("@/pages/LoginPage"));
const RegisterPage = lazy(() => import("@/pages/RegisterPage"));
const CabinetQuizzesPage = lazy(() => import("@/pages/cabinet/QuizzesPage"));
const NotFoundPage = lazy(() => import("@/pages/NotFoundPage"));

const CmsPageView = lazy(() => import("@/pages/site/CmsPageView"));
const MembersPage = lazy(() => import("@/pages/site/MembersPage"));
const MemberDetailPage = lazy(() => import("@/pages/site/MemberDetailPage"));
const LeadershipPage = lazy(() => import("@/pages/site/LeadershipPage"));
const RepublicTeamPage = lazy(() => import("@/pages/site/RepublicTeamPage"));
const DocumentsPage = lazy(() => import("@/pages/site/DocumentsPage"));
const MaterialsPage = lazy(() => import("@/pages/site/MaterialsPage"));
const EventsPage = lazy(() => import("@/pages/site/EventsPage"));
const GalleryPage = lazy(() => import("@/pages/site/GalleryPage"));
const FaqPage = lazy(() => import("@/pages/site/FaqPage"));
const ArticlesPage = lazy(() => import("@/pages/site/ArticlesPage"));
const StatisticsPage = lazy(() => import("@/pages/site/StatisticsPage"));
const CoordinatorsPage = lazy(() => import("@/pages/site/CoordinatorsPage"));
const AnnouncementsPage = lazy(() => import("@/pages/site/AnnouncementsPage"));
const ContactPage = lazy(() => import("@/pages/site/ContactPage"));
const SitemapPage = lazy(() => import("@/pages/site/SitemapPage"));

const DashboardPage = lazy(() => import("@/pages/cabinet/DashboardPage"));
const ReportsPage = lazy(() => import("@/pages/cabinet/ReportsEntry"));
const TasksPage = lazy(() => import("@/pages/cabinet/TasksPage"));
const RatingPage = lazy(() => import("@/pages/cabinet/RatingPage"));
const ScorecardPage = lazy(() => import("@/pages/cabinet/ScorecardPage"));
const ScanPage = lazy(() => import("@/pages/cabinet/ScanPage"));
const CardPage = lazy(() => import("@/pages/cabinet/CardPage"));
const CabinetReceptionPage = lazy(() => import("@/pages/cabinet/ReceptionPage"));
const VerifyPage = lazy(() => import("@/pages/site/VerifyPage"));
const CertificatePage = lazy(() => import("@/pages/site/CertificatePage"));
const QuizDirectionsPage = lazy(() => import("@/pages/site/QuizDirectionsPage"));
const QuizTakePage = lazy(() => import("@/pages/site/QuizTakePage"));
const QuizzesAdminPage = lazy(() => import("@/pages/admin/QuizzesAdminPage"));
const EventsCabinetPage = lazy(() => import("@/pages/cabinet/EventsPage"));
const QrDisplayPage = lazy(() => import("@/pages/cabinet/QrDisplayPage"));
const TeamPage = lazy(() => import("@/pages/cabinet/TeamPage"));
const ProfilePage = lazy(() => import("@/pages/cabinet/ProfilePage"));
const NotificationsPage = lazy(() => import("@/pages/cabinet/NotificationsPage"));
const ChatPage = lazy(() => import("@/pages/cabinet/ChatPage"));
const WarningsPage = lazy(() => import("@/pages/cabinet/WarningsPage"));
const HrPage = lazy(() => import("@/pages/admin/hr/HrPage"));
const CuratorPage = lazy(() => import("@/pages/admin/hr/CuratorPage"));
const AccountingPage = lazy(() => import("@/pages/cabinet/AccountingPage"));
const HrReportsPage = lazy(() => import("@/pages/cabinet/HrReportsPage"));

const AdminDashboardPage = lazy(() => import("@/pages/admin/AdminDashboardPage"));
const AnalyticsPage = lazy(() => import("@/pages/admin/AnalyticsPage"));
const TrafficPage = lazy(() => import("@/pages/admin/TrafficPage"));
const ReceptionAdminPage = lazy(() => import("@/pages/admin/ReceptionAdminPage"));
const SettingsPage = lazy(() => import("@/pages/admin/SettingsPage"));
const UsersPage = lazy(() => import("@/pages/admin/UsersPage"));
const ReportsReviewPage = lazy(() => import("@/pages/admin/ReportsReviewPage"));
const TasksAdminPage = lazy(() => import("@/pages/admin/TasksAdminPage"));
const CmsPage = lazy(() => import("@/pages/admin/CmsPage"));
const LogsPage = lazy(() => import("@/pages/admin/LogsPage"));
const SystemPage = lazy(() => import("@/pages/admin/SystemPage"));
const CertificateRequestsPage = lazy(() => import("@/pages/admin/CertificateRequestsPage"));
const MembershipPage = lazy(() => import("@/pages/admin/MembershipPage"));
const ApplicationsAdminPage = lazy(() => import("@/pages/admin/ApplicationsAdminPage"));
const TopCoordinatorsPage = lazy(() => import("@/pages/admin/TopCoordinatorsPage"));
const SectorUnitsPage = lazy(() => import("@/pages/admin/SectorUnitsPage"));
const PublicReportsPage = lazy(() => import("@/pages/admin/PublicReportsPage"));
const SectorPanelPage = lazy(() => import("@/pages/cabinet/SectorPanelPage"));
const SiteReportsPage = lazy(() => import("@/pages/site/ReportsPage"));
const AgencyPage = lazy(() => import("@/pages/agency/AgencyPage"));
const AgencyLoginPage = lazy(() => import("@/pages/agency/AgencyLoginPage"));
const AgencyLayout = lazy(() =>
  import("@/pages/agency/AgencyLayout").then((m) => ({ default: m.AgencyLayout })),
);
const AgencyReportsPage = lazy(() => import("@/pages/admin/AgencyReportsPage"));
const OfficialDocumentPage = lazy(() => import("@/pages/site/OfficialDocumentPage"));
const CertificateLayoutPage = lazy(() => import("@/pages/admin/CertificateLayoutPage"));
const ContentManagerPage = lazy(() => import("@/pages/admin/content/ContentManagerPage"));
const EventRegisterPage = lazy(() => import("@/pages/site/EventRegisterPage"));
const EventStatusPage = lazy(() => import("@/pages/site/EventStatusPage"));
const EventRegistrationsPage = lazy(() => import("@/pages/admin/EventRegistrationsPage"));
const EventRegistrationAdminPage = lazy(() => import("@/pages/admin/EventRegistrationAdminPage"));
const LearnPage = lazy(() => import("@/pages/learn/LearnPage"));
const LessonPlayer = lazy(() => import("@/pages/learn/LessonPlayer"));
const ExamPlayer = lazy(() => import("@/pages/learn/ExamPlayer"));
const LearnAdminPage = lazy(() => import("@/pages/admin/LearnAdminPage"));
const LearnStatsPage = lazy(() => import("@/pages/admin/LearnStatsPage"));



/** Har bir sahifa ochilishini statistikaga yozadi. */
function PageViewTracker() {
  const location = useLocation();

  useEffect(() => {
    // Material sahifalari o'zining ichida aniqroq yozadi
    if (/^\/news\/[^/]+$/.test(location.pathname)) return;
    const timer = window.setTimeout(() => trackPageView(location.pathname + location.search), 250);
    return () => window.clearTimeout(timer);
  }, [location.pathname, location.search]);

  return null;
}

function PageFallback() {
  return (
    <div className="flex min-h-[50vh] items-center justify-center">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
    </div>
  );
}

export default function App() {
  const bootstrap = useAuthStore((state) => state.bootstrap);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <PageViewTracker />
        <ImpersonationBanner />
        <Suspense fallback={<PageFallback />}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            {/* Interaktiv darslar va imtihon — to'liq ekran, istalgan foydalanuvchi */}
            <Route element={<ProtectedRoute />}>
              <Route path="/learn/lesson/:id" element={<LessonPlayer />} />
              <Route path="/learn/exam/:courseId" element={<ExamPlayer />} />
              <Route path="/learn/final" element={<ExamPlayer final />} />
            </Route>

            <Route element={<ProtectedRoute />}>
              <Route path="/cabinet" element={<CabinetLayout />}>
                <Route index element={<DashboardPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="tasks" element={<TasksPage />} />
                <Route path="tests" element={<CabinetQuizzesPage />} />
                <Route path="rating" element={<RatingPage />} />
                <Route path="scorecard" element={<ScorecardPage />} />
                <Route path="scan" element={<ScanPage />} />
                <Route path="card" element={<CardPage />} />
                <Route path="reception" element={<CabinetReceptionPage />} />
                <Route path="team" element={<TeamPage />} />
                <Route path="events" element={<EventsCabinetPage />} />
                <Route path="events/:code/qr" element={<QrDisplayPage />} />
                <Route path="notifications" element={<NotificationsPage />} />
                <Route path="profile" element={<ProfilePage />} />
                <Route path="sector" element={<SectorPanelPage />} />
                <Route path="chat" element={<ChatPage />} />
                <Route path="warnings" element={<WarningsPage />} />
                <Route path="accounting" element={<AccountingPage />} />
                <Route path="hr-reports" element={<HrReportsPage />} />
              </Route>
            </Route>

            {/* Sayt kontenti — matbuot xizmati va bosh administrator.
                Raqamli tizimlar mas'uli kontentni faqat ko'radi, sozlamalarni saqlay oladi */}
            <Route element={<ProtectedRoute roles={["content", "debugger", "it"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="cms" element={<CmsPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="content/:entity" element={<ContentManagerPage />} />
                <Route path="learn" element={<LearnAdminPage />} />
                <Route path="public-reports" element={<PublicReportsPage />} />
              </Route>
            </Route>
            <Route element={<ProtectedRoute roles={["content", "debugger"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="quizzes" element={<QuizzesAdminPage />} />
              </Route>
            </Route>
            {/* Sayt tashriflari — panel xodimlari va raqamli tizimlar mas'uli */}
            <Route element={<ProtectedRoute roles={["admin", "republic", "debugger", "it"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="traffic" element={<TrafficPage />} />
              </Route>
            </Route>

            <Route element={<ProtectedRoute roles={["admin", "republic", "debugger"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route index element={<AdminDashboardPage />} />
                <Route path="analytics" element={<AnalyticsPage />} />
                <Route path="reports" element={<ReportsReviewPage />} />
                <Route path="tasks" element={<TasksAdminPage />} />
                <Route path="reception" element={<ReceptionAdminPage />} />
                <Route path="sector-units" element={<SectorUnitsPage />} />
              </Route>
            </Route>

            {/* Tadbirlarga ro'yxatdan o'tganlar (volontyorlar) — kontent va hudud xodimlari */}
            <Route element={<ProtectedRoute roles={["content", "debugger", "admin", "republic"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="event-registrations" element={<EventRegistrationsPage />} />
                <Route path="event-registrations/:eventId" element={<EventRegistrationAdminPage />} />
              </Route>
            </Route>

            {/* Interaktiv kurslar statistikasi — matbuot, respublika koordinatori, bosh administrator */}
            <Route element={<ProtectedRoute roles={["content", "debugger", "republic"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="learn-stats" element={<LearnStatsPage />} />
              </Route>
            </Route>

            {/* Foydalanuvchilar — adminlar boshqaradi, HR faqat ko'radi.
                Bir yo'l (path) faqat bitta guruhda bo'lishi shart: ikkinchi nusxa hech qachon tanlanmaydi. */}
            <Route element={<ProtectedRoute roles={["admin", "republic", "debugger", "hr_head", "hr", "it"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="users" element={<UsersPage />} />
              </Route>
            </Route>
            {/* Eng faol koordinatorlar e'loni — matbuot, bosh administrator va respublika HR */}
            <Route element={<ProtectedRoute roles={["content", "debugger", "hr_head"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="top-coordinators" element={<TopCoordinatorsPage />} />
              </Route>
            </Route>

            {/* Kadrlar (HR) paneli: HR, mas'ul xodim, respublika koordinatori, hudud admini, bosh administrator */}
            <Route element={<ProtectedRoute roles={["hr_head", "hr", "curator", "debugger", "republic", "admin"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="hr" element={<HrPage />} />
              </Route>
            </Route>

            {/* Kurator (Yoshlar ishlari agentligining hududiy mas'ul xodimi) paneli */}
            <Route element={<ProtectedRoute roles={["curator", "debugger", "hr_head"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="curator" element={<CuratorPage />} />
              </Route>
            </Route>

            {/* Nazorat organi uchun alohida kirish */}
            <Route path="/nazorat/kirish" element={<AgencyLoginPage />} />

            {/* Nazorat organi paneli — agentlik vakili va bosh administrator */}
            <Route element={<ProtectedRoute roles={["agency", "debugger"]} />}>
              <Route path="/nazorat" element={<AgencyLayout />}>
                <Route index element={<AgencyPage />} />
              </Route>
            </Route>

            {/* Tizim jurnallari va holati — bosh administrator va raqamli tizimlar mas'uli */}
            <Route element={<ProtectedRoute roles={["debugger", "it"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="logs" element={<LogsPage />} />
                <Route path="system" element={<SystemPage />} />
              </Route>
            </Route>

            {/* Bosh administrator */}
            <Route element={<ProtectedRoute roles={["debugger"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="certificates" element={<CertificateRequestsPage />} />
                <Route path="membership" element={<MembershipPage />} />
                <Route path="applications" element={<ApplicationsAdminPage />} />
                <Route path="certificate-layout" element={<CertificateLayoutPage />} />
                <Route path="agency-reports" element={<AgencyReportsPage />} />
              </Route>
            </Route>

            <Route element={<SiteLayout />}>
              <Route index element={<HomePage />} />
              <Route path="news" element={<NewsListPage />} />
              <Route path="news/:slug" element={<NewsDetailPage />} />
              <Route path="reception" element={<ReceptionPage />} />
              <Route path="offices" element={<OfficesPage />} />

              {/* Sayt bo'limlari */}
              <Route path="members" element={<MembersPage />} />
              <Route path="members/:id" element={<MemberDetailPage />} />
              <Route path="map" element={<MembersPage />} />
              <Route path="about/leadership" element={<LeadershipPage />} />
              <Route path="about/republic" element={<RepublicTeamPage />} />
              <Route path="documents" element={<DocumentsPage />} />
              <Route path="materials" element={<MaterialsPage />} />
              <Route path="events" element={<EventsPage />} />
              <Route path="events/status" element={<EventStatusPage />} />
              <Route path="events/:id/register" element={<EventRegisterPage />} />
              <Route path="gallery" element={<GalleryPage kind="photo" />} />
              <Route path="video" element={<GalleryPage kind="video" />} />
              <Route path="faq" element={<FaqPage />} />
              <Route path="articles" element={<ArticlesPage />} />
              <Route path="statistics" element={<StatisticsPage />} />
              <Route path="announcements" element={<AnnouncementsPage />} />
              <Route path="contact" element={<ContactPage />} />
              <Route path="sitemap" element={<SitemapPage />} />
              <Route path="tests" element={<QuizDirectionsPage />} />
              <Route path="learn" element={<LearnPage />} />
              <Route path="verify" element={<VerifyPage />} />
              {/* Rasmiy hujjat blankasi — QR kod shu yerga olib keladi */}
              <Route path="hujjat/:code" element={<OfficialDocumentPage />} />
              <Route path="tests/:id" element={<QuizTakePage />} />
              <Route path="certificates/:code" element={<CertificatePage />} />
              <Route path="verify/:code" element={<VerifyPage />} />
              <Route path="rating" element={<CoordinatorsPage />} />
              <Route path="coordinators" element={<CoordinatorsPage />} />

              {/* CMS sahifalari (about/*, activity/*) */}
              <Route path="about" element={<CmsPageView />} />
              <Route path="about/*" element={<CmsPageView />} />
              <Route path="activity/reports" element={<SiteReportsPage />} />
              <Route path="activity" element={<CmsPageView />} />
              <Route path="activity/*" element={<CmsPageView />} />
              <Route path="p/:slug" element={<StaticPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </Suspense>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
