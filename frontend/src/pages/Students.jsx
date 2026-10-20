import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Search, ArrowUpRight } from "lucide-react";
import { useApi, api, errMsg, useConfig, API } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Empty, Panel, Field, StatusPill } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

function Promote({ onDone }) {
  const { cfg, sortedSections, sectionLabel } = useConfig();
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ section_id: "", to_academic_year_id: "", to_grade_id: "" });
  const [res, setRes] = useState(null);
  const run = async () => {
    try {
      const { data } = await api.post("/students/promote", f);
      setRes(data);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); setRes(null); }}>
      <DialogTrigger asChild><Button data-testid="promote-btn" variant="outline" className="rounded-xl border-indigo-200"><ArrowUpRight className="mr-2 h-4 w-4" /> Bulk promotion</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Bulk promotion</DialogTitle></DialogHeader>
        <p className="text-xs text-slate-500">Uses the latest report card (any subject grade E = fail) and attendance. 1–2 failed subjects → compartment; more → detained. History is preserved.</p>
        {cfg && (
          <div className="grid gap-3">
            <Field label="From section"><Select value={f.section_id} onValueChange={(v) => setF({ ...f, section_id: v })}><SelectTrigger data-testid="promote-section-select"><SelectValue placeholder="Section" /></SelectTrigger><SelectContent>{sortedSections.map((s) => <SelectItem key={s.id} value={s.id}>{sectionLabel(s.id)}</SelectItem>)}</SelectContent></Select></Field>
            <Field label="To academic year"><Select value={f.to_academic_year_id} onValueChange={(v) => setF({ ...f, to_academic_year_id: v })}><SelectTrigger data-testid="promote-year-select"><SelectValue placeholder="Year" /></SelectTrigger><SelectContent>{cfg.academic_years.map((y) => <SelectItem key={y.id} value={y.id}>{y.name}</SelectItem>)}</SelectContent></Select></Field>
            <Field label="To grade"><Select value={f.to_grade_id} onValueChange={(v) => setF({ ...f, to_grade_id: v })}><SelectTrigger data-testid="promote-grade-select"><SelectValue placeholder="Grade" /></SelectTrigger><SelectContent>{cfg.grades.map((g) => <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>)}</SelectContent></Select></Field>
            <Button data-testid="promote-run-btn" onClick={run} disabled={!f.section_id || !f.to_academic_year_id || !f.to_grade_id} className="bg-indigo-600">Run promotion</Button>
          </div>
        )}
        {res && (
          <div data-testid="promote-result" className="grid gap-2 text-sm">
            {Object.entries(res).map(([k, v]) => <div key={k}><b className="capitalize">{k}</b> ({v.length}): <span className="text-slate-600">{v.join(", ") || "—"}</span></div>)}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

export default function Students() {
  const { sortedSections, sectionLabel } = useConfig();
  const { has } = useAuth();
  const [section, setSection] = useState("all");
  const [q, setQ] = useState("");
  const qs = new URLSearchParams({ ...(section !== "all" && { section_id: section }), ...(q && { q }) }).toString();
  const { data, mutate } = useApi(`/students${qs ? `?${qs}` : ""}`);
  return (
    <div>
      <PageHeader eyebrow="Student Information System" title="Students" subtitle="One student ID across every academic year. Open a profile for the full 360° view."
        actions={has("institution_admin", "principal") && <>
          {has("institution_admin") && <a href={`${API}/export/students.csv`} data-testid="export-students-btn"><Button variant="outline" className="rounded-xl border-indigo-200">Export CSV (no health data)</Button></a>}
          <Promote onDone={mutate} />
        </>} />
      <Panel>
        <div className="mb-4 flex flex-wrap gap-3">
          <div className="relative"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><Input data-testid="student-search-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name or admission no." className="h-10 w-64 rounded-xl pl-9" /></div>
          <Select value={section} onValueChange={setSection}>
            <SelectTrigger data-testid="student-section-filter" className="h-10 w-48 rounded-xl"><SelectValue /></SelectTrigger>
            <SelectContent><SelectItem value="all">All sections</SelectItem>{(sortedSections || []).map((s) => <SelectItem key={s.id} value={s.id}>{sectionLabel(s.id)}</SelectItem>)}</SelectContent>
          </Select>
        </div>
        {!data ? <Loader /> : data.length === 0 ? <Empty text="No students found" /> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm" data-testid="students-table">
              <thead><tr className="border-b border-indigo-100 text-left text-xs uppercase tracking-wider text-slate-500"><th className="py-2">Roll</th><th>Name</th><th>Admission no.</th><th>Class</th><th>Parent</th><th>Status</th></tr></thead>
              <tbody>
                {data.map((s) => (
                  <tr key={s.id} className="border-b border-indigo-50 hover:bg-indigo-50/40">
                    <td className="py-2.5 text-slate-500">{s.current?.roll_no}</td>
                    <td><Link to={`/app/students/${s.id}`} data-testid={`student-link-${s.id}`} className="font-semibold text-[#1e1b4b] hover:text-indigo-600">{s.name}</Link></td>
                    <td className="font-mono-ui text-xs">{s.admission_no}</td>
                    <td>{sectionLabel(s.current?.section_id)}</td>
                    <td className="text-slate-600">{s.parent_name}</td>
                    <td>{s.promotion_flag ? <span className="text-xs font-semibold text-amber-700">{s.promotion_flag}</span> : <StatusPill status={s.status} />}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
