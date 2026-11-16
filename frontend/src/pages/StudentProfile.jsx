import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, CheckCircle2, Circle, Printer, Plus, ShieldCheck, History, Trash2 } from "lucide-react";
import { useApi, api, errMsg, assetUrl } from "@/lib/api";
import { ActivitiesPanel } from "@/components/StudentExtras";
import HealthRecords from "@/components/HealthRecords";
import ReportHistory from "@/components/ReportHistory";
import { CertificatesPanel, ConsentPanel } from "@/components/Certificates";
import { TransportStudentCard } from "@/pages/Transport";
import { useNavigate } from "react-router-dom";

function PeriodSummary({ sid }) {
  const { data, error } = useApi(`/timetable/period-attendance/student/${sid}`, { shouldRetryOnError: false });
  return (
    <Panel title="Period-wise attendance by subject" testid="period-summary">
      {error ? <Empty text="Not available for your role" /> : !data ? <Loader /> : data.length === 0 ? <Empty text="No period-wise attendance yet" /> : (
        <table className="w-full text-xs"><thead><tr className="text-left text-slate-500"><th className="py-1">Subject</th><th>Present</th><th>Late</th><th>Absent</th><th className="text-right">%</th></tr></thead>
          <tbody>{data.map((o) => <tr key={o.subject} className="border-t border-indigo-50"><td className="py-1">{o.subject}</td><td>{o.Present}</td><td>{o.Late}</td><td className="text-rose-600">{o.Absent}</td><td className="text-right font-bold">{o.percentage ?? "—"}</td></tr>)}</tbody></table>
      )}
    </Panel>
  );
}

