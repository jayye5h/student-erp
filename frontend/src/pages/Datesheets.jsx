import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, Printer, Download } from "lucide-react";
import { useApi, useConfig, assetUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, fmtDate } from "@/components/common";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

function DsTable({ entries }) {
  if (!entries || entries.length === 0) return <Empty text="Schedule not published yet" />;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead><tr className="text-left text-xs uppercase tracking-wide text-slate-500"><th className="py-1.5 pr-3">Subject</th><th className="px-2">Date</th><th className="px-2">Time</th><th className="px-2">Duration</th><th className="px-2">Room</th></tr></thead>
        <tbody>
          {entries.map((e, i) => (
            <tr key={i} className="border-t border-indigo-50">
              <td className="py-1.5 pr-3 font-medium">{e.subject}</td>
              <td className="px-2">{e.date ? fmtDate(e.date) : "—"}</td>
              <td className="px-2">{e.time || "—"}</td>
              <td className="px-2">{e.duration_min ? `${e.duration_min} min` : "—"}</td>
              <td className="px-2">{e.room || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Datesheets() {
  const { has } = useAuth();
  const { cfg, gradeName } = useConfig();
  const office = has("institution_admin", "principal", "admission_staff", "campus_admin", "vice_principal", "teacher", "department_head");
  const [grade, setGrade] = useState("");
  const { data: raw } = useApi(`/datesheets${grade ? `?grade_id=${grade}` : ""}`);
  const cf = useChildFilter();
  const data = raw && cf.isParent && cf.childId ? { exams: raw.exams.filter((ex) => ex.students?.some((s) => s.id === cf.childId)).map((ex) => ({ ...ex, students: ex.students.filter((s) => s.id === cf.childId) })) } : raw;
  return (
    <div>
      <PageHeader eyebrow="Examinations" title="Exam datesheets" subtitle={office ? "Published exam schedules across grades." : "Your child's upcoming exam schedule and admit cards."} />
      <ChildFilter f={cf} />
      {office && cfg && (
        <div className="mb-4">
          <Select value={grade || "all"} onValueChange={(v) => setGrade(v === "all" ? "" : v)}><SelectTrigger data-testid="datesheet-grade-filter" className="h-10 w-44 bg-white"><SelectValue placeholder="All grades" /></SelectTrigger><SelectContent><SelectItem value="all">All grades</SelectItem>{cfg.grades.map((g) => <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>)}</SelectContent></Select>
        </div>
      )}
      {!data ? <Loader /> : data.exams.length === 0 ? <Empty text="No datesheets published yet" testid="datesheets-empty" /> : (
        <div className="grid min-w-0 gap-4" data-testid="datesheets-list">
          {data.exams.map((ex) => (
            <Panel key={ex.id} testid={`datesheet-${ex.id}`} title={<span className="flex items-center gap-2"><CalendarClock className="h-4 w-4 text-indigo-500" /> {ex.name} · {gradeName(ex.grade_id)}</span>} action={<span className="flex items-center gap-2"><span className="text-xs text-slate-500">{ex.type}</span><a href={assetUrl(`/api/datesheets/${ex.id}/pdf${ex.students?.[0] ? `?student_id=${(ex.students.find((s) => s.id === cf.childId) || ex.students[0]).id}` : ""}`)} download data-testid={`datesheet-download-${ex.id}`} className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"><Download className="h-3.5 w-3.5" />PDF</a></span>}>
              <div className="-mx-1 overflow-x-auto px-1"><DsTable entries={ex.entries} /></div>
              {ex.students?.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2 border-t border-indigo-50 pt-3">
                  {ex.students.map((s) => (
                    <Link key={s.id} to={`/app/admit-card/${ex.id}/${s.id}`} data-testid={`admit-card-link-${ex.id}-${s.id}`} className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700">
                      <Printer className="h-3.5 w-3.5" /> Admit card · {s.name.split(" ")[0]}
                    </Link>
                  ))}
                </div>
              )}
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}
