import { Navigate } from "react-router-dom";
import { useAuth, OFFICE } from "@/context/AuthContext";
import AdminDashboard from "@/pages/AdminDashboard";
import TeacherDashboard from "@/pages/TeacherDashboard";
import FamilyDashboard from "@/pages/FamilyDashboard";

export default function Home() {
  const { user, has } = useAuth();
  if (user.tenant?.type === "Coaching Institute" && !has(...OFFICE) && user.roles?.length) return <Navigate to="/app/coaching" replace />;
  if (has(...OFFICE)) return <AdminDashboard />;
  if (has("teacher")) return <TeacherDashboard />;
  if (has("parent", "student")) return <FamilyDashboard />;
  if (has("health_officer")) return <Navigate to="/app/students" replace />;
  if (user.platform_role) return <Navigate to="/app/platform" replace />;
  return <div className="text-slate-500">No role assigned. Contact your administrator.</div>;
}