function StatusActions({ s, reload }) {
  const navigate = useNavigate();
  const markLeft = async () => {
    if (!window.confirm(`Mark ${s.name} as Left? History is kept.`)) return;
    await api.patch(`/students/${s.id}`, { status: "Left" }).catch((e) => toast.error(errMsg(e)));
    reload();
  };
  const readmit = async () => {
    try {
      const { data } = await api.post(`/admissions/readmit/${s.id}`);
      toast.success(`Re-admission application ${data.ref} created with the same student ID`);
      navigate(`/app/admissions/${data.id}`);
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return s.status === "Active"
    ? <Button variant="outline" data-testid="mark-left-btn" onClick={markLeft} className="rounded-xl">Mark as left</Button>
    : <Button data-testid="readmit-btn" onClick={readmit} className="rounded-xl bg-[#fde047] text-[#1e1b4b] hover:bg-yellow-300">Re-admit (same ID)</Button>;
}
import { useAuth } from "@/context/AuthContext";
import { Loader, Panel, StatusPill, Field, Empty, fmtDate, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const TL_COLOR = { admission: "bg-indigo-600", enrolment: "bg-emerald-500", previous: "bg-amber-500", leave: "bg-violet-500", report: "bg-sky-500" };

function Overview({ s, canManage, reload }) {
  const toggle = async (i) => {
    await api.post(`/students/${s.id}/onboarding/${i}`).catch((e) => toast.error(errMsg(e)));
    reload();
  };
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Panel title="Journey timeline" className="lg:col-span-2" testid="student-timeline">
        <ol className="relative ml-2 border-l-2 border-indigo-100">
          {s.timeline.map((t, i) => (
            <li key={i} className="mb-4 ml-4">
              <span className={`absolute -left-[7px] mt-1 h-3 w-3 rounded-full ${TL_COLOR[t.type]}`} />
              <div className="text-sm font-medium">{t.title}</div><div className="text-xs text-slate-400">{String(t.at).slice(0, 10)}</div>
            </li>
          ))}
        </ol>
      </Panel>
      <Panel title="Onboarding checklist" testid="student-onboarding">
        {(s.onboarding || []).map((o, i) => (
          <button key={o.item} disabled={!canManage} onClick={() => toggle(i)} data-testid={`onboarding-item-${i}`} className="flex w-full items-center gap-2 py-1.5 text-left text-sm disabled:cursor-default">
            {o.done ? <CheckCircle2 className="h-4 w-4 text-emerald-500" /> : <Circle className="h-4 w-4 text-slate-300" />}<span className={o.done ? "text-slate-500 line-through" : ""}>{o.item}</span>
          </button>
        ))}
      </Panel>
    </div>
  );
}

function Personal({ s, canManage, reload }) {
  const rows = [["Date of birth", s.dob], ["Gender", s.gender], ["Blood group", s.blood_group], ["Mother tongue", s.mother_tongue], ["Nationality", s.nationality], ["House", s.house],
    ["Parent / guardian", s.parent_name], ["Parent mobile", s.parent_mobile], ["Parent email", s.parent_email || "—"], ["Emergency contact", s.emergency_contact], ["Address", s.address], ["Admission date", s.admission_date], ["Student ID", s.student_code],
    ["Father", s.father_name && `${s.father_name} · ${s.father_occupation || ""}`], ["Father mobile", s.father_mobile], ["Mother", s.mother_name && `${s.mother_name} · ${s.mother_occupation || ""}`], ["Mother mobile", s.mother_mobile],
    ["Category", s.category], ["Religion", s.religion], ["Aadhaar", s.aadhaar_masked], ["Identification mark", s.identification_mark], ["Transport", [s.transport_mode, s.bus_route].filter(Boolean).join(" · ")],
    ["Previous school", s.previous_school], ["Annual family income", s.annual_income_band]];
  const editApaar = async () => {
    const v = window.prompt("APAAR ID (12 digits):", s.apaar_id || "");
    if (v === null) return;
    try {
      await api.patch(`/students/${s.id}`, { apaar_id: v.trim() });
      toast.success("APAAR ID saved");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="Personal & family" testid="student-personal">
      <div className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-3">{rows.map(([l, v]) => <div key={l}><div className="text-xs text-slate-500">{l}</div><div className="font-medium">{v || "—"}</div></div>)}
        <div><div className="text-xs text-slate-500">APAAR ID</div><div className="font-mono-ui font-medium" data-testid="student-apaar">{s.apaar_id || "—"} {canManage && <button onClick={editApaar} className="ml-1 text-xs font-semibold text-indigo-600" data-testid="edit-apaar-btn">Edit</button>}</div></div>
      </div>
      {"medical" in s && <div className="mt-5 rounded-xl border border-rose-100 bg-rose-50/50 p-4 text-sm" data-testid="student-medical"><div className="flex items-center gap-1 text-xs font-semibold text-rose-700"><ShieldCheck className="h-3 w-3" /> Medical (restricted — admin/principal only)</div>{s.medical || "No known conditions"}</div>}
      <PickupPersons s={s} canManage={canManage} reload={reload} />
    </Panel>
  );
}

function PickupPersons({ s, canManage, reload }) {
  const list = s.authorised_pickup || [];
  const add = async () => {
    const v = window.prompt("Authorised pickup person — enter as  Name | Relation | Phone");
    if (!v) return;
    const [name, relation, phone] = v.split("|").map((x) => (x || "").trim());
    if (!name) return toast.error("Name is required");
    try { await api.patch(`/students/${s.id}`, { authorised_pickup: [...list, { name, relation: relation || "", phone: phone || "" }] }); toast.success("Pickup person added"); reload(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  const remove = async (i) => { try { await api.patch(`/students/${s.id}`, { authorised_pickup: list.filter((_, j) => j !== i) }); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="mt-5" data-testid="pickup-persons">
      <div className="mb-2 flex items-center justify-between"><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Authorised pickup persons</div>{canManage && <button onClick={add} data-testid="add-pickup-btn" className="text-xs font-semibold text-indigo-600">+ Add</button>}</div>
      {list.length === 0 ? <div className="text-sm text-slate-400">None listed</div> : (
        <div className="grid gap-2 sm:grid-cols-2">{list.map((pk, i) => (
          <div key={i} className="flex items-center justify-between rounded-lg border border-indigo-100 px-3 py-2 text-sm" data-testid={`pickup-${i}`}>
            <span><b>{pk.name}</b> <span className="text-xs text-slate-400">{[pk.relation, pk.phone].filter(Boolean).join(" · ")}</span></span>
            {canManage && <button onClick={() => remove(i)} data-testid={`pickup-del-${i}`} className="text-slate-400 hover:text-rose-600"><Trash2 className="h-3.5 w-3.5" /></button>}
          </div>))}</div>
      )}
    </div>
  );
}

function DocumentsTab({ sid }) {
  const { data } = useApi("/forms/requests");
  if (!data) return <Loader />;
  const rows = data.requests.filter((r) => r.student_id === sid);
  return (
    <Panel title="Document & certificate requests" testid="profile-documents">
      {rows.length === 0 ? <Empty text="No requests" /> : rows.map((r) => (
        <div key={r.id} className="flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0" data-testid={`doc-${r.id}`}>
          <span><b>{r.type}</b> <span className="text-xs text-slate-400">{fmtDate(r.created_at)}</span>{r.document_url && <a href={assetUrl(r.document_url)} target="_blank" rel="noreferrer" className="ml-2 text-xs font-semibold text-indigo-600">View document</a>}</span>
          <StatusPill status={r.status} />
        </div>
      ))}
    </Panel>
  );
}

function LibraryTab({ sid }) {
  const { data } = useApi(`/library/loans?student_id=${sid}`);
  if (!data) return <Loader />;
  return (
    <Panel title="Library — borrowing history" testid="profile-library">
      {data.length === 0 ? <Empty text="No library activity" /> : (
        <table className="w-full text-sm"><thead><tr className="text-left text-xs text-slate-500"><th className="py-1">Book</th><th>Issued</th><th>Due</th><th>Status</th><th>Fine</th></tr></thead>
          <tbody>{data.map((l) => <tr key={l.id} className="border-t border-indigo-50"><td className="py-2 font-medium">{l.book_title}</td><td>{l.issued_on}</td><td>{l.due_date}</td><td><StatusPill status={l.status} /></td><td>{l.fine ? `₹${l.fine}` : "—"}</td></tr>)}</tbody></table>
      )}
    </Panel>
  );
}

function Academic({ s }) {
  const [ay, setAy] = useState(s.current.academic_year_id);
  const e = s.enrolments.find((x) => x.academic_year_id === ay) || s.enrolments[s.enrolments.length - 1];
  const { data } = useApi(`/attendance/student/${s.id}?academic_year_id=${ay}`);
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <span className="text-sm text-slate-500">Academic year</span>
        <Select value={ay} onValueChange={setAy}>
          <SelectTrigger className="w-40 rounded-xl bg-white" data-testid="year-selector"><SelectValue /></SelectTrigger>
          <SelectContent>{s.enrolments.map((x) => <SelectItem key={x.academic_year_id} value={x.academic_year_id}>{x.academic_year}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <div className="grid gap-4 sm:grid-cols-4" data-testid="year-summary">
        {[["Class", `${e.grade_name}-${e.section_name}`], ["Roll no.", e.roll_no], ["Class teacher", e.class_teacher || "—"], ["Attendance", e.attendance?.percentage != null ? `${e.attendance.percentage}%` : "—"]].map(([l, v]) => (
          <div key={l} className="surface p-4"><div className="text-xs text-slate-500">{l}</div><div className="font-display text-lg font-bold text-[#1e1b4b]">{v}</div></div>
        ))}
      </div>
      <div className="flex items-center gap-2 text-sm">Status: <StatusPill status={e.status} /> {e.compartment_subjects && <span className="text-xs text-amber-700">({e.compartment_subjects.join(", ")})</span>}</div>
      <Panel title="Monthly attendance" testid="monthly-attendance">
        {!data ? <Loader /> : data.months.length === 0 ? <Empty text="No attendance for this year" /> : (
          <table className="w-full text-sm"><thead><tr className="text-left text-xs text-slate-500"><th className="py-1">Month</th><th>Present</th><th>Absent</th><th>Late</th><th>Leave</th></tr></thead>
            <tbody>{data.months.map((m) => <tr key={m.month} className="border-t border-indigo-50"><td className="py-1.5">{m.month}</td><td>{m.Present || 0}</td><td className="text-rose-600">{m.Absent || 0}</td><td>{m.Late || 0}</td><td>{m.Leave || 0}</td></tr>)}</tbody></table>
        )}
      </Panel>
      <Panel title="Report cards" testid="student-report-cards">
        {s.report_cards.length === 0 ? <Empty text="No report cards" /> : s.report_cards.map((r) => (
          <Link key={r.id} to={`/app/report-cards/${r.id}`} className="lift mb-2 flex items-center justify-between rounded-xl border border-indigo-100 px-4 py-3" data-testid={`student-rc-${r.id}`}>
            <span className="font-semibold">{r.academic_year} · {r.format}</span><span className="flex items-center gap-3"><StatusPill status={r.status} /><b>{r.overall?.percentage}%</b></span>
          </Link>
        ))}
      </Panel>
    </div>
  );
}

function Previous({ s, canManage, reload }) {
  const [f, setF] = useState({ school: "", board: "", academic_year: "", grade: "", record_type: "Report card", source: "Manual entry", details: "", percentage: "" });
  const add = async () => {
    try {
      await api.post(`/students/${s.id}/previous-records`, { ...f, percentage: f.percentage === "" ? null : Number(f.percentage) });
      toast.success("Record added as Unverified");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const verify = async (rid) => {
    await api.post(`/students/${s.id}/previous-records/${rid}/verify`).catch((e) => toast.error(errMsg(e)));
    reload();
  };
  return (
    <div className="space-y-6">
      <Panel title="Previous school records" testid="previous-records">
        {s.previous_records.length === 0 ? <Empty text="No historical records" /> : (
          <table className="w-full text-sm"><thead><tr className="text-left text-xs text-slate-500"><th className="py-1">Year</th><th>Grade</th><th>School</th><th>Type</th><th>%</th><th>Source</th><th>Verification</th><th /></tr></thead>
            <tbody>{s.previous_records.map((r) => (
              <tr key={r.id} className="border-t border-indigo-50" data-testid={`prev-record-${r.id}`}>
                <td className="py-2">{r.academic_year}</td><td>{r.grade}</td><td>{r.school}<div className="text-[10px] text-slate-400">{r.board}</div></td><td>{r.record_type}</td><td>{r.percentage ?? "—"}</td>
                <td><span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold">{r.source}</span></td><td><StatusPill status={r.verification} /></td>
                <td>{canManage && r.verification !== "Verified" && <Button size="sm" variant="outline" onClick={() => verify(r.id)} data-testid={`verify-record-${r.id}`}>Verify</Button>}</td>
              </tr>))}</tbody></table>
        )}
      </Panel>
      {canManage && (
        <Panel title="Add historical record" testid="add-previous-record">
          <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {[["school", "School"], ["board", "Board"], ["academic_year", "Academic year"], ["grade", "Grade"], ["percentage", "Percentage"], ["details", "Notes"]].map(([k, l]) => <Field key={k} label={l}><Input data-testid={`prev-${k}-input`} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></Field>)}
            <Field label="Source"><Select value={f.source} onValueChange={(v) => setF({ ...f, source: v })}><SelectTrigger data-testid="prev-source-select"><SelectValue /></SelectTrigger><SelectContent>{["Manual entry", "Imported", "Uploaded document"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select></Field>
            <Button data-testid="prev-add-btn" onClick={add} disabled={!f.school || !f.academic_year || !f.grade} className="self-end bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> Add record</Button>
          </div>
        </Panel>
      )}
    </div>
  );
}

function Comms({ s }) {
  return (
    <Panel title="Communication trail" testid="student-comms">
      {s.communications.length === 0 ? <Empty /> : s.communications.map((c) => (
        <div key={c.id} className="border-b border-indigo-50 py-2.5 text-sm last:border-0"><span className="mr-2 rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-bold uppercase text-indigo-700">{c.channel}</span>{c.message}
          <div className="text-[10px] text-slate-400">{fmtDateTime(c.created_at)} · to {c.to || "—"} · {c.status}</div></div>
      ))}
    </Panel>
  );
}

function TCDialog({ sid }) {
  const [tc, setTc] = useState(null);
  const load = async () => setTc((await api.get(`/students/${sid}/transfer-certificate`)).data);
  return (
    <Dialog onOpenChange={(o) => o && load()}>
      <DialogTrigger asChild><Button variant="outline" data-testid="tc-btn" className="rounded-xl"><Printer className="mr-2 h-4 w-4" /> Transfer certificate</Button></DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogHeader className="no-print"><DialogTitle>Transfer certificate</DialogTitle></DialogHeader>
        {!tc ? <Loader /> : (
          <div className="print-area border-2 border-[#1e1b4b] p-8 text-sm" data-testid="tc-document">
            <div className="text-center"><div className="font-display text-xl font-extrabold">{tc.institution}</div><div className="text-xs">{tc.address} · Affiliated to {tc.board}</div><div className="mt-3 text-base font-bold underline">TRANSFER CERTIFICATE</div></div>
            <div className="mt-2 flex justify-between text-xs"><span>TC No: {tc.tc_no}</span><span>Date: {fmtDate(tc.issued_on)}</span></div>
            <div className="mt-5 grid gap-2">{[["Name of student", tc.student], ["Admission no.", tc.admission_no], ["Date of birth", tc.dob], ["Parent / guardian", tc.parent_name], ["Date of admission", tc.admission_date], ["Class last studied", tc.last_class], ["Academic year", tc.academic_year], ["General conduct", tc.conduct]].map(([l, v]) => <div key={l} className="flex border-b border-dotted border-slate-300 py-1"><span className="w-48 text-slate-600">{l}</span><b>{v}</b></div>)}</div>
            <div className="mt-12 flex justify-between text-xs"><span>Class teacher</span><span>Principal</span></div>
          </div>
        )}
        <Button className="no-print bg-indigo-600" onClick={() => window.print()} data-testid="tc-print-btn">Print</Button>
      </DialogContent>
    </Dialog>
  );
}

export default function StudentProfile() {
  const { id } = useParams();
  const { data: s, mutate } = useApi(`/students/${id}`);
  const { has } = useAuth();
  if (!s) return <Loader />;
  const canManage = has("institution_admin", "principal");
  const cur = s.enrolments[s.enrolments.length - 1];
  return (
    <div>
      <Link to="/app/students" className="mb-4 inline-flex items-center gap-1 text-sm text-indigo-600" data-testid="back-to-students"><ArrowLeft className="h-4 w-4" /> Students</Link>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-3xl bg-[#1e1b4b] p-6 text-white">
        <div className="flex items-center gap-4">
          <div className="grid h-16 w-16 place-items-center rounded-2xl bg-indigo-500 font-display text-2xl font-extrabold">{s.name[0]}</div>
          <div>
            <h1 className="text-2xl font-extrabold" data-testid="student-name">{s.name}</h1>
            <div className="text-sm text-indigo-200">{cur.grade_name}-{cur.section_name} · Roll {cur.roll_no} · <span className="font-mono-ui">{s.admission_no}</span></div>
            <div className="mt-1 flex items-center gap-1 text-xs text-indigo-300"><History className="h-3 w-3" /> {s.enrolments.length} academic year(s) · {s.previous_records.length} previous-school record(s)</div>
          </div>
        </div>
        {canManage && <div className="flex gap-2"><StatusActions s={s} reload={mutate} /><TCDialog sid={s.id} /></div>}
      </div>
      <Tabs defaultValue="overview">
        <TabsList className="mb-6 flex h-auto flex-wrap justify-start bg-white p-1">
          {[["overview", "Overview"], ["personal", "Personal & family"], ["academic", "Academic history"], ["report-cards", "Report cards"], ["previous", "Previous school"], ["health", "Health & activities"], ["documents", "Documents"], ["library", "Library"], ["transport", "Transport"], ["certificates", "Certificates"], ["comms", "Communication"]].map(([v, l]) => (
            <TabsTrigger key={v} value={v} data-testid={`profile-tab-${v}`} className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">{l}</TabsTrigger>
          ))}
        </TabsList>
        <TabsContent value="overview"><Overview s={s} canManage={canManage} reload={mutate} /></TabsContent>
        <TabsContent value="personal"><Personal s={s} canManage={canManage || has("campus_admin")} reload={mutate} /></TabsContent>
        <TabsContent value="academic"><Academic s={s} /></TabsContent>
        <TabsContent value="report-cards"><ReportHistory sid={s.id} /></TabsContent>
        <TabsContent value="previous"><Previous s={s} canManage={canManage} reload={mutate} /></TabsContent>
        <TabsContent value="health" className="grid gap-6 lg:grid-cols-2"><div className="lg:col-span-2"><HealthRecords sid={s.id} /></div><PeriodSummary sid={s.id} /><div className="lg:col-span-2"><ActivitiesPanel sid={s.id} canRecord={canManage || has("teacher")} /></div></TabsContent>
        <TabsContent value="documents"><DocumentsTab sid={s.id} /></TabsContent>
        <TabsContent value="library"><LibraryTab sid={s.id} /></TabsContent>
        <TabsContent value="transport"><Panel title="Transport" testid="profile-transport"><TransportStudentCard sid={s.id} /></Panel></TabsContent>
        <TabsContent value="certificates"><CertificatesPanel sid={s.id} canIssue={canManage || has("campus_admin")} /></TabsContent>
        <TabsContent value="comms" className="grid gap-6 lg:grid-cols-3"><div className="lg:col-span-2"><Comms s={s} /></div>{(canManage || has("campus_admin")) && <ConsentPanel sid={s.id} />}</TabsContent>
      </Tabs>
    </div>
  );
}
