import ProductGuide from "@/components/ProductGuide";
import { Link } from "react-router-dom";
import { Users, UserCheck, UserPlus, CalendarOff, GraduationCap, FileText, AlertTriangle } from "lucide-react";
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid, BarChart, Bar } from "recharts";
import { useApi, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, StatCard, Panel, Loader, Empty } from "@/components/common";
import { AIQueryBox } from "@/components/AIQueryBox";
import { OnlineClassesPanel, MessagesPanel } from "@/components/StudentExtras";

const FUNNEL = ["Enquiry", "Application", "Documents", "Verification", "Test/Interview", "Offer", "Accepted", "Enrolled"];

function AlertsPanel() {
  const { data, error } = useApi("/attendance/alerts");
  const { sectionLabel } = useConfig();
  return (
    <Panel testid="chronic-alerts-panel" title={<span className="flex items-center gap-2"><AlertTriangle className="h-4 w-4 text-rose-500" /> Chronic absenteeism</span>}
      action={data?.threshold != null && <span className="text-xs text-slate-500">below {data.threshold}%</span>}>
      {error ? <Empty text="Attendance isn't set up for the current session yet" /> : !data ? <Loader /> : data.students.length === 0 ? <Empty text="No students below threshold" /> : (
        <div className="divide-y divide-indigo-50">
          {data.students.slice(0, 8).map((s) => (
            <Link key={s.id} to={`/app/students/${s.id}`} data-testid={`alert-student-${s.id}`} className="flex items-center justify-between py-2.5 text-sm hover:text-indigo-700">
              <div><div className="font-medium">{s.name}</div><div className="text-xs text-slate-500">{sectionLabel(s.section_id)} · {s.recent_absences} absences in last 10 days</div></div>
              <span className="rounded-full bg-rose-50 px-2.5 py-1 text-xs font-bold text-rose-700">{s.percentage}%</span>
            </Link>
          ))}
        </div>
      )}
    </Panel>
  );
}

function PendingAchievements() {
  const { data } = useApi("/achievements?status=Verified");
  const { data: sub } = useApi("/achievements?status=Submitted");
  return (
    <Panel title="Achievements awaiting action" testid="pending-achievements-panel" action={<Link to="/app/achievements" className="text-xs font-semibold text-indigo-600">Review →</Link>}>
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded-lg bg-amber-50 p-3"><div className="text-xs text-amber-700">To verify</div><div className="font-display text-2xl font-extrabold text-amber-800">{sub?.length ?? "—"}</div></div>
        <div className="rounded-lg bg-indigo-50 p-3"><div className="text-xs text-indigo-700">To approve</div><div className="font-display text-2xl font-extrabold text-indigo-800">{data?.length ?? "—"}</div></div>
      </div>
      <Link to="/app/achievements" className="mt-3 block text-xs text-slate-500">Hall of Fame →</Link>
    </Panel>
  );
}

export default function AdminDashboard() {
  const { data } = useApi("/dashboard/admin");
  const { user, has } = useAuth();
  if (!data) return <Loader />;
  const t = data.attendance_today;
  const marked = Object.values(t).reduce((a, b) => a + b, 0);
  const rate = marked ? Math.round((100 * ((t.Present || 0) + (t.Late || 0))) / (marked - (t.Leave || 0) || 1)) : null;
  const funnel = FUNNEL.map((s) => ({ stage: s.replace("Test/Interview", "Test"), n: data.funnel[s] || 0 }));
  return (
    <div>
      <PageHeader hero eyebrow={user.tenant?.name} title={`Good day, ${user.name.split(" ")[0]}`} subtitle="Institution snapshot for today — attendance, admissions and academic progress." actions={<ProductGuide />} />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard testid="stat-students" label="Active students" value={data.students} icon={Users} hint={`${data.sections} sections`} />
        <StatCard testid="stat-attendance-today" label="Attendance today" value={rate != null ? `${rate}%` : "—"} icon={UserCheck} tone="emerald" hint={`${marked} marked · ${t.Absent || 0} absent`} />
        <StatCard testid="stat-leads" label="Admission leads" value={Object.values(data.funnel).reduce((a, b) => a + b, 0)} icon={UserPlus} tone="amber" hint={`${data.funnel.Enrolled || 0} enrolled`} />
        <StatCard testid="stat-pending-leaves" label="Pending leaves" value={data.pending_leaves} icon={CalendarOff} tone="violet" hint={`${data.staff} staff · ${data.parents} parent${data.parents === 1 ? "" : "s"}`} />
      </div>
      {has("institution_admin", "principal") && <div className="mt-6"><AIQueryBox /></div>}
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Panel title="Attendance trend (3 weeks)" className="lg:col-span-2" testid="attendance-trend-panel">
          <div className="h-52">
            <ResponsiveContainer>
              <AreaChart data={data.trend}>
                <defs><linearGradient id="g1" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="rgb(var(--ix-600))" stopOpacity={0.3} /><stop offset="100%" stopColor="rgb(var(--ix-600))" stopOpacity={0} /></linearGradient></defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" />
                <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} fontSize={11} />
                <YAxis domain={[50, 100]} fontSize={11} />
                <Tooltip />
                <Area type="monotone" dataKey="rate" stroke="rgb(var(--ix-600))" strokeWidth={2} fill="url(#g1)" name="Attendance %" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <AlertsPanel />
        <div className="lg:col-span-2 grid gap-6 md:grid-cols-2"><MessagesPanel /><OnlineClassesPanel /></div>
        <PendingAchievements />
        <Panel title="Admission funnel" className="lg:col-span-2" testid="admission-funnel-panel" action={<Link to="/app/admissions" className="text-xs font-semibold text-indigo-600">Open pipeline →</Link>}>
          <div className="h-48">
            <ResponsiveContainer>
              <BarChart data={funnel}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" vertical={false} />
                <XAxis dataKey="stage" fontSize={11} />
                <YAxis allowDecimals={false} fontSize={11} />
                <Tooltip />
                <Bar dataKey="n" fill="rgb(var(--ix-600))" radius={[6, 6, 0, 0]} name="Applicants" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel title="Results overview" testid="results-panel">
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl bg-emerald-50 p-3"><div className="text-xs text-emerald-700">Published cards</div><div className="font-display text-2xl font-extrabold text-emerald-800">{data.published_cards}</div></div>
            <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-600">Drafts</div><div className="font-display text-2xl font-extrabold text-slate-800">{data.draft_cards}</div></div>
          </div>
          <div className="mt-4 space-y-2">
            {data.grade_distribution.map((g) => (
              <div key={g.grade} className="flex items-center gap-3 text-xs">
                <span className="w-6 font-bold">{g.grade}</span>
                <div className="h-2 flex-1 rounded-full bg-indigo-50"><div className="h-2 rounded-full bg-indigo-500" style={{ width: `${Math.min(100, g.n * 8)}%` }} /></div>
                <span className="w-6 text-right text-slate-500">{g.n}</span>
              </div>
            ))}
          </div>
          <div className="mt-4 flex gap-3 text-xs font-semibold text-indigo-600">
            <Link to="/app/report-cards" className="flex items-center gap-1"><FileText className="h-3 w-3" /> Report cards</Link>
            <Link to="/app/exams" className="flex items-center gap-1"><GraduationCap className="h-3 w-3" /> Exams</Link>
          </div>
        </Panel>
      </div>
    </div>
  );
}
