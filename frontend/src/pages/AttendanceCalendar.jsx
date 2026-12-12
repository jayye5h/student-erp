import { useState, useMemo, useEffect } from "react";
import { ChevronLeft, ChevronRight, CalendarDays, Search } from "lucide-react";
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { useApi } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Panel, Loader, Empty } from "@/components/common";
import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

const ST = {
  Present: { c: "bg-emerald-500 text-white", dot: "bg-emerald-500", short: "P" },
  Absent: { c: "bg-rose-500 text-white", dot: "bg-rose-500", short: "A" },
  Late: { c: "bg-amber-400 text-white", dot: "bg-amber-400", short: "L" },
  Leave: { c: "bg-sky-500 text-white", dot: "bg-sky-500", short: "LV" },
  "Half-Day": { c: "bg-violet-500 text-white", dot: "bg-violet-500", short: "½" },
  Excused: { c: "bg-slate-400 text-white", dot: "bg-slate-400", short: "E" },
};
const WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const mLabel = (m, opt = { month: "long", year: "numeric" }) => new Date(`${m}-01T00:00:00`).toLocaleDateString("en-IN", opt);
const shift = (m, d) => { const x = new Date(`${m}-01T00:00:00`); x.setMonth(x.getMonth() + d); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`; };
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const tone = (p) => (p == null ? "text-slate-400" : p >= 90 ? "text-emerald-600" : p >= 75 ? "text-amber-600" : "text-rose-600");

function MonthGrid({ month, days }) {
  const map = Object.fromEntries(days.map((d) => [d.date, d]));
  const first = new Date(`${month}-01T00:00:00`);
  const lead = (first.getDay() + 6) % 7;
  const n = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  const t = today();
  const cells = [...Array(lead).fill(null), ...Array.from({ length: n }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`)];
  return (
    <div className="grid grid-cols-7 gap-1.5" data-testid="att-cal-grid">
      {WD.map((w) => <div key={w} className="pb-1 text-center text-[11px] font-semibold uppercase tracking-wider text-slate-400">{w}</div>)}
      {cells.map((ds, i) => {
        if (!ds) return <div key={`e${i}`} />;
        const r = map[ds];
        const sun = new Date(`${ds}T00:00:00`).getDay() === 0;
        const future = ds > t;
        return (
          <div key={ds} title={r ? `${r.status}${r.note ? ` — ${r.note}` : ""}` : sun ? "Sunday" : future ? "" : "No class / holiday"} data-testid={`att-day-${ds}`} data-status={r?.status || ""}
            className={`relative flex aspect-square sm:aspect-auto sm:h-16 flex-col items-center justify-center rounded-xl border text-sm transition-transform hover:scale-[1.04] ${r ? `${ST[r.status]?.c || "bg-slate-200"} border-transparent shadow-sm` : sun ? "border-transparent bg-slate-50 text-slate-300" : future ? "border-dashed border-slate-200 text-slate-300" : "border-slate-100 bg-white text-slate-400"} ${ds === t ? "ring-2 ring-indigo-500 ring-offset-2" : ""}`}>
            <span className="font-semibold">{Number(ds.slice(8))}</span>
            {r && <span className="text-[10px] font-bold opacity-90">{ST[r.status]?.short}</span>}
          </div>
        );
      })}
    </div>
  );
}

function Summary({ data, month, setMonth }) {
  const chart = data.months.map((m) => ({ m: mLabel(m.month, { month: "short" }), pct: m.pct }));
  return (
    <div className="grid gap-4">
      <div className="surface flex items-center gap-4 p-5" data-testid="att-overall">
        <div className={`grid h-20 w-20 place-items-center rounded-full border-[6px] border-indigo-100 font-display text-xl font-bold ${tone(data.overall_pct)}`}>{data.overall_pct ?? "—"}{data.overall_pct != null && "%"}</div>
        <div><div className="text-xs font-semibold uppercase tracking-wider text-slate-400">This session so far</div><div className="font-semibold text-[#1e1b4b]">{data.student.name}</div><div className="text-xs text-slate-500">{data.student.class}</div></div>
      </div>
      <Panel title="Month-on-month attendance %" testid="att-trend">
        {chart.length ? <div className="h-44"><ResponsiveContainer><AreaChart data={chart} margin={{ left: -20, right: 8, top: 8 }}>
          <defs><linearGradient id="attg" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="rgb(var(--ix-600))" stopOpacity={0.35} /><stop offset="100%" stopColor="rgb(var(--ix-600))" stopOpacity={0} /></linearGradient></defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#eef0f6" /><XAxis dataKey="m" tick={{ fontSize: 11 }} /><YAxis domain={[(min) => Math.max(0, Math.floor((min - 5) / 10) * 10), 100]} tick={{ fontSize: 11 }} />
          <Tooltip formatter={(v) => [`${v}%`, "Attendance"]} /><Area type="monotone" dataKey="pct" stroke="rgb(var(--ix-600))" strokeWidth={2.5} fill="url(#attg)" dot={{ r: 3 }} />
        </AreaChart></ResponsiveContainer></div> : <Empty text="No attendance yet" />}
      </Panel>
      <Panel title="Month by month" testid="att-months">
        <div className="grid gap-1">
          {[...data.months].reverse().map((m) => (
            <button key={m.month} type="button" onClick={() => setMonth(m.month)} data-testid={`att-month-${m.month}`}
              className={`grid grid-cols-[5.5rem_1fr_3rem] items-center gap-3 rounded-lg px-2 py-2 text-left text-sm transition-colors ${m.month === month ? "bg-indigo-50" : "hover:bg-slate-50"}`}>
              <span className="font-medium text-[#1e1b4b]">{mLabel(m.month, { month: "short", year: "2-digit" })}</span>
              <span className="h-2 overflow-hidden rounded-full bg-slate-100"><span className={`block h-full rounded-full ${m.pct >= 90 ? "bg-emerald-500" : m.pct >= 75 ? "bg-amber-400" : "bg-rose-500"}`} style={{ width: `${m.pct || 0}%` }} /></span>
              <span className={`text-right font-semibold ${tone(m.pct)}`}>{m.pct == null ? "—" : `${m.pct}%`}</span>
            </button>
          ))}
        </div>
      </Panel>
    </div>
  );
}

