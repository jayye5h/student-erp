import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { flushSync, createPortal } from "react-dom";
import { ChevronDown, Download, TrendingUp, TrendingDown, Minus, Award, CalendarCheck, GraduationCap, ExternalLink } from "lucide-react";
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, Legend } from "recharts";
import { useApi } from "@/lib/api";
import { Panel, Empty, Loader } from "@/components/common";
import { Button } from "@/components/ui/button";
import ReportSheet from "@/components/ReportSheet";

const COLORS = ["rgb(var(--ix-600))", "#f59e0b", "#10b981", "#e11d48", "#0ea5e9", "#8b5cf6", "#64748b", "#14b8a6"];

function Delta({ now, prev }) {
  if (now == null || prev == null) return null;
  const d = Math.round((now - prev) * 10) / 10;
  const Icon = d > 0 ? TrendingUp : d < 0 ? TrendingDown : Minus;
  return <span className={`inline-flex items-center gap-0.5 text-[11px] font-semibold ${d > 0 ? "text-emerald-600" : d < 0 ? "text-rose-600" : "text-slate-400"}`}><Icon className="h-3 w-3" />{d > 0 ? "+" : ""}{d}</span>;
}

function YearCard({ c, prev, open, onToggle, onPrint, canManage }) {
  return (
    <div className={`rounded-2xl border bg-white transition-shadow ${open ? "border-indigo-300 shadow-md" : "border-indigo-100"}`} data-testid={`rh-year-${c.academic_year}`}>
      <button onClick={onToggle} className="flex w-full flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 text-left" data-testid={`rh-toggle-${c.academic_year}`}>
        <div className="min-w-[150px]">
          <div className="flex items-center gap-2 font-display text-lg font-extrabold text-[#1e1b4b]">{c.academic_year}
            {c.in_progress && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-800">In progress</span>}
            {!c.in_progress && c.status !== "Published" && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-600">{c.status}</span>}
          </div>
          <div className="text-xs text-slate-500">{c.grade}{c.section ? `-${c.section}` : ""}{c.external ? ` · ${c.school}` : ""}</div>
        </div>
        <div className="text-center"><div className="text-[10px] uppercase tracking-wider text-slate-400">Overall</div><div className="font-display text-xl font-extrabold text-indigo-700">{c.overall?.percentage ?? "—"}%</div><Delta now={c.overall?.percentage} prev={prev?.overall?.percentage} /></div>
        <div className="text-center"><div className="text-[10px] uppercase tracking-wider text-slate-400">Grade</div><div className="text-lg font-bold">{c.overall?.grade}</div></div>
        <div className="text-center"><div className="text-[10px] uppercase tracking-wider text-slate-400">Class rank</div><div className="text-lg font-bold">{c.rank ? `${c.rank}/${c.class_size}` : "—"}</div></div>
        <div className="text-center"><div className="text-[10px] uppercase tracking-wider text-slate-400">Attendance</div><div className="text-lg font-bold">{c.attendance?.percentage ?? "—"}%</div></div>
        <div className="text-center"><div className="text-[10px] uppercase tracking-wider text-slate-400">Result</div><div className={`text-sm font-bold ${c.overall?.result === "Fail" ? "text-rose-600" : "text-emerald-700"}`}>{c.in_progress ? "—" : c.overall?.result}</div></div>
        <ChevronDown className={`ml-auto h-5 w-5 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="border-t border-indigo-50 px-4 pb-4 pt-3">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => onPrint(c)} data-testid={`rh-pdf-${c.academic_year}`}><Download className="mr-1 h-3.5 w-3.5" /> Download PDF</Button>
            {c.id && canManage && <Link to={`/app/report-cards/${c.id}`}><Button size="sm" variant="ghost"><ExternalLink className="mr-1 h-3.5 w-3.5" /> Open card</Button></Link>}
            {c.draft_id && canManage && <Link to={`/app/report-cards/${c.draft_id}`}><Button size="sm" variant="ghost"><ExternalLink className="mr-1 h-3.5 w-3.5" /> Open draft card</Button></Link>}
          </div>
          <ReportSheet c={c} />
        </div>
      )}
    </div>
  );
}

/** Year-on-year report cards for one student: progress charts + every year's full card (printable). */
export default function ReportHistory({ sid }) {
  const { data, error } = useApi(sid ? `/students/${sid}/report-history` : null);
  const [open, setOpen] = useState(null);
  const [printing, setPrinting] = useState(null);
  const subjectsSeries = useMemo(() => {
    if (!data) return { rows: [], names: [] };
    const count = {};
    data.trend.forEach((t) => Object.keys(t.subjects).forEach((n) => { count[n] = (count[n] || 0) + 1; }));
    const names = Object.keys(count).filter((n) => count[n] >= 2).sort((a, b) => count[b] - count[a]).slice(0, 8);
    return { names, rows: data.trend.map((t) => ({ year: t.year, ...Object.fromEntries(names.map((n) => [n, t.subjects[n] ?? null])) })) };
  }, [data]);
  if (error) return <Panel title="Report cards"><Empty text="Report cards are not available for this student." /></Panel>;
  if (!data) return <Loader />;
  const years = data.years;
  if (!years.length) return <Panel title="Report cards" testid="report-history"><Empty text="No report cards yet" /></Panel>;
  const done = years.filter((y) => !y.in_progress);
  const best = [...done].sort((a, b) => (b.overall?.percentage || 0) - (a.overall?.percentage || 0))[0];
  const bestRank = [...done].filter((y) => y.rank).sort((a, b) => a.rank / a.class_size - b.rank / b.class_size)[0];
  const avgAtt = years.filter((y) => y.attendance?.percentage != null);
  const att = avgAtt.length ? Math.round((avgAtt.reduce((s, y) => s + y.attendance.percentage, 0) / avgAtt.length) * 10) / 10 : null;
  const openKey = open ?? years[0]?.academic_year;
  const doPrint = (c) => {
    flushSync(() => setPrinting(c));
    document.body.classList.add("printing-card");
    const done_ = () => { document.body.classList.remove("printing-card"); setPrinting(null); window.removeEventListener("afterprint", done_); };
    window.addEventListener("afterprint", done_);
    setTimeout(() => window.print(), 50);
  };
  const chartRows = data.trend.map((t) => ({ ...t, label: `${t.year}${t.in_progress ? "*" : ""}` }));

  return (
    <div className="space-y-5" data-testid="report-history">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[[GraduationCap, "Years on record", years.length, `${years[years.length - 1].academic_year} → ${years[0].academic_year}`],
          [Award, "Best year", best ? `${best.overall?.percentage}%` : "—", best ? `${best.academic_year} · ${best.grade}` : ""],
          [TrendingUp, "Best class rank", bestRank ? `${bestRank.rank}/${bestRank.class_size}` : "—", bestRank?.academic_year || ""],
          [CalendarCheck, "Average attendance", att != null ? `${att}%` : "—", "across all years"]].map(([Icon, l, v, h]) => (
          <div key={l} className="rounded-2xl border border-indigo-100 bg-white p-4" data-testid={`rh-stat-${l.toLowerCase().replace(/\s+/g, "-")}`}>
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-500">{l}<Icon className="h-4 w-4 text-indigo-400" /></div>
            <div className="mt-1 font-display text-2xl font-extrabold text-[#1e1b4b]">{v}</div><div className="text-xs text-slate-500">{h}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Progress across years" testid="rh-progress-chart">
          <div className="h-64">
            <ResponsiveContainer>
              <LineChart data={chartRows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" /><XAxis dataKey="label" fontSize={11} /><YAxis domain={[0, 100]} fontSize={11} />
                <Tooltip formatter={(v, n) => [`${v}%`, n]} labelFormatter={(l) => { const t = chartRows.find((x) => x.label === l); return t ? `${t.year} · ${t.class}${t.rank ? ` · rank ${t.rank}/${t.class_size}` : ""}${t.in_progress ? " (in progress)" : ""}` : l; }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line dataKey="overall" name="Overall %" stroke="rgb(var(--ix-600))" strokeWidth={3} dot={{ r: 4 }} />
                <Line dataKey="attendance" name="Attendance %" stroke="#10b981" strokeWidth={2} strokeDasharray="5 4" />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="text-[10px] text-slate-400">* current year, in progress</div>
        </Panel>
        <Panel title="Subject trends" testid="rh-subject-chart">
          {subjectsSeries.names.length === 0 ? <Empty text="Needs at least two years with the same subjects" /> : (
            <div className="h-64">
              <ResponsiveContainer>
                <LineChart data={subjectsSeries.rows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" /><XAxis dataKey="year" fontSize={11} /><YAxis domain={[0, 100]} fontSize={11} />
                  <Tooltip /><Legend wrapperStyle={{ fontSize: 11 }} />
                  {subjectsSeries.names.map((n, i) => <Line key={n} dataKey={n} stroke={COLORS[i % COLORS.length]} strokeWidth={2} connectNulls dot={{ r: 3 }} />)}
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Panel>
      </div>

      <div className="space-y-3" data-testid="rh-year-list">
        {years.map((c, i) => (
          <YearCard key={c.academic_year} c={c} prev={years[i + 1] && !!years[i + 1].external === !!c.external ? years[i + 1] : null} open={openKey === c.academic_year} canManage={data.can_manage}
            onToggle={() => setOpen(openKey === c.academic_year ? "__none__" : c.academic_year)} onPrint={doPrint} />
        ))}
      </div>

      {printing && createPortal(<div className="print-card" aria-hidden="true"><ReportSheet c={printing} /></div>, document.body)}
    </div>
  );
}
