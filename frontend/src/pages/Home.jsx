import { Navigate } from "react-router-dom";
import { useAuth, OFFICE } from "@/context/AuthContext";
import AdminDashboard from "@/pages/AdminDashboard";
import TeacherDashboard from "@/pages/TeacherDashboard";
import FamilyDashboard from "@/pages/FamilyDashboard";
import StaffHome from "@/pages/StaffHome";

export default function Home() {
  const { user, has } = useAuth();
  if (user.tenant?.type === "Coaching Institute" && !has(...OFFICE) && user.roles?.length) return <Navigate to="/app/coaching" replace />;
  if (has(...OFFICE, "vice_principal")) return <AdminDashboard />;
  if (has("teacher")) return <TeacherDashboard />;
  if (has("parent", "student")) return <FamilyDashboard />;
  if (has("health_officer")) return <Navigate to="/app/health" replace />;
  if (has("admission_head", "counsellor", "admission_coordinator")) return <Navigate to="/app/crm" replace />;
  if (has("kitchen_staff")) return <Navigate to="/app/meals" replace />;
  if (has("accounts_staff")) return <Navigate to="/app/crm" replace />;
  if (has("department_head", "accounts_staff", "sports_coordinator", "librarian", "transport_coordinator", "hostel_warden", "hr_staff", "counsellor", "external_auditor")) return <StaffHome />;
  if (has("alumni")) return <StaffHome />;
  if (user.platform_role) return <Navigate to="/app/platform" replace />;
  return <div className="text-slate-500">No role assigned. Contact your administrator.</div>;
}
