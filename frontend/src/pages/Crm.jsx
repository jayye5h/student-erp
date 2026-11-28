import { useState, useMemo } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { QRCodeSVG } from "qrcode.react";
import { UserPlus, AlarmClock, AlertTriangle, Trophy, Percent, Inbox, Upload, Plus, GripVertical, Trash2, Copy, Download, Printer, LayoutGrid, List as ListIcon, Table2 } from "lucide-react";
import { useApi, api, errMsg, API } from "@/lib/api";
import { PageHeader, StatCard, Panel, Loader, Empty, Field, fmtDate, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { HealthForm as FormDialog } from "@/components/HealthRecords";

const ORIGIN = window.location.origin;
export const STAGE_TONE = (k) => (k === "student_created" ? "bg-emerald-100 text-emerald-800" : ["waitlisted"].includes(k) ? "bg-amber-100 text-amber-800" : ["not_selected", "declined", "withdrawn", "lost"].includes(k) ? "bg-rose-100 text-rose-700" : "bg-indigo-50 text-indigo-700");

function Sel({ value, onChange, items, placeholder, testid }) {
  return (
    <select data-testid={testid} value={value} onChange={(e) => onChange(e.target.value)} className="h-9 rounded-lg border border-indigo-100 bg-white px-2 text-sm">
      <option value="">{placeholder}</option>{items.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );
}

export function LeadDashboard() {
  const { data, error } = useApi("/crm/dashboard");
  if (error) return <div className="p-10 text-sm text-slate-500" data-testid="crm-no-access">You don't have access to Admissions.</div>;
  if (!data) return <Loader />;
  const k = data.kpis;
  return (
    <div>
      <PageHeader eyebrow="Admissions" title="Lead dashboard" subtitle={data.scope === "mine" ? "Your leads, follow-ups and SLA alerts" : "Every open lead, follow-up and SLA alert across counsellors"}
        actions={<Link to="/app/crm/applicants"><Button className="bg-indigo-600" data-testid="crm-go-applicants">All applicants</Button></Link>} />
      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-6">
        <StatCard testid="crm-kpi-open" label="Open leads" value={k.open} icon={Inbox} />
        <StatCard testid="crm-kpi-new" label="New today" value={k.new_today} icon={UserPlus} tone="sky" />
        <StatCard testid="crm-kpi-followups" label="Follow-ups due" value={k.followups_due} icon={AlarmClock} tone="amber" />
        <StatCard testid="crm-kpi-overdue" label="Overdue follow-ups" value={k.overdue} icon={AlertTriangle} tone="rose" />
        <StatCard testid="crm-kpi-sla" label="SLA breaches" value={k.sla_breaches} icon={AlertTriangle} tone="rose" hint={`escalates to ${data.escalate_to}`} />
        <StatCard testid="crm-kpi-conv" label="Converted" value={`${k.won} · ${k.conversion}%`} icon={Trophy} tone="emerald" />
      </div>
      <Panel title="Pipeline" className="mb-5" testid="crm-pipeline">
        <div className="flex gap-2 overflow-x-auto pb-1">
          {data.stages.map((s) => (
            <Link key={s.key} to={`/app/crm/applicants?stage=${s.key}`} className="min-w-[110px] rounded-xl border border-indigo-100 px-3 py-2 hover:bg-indigo-50">
              <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">{s.label}</div><div className="font-display text-xl font-extrabold text-[#1e1b4b]">{data.by_stage[s.key] || 0}</div>
            </Link>
          ))}
        </div>
      </Panel>
      <div className="grid gap-5 lg:grid-cols-3">
        <Panel title="Follow-ups" testid="crm-followups">
          {data.followups.length === 0 ? <Empty text="No follow-ups" /> : data.followups.map((f) => (
            <Link key={f.id} to={`/app/crm/applicants/${f.applicant_id}`} className="flex items-start justify-between border-b border-indigo-50 py-2 text-xs last:border-0">
              <span><b>{f.student}</b> <span className="text-slate-400">{f.app_no}</span><div className="text-slate-600">{f.note}</div></span>
              <span className={f.overdue ? "font-semibold text-rose-600" : "text-slate-500"}>{fmtDateTime(f.due_at)}</span>
            </Link>
          ))}
        </Panel>
        <Panel title="SLA breaches" testid="crm-breaches">
          {data.breaches.length === 0 ? <Empty text="All leads within SLA" /> : data.breaches.map((a) => (
            <Link key={a.id} to={`/app/crm/applicants/${a.id}`} className="flex justify-between border-b border-indigo-50 py-2 text-xs last:border-0">
              <span><b>{a.student.name}</b><div className="text-slate-500">{a.counsellor || "Unassigned"}</div></span>
              <span className="text-right text-rose-600">{a.sla.days_in_stage}d in stage<div className="text-[10px] text-slate-400">SLA {a.sla.sla_days}d</div></span>
            </Link>
          ))}
        </Panel>
        <Panel title="Stuck leads (no activity)" testid="crm-stuck">
          {data.stuck.length === 0 ? <Empty text="No stuck leads" /> : data.stuck.map((a) => (
            <Link key={a.id} to={`/app/crm/applicants/${a.id}`} className="flex justify-between border-b border-indigo-50 py-2 text-xs last:border-0">
              <span><b>{a.student.name}</b> · {a.grade_name}</span><span className="text-amber-700">last update {fmtDate(a.updated_at)}</span>
            </Link>
          ))}
        </Panel>
      </div>
    </div>
  );
}

export function Applicants() {
  const qs = new URLSearchParams(window.location.search);
  const [f, setF] = useState({ stage: qs.get("stage") || "", grade_id: "", source: "", counsellor_id: "", q: "", date_from: "", date_to: "" });
  const [view, setView] = useState("kanban");
  const query = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  const { data, mutate } = useApi(`/crm/applicants?${query}`);
  const { data: cfg } = useApi("/config/all");
  const nav = useNavigate();
  const counsellors = useMemo(() => [...new Map((data?.applicants || []).filter((a) => a.counsellor_id).map((a) => [a.counsellor_id, a.counsellor])).entries()], [data]);
  if (!data) return <Loader />;
  const grades = (cfg?.grades || []).map((g) => [g.id, g.name]);
  const importCsv = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const fd = new FormData(); fd.append("file", file);
    try { const { data: r } = await api.post("/crm/applicants/import", fd); toast.success(`${r.created} created, ${r.duplicates} duplicates merged`); r.errors.forEach((x) => toast.error(x)); mutate(); } catch (er) { toast.error(errMsg(er)); }
  };
  const cols = [...data.stages, ...Object.entries(data.closed).map(([key, label]) => ({ key, label }))];
  const Card = ({ a }) => (
    <button onClick={() => nav(`/app/crm/applicants/${a.id}`)} data-testid={`crm-card-${a.id}`} className="w-full rounded-xl border border-indigo-100 bg-white p-2.5 text-left text-xs shadow-sm hover:border-indigo-300">
      <div className="flex items-center justify-between"><b className="text-[13px]">{a.student.name}</b>{a.sla.breached && <AlertTriangle className="h-3.5 w-3.5 text-rose-500" />}</div>
      <div className="text-slate-500">{a.app_no} · {a.grade_name}</div>
      <div className="mt-1 flex justify-between text-[10px] text-slate-400"><span>{a.source}</span><span>{a.counsellor || "Unassigned"}</span></div>
    </button>
  );
  return (
    <div>
      <PageHeader eyebrow="Admissions" title="All applicants" subtitle="Applicants stay here until payment completes — then they become students and move to Student Adoption."
        actions={<div className="flex gap-2">
          <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-indigo-200 px-3 py-2 text-sm font-medium text-indigo-700"><Upload className="h-4 w-4" /> CSV<input type="file" accept=".csv" hidden onChange={importCsv} data-testid="crm-import" /></label>
          <FormDialog testid="crm-new" title="New applicant (walk-in / phone / referral)" trigger={<Button className="bg-indigo-600" data-testid="crm-new-btn"><Plus className="mr-1 h-4 w-4" /> New applicant</Button>}
            onSubmit={async (v) => { const { data: r } = await api.post("/crm/applicants", { ...v, grade_id: (cfg?.grades || []).find((g) => g.name === v.grade)?.id }); toast.success(r.duplicate ? "Duplicate — merged into existing applicant" : `Created ${r.app_no}`); mutate(); }}
            fields={[{ key: "student_name", label: "Student name" }, { key: "dob", label: "Date of birth", type: "date" }, { key: "grade", label: "Grade", options: grades.map((g) => g[1]) },
              { key: "gender", label: "Gender", options: ["Female", "Male", "Other"] }, { key: "parent_name", label: "Parent name" }, { key: "phone", label: "Phone" }, { key: "email", label: "Email" },
              { key: "source", label: "Source", options: data.sources, default: "Walk-in" }, { key: "referred_by", label: "Referred by (partner / parent)", wide: true }]} />
        </div>} />
      <div className="mb-4 flex flex-wrap items-center gap-2" data-testid="crm-filters">
        <Input placeholder="Search name, app no, phone" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} className="h-9 w-56" data-testid="crm-search" />
        <Sel testid="crm-f-stage" value={f.stage} onChange={(v) => setF({ ...f, stage: v })} items={cols.map((c) => [c.key, c.label])} placeholder="All stages" />
        <Sel testid="crm-f-grade" value={f.grade_id} onChange={(v) => setF({ ...f, grade_id: v })} items={grades} placeholder="All grades" />
        <Sel testid="crm-f-source" value={f.source} onChange={(v) => setF({ ...f, source: v })} items={data.sources.map((s) => [s, s])} placeholder="All sources" />
        <Sel testid="crm-f-counsellor" value={f.counsellor_id} onChange={(v) => setF({ ...f, counsellor_id: v })} items={counsellors} placeholder="All counsellors" />
        <Input type="date" className="h-9 w-36" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value })} /><Input type="date" className="h-9 w-36" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value })} />
        <div className="ml-auto flex rounded-lg border border-indigo-100 p-0.5">
          {[["kanban", LayoutGrid], ["list", ListIcon], ["table", Table2]].map(([v, I]) => <button key={v} data-testid={`crm-view-${v}`} onClick={() => setView(v)} className={`rounded-md p-1.5 ${view === v ? "bg-indigo-600 text-white" : "text-slate-500"}`}><I className="h-4 w-4" /></button>)}
        </div>
      </div>
      {data.applicants.length === 0 ? <Empty text="No applicants match" /> : view === "kanban" ? (
        <div className="flex gap-3 overflow-x-auto pb-3" data-testid="crm-kanban">
          {cols.filter((c) => !f.stage || c.key === f.stage).map((c) => {
            const list = data.applicants.filter((a) => a.stage === c.key);
            return (
              <div key={c.key} className="w-60 shrink-0 rounded-2xl bg-indigo-50/60 p-2">
                <div className="mb-2 flex justify-between px-1 text-[11px] font-bold uppercase tracking-wide text-slate-600"><span>{c.label}</span><span>{list.length}</span></div>
                <div className="space-y-2">{list.map((a) => <Card key={a.id} a={a} />)}</div>
              </div>
            );
          })}
        </div>
      ) : view === "list" ? (
        <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3" data-testid="crm-list">{data.applicants.map((a) => <Card key={a.id} a={a} />)}</div>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-indigo-100 bg-white" data-testid="crm-table">
          <table className="w-full text-xs">
            <thead><tr className="border-b border-indigo-100 text-left text-[11px] uppercase text-slate-500">{["App no", "Student", "Grade", "Parent", "Phone", "Source", "Counsellor", "Stage", "Days in stage", "Docs", "Created"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr></thead>
            <tbody>{data.applicants.map((a) => (
              <tr key={a.id} onClick={() => nav(`/app/crm/applicants/${a.id}`)} className="cursor-pointer border-b border-indigo-50 hover:bg-indigo-50/40">
                <td className="px-3 py-2">{a.app_no}</td><td className="px-3 font-semibold">{a.student.name}</td><td className="px-3">{a.grade_name}</td><td className="px-3">{a.parent_name}</td><td className="px-3">{a.phone}</td>
                <td className="px-3">{a.source}</td><td className="px-3">{a.counsellor || "—"}</td><td className="px-3"><span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${STAGE_TONE(a.stage)}`}>{cols.find((c) => c.key === a.stage)?.label}</span></td>
                <td className={`px-3 ${a.sla.breached ? "font-semibold text-rose-600" : ""}`}>{a.sla.days_in_stage}</td><td className="px-3">{a.docs_done}/{a.documents.length}</td><td className="px-3">{fmtDate(a.created_at)}</td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function InterviewCalendar() {
  const [start, setStart] = useState("");
  const { data } = useApi(`/crm/interviews${start ? `?start=${start}` : ""}`);
  if (!data) return <Loader />;
  const days = [...Array(14)].map((_, i) => { const d = new Date(data.start); d.setDate(d.getDate() + i); return d.toISOString().slice(0, 10); });
  const shift = (n) => { const d = new Date(data.start); d.setDate(d.getDate() + n); setStart(d.toISOString().slice(0, 10)); };
  return (
    <div>
      <PageHeader eyebrow="Admissions" title="Interview calendar" subtitle="Two weeks of scheduled interactions" actions={<div className="flex gap-2"><Button variant="outline" onClick={() => shift(-14)}>← Earlier</Button><Button variant="outline" onClick={() => shift(14)} data-testid="iv-next">Later →</Button></div>} />
      <div className="grid gap-2 md:grid-cols-7" data-testid="iv-calendar">
        {days.map((d) => {
          const list = data.interviews.filter((x) => x.interview.date === d);
          return (
            <div key={d} className={`min-h-[110px] rounded-xl border p-2 ${d === new Date().toISOString().slice(0, 10) ? "border-indigo-400 bg-indigo-50/50" : "border-indigo-100 bg-white"}`}>
              <div className="mb-1 text-[11px] font-bold text-slate-500">{new Date(d).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })}</div>
              {list.map((x) => (
                <Link key={x.id} to={`/app/crm/applicants/${x.id}`} className="mb-1 block rounded-lg bg-indigo-600/90 px-2 py-1 text-[11px] text-white" data-testid={`iv-${x.id}`}>
                  <b>{x.interview.time}</b> {x.student.name}<div className="text-[10px] text-indigo-100">{x.grade_name} · {x.interview.mode}{x.interview.result ? ` · ${x.interview.result}` : ""}</div>
                </Link>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}

const TYPES = ["text", "number", "dropdown", "multi-select", "date", "file", "checkbox", "textarea"];

function FormBuilder({ form, grades, sources, onSaved, onCancel }) {
  const [f, setF] = useState(form || { name: "", label: "", source: "Website", active: true, grade_ids: [], fields: [] });
  const [drag, setDrag] = useState(null);
  const setField = (i, patch) => setF({ ...f, fields: f.fields.map((x, j) => (j === i ? { ...x, ...patch } : x)) });
  const drop = (i) => { if (drag === null || drag === i) return; const arr = [...f.fields]; const [m] = arr.splice(drag, 1); arr.splice(i, 0, m); setF({ ...f, fields: arr }); setDrag(null); };
  const save = async () => {
    try { form?.id ? await api.put(`/crm/forms/${form.id}`, f) : await api.post("/crm/forms", f); toast.success("Form saved"); onSaved(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Panel title={form?.id ? "Edit form" : "New lead form"} testid="form-builder">
      <div className="grid gap-3 md:grid-cols-4">
        <Field label="Form name"><Input data-testid="fb-name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Heading shown to parents"><Input data-testid="fb-label" value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} /></Field>
        <Field label="Source tag"><select className="h-9 w-full rounded-lg border border-indigo-100 px-2 text-sm" value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })}>{sources.map((s) => <option key={s}>{s}</option>)}</select></Field>
        <Field label="Active"><Switch data-testid="fb-active" checked={f.active} onCheckedChange={(v) => setF({ ...f, active: v })} /></Field>
      </div>
      <div className="mt-3 text-[11px] font-semibold uppercase text-slate-500">Grades on this form (none = all)</div>
      <div className="mt-1 flex flex-wrap gap-1.5">{grades.map((g) => <button key={g.id} onClick={() => setF({ ...f, grade_ids: f.grade_ids.includes(g.id) ? f.grade_ids.filter((x) => x !== g.id) : [...f.grade_ids, g.id] })} className={`rounded-full border px-2.5 py-0.5 text-xs ${f.grade_ids.includes(g.id) ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-100"}`}>{g.name}</button>)}</div>
      <div className="mt-4 rounded-xl bg-slate-50 p-3 text-xs text-slate-500"><b>Fixed mandatory fields:</b> Student name · Date of birth · Grade · Parent name · Phone · Email</div>
      <div className="mt-3 space-y-2" data-testid="fb-fields">
        {f.fields.map((x, i) => (
          <div key={i} draggable onDragStart={() => setDrag(i)} onDragOver={(e) => e.preventDefault()} onDrop={() => drop(i)} data-testid={`fb-field-${i}`}
            className={`grid items-center gap-2 rounded-xl border bg-white p-2 md:grid-cols-[20px_1fr_140px_1fr_90px_32px] ${drag === i ? "border-indigo-400" : "border-indigo-100"}`}>
            <GripVertical className="h-4 w-4 cursor-grab text-slate-400" />
            <Input value={x.label} placeholder="Question label" onChange={(e) => setField(i, { label: e.target.value })} className="h-8" data-testid={`fb-field-label-${i}`} />
            <select value={x.type} onChange={(e) => setField(i, { type: e.target.value })} className="h-8 rounded-lg border border-indigo-100 px-2 text-xs" data-testid={`fb-field-type-${i}`}>{TYPES.map((t) => <option key={t}>{t}</option>)}</select>
            <Input value={(x.options || []).join(", ")} placeholder={["dropdown", "multi-select"].includes(x.type) ? "Options, comma separated" : "—"} disabled={!["dropdown", "multi-select"].includes(x.type)} onChange={(e) => setField(i, { options: e.target.value.split(",").map((o) => o.trim()).filter(Boolean) })} className="h-8" />
            <label className="flex items-center gap-1 text-xs"><Switch checked={!!x.required} onCheckedChange={(v) => setField(i, { required: v })} /> Required</label>
            <button onClick={() => setF({ ...f, fields: f.fields.filter((_, j) => j !== i) })} className="text-slate-400 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>
          </div>
        ))}
      </div>
      <div className="mt-3 flex gap-2">
        <Button variant="outline" data-testid="fb-add-field" onClick={() => setF({ ...f, fields: [...f.fields, { label: "", type: "text", options: [], required: false }] })}><Plus className="mr-1 h-4 w-4" /> Add field</Button>
        <Button className="bg-indigo-600" onClick={save} data-testid="fb-save">Save form</Button><Button variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </Panel>
  );
}

export function LeadForms() {
  const { data, mutate } = useApi("/crm/forms");
  const { data: cfg } = useApi("/config/all");
  const { data: st } = useApi("/crm/settings");
  const [edit, setEdit] = useState(null);
  if (!data || !cfg || !st) return <Loader />;
  return (
    <div>
      <PageHeader eyebrow="Admissions" title="Lead forms" subtitle="Build forms, share the link, embed them on your website or print the QR code. Every submission becomes a lead." actions={<Button className="bg-indigo-600" onClick={() => setEdit({})} data-testid="forms-new">New form</Button>} />
      {edit && <div className="mb-5"><FormBuilder form={edit.id ? edit : null} grades={cfg.grades || []} sources={st.sources} onSaved={() => { setEdit(null); mutate(); }} onCancel={() => setEdit(null)} /></div>}
      <div className="grid gap-4 lg:grid-cols-2">
        {data.forms.map((f) => {
          const link = `${ORIGIN}/enquire/${f.slug}`;
          const embed = `<iframe src="${link}" width="100%" height="900" style="border:0"></iframe>`;
          return (
            <Panel key={f.id} testid={`form-${f.id}`} title={<span>{f.name} <span className={`ml-2 rounded-full px-2 py-0.5 text-[10px] ${f.active ? "bg-emerald-100 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>{f.active ? "Active" : "Inactive"}</span></span>}
              action={<div className="flex gap-1"><Button size="sm" variant="outline" onClick={() => setEdit(f)} data-testid={`form-edit-${f.id}`}>Edit</Button><Button size="sm" variant="ghost" onClick={async () => { await api.delete(`/crm/forms/${f.id}`); mutate(); }}><Trash2 className="h-3.5 w-3.5" /></Button></div>}>
              <div className="flex gap-4">
                <div className="rounded-xl border border-indigo-100 p-2" data-testid={`form-qr-${f.id}`}><QRCodeSVG value={link} size={96} /></div>
                <div className="min-w-0 flex-1 space-y-1.5 text-xs">
                  <div className="text-slate-600">{f.label} · source <b>{f.source}</b> · {f.fields.length} custom fields · <b>{f.submissions}</b> submissions</div>
                  <div className="flex items-center gap-1"><code className="truncate rounded bg-slate-100 px-2 py-1">{link}</code><Button size="sm" variant="ghost" onClick={() => { navigator.clipboard?.writeText(link); toast.success("Link copied"); }}><Copy className="h-3.5 w-3.5" /></Button></div>
                  <div className="flex items-center gap-1"><code className="truncate rounded bg-slate-100 px-2 py-1">{embed}</code><Button size="sm" variant="ghost" onClick={() => { navigator.clipboard?.writeText(embed); toast.success("Embed code copied"); }}><Copy className="h-3.5 w-3.5" /></Button></div>
                  <a href={link} target="_blank" rel="noreferrer" className="font-semibold text-indigo-600">Open form →</a>
                </div>
              </div>
            </Panel>
          );
        })}
      </div>
    </div>
  );
}

export function CrmReports() {
  const [f, setF] = useState({ date_from: "", date_to: "", grade_id: "" });
  const q = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  const { data } = useApi(`/crm/analytics?${q}`);
  const { data: cfg } = useApi("/config/all");
  if (!data) return <Loader />;
  const e = data.executive;
  const T = ({ rows, cols, testid }) => (
    <div className="overflow-x-auto" data-testid={testid}><table className="w-full text-xs"><thead><tr className="border-b border-indigo-100 text-left text-[11px] uppercase text-slate-500">{cols.map(([, l]) => <th key={l} className="py-2 pr-3">{l}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i} className="border-b border-indigo-50">{cols.map(([k]) => <td key={k} className="py-1.5 pr-3">{r[k] ?? "—"}</td>)}</tr>)}</tbody></table></div>
  );
  return (
    <div className="print-wide">
      <PageHeader eyebrow="Admissions" title="Admission reports" subtitle="Funnel, sources, counsellors and seat fill"
        actions={<div className="no-print flex gap-2"><a href={`${API}/crm/analytics/export?kind=applicants`}><Button variant="outline" data-testid="rep-excel"><Download className="mr-1 h-4 w-4" /> Excel (CSV)</Button></a><Button variant="outline" onClick={() => window.print()} data-testid="rep-pdf"><Printer className="mr-1 h-4 w-4" /> PDF</Button></div>} />
      <div className="no-print mb-4 flex flex-wrap gap-2"><Input type="date" className="h-9 w-40" value={f.date_from} onChange={(x) => setF({ ...f, date_from: x.target.value })} /><Input type="date" className="h-9 w-40" value={f.date_to} onChange={(x) => setF({ ...f, date_to: x.target.value })} />
        <Sel value={f.grade_id} onChange={(v) => setF({ ...f, grade_id: v })} items={(cfg?.grades || []).map((g) => [g.id, g.name])} placeholder="All grades" /></div>
      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <StatCard label="Leads" value={e.leads} icon={Inbox} /><StatCard label="Admitted" value={e.admitted} icon={Trophy} tone="emerald" /><StatCard label="Conversion" value={`${e.conversion}%`} icon={Percent} tone="sky" />
        <StatCard label="Avg days to admit" value={e.avg_days_to_admit ?? "—"} icon={AlarmClock} tone="amber" /><StatCard label="Seat fill" value={e.seat_fill_pct != null ? `${e.seat_fill_pct}%` : "—"} icon={LayoutGrid} tone="violet" />
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Lead funnel" testid="rep-funnel">
          {data.funnel.map((s) => <div key={s.key} className="mb-1.5 text-xs"><div className="flex justify-between"><span>{s.label}</span><b>{s.count} · {s.pct}%</b></div><div className="h-2 rounded-full bg-indigo-50"><div className="h-2 rounded-full bg-indigo-500" style={{ width: `${s.pct}%` }} /></div></div>)}
        </Panel>
        <Panel title="Source performance"><T testid="rep-sources" rows={data.sources} cols={[["source", "Source"], ["leads", "Leads"], ["won", "Admitted"], ["lost", "Lost"], ["conversion", "Conv %"]]} /></Panel>
        <Panel title="Counsellor performance"><T testid="rep-counsellors" rows={data.counsellors} cols={[["counsellor", "Counsellor"], ["leads", "Leads"], ["won", "Admitted"], ["conversion", "Conv %"], ["avg_response_hours", "Avg response (h)"], ["avg_cycle_days", "Cycle (days)"]]} /></Panel>
        <Panel title="Seat fill vs capacity"><T testid="rep-seats" rows={data.seat_fill} cols={[["grade", "Grade"], ["capacity", "Seats"], ["filled", "Filled"], ["pct", "Fill %"], ["applicants", "Applicants"]]} /></Panel>
        <Panel title="Year on year"><T rows={data.yoy} cols={[["year", "Year"], ["leads", "Leads"], ["won", "Admitted"]]} /></Panel>
      </div>
    </div>
  );
}

export function CrmSettings() {
  const { data, mutate } = useApi("/crm/settings");
  const { data: fees, mutate: mf } = useApi("/fees/structures");
  const { data: cfg } = useApi("/config/all");
  const [srcs, setSrcs] = useState(null);
  if (!data || !fees || !cfg) return <Loader />;
  const save = async (patch, msg = "Saved") => { try { await api.put("/crm/settings", patch); toast.success(msg); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  const sources = srcs ?? data.sources.join(", ");
  return (
    <div>
      <PageHeader eyebrow="Admissions" title="Admission settings" subtitle="Sources, documents, assignment, offers, seats, fees and message templates" />
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Admission workflow (configured by Biglyp Ops)" testid="set-workflow">
          <div className="mb-2 text-[11px] text-slate-500">Stage names, SLAs and notifications are set up by Biglyp Ops at onboarding. Contact support to change them.</div>
          {data.stages.map((s, i) => <div key={s.key} className="flex justify-between border-b border-indigo-50 py-1 text-xs"><span>{i + 1}. {s.label}</span><span className="text-slate-500">SLA {s.sla_days}d · {s.auto_notify ? "notifies parent" : "silent"}</span></div>)}
        </Panel>
        <Panel title="Lead sources">
          <Input value={sources} onChange={(e) => setSrcs(e.target.value)} data-testid="set-sources" />
          <Button size="sm" className="mt-2 bg-indigo-600" onClick={() => save({ sources: sources.split(",").map((s) => s.trim()).filter(Boolean) })} data-testid="set-sources-save">Save sources</Button>
        </Panel>
        <Panel title="Counsellor assignment">
          <div className="flex flex-wrap gap-2">{[["round_robin", "Round-robin"], ["capacity", "Least loaded (capacity)"], ["grade", "By grade"], ["source", "By source"]].map(([k, l]) => (
            <Button key={k} size="sm" variant={data.assignment.mode === k ? "default" : "outline"} className={data.assignment.mode === k ? "bg-indigo-600" : ""} data-testid={`set-assign-${k}`} onClick={() => save({ assignment: { ...data.assignment, mode: k } }, `Assignment: ${l}`)}>{l}</Button>))}</div>
        </Panel>
        <Panel title="Offers & escalation">
          <div className="grid grid-cols-3 gap-2 text-xs">
            {[["Offer expiry (days)", "offer", "expiry_days"], ["Remind after (days)", "offer", "remind_after_days"], ["Stuck after (days)", "escalation", "stuck_days"]].map(([l, g, k]) => (
              <Field key={k} label={l}><Input type="number" defaultValue={data[g][k]} onBlur={(e) => save({ [g]: { ...data[g], [k]: Number(e.target.value) } })} /></Field>))}
          </div>
        </Panel>
        <Panel title="Document checklist (default)">
          <Input defaultValue={(data.doc_checklist.default || []).join(", ")} onBlur={(e) => save({ doc_checklist: { ...data.doc_checklist, default: e.target.value.split(",").map((s) => s.trim()).filter(Boolean) } })} data-testid="set-docs" />
          <div className="mt-1 text-[11px] text-slate-400">Comma separated; applies to new applicants.</div>
        </Panel>
        <Panel title="Seats per grade & bank details for transfers">
          <div className="grid grid-cols-3 gap-2">{(cfg.grades || []).map((g) => <Field key={g.id} label={g.name}><Input type="number" defaultValue={data.seats[g.id] || ""} onBlur={(e) => save({ seats: { ...data.seats, [g.id]: Number(e.target.value) } })} /></Field>)}</div>
          <div className="mt-3 grid grid-cols-2 gap-2">{["account_name", "account_no", "ifsc", "bank"].map((k) => <Field key={k} label={k.replace("_", " ")}><Input defaultValue={data.bank[k]} onBlur={(e) => save({ bank: { ...data.bank, [k]: e.target.value } })} /></Field>)}</div>
          <div className={`mt-2 text-[11px] ${data.razorpay ? "text-emerald-700" : "text-amber-700"}`}>Online payments (Razorpay): {data.razorpay ? "enabled" : "not set up yet — parents can pay by bank transfer or cheque"}</div>
        </Panel>
        <Panel title="Fee structure by grade" className="lg:col-span-2" testid="set-fees">
          <div className="grid gap-3 md:grid-cols-3">{(cfg.grades || []).map((g) => {
            const fs = fees.find((x) => x.grade_id === g.id);
            return (
              <div key={g.id} className="rounded-xl border border-indigo-100 p-3 text-xs">
                <div className="mb-1 font-bold">{g.name}</div>
                {(fs?.heads || []).map((h) => <div key={h.name} className="flex justify-between"><span>{h.name} <span className="text-slate-400">({h.type === "one_time" ? "one-time" : "annual"})</span></span><span>₹{Number(h.amount).toLocaleString("en-IN")}</span></div>)}
                {fs && <div className="mt-1 border-t border-indigo-50 pt-1 font-semibold">One-time ₹{fs.one_time.toLocaleString("en-IN")} · Annual ₹{fs.annual.toLocaleString("en-IN")}</div>}
                <FormDialog testid={`fee-${g.id}`} title={`Fees — ${g.name}`} trigger={<Button size="sm" variant="outline" className="mt-2">{fs ? "Edit" : "Set up"}</Button>}
                  fields={[{ key: "admission", label: "Admission fee (one-time)", type: "number", default: fs?.heads.find((h) => h.name === "Admission fee")?.amount || "" },
                    { key: "tuition", label: "Tuition fee (annual)", type: "number", default: fs?.heads.find((h) => h.name === "Tuition fee")?.amount || "" },
                    { key: "other", label: "Other annual fees", type: "number", default: fs ? fs.annual - (fs.heads.find((h) => h.name === "Tuition fee")?.amount || 0) : "" }]}
                  onSubmit={async (v) => { await api.put("/fees/structures", { grade_id: g.id, heads: [{ name: "Admission fee", amount: Number(v.admission), type: "one_time" }, { name: "Tuition fee", amount: Number(v.tuition), type: "annual" }, { name: "Other annual fees", amount: Number(v.other || 0), type: "annual" }] }); toast.success("Fees saved"); mf(); }} />
              </div>
            );
          })}</div>
        </Panel>
        <Panel title="Message templates (SMS · email · WhatsApp)" className="lg:col-span-2">
          <div className="grid gap-2 md:grid-cols-2">{Object.entries(data.templates).map(([k, v]) => <Field key={k} label={k}><Input defaultValue={v} onBlur={(e) => save({ templates: { ...data.templates, [k]: e.target.value } }, "Template saved")} /></Field>)}</div>
          <div className="mt-1 text-[11px] text-slate-400">Placeholders: {"{parent} {student} {school} {app_no} {grade} {link} {date} {time} {amount} {admission_no}"}. WhatsApp messages are logged until a WhatsApp provider is connected.</div>
        </Panel>
      </div>
    </div>
  );
}
