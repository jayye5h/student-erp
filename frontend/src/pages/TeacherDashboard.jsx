import { Link } from "react-router-dom";
import { CalendarCheck, ClipboardList, CalendarOff, CheckCircle2, Circle } from "lucide-react";
import { useApi } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, StatCard, Panel, Loader, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";

export default function TeacherDashboard() {
  const { data } = useApi("/dashboard/teacher");
  const { user } = useAuth();
  if (!data) return <Loader />;
  const pending = data.sections.filter((s) => s.is_class_teacher && !s.marked_today);
  return (
    <div>
      <PageHeader hero eyebrow="Teacher portal" title={`Hello, ${user.name.split(" ")[0]}`} subtitle="Your classes, today's attendance and pending actions." />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard testid="stat-my-sections" label="My sections" value={data.sections.length} icon={CalendarCheck} />
        <StatCard testid="stat-pending-attendance" label="Attendance pending" value={pending.length} icon={Circle} tone="amber" hint="as class teacher" />
        <StatCard testid="stat-subjects" label="Subject classes" value={data.assignments.length} icon={ClipboardList} tone="emerald" />
        <StatCard testid="stat-teacher-leaves" label="Leave requests" value={data.pending_leaves} icon={CalendarOff} tone="violet" hint="awaiting you" />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="Today's attendance" testid="teacher-sections-panel">
          {data.sections.length === 0 ? <Empty text="No sections assigned" /> : (
            <div className="divide-y divide-indigo-50">
              {data.sections.map((s) => (
                <div key={s.id} className="flex items-center justify-between py-3" data-testid={`teacher-section-${s.id}`}>
                  <div className="flex items-center gap-3">
                    {s.marked_today ? <CheckCircle2 className="h-5 w-5 text-emerald-500" /> : <Circle className="h-5 w-5 text-amber-500" />}
                    <div>
                      <div className="font-medium">{s.name} {s.is_class_teacher && <span className="ml-1 rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-bold uppercase text-indigo-700">Class teacher</span>}</div>
                      <div className="text-xs text-slate-500">{s.students} students · {s.marked_today ? "Marked" : "Not marked yet"}</div>
                    </div>
                  </div>
                  {s.is_class_teacher ? <Link to={`/app/attendance?section=${s.id}`}><Button size="sm" variant={s.marked_today ? "outline" : "default"} className="rounded-lg" data-testid={`mark-attendance-${s.id}`}>{s.marked_today ? "Review" : "Mark now"}</Button></Link> : <span className="text-xs text-slate-400">Subject teacher</span>}
                </div>
              ))}
            </div>
          )}
        </Panel>
        <Panel title="My subject classes" testid="teacher-assignments-panel" action={<Link to="/app/exams" className="text-xs font-semibold text-indigo-600">Enter marks →</Link>}>
          <div className="flex flex-wrap gap-2">
            {data.assignments.map((a) => (
              <Link key={`${a.section_id}-${a.subject_id}`} to={`/app/exams?section=${a.section_id}&subject=${a.subject_id}`} className="lift rounded-xl border border-indigo-100 bg-indigo-50/40 px-3 py-2 text-sm">
                <div className="font-semibold text-[#1e1b4b]">{a.subject}</div><div className="text-xs text-slate-500">{a.section}</div>
              </Link>
            ))}
          </div>
          {data.pending_leaves > 0 && (
            <Link to="/app/leaves" className="mt-5 flex items-center justify-between rounded-xl bg-violet-50 px-4 py-3 text-sm text-violet-800" data-testid="teacher-leaves-link">
              <span>{data.pending_leaves} leave request(s) need your decision</span><span className="font-semibold">Review →</span>
            </Link>
          )}
        </Panel>
      </div>
    </div>
  );
}
