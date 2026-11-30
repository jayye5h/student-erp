import { Link } from "react-router-dom";
import { CalendarRange, UserRound, CheckCircle2, Circle, Sparkles } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Cell } from "recharts";
import { Panel, Empty, fmtDate } from "@/components/common";

const barColor = (p) => (p >= 80 ? "#10b981" : p >= 60 ? "rgb(var(--ix-600))" : p >= 33 ? "#f59e0b" : "#ef4444");
const nowHM = () => new Date().toTimeString().slice(0, 5);

export function TodayTimetable({ c }) {
  const t = nowHM();
  return (
    <Panel title={<span className="flex items-center gap-2"><CalendarRange className="h-4 w-4 text-indigo-500" /> Today's timetable · {c.day}</span>}
      action={<Link to="/app/timetable" className="text-xs font-semibold text-indigo-600" data-testid="family-full-timetable-link">Full week →</Link>} testid="family-today-timetable">
      {c.today_periods.length === 0 ? <Empty text="No classes scheduled today" /> : (
        <div className="divide-y divide-indigo-50">
          {c.today_periods.map((p) => {
            const live = p.start <= t && t < p.end;
            return p.type === "break" ? (
              <div key={p.id} className="py-1.5 text-center text-[10px] font-semibold uppercase tracking-widest text-amber-600">{p.name} · {p.start}–{p.end}</div>
            ) : (
              <div key={p.id} className={`flex items-center gap-3 py-2 text-sm ${live ? "rounded-lg bg-indigo-50 px-2" : ""}`} data-testid={`family-period-${p.id}`}>
                <span className="w-24 shrink-0 font-mono-ui text-[11px] text-slate-500">{p.start}–{p.end}</span>
                <span className="flex-1 font-medium text-[#1e1b4b]">{p.subject || "—"}{live && <span className="ml-2 rounded bg-indigo-600 px-1.5 py-0.5 text-[9px] font-bold uppercase text-white">Now</span>}</span>
                <span className="text-right text-xs text-slate-500">
                  {p.substitute ? <span className="font-semibold text-violet-700">Sub: {p.substitute}</span> : p.teacher}
                  {p.room && <span className="block text-[10px] text-slate-400">{p.room}</span>}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </Panel>
  );
}

export function SubjectPerformance({ c }) {
  const lc = c.latest_card;
  return (
    <Panel title="Subject-wise performance" testid="family-subject-performance"
      action={lc && <Link to={`/app/report-cards/${lc.id}`} className="text-xs font-semibold text-indigo-600">{lc.academic_year} card →</Link>}>
      {!c.subject_performance.length ? <Empty text="Results appear here once a report card is published" /> : (
        <>
          <div className="h-48">
            <ResponsiveContainer>
              <BarChart data={c.subject_performance} margin={{ left: -20, right: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" vertical={false} />
                <XAxis dataKey="subject" fontSize={10} interval={0} tickFormatter={(s) => (s.length > 9 ? `${s.slice(0, 7)}…` : s)} />
                <YAxis domain={[0, 100]} fontSize={10} />
                <Tooltip formatter={(v, n, o) => [`${v}% (${o.payload.grade})`, "Score"]} />
                <Bar dataKey="percentage" radius={[4, 4, 0, 0]}>{c.subject_performance.map((s) => <Cell key={s.subject} fill={barColor(s.percentage || 0)} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-600">
            <span>Overall <b>{lc.overall?.percentage}%</b> ({lc.overall?.grade})</span>
            {lc.rank && <span>Rank <b>{lc.rank}/{lc.class_size}</b></span>}
          </div>
          {(lc.ai_remark || lc.teacher_remark) && (
            <div className="mt-3 rounded-lg border border-violet-100 bg-violet-50/50 p-3 text-xs text-slate-700" data-testid="family-teacher-remark">
              <div className="mb-1 flex items-center gap-1 font-semibold text-violet-700"><Sparkles className="h-3 w-3" /> Class teacher's remark</div>{lc.ai_remark || lc.teacher_remark}
            </div>
          )}
        </>
      )}
    </Panel>
  );
}

export function MonthlyAttendance({ c }) {
  return (
    <Panel title="Monthly attendance" testid="family-monthly-attendance">
      {!c.months.length ? <Empty text="No attendance recorded yet" /> : (
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500"><th className="py-1">Month</th><th>Present</th><th>Absent</th><th>Late</th><th>Leave</th><th className="text-right">%</th></tr></thead>
          <tbody>
            {c.months.map((m) => {
              const att = (m.Present || 0) + (m.Late || 0) + 0.5 * (m["Half-Day"] || 0);
              const el = att + (m.Absent || 0) + 0.5 * (m["Half-Day"] || 0);
              const pct = el ? Math.round((100 * att) / el) : null;
              return (
                <tr key={m.month} className="border-t border-indigo-50">
                  <td className="py-1.5 font-medium">{new Date(`${m.month}-01`).toLocaleDateString("en-IN", { month: "short", year: "numeric" })}</td>
                  <td>{m.Present || 0}</td><td className="text-rose-600">{m.Absent || 0}</td><td>{m.Late || 0}</td><td>{m.Leave || 0}</td>
                  <td className={`text-right font-bold ${pct != null && pct < 75 ? "text-rose-600" : "text-emerald-700"}`}>{pct ?? "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

export function ProfileCard({ c, isParent }) {
  const p = c.profile;
  const rows = [["Class teacher", p.class_teacher || "—"], ["Academic year", p.academic_year], ["Date of birth", fmtDate(p.dob)], ["Blood group", p.blood_group], ["House", p.house], ["Admitted on", fmtDate(p.admission_date)]];
  if (isParent) rows.push(["Registered mobile", p.parent_mobile]);
  return (
    <Panel title={<span className="flex items-center gap-2"><UserRound className="h-4 w-4 text-indigo-500" /> Student profile</span>} testid="family-profile">
      <div className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
        {rows.map(([l, v]) => <div key={l}><div className="text-slate-500">{l}</div><div className="font-semibold text-[#1e1b4b]">{v || "—"}</div></div>)}
      </div>
    </Panel>
  );
}

export function Onboarding({ c }) {
  const items = c.onboarding || [];
  const pending = items.filter((o) => !o.done).length;
  if (!items.length) return null;
  return (
    <Panel title="Onboarding checklist" action={<span className={`text-xs font-semibold ${pending ? "text-amber-600" : "text-emerald-600"}`}>{pending ? `${pending} pending` : "All done"}</span>} testid="family-onboarding">
      {items.map((o) => (
        <div key={o.item} className="flex items-center gap-2 py-1 text-xs">
          {o.done ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" /> : <Circle className="h-3.5 w-3.5 text-amber-500" />}
          <span className={o.done ? "text-slate-500" : "font-medium"}>{o.item}</span>
        </div>
      ))}
      {pending > 0 && <p className="mt-2 text-[10px] text-slate-400">Please complete pending items with the school office.</p>}
    </Panel>
  );
}
