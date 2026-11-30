import { Link } from "react-router-dom";
import { Users, CalendarRange, Trophy, Megaphone, ScrollText, Info } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Panel } from "@/components/common";
import { ROLE_LABEL } from "@/lib/roles";

const LINKS = [
  { to: "/app/students", label: "Student directory", icon: Users, roles: ["department_head", "accounts_staff", "sports_coordinator", "librarian", "transport_coordinator", "hostel_warden", "counsellor"] },
  { to: "/app/timetable", label: "Timetable", icon: CalendarRange, roles: ["department_head", "accounts_staff", "sports_coordinator", "librarian", "transport_coordinator", "hostel_warden", "counsellor", "hr_staff"] },
  { to: "/app/achievements", label: "Achievements", icon: Trophy, roles: ["sports_coordinator", "department_head", "counsellor"] },
  { to: "/app/principal-desk", label: "Principal's Desk", icon: Megaphone, roles: null },
  { to: "/app/logs", label: "Logs & audit (read-only)", icon: ScrollText, roles: ["external_auditor"] },
];

export default function StaffHome() {
  const { user, has } = useAuth();
  const links = LINKS.filter((l) => !l.roles || has(...l.roles));
  return (
    <div>
      <PageHeader hero eyebrow={(user.roles || []).map((r) => ROLE_LABEL[r]).join(" · ")} title={`Welcome, ${user.name.split(" ")[0]}`} subtitle="Your workspace at the institution." />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" data-testid="staff-home-links">
        {links.map((l) => (
          <Link key={l.to} to={l.to} className="lift surface flex items-center gap-3 p-4 text-sm font-semibold text-[#1e1b4b]" data-testid={`staff-link-${l.to.split("/").pop()}`}>
            <l.icon className="h-5 w-5 text-indigo-500" /> {l.label}
          </Link>
        ))}
      </div>
      <Panel className="mt-4" title={<span className="flex items-center gap-2"><Info className="h-4 w-4" /> Coming next</span>} testid="staff-home-note">
        <p className="text-sm text-slate-600">Dedicated workspaces for library, transport, hostel, HR, counselling and finance are part of the next phases of Biglyp ERP. Your role and access are already set up.</p>
      </Panel>
    </div>
  );
}
