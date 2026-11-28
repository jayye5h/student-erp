import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { toast } from "sonner";
import { AlertTriangle, ExternalLink } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { PageHeader, Panel, Loader, Empty, fmtDate, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { HealthForm as FormDialog } from "@/components/HealthRecords";
import { STAGE_TONE } from "@/pages/Crm";

const ORIGIN = window.location.origin;
const act = async (fn, msg, after) => { try { await fn(); toast.success(msg); after && after(); } catch (e) { toast.error(errMsg(e)); } };
const DOC_TONE = { Verified: "text-emerald-700 bg-emerald-50", Received: "text-sky-700 bg-sky-50", Rejected: "text-rose-700 bg-rose-50", Pending: "text-slate-500 bg-slate-100", Mismatch: "text-rose-700 bg-rose-50", "Not required": "text-slate-500 bg-slate-100" };

export function Applicant360() {
  const { id } = useParams();
  const { data: a, mutate } = useApi(`/crm/applicants/${id}`);
  const [note, setNote] = useState("");
  if (!a) return <Loader />;
  const label = (k) => a.stages.find((s) => s.key === k)?.label || a.closed_labels[k] || k;
  const idx = a.stages.findIndex((s) => s.key === a.stage);
  const post = (path, body, msg) => act(() => api.post(`/crm/applicants/${id}/${path}`, body), msg, mutate);
  const nextStage = idx >= 0 && idx < a.stages.length - 3 ? a.stages[idx + 1] : null;
  const iv = a.interview || {};
  return (
    <div>
      <PageHeader eyebrow={`Applicant · ${a.app_no}`} title={a.student.name}
        subtitle={`${a.grade_name} · ${a.source} · counsellor ${a.counsellor || "unassigned"} · ${a.sla.days_in_stage} days in stage${a.sla.breached ? " (SLA breached)" : ""}`}
        actions={<div className="flex flex-wrap gap-2">
          {a.student_id && <Link to={`/app/students/${a.student_id}`}><Button variant="outline" data-testid="a360-student">Student {a.admission_no} <ExternalLink className="ml-1 h-3.5 w-3.5" /></Button></Link>}
          {nextStage && a.status === "open" && <Button className="bg-indigo-600" data-testid="a360-next" onClick={() => post("stage", { to: nextStage.key }, `Moved to ${nextStage.label}`)}>Move to {nextStage.label}</Button>}
          {a.status === "open" && <FormDialog testid="a360-close" title="Close applicant" trigger={<Button variant="outline" data-testid="a360-close-btn">Close…</Button>}
            fields={[{ key: "to", label: "Outcome", options: ["lost", "withdrawn"], default: "lost" }, { key: "note", label: "Reason", wide: true }]} onSubmit={(v) => post("stage", v, "Closed")} />}
          {a.can.full && <FormDialog testid="a360-assign" title="Reassign counsellor" trigger={<Button variant="outline" data-testid="a360-assign-btn">Reassign</Button>}
            fields={[{ key: "user", label: "Counsellor", options: a.counsellors.map((c) => c.name) }, { key: "reason", label: "Reason", wide: true }]}
            onSubmit={(v) => api.post(`/crm/applicants/${id}/assign`, { user_id: a.counsellors.find((c) => c.name === v.user)?.user_id, reason: v.reason }).then(() => mutate())} />}
        </div>} />
      <div className="mb-5 flex gap-1 overflow-x-auto" data-testid="a360-stages">
        {a.stages.map((s, i) => <div key={s.key} className={`min-w-[92px] flex-1 rounded-lg px-2 py-1.5 text-center text-[10px] font-semibold ${i < idx || a.stage === "student_created" ? "bg-emerald-100 text-emerald-800" : i === idx ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-500"}`}>{s.label}</div>)}
        {idx < 0 && <div className={`rounded-lg px-3 py-1.5 text-[10px] font-bold ${STAGE_TONE(a.stage)}`}>{label(a.stage)}</div>}
      </div>
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <Panel title="Student & family" testid="a360-profile" action={<FormDialog testid="a360-edit" title="Enrich profile" trigger={<Button size="sm" variant="outline">Edit</Button>}
            fields={[{ key: "dob", label: "Date of birth", type: "date", default: a.student.dob }, { key: "gender", label: "Gender", options: ["Female", "Male", "Other"], default: a.student.gender },
              { key: "blood_group", label: "Blood group", default: a.student.blood_group || "" }, { key: "photo_url", label: "Photo URL", default: a.student.photo_url || "" },
              { key: "parent2", label: "Second parent (name, phone)", wide: true, default: a.parents[1] ? `${a.parents[1].name}, ${a.parents[1].phone}` : "" },
              { key: "school", label: "Previous school", default: a.prev_school?.school || "" }, { key: "last_class", label: "Last class", default: a.prev_school?.last_class || "" },
              { key: "history", label: "Academic history (year: %, one per line)", area: true, wide: true, default: (a.academic_history || []).map((h) => `${h.year}: ${h.percentage}`).join("\n") },
              { key: "tags", label: "Tags (comma separated)", wide: true, default: a.tags.join(", ") }]}
            onSubmit={(v) => { const [n2, p2] = (v.parent2 || "").split(",").map((x) => x.trim());
              return api.patch(`/crm/applicants/${id}`, { student: { dob: v.dob, gender: v.gender, blood_group: v.blood_group, photo_url: v.photo_url }, tags: v.tags.split(",").map((t) => t.trim()).filter(Boolean),
                prev_school: { ...a.prev_school, school: v.school, last_class: v.last_class }, parents: [a.parents[0], ...(n2 ? [{ relation: "Parent", name: n2, phone: p2 || "", email: "" }] : [])],
                academic_history: v.history.split("\n").filter((l) => l.includes(":")).map((l) => ({ year: l.split(":")[0].trim(), percentage: l.split(":")[1].trim() })) }).then(() => mutate()); }} />}>
            <div className="flex gap-4">
              {a.student.photo_url ? <img src={a.student.photo_url} alt="" className="h-20 w-20 rounded-xl object-cover" /> : <div className="grid h-20 w-20 place-items-center rounded-xl bg-indigo-100 text-2xl font-bold text-indigo-700">{a.student.name[0]}</div>}
              <div className="grid flex-1 grid-cols-2 gap-x-6 gap-y-1 text-xs md:grid-cols-3">
                {[["DOB", fmtDate(a.student.dob)], ["Gender", a.student.gender || "—"], ["Grade", a.grade_name], ["Phone", a.phone], ["Email", a.email || "—"], ["Previous school", a.prev_school?.school || "—"]].map(([l, v]) => <div key={l}><span className="text-slate-400">{l}: </span><b>{v}</b></div>)}
              </div>
            </div>
            <div className="mt-3 grid gap-3 text-xs md:grid-cols-3">
              <div><div className="font-semibold text-slate-500">Parents</div>{a.parents.map((p) => <div key={p.name}>{p.name} · {p.phone}</div>)}</div>
              <div><div className="font-semibold text-slate-500">Siblings in school</div>{a.siblings.length ? a.siblings.map((s) => <div key={s.name}>{s.name} ({s.admission_no})</div>) : "—"}</div>
              <div><div className="font-semibold text-slate-500">Academic history</div>{(a.academic_history || []).length ? a.academic_history.map((h) => <div key={h.year}>{h.year}: {h.percentage}</div>) : "—"}</div>
            </div>
            {Object.keys(a.custom || {}).length > 0 && <div className="mt-2 text-xs text-slate-500">Form answers: {Object.entries(a.custom).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join("/") : String(v)}`).join(" · ")}</div>}
            <div className="mt-2 flex flex-wrap gap-1">{a.tags.map((t) => <span key={t} className="rounded-full bg-violet-50 px-2 py-0.5 text-[10px] font-semibold text-violet-700">{t}</span>)}</div>
          </Panel>

          <Panel title="Documents" testid="a360-docs" action={<div className="flex gap-1">
            <Button size="sm" variant="outline" onClick={() => { navigator.clipboard?.writeText(`${ORIGIN}${a.doc_link_path}`); toast.success("Upload link copied"); }} data-testid="a360-doclink">Copy parent upload link</Button>
            <Button size="sm" variant="outline" onClick={() => post("documents/remind", {}, "Reminder sent")} data-testid="a360-docremind">Send reminder</Button></div>}>
            {a.documents.map((d) => (
              <div key={d.name} className="flex flex-wrap items-center justify-between gap-2 border-b border-indigo-50 py-1.5 text-xs last:border-0" data-testid={`a360-doc-${d.name}`}>
                <span>{d.name}{d.mandatory && <span className="text-rose-500"> *</span>} {d.file_url && <a href={d.file_url} target="_blank" rel="noreferrer" className="ml-1 text-indigo-600">view</a>}{d.remarks && <span className="ml-2 text-rose-600">{d.remarks}</span>}</span>
                <span className="flex items-center gap-1"><span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${DOC_TONE[d.status]}`}>{d.status}</span>
                  {["Received", "Verified"].map((s) => <Button key={s} size="sm" variant="ghost" className="h-6 px-2 text-[10px]" onClick={() => post("documents", { name: d.name, status: s }, `${d.name}: ${s}`)}>{s}</Button>)}
                  <Button size="sm" variant="ghost" className="h-6 px-2 text-[10px] text-rose-600" onClick={() => { const r = window.prompt("Reason for rejection"); if (r) post("documents", { name: d.name, status: "Rejected", remarks: r }, "Rejected"); }}>Reject</Button></span>
              </div>
            ))}
          </Panel>

          <div className="grid gap-5 md:grid-cols-2">
            <Panel title="Interview" testid="a360-interview">
              {iv.date ? <div className="text-xs"><b>{fmtDate(iv.date)} {iv.time}</b> · {iv.mode} · {iv.venue}<div className="text-slate-500">Panel: {(iv.panel || []).join(", ")}</div>
                {iv.result && <div className="mt-2"><b>{iv.result}</b>{iv.waitlist_pos && ` · waitlist #${iv.waitlist_pos}`} — {iv.remarks}<div className="text-slate-500">{Object.entries(iv.scores || {}).map(([k, v]) => `${k} ${v}/10`).join(" · ")}</div></div>}</div> : <Empty text="Not scheduled" />}
              {a.status === "open" && <div className="mt-2 flex gap-2">
                <FormDialog testid="a360-iv" title="Schedule interview" trigger={<Button size="sm" variant="outline" data-testid="a360-iv-btn">{iv.date ? "Reschedule" : "Schedule"}</Button>}
                  fields={[{ key: "date", label: "Date", type: "date" }, { key: "time", label: "Time", type: "time", default: "10:00" }, { key: "mode", label: "Mode", options: ["In person", "Online"], default: "In person" },
                    { key: "venue", label: "Venue or meeting link", wide: true }, { key: "panel", label: "Panel (comma separated)", wide: true }]}
                  onSubmit={(v) => api.post(`/crm/applicants/${id}/interview`, { ...v, panel: v.panel.split(",").map((x) => x.trim()).filter(Boolean) }).then(() => mutate())} />
                {iv.date && <FormDialog testid="a360-ivr" title="Interview evaluation" trigger={<Button size="sm" className="bg-indigo-600" data-testid="a360-ivr-btn">Record result</Button>}
                  fields={[...a.eval_criteria.map((c) => ({ key: c, label: `${c} (0-10)`, type: "number", default: 7 })), { key: "result", label: "Result", options: ["Selected", "Waitlisted", "Not Selected"], default: "Selected" }, { key: "remarks", label: "Remarks", wide: true }]}
                  onSubmit={(v) => api.post(`/crm/applicants/${id}/interview/result`, { result: v.result, remarks: v.remarks, scores: Object.fromEntries(a.eval_criteria.map((c) => [c, Number(v[c])])) }).then(() => mutate())} />}
              </div>}
            </Panel>
            <Panel title="Offer & payment" testid="a360-offer">
              {a.offer ? <div className="text-xs"><b>{a.offer.status}</b> · expires {fmtDate(a.offer.expires_on)}<div>Admission fee ₹{a.offer.admission_fee?.toLocaleString("en-IN")} · annual ₹{a.offer.annual_fee?.toLocaleString("en-IN")}</div>
                {a.offer.decline_reason && <div className="text-rose-600">Declined: {a.offer.decline_reason}</div>}
                <a href={`${ORIGIN}/admission-offer/${a.offer.token}`} target="_blank" rel="noreferrer" className="text-indigo-600" data-testid="a360-offer-link">Open offer letter →</a></div> : <Empty text="No offer yet" />}
              {a.payment && <div className="mt-2 rounded-lg bg-slate-50 p-2 text-xs" data-testid="a360-payment"><b>Payment {a.payment.status}</b> · ₹{a.payment.paid?.toLocaleString("en-IN")} of ₹{a.payment.amount?.toLocaleString("en-IN")}
                {a.payment.txns.map((t) => <div key={t.id} className="text-slate-500">{t.mode} ₹{t.amount} · {t.reference} · {t.status}</div>)}
                <a href={`${ORIGIN}/admission-pay/${a.payment.token}`} target="_blank" rel="noreferrer" className="text-indigo-600">Payment page →</a></div>}
              <div className="mt-2 flex flex-wrap gap-2">
                {iv.result === "Selected" && !a.offer && <Button size="sm" className="bg-indigo-600" data-testid="a360-offer-gen" onClick={() => post("offer", {}, "Offer generated")}>Generate offer</Button>}
                {a.offer && ["Draft", "Sent"].includes(a.offer.status) && <Button size="sm" variant="outline" data-testid="a360-offer-send" onClick={() => post("offer/send", {}, "Offer sent by SMS, email & WhatsApp")}>{a.offer.status === "Sent" ? "Resend offer" : "Send offer"}</Button>}
                {a.status === "open" && a.offer?.status === "Accepted" && a.payment?.status !== "Completed" && <FormDialog testid="a360-paylink" title="Payment link" trigger={<Button size="sm" variant="outline" data-testid="a360-paylink-btn">Send payment link</Button>}
                  fields={[{ key: "amount", label: "Amount (₹)", type: "number", default: a.payment?.amount || a.offer.admission_fee }]} onSubmit={(v) => api.post(`/crm/applicants/${id}/payment`, { amount: Number(v.amount) }).then(() => mutate())} />}
                {a.status === "open" && a.payment && a.payment.status !== "Completed" && (a.can.fees || a.can.full) && <FormDialog testid="a360-manual" title="Record bank transfer / cheque" trigger={<Button size="sm" className="bg-emerald-600" data-testid="a360-manual-btn">Record payment</Button>}
                  fields={[{ key: "mode", label: "Mode", options: ["Bank transfer", "Cheque/DD", "Cash"], default: "Bank transfer" }, { key: "amount", label: "Amount", type: "number", default: a.payment.amount - a.payment.paid },
                    { key: "reference", label: "UTR / cheque no." }, { key: "date", label: "Date", type: "date" }, { key: "bank", label: "Bank" }, { key: "status", label: "Status", options: ["Cleared", "Bounced"], default: "Cleared" }]}
                  onSubmit={(v) => api.post(`/crm/applicants/${id}/payment/manual`, { ...v, amount: Number(v.amount) }).then((r) => { if (r.data.status === "Completed") toast.success("Payment complete — student created and sent to Adoption"); mutate(); })} />}
              </div>
            </Panel>
          </div>
        </div>
        <div className="space-y-5">
          <Panel title="Follow-ups" testid="a360-followups" action={<FormDialog testid="a360-fu" title="Schedule follow-up" trigger={<Button size="sm" variant="outline" data-testid="a360-fu-btn">Add</Button>}
            fields={[{ key: "due_at", label: "When", type: "datetime-local" }, { key: "channel", label: "Channel", options: ["Call", "WhatsApp", "Email", "Visit"], default: "Call" }, { key: "note", label: "Note", wide: true }]}
            onSubmit={(v) => api.post(`/crm/applicants/${id}/followups`, { ...v, due_at: new Date(v.due_at).toISOString() }).then(() => mutate())} />}>
            {a.followups.length === 0 ? <Empty text="None" /> : a.followups.map((f) => (
              <div key={f.id} className="flex items-start justify-between border-b border-indigo-50 py-1.5 text-xs last:border-0">
                <span className={f.done ? "text-slate-400 line-through" : ""}>{f.channel}: {f.note}<div className="text-[10px]">{fmtDateTime(f.due_at)}{f.outcome && ` · ${f.outcome}`}</div></span>
                {!f.done && <Button size="sm" variant="ghost" className="h-6 px-2 text-[10px]" onClick={() => { const o = window.prompt("Outcome"); if (o) post(`followups/${f.id}/done`, { text: o }, "Done"); }}>Done</Button>}
              </div>))}
          </Panel>
          <Panel title="Notes">
            <div className="flex gap-2"><Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note" data-testid="a360-note" /><Button size="sm" onClick={() => { post("notes", { text: note }, "Note added"); setNote(""); }} disabled={!note} data-testid="a360-note-btn">Add</Button></div>
            {a.notes.slice().reverse().map((n) => <div key={n.id} className="mt-2 text-xs"><b>{n.by}</b> · {fmtDateTime(n.at)}<div>{n.text}</div></div>)}
          </Panel>
          <Panel title="Timeline" testid="a360-timeline">
            <div className="max-h-[480px] space-y-2 overflow-y-auto">{a.timeline.map((e) => (
              <div key={e.id} className="border-l-2 border-indigo-200 pl-2 text-xs"><div className="text-[10px] text-slate-400">{fmtDateTime(e.at)} · {e.by}</div>{e.type === "duplicate" && <AlertTriangle className="mr-1 inline h-3 w-3 text-amber-500" />}{e.text}</div>))}</div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