function StaffPicker({ value, onPick }) {
  const { data } = useApi("/students");
  const [q, setQ] = useState("");
  useEffect(() => {
    if (!value && data?.length) onPick(data[0].id);
  }, [value, data, onPick]);
  const list = useMemo(() => (data || []).filter((s) => `${s.name} ${s.admission_no || ""}`.toLowerCase().includes(q.toLowerCase())).slice(0, 8), [data, q]);
  const cur = (data || []).find((s) => s.id === value);
  return (
    <div className="relative mb-4 max-w-md" data-testid="att-student-picker">
      <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
      <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={cur ? `${cur.name} — search another student` : "Search a student by name or admission no."} className="pl-9" data-testid="att-student-search" />
      {q && <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-xl border border-slate-100 bg-white shadow-lg">
        {list.map((s) => <button key={s.id} type="button" onClick={() => { onPick(s.id); setQ(""); }} className="block w-full px-3 py-2 text-left text-sm hover:bg-indigo-50" data-testid={`att-pick-${s.id}`}>{s.name} <span className="text-xs text-slate-400">{s.admission_no}</span></button>)}
        {!list.length && <div className="px-3 py-2 text-sm text-slate-400">No match</div>}
      </div>}
    </div>
  );
}

export default function AttendanceCalendar() {
  const { has } = useAuth();
  const cf = useChildFilter();
  const family = cf.isParent || (has("student") && !has("teacher", "institution_admin", "principal"));
  const { data: me } = useApi(family && !cf.isParent ? "/students" : null);
  const [picked, setPicked] = useState("");
  const [month, setMonth] = useState(today().slice(0, 7));
  const sid = cf.isParent ? cf.childId : family ? me?.[0]?.id : picked;
  const { data } = useApi(sid ? `/attendance-calendar/${sid}?month=${month}` : null);
  const counts = (data?.days || []).reduce((m, d) => ((m[d.status] = (m[d.status] || 0) + 1), m), {});
  const minM = data?.range.start.slice(0, 7);
  const maxM = today().slice(0, 7);
  return (
    <div data-testid="attendance-calendar-page">
      <PageHeader eyebrow="Attendance" title="Attendance calendar" subtitle={family ? "Day-by-day attendance for the month, with the month-on-month trend on the side." : "Pick any student to see their monthly calendar and month-on-month attendance."} />
      <ChildFilter f={cf} />
      {!family && <StaffPicker value={picked} onPick={setPicked} />}
      {!sid ? <Empty text={family ? "No student linked to this account" : "Search and pick a student to see their attendance"} testid="att-empty" /> : !data ? <Loader /> : (
        <div className="grid gap-5 lg:grid-cols-12">
          <div className="surface p-5 lg:col-span-8" data-testid="att-calendar">
            <div className="mb-4 flex flex-wrap items-center gap-3">
              <CalendarDays className="h-5 w-5 text-indigo-600" />
              <h2 className="font-display text-xl font-semibold text-[#1e1b4b]" data-testid="att-month-label">{mLabel(month)}</h2>
              <div className="ml-auto flex gap-1">
                <Button size="icon" variant="outline" className="h-8 w-8" disabled={minM && month <= minM} onClick={() => setMonth(shift(month, -1))} data-testid="att-prev"><ChevronLeft className="h-4 w-4" /></Button>
                <Button size="sm" variant="outline" className="h-8" onClick={() => setMonth(maxM)} data-testid="att-today">This month</Button>
                <Button size="icon" variant="outline" className="h-8 w-8" disabled={month >= maxM} onClick={() => setMonth(shift(month, 1))} data-testid="att-next"><ChevronRight className="h-4 w-4" /></Button>
              </div>
            </div>
            <MonthGrid month={month} days={data.days} />
            <div className="mt-5 flex flex-wrap gap-2" data-testid="att-month-counts">
              {Object.entries(ST).map(([k, v]) => <span key={k} className="flex items-center gap-1.5 rounded-full border border-slate-100 bg-white px-2.5 py-1 text-xs"><span className={`h-2.5 w-2.5 rounded-full ${v.dot}`} />{k}<b className="text-[#1e1b4b]">{counts[k] || 0}</b></span>)}
              <span className="ml-auto text-xs text-slate-500" data-testid="att-month-pct">Month: <b className={tone(data.months.find((m) => m.month === month)?.pct)}>{data.months.find((m) => m.month === month)?.pct != null ? `${data.months.find((m) => m.month === month).pct}%` : "—"}</b> · {data.days.length} school days marked</span>
            </div>
          </div>
          <div className="lg:col-span-4"><Summary data={data} month={month} setMonth={setMonth} /></div>
        </div>
      )}
    </div>
  );
}
