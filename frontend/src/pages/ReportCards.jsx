import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Loader2, RefreshCw, Send } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, StatusPill } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import ReportHistory from "@/components/ReportHistory";

function FamilyReportCards() {
  const { data } = useApi("/dashboard/family");
  const { has } = useAuth();
  const [idx, setIdx] = useState(() => Number(new URLSearchParams(window.location.search).get("child") || 0));
  if (!data) return <Loader />;
  const kids = data.children || [];
  const c = kids[idx] || kids[0];
  return (
    <div>
      <PageHeader eyebrow={has("parent") ? "Parent portal" : "Student portal"} title="Report Cards"
        subtitle="Year-on-year results — every subject, exam-wise marks, class rank, attendance and teacher remarks. Download any year as a PDF." />
      {!c ? <Empty text="No student is linked to your account yet." /> : (
        <>
          {kids.length > 1 && (
            <div className="mb-5 flex flex-wrap gap-2" data-testid="rh-child-selector">
              {kids.map((k, i) => (
                <button key={k.id} data-testid={`rh-child-${i}`} onClick={() => setIdx(i)}
                  className={`rounded-xl border px-4 py-2 text-left text-sm ${k.id === c.id ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-100 bg-white"}`}>
                  <div className="font-semibold">{k.name}</div><div className={`text-xs ${k.id === c.id ? "text-indigo-100" : "text-slate-500"}`}>{k.class}</div>
                </button>
              ))}
            </div>
          )}
          <ReportHistory sid={c.id} key={c.id} />
        </>
      )}
    </div>
  );
}

export default function ReportCards() {
  const { has } = useAuth();
  const staff = has("institution_admin", "principal", "teacher", "campus_admin");
  return staff || !has("parent", "student") ? <StaffReportCards /> : <FamilyReportCards />;
}

function StaffReportCards() {
  const { cfg, sortedSections, sectionLabel, currentYear } = useConfig();
  const { has } = useAuth();
  const manager = has("institution_admin", "principal");
  const [section, setSection] = useState("");
  const [year, setYear] = useState("");
  useEffect(() => {
    if (!section && sortedSections?.length) setSection(sortedSections[0].id);
  }, [section, sortedSections]);
  const [format, setFormat] = useState("CBSE");
  const [sel, setSel] = useState([]);
  const [busy, setBusy] = useState(false);
  const ay = year || currentYear?.id;
  const { data, mutate } = useApi(section && ay ? `/report-cards?section_id=${section}&academic_year_id=${ay}` : null);
  if (!cfg) return <Loader />;
  const gen = async () => {
    setBusy(true);
    try {
      const { data: r } = await api.post("/report-cards/generate", { section_id: section, academic_year_id: ay, format });
      toast.success(`${r.generated} report cards generated`);
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  const publish = async () => {
    try {
      const { data: r } = await api.post("/report-cards/publish", { ids: sel });
      toast.success(`${r.published} published · parents notified`);
      setSel([]);
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <div>
      <PageHeader eyebrow="Results" title="Report cards" subtitle="Generate from entered marks, add teacher or AI remarks, then publish to the parent portal." />
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Select value={section} onValueChange={setSection}><SelectTrigger data-testid="rc-section-select" className="h-10 w-44 rounded-xl bg-white"><SelectValue placeholder="Section" /></SelectTrigger>
          <SelectContent>{sortedSections.map((s) => <SelectItem key={s.id} value={s.id}>{sectionLabel(s.id)}</SelectItem>)}</SelectContent></Select>
        <Select value={ay} onValueChange={setYear}><SelectTrigger data-testid="rc-year-select" className="h-10 w-36 rounded-xl bg-white"><SelectValue placeholder="Year" /></SelectTrigger>
          <SelectContent>{cfg.academic_years.map((y) => <SelectItem key={y.id} value={y.id}>{y.name}</SelectItem>)}</SelectContent></Select>
        {manager && <>
          <Select value={format} onValueChange={setFormat}><SelectTrigger data-testid="rc-format-select" className="h-10 w-32 rounded-xl bg-white"><SelectValue /></SelectTrigger>
            <SelectContent><SelectItem value="CBSE">CBSE</SelectItem><SelectItem value="ICSE">ICSE</SelectItem></SelectContent></Select>
          <Button data-testid="rc-generate-btn" onClick={gen} disabled={!section || busy} className="rounded-xl bg-indigo-600">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RefreshCw className="mr-2 h-4 w-4" />} Generate</Button>
          <Button data-testid="rc-publish-btn" onClick={publish} disabled={!sel.length} variant="outline" className="rounded-xl border-emerald-300 text-emerald-700"><Send className="mr-2 h-4 w-4" /> Publish ({sel.length})</Button>
        </>}
      </div>
      <Panel testid="rc-list">
        {!section ? <Empty text="Choose a section" /> : !data ? <Loader /> : data.length === 0 ? <Empty text="No report cards yet for this section and year" /> : (
          <table className="w-full text-sm">
            <thead><tr className="border-b border-indigo-100 text-left text-xs uppercase tracking-wider text-slate-500">{manager && <th className="w-8" />}<th className="py-2">Roll</th><th>Student</th><th>Overall</th><th>Grade</th><th>Rank</th><th>Attendance</th><th>Remark</th><th>Status</th></tr></thead>
            <tbody>
              {data.map((c) => (
                <tr key={c.id} className="border-b border-indigo-50 hover:bg-indigo-50/40">
                  {manager && <td>{c.status !== "Published" && <Checkbox data-testid={`rc-select-${c.id}`} checked={sel.includes(c.id)} onCheckedChange={(v) => setSel(v ? [...sel, c.id] : sel.filter((x) => x !== c.id))} />}</td>}
                  <td className="py-2.5 text-slate-500">{c.roll_no}</td>
                  <td><Link to={`/app/report-cards/${c.id}`} data-testid={`rc-open-${c.id}`} className="font-semibold text-[#1e1b4b] hover:text-indigo-600">{c.student_name}</Link></td>
                  <td className="font-bold">{c.overall?.percentage ?? "—"}%</td><td>{c.overall?.grade}</td><td>{c.rank ?? "—"}</td><td>{c.attendance?.percentage ?? "—"}%</td>
                  <td className="text-xs">{c.ai_remark || c.teacher_remark ? "✓" : "—"}</td>
                  <td><StatusPill status={c.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  );
}