export function Adoption() {
  const { data, mutate } = useApi("/adoption");
  const { data: rep } = useApi("/adoption-reports");
  const [sel, setSel] = useState([]);
  const [view, setView] = useState("kanban");
  if (!data) return <Loader />;
  const bulk = (to) => act(async () => { const { data: r } = await api.post("/adoption/bulk", { ids: sel, to }); r.skipped.forEach((x) => toast.error(x)); setSel([]); }, "Bulk move done", mutate);
  const Card = ({ x }) => (
    <div className="rounded-xl border border-indigo-100 bg-white p-2.5 text-xs shadow-sm" data-testid={`adp-${x.id}`}>
      <div className="flex items-center justify-between"><label className="flex items-center gap-1"><input type="checkbox" checked={sel.includes(x.id)} onChange={() => setSel(sel.includes(x.id) ? sel.filter((i) => i !== x.id) : [...sel, x.id])} /><Link to={`/app/adoption/${x.id}`} className="font-bold text-[#1e1b4b]">{x.student_name}</Link></label>
        {x.sla.overdue && <AlertTriangle className="h-3.5 w-3.5 text-rose-500" />}</div>
      <div className="text-slate-500">{x.admission_no} · {x.grade}{x.lateral && <span className="ml-1 rounded bg-amber-100 px-1 text-[9px] font-bold text-amber-800">LATERAL</span>}</div>
      <div className="mt-1 h-1.5 rounded-full bg-indigo-50"><div className="h-1.5 rounded-full bg-emerald-500" style={{ width: `${x.profile_pct}%` }} /></div><div className="text-[10px] text-slate-400">Profile {x.profile_pct}%</div>
    </div>
  );
  return (
    <div>
      <PageHeader eyebrow="Admissions" title="Student adoption" subtitle="Starts automatically when an applicant's payment completes. Finish each stage, then Adopt to make the student fully active." />
      {rep && <div className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-5" data-testid="adp-pending">{Object.entries(rep.pending).map(([k, v]) => <div key={k} className="rounded-xl border border-indigo-100 bg-white px-3 py-2 text-xs"><div className="text-slate-500">{k}</div><div className="text-xl font-extrabold">{v}</div></div>)}</div>}
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {sel.length > 0 && <>{data.stages.slice(1, 5).map((s) => <Button key={s.key} size="sm" variant="outline" onClick={() => bulk(s.key)} data-testid={`adp-bulk-${s.key}`}>Move {sel.length} → {s.label}</Button>)}</>}
        <div className="ml-auto flex gap-1">{["kanban", "list"].map((v) => <Button key={v} size="sm" variant={view === v ? "default" : "outline"} onClick={() => setView(v)}>{v}</Button>)}</div>
      </div>
      {data.adoptions.length === 0 ? <Empty text="No students in adoption yet" /> : view === "kanban" ? (
        <div className="flex gap-3 overflow-x-auto pb-3" data-testid="adp-kanban">{data.stages.map((s) => (
          <div key={s.key} className="w-60 shrink-0 rounded-2xl bg-indigo-50/60 p-2"><div className="mb-2 flex justify-between px-1 text-[11px] font-bold uppercase text-slate-600"><span>{s.label}</span><span>{data.adoptions.filter((x) => x.stage === s.key).length}</span></div>
            <div className="space-y-2">{data.adoptions.filter((x) => x.stage === s.key).map((x) => <Card key={x.id} x={x} />)}</div></div>))}</div>
      ) : <div className="grid gap-2 md:grid-cols-3">{data.adoptions.map((x) => <Card key={x.id} x={x} />)}</div>}
      {rep && <Panel title="Adoption funnel & drop-off" className="mt-5" testid="adp-report"><div className="grid gap-4 md:grid-cols-2">
        <div>{rep.funnel.map((f) => <div key={f.key} className="flex justify-between border-b border-indigo-50 py-1 text-xs"><span>{f.label}</span><b>{f.count}</b></div>)}</div>
        <div>{rep.drop_off.map((f) => <div key={f.stage} className="flex justify-between border-b border-indigo-50 py-1 text-xs"><span>{f.stage} — overdue</span><b className={f.stuck ? "text-rose-600" : ""}>{f.stuck}</b></div>)}<div className="mt-2 text-xs text-slate-500">Lateral entries: {rep.lateral} of {rep.total}</div></div></div></Panel>}
    </div>
  );
}

export function AdoptionDetail() {
  const { id } = useParams();
  const { data: d, mutate } = useApi(`/adoption/${id}`);
  if (!d) return <Loader />;
  const post = (path, body, msg) => act(() => api.post(`/adoption/${id}/${path}`, body), msg, mutate);
  const idx = d.stages.findIndex((s) => s.key === d.stage);
  const o = d.orientation;
  return (
    <div>
      <PageHeader eyebrow={`Adoption · ${d.admission_no}`} title={d.student_name} subtitle={`${d.stages[idx].label} · ${d.sla.days} days in stage (SLA ${d.sla.sla_days}d${d.lateral ? ", compressed for lateral entry" : ""})`}
        actions={<div className="flex gap-2"><Link to={`/app/students/${d.student_id}`}><Button variant="outline">Student record</Button></Link>
          {d.stage === "orientation" && d.can.full && <Button className="bg-emerald-600" data-testid="adp-adopt" onClick={() => post("adopt", {}, "Adopted — student is fully active")}>Adopt (activate)</Button>}</div>} />
      <div className="mb-5 flex gap-1">{d.stages.map((s, i) => <div key={s.key} className={`flex-1 rounded-lg px-2 py-1.5 text-center text-[10px] font-semibold ${i < idx || d.stage === "onboarded" ? "bg-emerald-100 text-emerald-800" : i === idx ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-500"}`}>{s.label}</div>)}</div>
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="1 · Documents (originals vs copies)" testid="adp-docs">{d.documents.map((x) => (
          <div key={x.name} className="flex items-center justify-between border-b border-indigo-50 py-1.5 text-xs last:border-0">
            <span>{x.name} <span className="text-slate-400">{x.carried ? `copy: ${x.copy_status}` : "new"}</span>{x.file_url && <a href={x.file_url} target="_blank" rel="noreferrer" className="ml-1 text-indigo-600">copy</a>}</span>
            <span className="flex items-center gap-1"><span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${DOC_TONE[x.original]}`}>{x.original}</span>
              {["Verified", "Mismatch", "Not required"].map((s) => <Button key={s} size="sm" variant="ghost" className="h-6 px-1.5 text-[10px]" onClick={() => post("documents", { name: x.name, original: s }, `${x.name}: ${s}`)}>{s}</Button>)}</span>
          </div>))}</Panel>
        <Panel title="2 · Fee plan" testid="adp-fee">
          {d.fee_plan ? <div className="text-xs"><b>{d.fee_plan.plan}</b> · ₹{d.fee_plan.total.toLocaleString("en-IN")}{d.fee_plan.schedule.map((s) => <div key={s.no} className="flex justify-between border-b border-indigo-50 py-0.5"><span>{s.label} · due {fmtDate(s.due_date)}</span><span>₹{s.amount.toLocaleString("en-IN")}</span></div>)}</div> : <Empty text="Not confirmed" />}
          {d.fee_structure ? <div className="mt-2 flex flex-wrap gap-1">{d.fee_structure.plans.map((pl) => <Button key={pl} size="sm" variant="outline" data-testid={`adp-plan-${pl}`} onClick={() => post("fee-plan", { plan: pl }, `${pl} plan confirmed`)}>{pl}</Button>)}</div> : <div className="text-xs text-amber-700">Set up fees for this grade in Admission Settings.</div>}
        </Panel>
        <Panel title="3 · Section, house & electives" testid="adp-place">
          {d.placement ? <div className="text-xs">Section <b>{d.placement.section}</b> · House <b>{d.placement.house}</b> · Roll <b>{d.placement.roll_no}</b><div className="text-slate-500">{d.placement.rule}</div></div> : <Empty text="Not placed" />}
          <div className="mt-2 flex flex-wrap gap-2">
            <Button size="sm" className="bg-indigo-600" data-testid="adp-auto-place" onClick={() => post("placement", {}, "Placed by rules")}>Auto-place by rules</Button>
            <FormDialog testid="adp-manual" title="Manual placement" trigger={<Button size="sm" variant="outline">Manual…</Button>}
              fields={[{ key: "section", label: "Section", options: d.sections.map((s) => `${s.name} (${s.count}/${s.capacity || 40})`) }, { key: "house", label: "House", options: d.houses },
                { key: "second_language", label: "Second language", options: ["Hindi", "Marathi", "Sanskrit", "French"] }, { key: "electives", label: "Electives (comma separated)", wide: true }]}
              onSubmit={(v) => api.post(`/adoption/${id}/placement`, { section_id: d.sections.find((s) => v.section?.startsWith(`${s.name} `))?.id || "", house: v.house, second_language: v.second_language, electives: (v.electives || "").split(",").map((x) => x.trim()).filter(Boolean) }).then(() => mutate())} />
          </div>
        </Panel>
        <Panel title="4 · Orientation" testid="adp-orient">
          <div className="text-xs">{o.session || "No session chosen"} · {o.attended ? <b className="text-emerald-700">attended</b> : "not attended"}</div>
          <div className="mt-2 flex flex-wrap gap-1">{d.sessions.map((s) => <Button key={s.id} size="sm" variant={o.session_id === s.id ? "default" : "outline"} onClick={() => post("orientation", { session_id: s.id, invite: true }, "Parent invited")}>{s.title} · {fmtDate(s.date)}</Button>)}
            <Button size="sm" variant="outline" data-testid="adp-attended" onClick={() => post("orientation", { attended: !o.attended }, "Attendance updated")}>{o.attended ? "Mark not attended" : "Mark attended"}</Button></div>
          <div className="mt-2 grid grid-cols-2 gap-1">{o.checklist.map((c, i) => <label key={c.item} className="flex items-center gap-1 text-xs"><input type="checkbox" checked={c.done} data-testid={`adp-check-${i}`} onChange={() => post("orientation", { checklist: o.checklist.map((x, j) => (j === i ? { ...x, done: !x.done } : x)) }, "Checklist updated")} />{c.item}</label>)}</div>
        </Panel>
        <Panel title={`Profile completion · ${d.profile.pct}%`} testid="adp-profile" action={<Button size="sm" variant="outline" onClick={() => post("nudge", {}, "Parent nudged")} data-testid="adp-nudge">Nudge parent</Button>}>
          <div className="h-2 rounded-full bg-indigo-50"><div className="h-2 rounded-full bg-emerald-500" style={{ width: `${d.profile.pct}%` }} /></div>
          <div className="mt-2 grid grid-cols-2 gap-1 text-xs">{Object.entries(d.profile.sections).map(([k, v]) => <div key={k} className={v.missing.length ? "text-amber-700" : "text-emerald-700"}>{k}: {v.done}/{v.total}{v.missing.length > 0 && ` (missing ${v.missing.join(", ")})`}</div>)}</div>
        </Panel>
        <Panel title="Lateral entry" testid="adp-lateral">
          {d.lateral ? <>{d.gap_checklist.map((g, i) => <label key={g.item} className="flex items-center gap-1 text-xs"><input type="checkbox" checked={g.done} onChange={() => post("lateral", { gap_checklist: d.gap_checklist.map((x, j) => (j === i ? { ...x, done: !x.done } : x)), catch_up_plan: d.catch_up_plan }, "Updated")} />{g.item}</label>)}
            <textarea className="mt-2 w-full rounded-lg border border-indigo-100 p-2 text-xs" rows={3} defaultValue={d.catch_up_plan} placeholder="Catch-up plan for the class teacher" onBlur={(e) => post("lateral", { gap_checklist: d.gap_checklist, catch_up_plan: e.target.value }, "Catch-up plan saved")} /></>
            : <Button size="sm" variant="outline" onClick={() => post("lateral", { gap_checklist: ["Syllabus gap assessed (core subjects)", "Previous marks reviewed", "Catch-up plan shared with class teacher", "Buddy assigned", "Parent briefed"].map((item) => ({ item, done: false })), catch_up_plan: "" }, "Marked as lateral entry")}>Mark as mid-term (lateral) entry</Button>}
        </Panel>
        <Panel title="Audit trail" className="lg:col-span-2">{d.events.map((e) => <div key={e.id} className="text-xs"><span className="text-slate-400">{fmtDateTime(e.at)} · {e.by}</span> — {e.text}</div>)}</Panel>
      </div>
    </div>
  );
}
