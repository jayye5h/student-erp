import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { ThemeProvider, ThemeSwitch } from "@/lib/theme";
import Landing from "@/pages/Landing";
import Login from "@/pages/Login";
import AuthCallback from "@/pages/AuthCallback";
import AppShell from "@/components/AppShell";
import Home from "@/pages/Home";
import Platform from "@/pages/Platform";
import Setup from "@/pages/Setup";
import Admissions from "@/pages/Admissions";
import Apply from "@/pages/Apply";
import CoachingPage, { BatchDetail } from "@/pages/Coaching";
import Support from "@/pages/Support";
import CertificatePrint from "@/pages/CertificatePrint";
import ApplicantDetail from "@/pages/ApplicantDetail";
import Students from "@/pages/Students";
import StudentProfile from "@/pages/StudentProfile";
import Attendance from "@/pages/Attendance";
import Leaves from "@/pages/Leaves";
import Exams from "@/pages/Exams";
import Datesheets from "@/pages/Datesheets";
import AdmitCard from "@/pages/AdmitCard";
import Syllabus from "@/pages/Syllabus";
import StaffAttendance from "@/pages/StaffAttendance";
import Branding from "@/pages/Branding";
import ReportCards from "@/pages/ReportCards";
import ReportCardPage from "@/pages/ReportCardPage";
import Users from "@/pages/Users";
import Logs from "@/pages/Logs";
import Timetable from "@/pages/Timetable";
import { AchievementsPage, OnlineClassesPage, PrincipalDeskPage } from "@/pages/Engage";
import Homework from "@/pages/Homework";
import Diary from "@/pages/Diary";
import Circulars from "@/pages/Circulars";
import Forms from "@/pages/Forms";
import Library from "@/pages/Library";
import Transport from "@/pages/Transport";
import Helpdesk from "@/pages/Helpdesk";
import { LeadDashboard, Applicants, InterviewCalendar, LeadForms, CrmReports, CrmSettings } from "@/pages/Crm";
import { Applicant360, Adoption, AdoptionDetail } from "@/pages/CrmDetail";
import { TodayMeals, WeeklyMenu, DietaryProfiles, MealsDashboard, MealsReports, MealsSettings, ParentMeals } from "@/pages/Meals";
import QuestionPapers from "@/pages/QuestionPapers";
import AttendanceCalendar from "@/pages/AttendanceCalendar";
import Events from "@/pages/Events";
import NotificationsPage from "@/pages/NotificationsPage";
import { Birthdays, MyTeachers, StudentProfile as FamilyProfile, SmsHistory, FeeManagement } from "@/pages/FamilyPages";
import { PublicApply, PublicDocs, PublicOffer, PublicPay } from "@/pages/PublicAdmission";
import HealthPage from "@/pages/Health";
import Account from "@/pages/Account";
import { Loader } from "@/components/common";

function Protected({ children }) {
  const { user } = useAuth();
  if (user === null) return <Loader full />;
  if (user === false) return <Navigate to="/login" replace />;
  return children;
}

function AppRouter() {
  const location = useLocation();
  if (location.hash?.includes("session_id=")) return <AuthCallback />;
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/apply/:code" element={<Apply />} />
      <Route path="/enquire/:slug" element={<PublicApply />} />
      <Route path="/admission-docs/:token" element={<PublicDocs />} />
      <Route path="/admission-offer/:token" element={<PublicOffer />} />
      <Route path="/admission-pay/:token" element={<PublicPay />} />
      <Route path="/app" element={<Protected><AppShell /></Protected>}>
        <Route index element={<Home />} />
        <Route path="platform" element={<Platform />} />
        <Route path="setup" element={<Setup />} />
        <Route path="admissions" element={<Admissions />} />
        <Route path="admissions/:id" element={<ApplicantDetail />} />
        <Route path="students" element={<Students />} />
        <Route path="students/:id" element={<StudentProfile />} />
        <Route path="attendance" element={<Attendance />} />
        <Route path="attendance-calendar" element={<AttendanceCalendar />} />
        <Route path="question-papers" element={<QuestionPapers />} />
        <Route path="events" element={<Events />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="birthdays" element={<Birthdays />} />
        <Route path="my-teachers" element={<MyTeachers />} />
        <Route path="student-profile" element={<FamilyProfile />} />
        <Route path="sms-history" element={<SmsHistory />} />
        <Route path="fees" element={<FeeManagement />} />
        <Route path="leaves" element={<Leaves />} />
        <Route path="exams" element={<Exams />} />
        <Route path="datesheets" element={<Datesheets />} />
        <Route path="admit-card/:eid/:sid" element={<AdmitCard />} />
        <Route path="syllabus" element={<Syllabus />} />
        <Route path="staff-attendance" element={<StaffAttendance />} />
        <Route path="branding" element={<Branding />} />
        <Route path="report-cards" element={<ReportCards />} />
        <Route path="report-cards/:id" element={<ReportCardPage />} />
        <Route path="users" element={<Users />} />
        <Route path="logs" element={<Logs />} />
        <Route path="support" element={<Support />} />
        <Route path="certificates/:id" element={<CertificatePrint />} />
        <Route path="timetable" element={<Timetable />} />
        <Route path="coaching" element={<CoachingPage />} />
        <Route path="coaching/:id" element={<BatchDetail />} />
        <Route path="achievements" element={<AchievementsPage />} />
        <Route path="homework" element={<Homework />} />
        <Route path="diary" element={<Diary />} />
        <Route path="circulars" element={<Circulars />} />
        <Route path="forms" element={<Forms />} />
        <Route path="library" element={<Library />} />
        <Route path="transport" element={<Transport />} />
        <Route path="helpdesk" element={<Helpdesk />} />
        <Route path="health" element={<HealthPage />} />
        <Route path="crm" element={<LeadDashboard />} />
        <Route path="crm/applicants" element={<Applicants />} />
        <Route path="crm/applicants/:id" element={<Applicant360 />} />
        <Route path="crm/interviews" element={<InterviewCalendar />} />
        <Route path="crm/forms" element={<LeadForms />} />
        <Route path="crm/reports" element={<CrmReports />} />
        <Route path="crm/settings" element={<CrmSettings />} />
        <Route path="adoption" element={<Adoption />} />
        <Route path="adoption/:id" element={<AdoptionDetail />} />
        <Route path="meals" element={<TodayMeals />} />
        <Route path="meals/menu" element={<WeeklyMenu />} />
        <Route path="meals/dietary" element={<DietaryProfiles />} />
        <Route path="meals/dashboard" element={<MealsDashboard />} />
        <Route path="meals/reports" element={<MealsReports />} />
        <Route path="meals/settings" element={<MealsSettings />} />
        <Route path="meals/child" element={<ParentMeals />} />
        <Route path="account" element={<Account />} />
        <Route path="online-classes" element={<OnlineClassesPage />} />
        <Route path="principal-desk" element={<PrincipalDeskPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AuthProvider>
          <AppRouter />
          <ThemeSwitch />
          <Toaster richColors position="top-right" />
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  );
}
