import { useState, useEffect } from "react";
import { useSearchParams, Link } from "react-router-dom";
import { toast } from "sonner";
import { Loader2, CheckCheck, AlertTriangle } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const OPTS = [
  ["Present", "P", "bg-emerald-500"], ["Absent", "A", "bg-rose-500"], ["Late", "L", "bg-amber-500"], ["Half-Day", "H", "bg-orange-400"], ["Excused", "E", "bg-slate-400"],
];
const today = () => new Date().toLocaleDateString("en-CA");

function Sheet({ section, date }) {
  const { data, mutate } = useApi(section ? `/attendance/sheet?section_id=${section}&date=${date}` : null);
  const [marks, setMarks] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (data) setMarks(Object.fromEntries(data.students.map((s) => [s.id, s.on_leave ? "Leave" : s.status || "Present"])));
  }, [data]);
  if (!section) return <Empty text="Choose a section" />;
  if (!data) return <Loader />;
  const save = async () => {
    setBusy(true);
    try {
      const { data: r } = await api.post("/attendance/mark", { section_id: section, date, records: Object.entries(marks).map(([student_id, status]) => ({ student_id, status })) });
      toast.success(`Attendance saved · ${r.notifications} parent alert(s) logged`);
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  const counts = Object.values(marks).reduce((a, s) => ({ ...a, [s]: (a[s] || 0) + 1 }), {});
  return (
    <Panel testid="attendance-sheet" title={data.marked ? "Already marked — edit and re-save" : "Default is Present — tap exceptions"}
      action={<Button variant="outline" size="sm" data-testid="mark-all-present-btn" onClick={() => setMarks(Object.fromEntries(data.students.map((s) => [s.id, s.on_leave ? "Leave" : "Present"])))}><CheckCheck className="mr-1 h-4 w-4" /> All present</Button>}>
      <div className="divide-y divide-indigo-50">
        {data.students.map((s) => (
          <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5" data-testid={`att-row-${s.id}`}>
            <div className="flex items-center gap-3"><span className="w-6 text-xs text-slate-400">{s.current.roll_no}</span><span className="font-medium">{s.name}</span></div>
            {s.on_leave ? <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700" data-testid={`att-leave-${s.id}`}>On approved leave</span> : (
              <div className="flex gap-1.5">
                {OPTS.map(([st, k, c]) => (
                  <button key={st} title={st} data-testid={`att-${s.id}-${st.toLowerCase()}`} onClick={() => setMarks({ ...marks, [s.id]: st })}
                    className={`h-9 w-9 rounded-lg text-xs font-bold transition-transform hover:-translate-y-0.5 ${marks[s.id] === st ? `${c} text-white shadow` : "bg-slate-100 text-slate-500"}`}>{k}</button>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-indigo-50 pt-4">
        <div className="flex gap-4 text-xs text-slate-600">{Object.entries(counts).map(([k, v]) => <span key={k}><b>{v}</b> {k}</span>)}</div>
        <Button data-testid="attendance-save-btn" onClick={save} disabled={busy} className="bg-indigo-600">{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Save attendance</Button>
      </div>
    </Panel>
  );
}

function Summary({ section }) {
  const { data } = useApi(section ? `/attendance/summary?section_id=${section}` : null);
  if (!section) return null;
  if (!data) return <Loader />;
  return (
    <Panel title="Year-to-date summary" testid="attendance-summary">
      <div className="space-y-2">
        {data.students.map((s) => (
          <Link to={`/app/students/${s.id}`} key={s.id} className="flex items-center gap-3 text-sm hover:text-indigo-700">
            <span className="w-36 truncate">{s.name}</span>
            <div className="h-2 flex-1 rounded-full bg-indigo-50"><div className={`h-2 rounded-full ${s.chronic ? "bg-rose-500" : "bg-emerald-500"}`} style={{ width: `${s.percentage || 0}%` }} /></div>
            <span className={`w-14 text-right text-xs font-bold ${s.chronic ? "text-rose-600" : ""}`}>{s.percentage ?? "—"}%</span>
            {s.chronic && <AlertTriangle className="h-4 w-4 text-rose-500" data-testid={`chronic-flag-${s.id}`} />}
          </Link>
        ))}
      </div>
      <p className="mt-3 text-xs text-slate-500">Red = below {data.threshold}% threshold (chronic absenteeism alert).</p>
    </Panel>
  );
}

function PeriodWise({ section: classSection, date, sections, label }) {
  const { data: st } = useApi("/timetable/structure");
  const [section, setSection] = useState(classSection || "");
  const [pid, setPid] = useState("");
  useEffect(() => {
    if (!section && (classSection || sections?.length)) setSection(classSection || sections[0]);
  }, [section, classSection, sections]);
  useEffect(() => {
    if (!pid && st?.periods?.length) {
      const firstClass = st.periods.find((x) => x.type === "class");
      if (firstClass) setPid(firstClass.id);
    }
  }, [pid, st]);
  const { data, mutate, error } = useApi(section && pid ? `/timetable/period-attendance?section_id=${section}&date=${date}&period_id=${pid}` : null, { shouldRetryOnError: false });
  const [m, setM] = useState({});
  useEffect(() => {
    if (data) setM(Object.fromEntries(data.students.map((s) => [s.id, s.status || "Present"])));
  }, [data]);
  const save = async () => {
    try {
      await api.post("/timetable/period-attendance", { section_id: section, date, period_id: pid, records: Object.entries(m).map(([student_id, status]) => ({ student_id, status })) });
      toast.success("Period attendance saved");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="Period-wise attendance" testid="period-attendance" action={st && (
      <div className="flex gap-1">
      <Select value={section} onValueChange={setSection}><SelectTrigger className="h-8 w-28 text-xs" data-testid="pa-section-select"><SelectValue placeholder="Section" /></SelectTrigger>
        <SelectContent>{sections.map((id) => <SelectItem key={id} value={id}>{label(id)}</SelectItem>)}</SelectContent></Select>
      <Select value={pid} onValueChange={setPid}><SelectTrigger className="h-8 w-44 text-xs" data-testid="pa-period-select"><SelectValue placeholder="Choose period" /></SelectTrigger>
        <SelectContent>{st.periods.filter((x) => x.type === "class").map((x) => <SelectItem key={x.id} value={x.id}>{x.name} · {x.start}</SelectItem>)}</SelectContent></Select></div>)}>
      {!section || !pid ? <Empty text="Choose a section and period" /> : error ? <Empty text={errMsg(error)} /> : !data ? <Loader /> : (
        <>
          <div className="mb-2 text-xs text-slate-500">Subject: <b>{data.subject || "—"}</b></div>
          {data.students.map((s) => (
            <div key={s.id} className="flex items-center justify-between py-1 text-sm" data-testid={`pa-row-${s.id}`}>
              <span>{s.name}</span>
              <div className="flex gap-1">{["Present", "Late", "Absent"].map((x) => <button key={x} data-testid={`pa-${s.id}-${x.toLowerCase()}`} onClick={() => setM({ ...m, [s.id]: x })} className={`h-7 w-7 rounded text-[10px] font-bold ${m[s.id] === x ? (x === "Absent" ? "bg-rose-500 text-white" : x === "Late" ? "bg-amber-500 text-white" : "bg-emerald-500 text-white") : "bg-slate-100 text-slate-500"}`}>{x[0]}</button>)}</div>
            </div>
          ))}
          <Button size="sm" data-testid="pa-save-btn" onClick={save} className="mt-3 bg-indigo-600">Save period attendance</Button>
        </>
      )}
    </Panel>
  );
}

export default function Attendance() {
  const [params] = useSearchParams();
  const { cfg, sectionLabel, sortedSections } = useConfig();
  const { user, has } = useAuth();
  const { data: tdash } = useApi(has("teacher") && !has("institution_admin", "principal") ? "/dashboard/teacher" : null);
  const [section, setSection] = useState(params.get("section") || "");
  const [date, setDate] = useState(today());
  const classSecs = tdash ? tdash.sections.filter((s) => s.is_class_teacher).map((s) => s.id) : null;
  useEffect(() => {
    if (!section && classSecs?.length) setSection(classSecs[0]);
    else if (!section && !classSecs && sortedSections?.length) setSection(sortedSections[0].id);
  }, [classSecs, section, sortedSections]);
  if (!cfg) return <Loader />;
  const allowed = classSecs || sortedSections.map((s) => s.id);
  return (
    <div>
      <PageHeader eyebrow="Attendance" title="Daily attendance" subtitle="Class teachers mark their own section. Absent and late marks log an SMS + in-app alert to the parent. Approved leave is applied automatically."
        actions={<>
          <Select value={section} onValueChange={setSection}><SelectTrigger data-testid="attendance-section-select" className="h-10 w-48 rounded-xl bg-white"><SelectValue placeholder="Select section" /></SelectTrigger>
            <SelectContent>{allowed.map((id) => <SelectItem key={id} value={id}>{sectionLabel(id)}</SelectItem>)}</SelectContent></Select>
          <Input data-testid="attendance-date-input" type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} className="h-10 w-44 rounded-xl bg-white" />
        </>} />
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3"><Sheet section={section} date={date} key={`${section}-${date}-${user.user_id}`} /></div>
        <div className="lg:col-span-2 space-y-6"><Summary section={section} /><PeriodWise section={section} date={date} sections={tdash ? tdash.sections.map((s) => s.id) : sortedSections.map((s) => s.id)} label={sectionLabel} key={`pw-${section}-${date}`} /></div>
      </div>
    </div>
  );
}
