import { useState } from "react";
import { toast } from "sonner";
import { HeartPulse, Plus, ShieldAlert, ShieldCheck, Stethoscope, Syringe, Pill, Activity, BedDouble, Trash2, BadgeCheck, AlertTriangle } from "lucide-react";
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, Legend } from "recharts";
import { useApi, api, errMsg, API } from "@/lib/api";
import { Panel, Empty, Loader, Field, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const SEV = { Severe: "bg-rose-100 text-rose-700 border-rose-200", Moderate: "bg-amber-100 text-amber-800 border-amber-200", Mild: "bg-emerald-50 text-emerald-700 border-emerald-200" };
const OUT = { "Returned to class": "text-emerald-700 bg-emerald-50", "Rested & returned": "text-sky-700 bg-sky-50", "Sent home": "text-amber-800 bg-amber-50",
  "Picked up by parent": "text-amber-800 bg-amber-50", "Referred to hospital": "text-rose-700 bg-rose-50" };
export const localDate = (d = new Date()) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const today = () => localDate();
const nowTime = () => new Date().toTimeString().slice(0, 5);

function Pick({ value, onChange, items, testid }) {
  return (
    <Select value={value || ""} onValueChange={onChange}>
      <SelectTrigger data-testid={testid} className="w-full"><SelectValue placeholder="Select" /></SelectTrigger>
      <SelectContent>{items.map((i) => <SelectItem key={i} value={i}>{i}</SelectItem>)}</SelectContent>
    </Select>
  );
}

/** Generic dialog form. fields: {key,label,type,options,area,wide,default,toggle} */
export function HealthForm({ trigger, title, fields, onSubmit, testid }) {
  const init = () => Object.fromEntries(fields.map((x) => [x.key, typeof x.default === "function" ? x.default() : x.default ?? ""]));
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(init);
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true);
    try {
      await onSubmit(f);
      setOpen(false);
      setF(init());
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); if (o) setF(init()); }}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          {fields.map((x) => (
            <div key={x.key} className={x.wide ? "sm:col-span-2" : ""}>
              {x.toggle ? (
                <label className="flex items-center justify-between rounded-lg border border-indigo-100 px-3 py-2 text-sm">
                  <span>{x.label}</span><Switch data-testid={`${testid}-${x.key}`} checked={!!f[x.key]} onCheckedChange={(v) => setF({ ...f, [x.key]: v })} />
                </label>
              ) : (
                <Field label={x.label}>
                  {x.options ? <Pick testid={`${testid}-${x.key}`} value={f[x.key]} onChange={(v) => setF({ ...f, [x.key]: v })} items={x.options} />
                    : x.area ? <Textarea data-testid={`${testid}-${x.key}`} value={f[x.key]} onChange={(e) => setF({ ...f, [x.key]: e.target.value })} />
                      : <Input data-testid={`${testid}-${x.key}`} type={x.type || "text"} step="any" value={f[x.key]} onChange={(e) => setF({ ...f, [x.key]: e.target.value })} />}
                </Field>
              )}
            </div>
          ))}
        </div>
        <Button data-testid={`${testid}-submit`} disabled={busy} onClick={submit} className="bg-indigo-600">Save</Button>
      </DialogContent>
    </Dialog>
  );
}

const num = (v) => (v === "" || v == null ? null : Number(v));

export const visitFields = (o) => [
  { key: "date", label: "Date", type: "date", default: today }, { key: "time_in", label: "Time in", type: "time", default: nowTime },
  { key: "complaint", label: "Complaint", wide: true }, { key: "temperature_f", label: "Temperature (°F)", type: "number" },
  { key: "time_out", label: "Time out", type: "time" }, { key: "treatment", label: "Care given", area: true, wide: true },
  { key: "outcome", label: "Outcome", options: o.outcomes, default: "Returned to class", wide: true }, { key: "notes", label: "Notes", wide: true },
  { key: "notify_parent", label: "Alert parent (app, SMS & email)", toggle: true, default: true, wide: true },
];
export const visitPayload = (f) => ({ ...f, temperature_f: num(f.temperature_f) });

function Tab({ id, cur, set, icon: Icon, label, count }) {
  return (
    <button data-testid={`health-tab-${id}`} onClick={() => set(id)}
      className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${cur === id ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-indigo-50"}`}>
      <Icon className="h-3.5 w-3.5" /> {label}{count != null && <span className={`rounded-full px-1.5 text-[10px] ${cur === id ? "bg-white/20" : "bg-indigo-50 text-indigo-700"}`}>{count}</span>}
    </button>
  );
}

function Table({ head, rows, testid }) {
  return (
    <div className="overflow-x-auto" data-testid={testid}>
      <table className="w-full text-xs">
        <thead><tr className="border-b border-indigo-100 text-left text-[11px] uppercase tracking-wider text-slate-500">{head.map((h) => <th key={h} className="py-2 pr-3 font-semibold">{h}</th>)}</tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
  );
}

export function AllergyChips({ allergies }) {
  if (!allergies?.length) return <span className="text-xs text-slate-400">No known allergies</span>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {allergies.map((a) => (
        <span key={a.id} className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${SEV[a.severity]}`} title={a.reaction}>
          {a.severity === "Severe" && <AlertTriangle className="h-3 w-3" />}{a.allergen} · {a.severity}{a.status === "Unverified" && <span className="font-normal italic">(unverified)</span>}
        </span>
      ))}
    </div>
  );
}

/** Full health record for one student — used on the student profile, the parent dashboard and the Health page. */
export default function HealthRecords({ sid, className = "" }) {
  const { data, mutate, error } = useApi(sid ? `/health/${sid}/profile` : null);
  const [tab, setTab] = useState("overview");
  if (error) return <Panel title="Health"><Empty text="Health records are restricted to the school nurse, administrators and the child's family" /></Panel>;
  if (!data) return <Loader />;
  const o = data.options;
  const post = (path, body, msg) => async (f) => { await api.post(`/health/${sid}/${path}`, body(f)); toast.success(msg); mutate(); };
  const latest = data.checkups[0];
  const growth = data.growth.map((g) => ({ ...g, label: new Date(g.date).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" }) }));
  const dueVax = data.vaccinations.filter((v) => v.status !== "Given");
  const verify = async (a) => { try { await api.post(`/health/${sid}/allergies/${a.id}/verify`); toast.success("Allergy verified"); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  const remove = async (a) => { try { await api.delete(`/health/${sid}/allergies/${a.id}`); toast.success("Allergy removed"); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  const removeEntry = async (kind, id) => {
    if (!window.confirm("Remove this entry? It stays in the audit log.")) return;
    try { await api.delete(`/health/${sid}/${kind}/${id}`); toast.success("Entry removed"); mutate(); } catch (e) { toast.error(errMsg(e)); }
  };
  const Del = ({ kind, id }) => data.can_edit ? <td className="pl-1"><button data-testid={`health-remove-${kind}-${id}`} onClick={() => removeEntry(kind, id)} className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600" aria-label="Remove"><Trash2 className="h-3 w-3" /></button></td> : null;
  const vaxGiven = async (v) => { try { await api.post(`/health/${sid}/vaccinations/${v.id}/given`); toast.success("Marked as given"); mutate(); } catch (e) { toast.error(errMsg(e)); } };

  const allergyForm = (
    <HealthForm testid="allergy-form" title={data.can_edit ? "Add allergy" : "Report an allergy"} onSubmit={post("allergies", (f) => f, data.can_edit ? "Allergy added" : "Allergy reported — the school nurse will verify it")}
      trigger={<Button size="sm" variant="outline" data-testid="allergy-add-btn"><Plus className="mr-1 h-3 w-3" /> {data.can_edit ? "Allergy" : "Report allergy"}</Button>}
      fields={[{ key: "allergen", label: "Allergen (e.g. Peanuts)", wide: true }, { key: "type", label: "Type", options: o.allergy_types, default: "Food" },
        { key: "severity", label: "Severity", options: o.severity, default: "Mild" }, { key: "reaction", label: "Reaction", wide: true },
        { key: "action_plan", label: "What to do if exposed", area: true, wide: true }]} />
  );
  const actions = (
    <div className="flex flex-wrap gap-2">
      {(data.can_edit || data.can_report) && allergyForm}
      {data.can_edit && <>
        <HealthForm testid="visit-form" title="Log sick-room visit" onSubmit={post("visits", visitPayload, "Visit logged")} fields={visitFields(o)}
          trigger={<Button size="sm" className="bg-indigo-600" data-testid="visit-add-btn"><Plus className="mr-1 h-3 w-3" /> Sick-room visit</Button>} />
        <HealthForm testid="checkup-form" title="Record check-up" onSubmit={post("checkups", (f) => ({ ...f, height_cm: num(f.height_cm), weight_kg: num(f.weight_kg), pulse: num(f.pulse) }), "Check-up saved")}
          trigger={<Button size="sm" variant="outline" data-testid="checkup-add-btn"><Plus className="mr-1 h-3 w-3" /> Check-up</Button>}
          fields={[{ key: "date", label: "Date", type: "date", default: today }, { key: "type", label: "Type", options: o.checkup_types, default: "Annual" },
            { key: "height_cm", label: "Height (cm)", type: "number" }, { key: "weight_kg", label: "Weight (kg)", type: "number" },
            { key: "vision_left", label: "Vision left" }, { key: "vision_right", label: "Vision right" }, { key: "dental", label: "Dental" }, { key: "hearing", label: "Hearing" },
            { key: "bp", label: "Blood pressure" }, { key: "pulse", label: "Pulse", type: "number" }, { key: "doctor", label: "Doctor", wide: true },
            { key: "findings", label: "Findings", area: true, wide: true }, { key: "recommendations", label: "Recommendations", area: true, wide: true }]} />
        <HealthForm testid="vaccine-form" title="Add vaccination" onSubmit={post("vaccinations", (f) => f, "Vaccination saved")}
          trigger={<Button size="sm" variant="outline" data-testid="vaccine-add-btn"><Plus className="mr-1 h-3 w-3" /> Vaccine</Button>}
          fields={[{ key: "vaccine", label: "Vaccine", wide: true }, { key: "dose", label: "Dose (e.g. Booster)" }, { key: "status", label: "Status", options: o.vaccine_status, default: "Given" },
            { key: "date_given", label: "Date given", type: "date" }, { key: "due_date", label: "Due date", type: "date" }, { key: "given_at", label: "Given at", wide: true }, { key: "notes", label: "Notes", wide: true }]} />
        <HealthForm testid="medicine-form" title="Medicine given at school" onSubmit={post("medicines", (f) => f, "Medicine logged — parent alerted in the app")}
          trigger={<Button size="sm" variant="outline" data-testid="medicine-add-btn"><Plus className="mr-1 h-3 w-3" /> Medicine</Button>}
          fields={[{ key: "date", label: "Date", type: "date", default: today }, { key: "time", label: "Time", type: "time", default: nowTime },
            { key: "medicine", label: "Medicine" }, { key: "dose", label: "Dose" }, { key: "reason", label: "Reason", wide: true },
            { key: "parent_consent", label: "Parent consent", options: o.consent, default: o.consent[0], wide: true }, { key: "notes", label: "Notes", wide: true }]} />
        <a href={`${API}/health/${sid}/export`} data-testid="health-export-btn"><Button size="sm" variant="ghost">Export growth CSV</Button></a>
      </>}
    </div>
  );

  return (
    <Panel testid="health-records" className={className} title={<span className="flex items-center gap-2"><HeartPulse className="h-4 w-4 text-rose-500" /> Health record</span>} action={actions}>
      <div className="mb-4 flex flex-wrap gap-1 rounded-xl bg-indigo-50/60 p-1">
        <Tab id="overview" cur={tab} set={setTab} icon={Activity} label="Overview" />
        <Tab id="visits" cur={tab} set={setTab} icon={BedDouble} label="Sick-room visits" count={data.visits.length} />
        <Tab id="checkups" cur={tab} set={setTab} icon={Stethoscope} label="Check-ups" count={data.checkups.length} />
        <Tab id="allergies" cur={tab} set={setTab} icon={ShieldAlert} label="Allergies" count={data.allergies.length} />
        <Tab id="vaccines" cur={tab} set={setTab} icon={Syringe} label="Vaccinations" count={data.vaccinations.length} />
        <Tab id="medicines" cur={tab} set={setTab} icon={Pill} label="Medicines" count={data.medicines.length} />
        <Tab id="growth" cur={tab} set={setTab} icon={Activity} label="Growth chart" />
      </div>

      {tab === "overview" && (
        <div className="grid gap-4 md:grid-cols-3" data-testid="health-overview">
          <div className="rounded-xl border border-indigo-100 p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Essentials</div>
            <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
              <div><div className="text-slate-400">Blood group</div><div className="text-base font-bold text-rose-600">{data.student.blood_group || "—"}</div></div>
              <div><div className="text-slate-400">Emergency</div><div className="font-semibold">{data.student.emergency_contact || data.student.parent_mobile || "—"}</div></div>
            </div>
            {data.medical !== undefined && <div className="mt-3 rounded-lg bg-rose-50 px-2.5 py-1.5 text-[11px] text-rose-800" data-testid="health-medical"><ShieldCheck className="mr-1 inline h-3 w-3" />Medical (staff only): {data.medical || "No known conditions"}</div>}
          </div>
          <div className="rounded-xl border border-indigo-100 p-3">
            <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Allergies</div>
            <AllergyChips allergies={data.allergies} />
            {dueVax.length > 0 && <div className="mt-3 rounded-lg bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800" data-testid="health-vax-due"><Syringe className="mr-1 inline h-3 w-3" />{dueVax.length} vaccination{dueVax.length > 1 ? "s" : ""} due: {dueVax.map((v) => v.vaccine).join(", ")}</div>}
          </div>
          <div className="rounded-xl border border-indigo-100 p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Latest check-up</div>
            {latest ? (
              <div className="mt-2 text-xs">
                <div className="font-semibold">{latest.type} · {fmtDate(latest.date)}</div>
                <div className="mt-1 text-slate-600">{[latest.height_cm && `${latest.height_cm} cm`, latest.weight_kg && `${latest.weight_kg} kg`, latest.bmi && `BMI ${latest.bmi}`].filter(Boolean).join(" · ")}</div>
                <div className="mt-1 text-slate-500">{latest.findings || "No concerns"}</div>
              </div>
            ) : <div className="mt-2 text-xs text-slate-400">No check-ups yet</div>}
          </div>
          <div className="md:col-span-3">
            <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Recent sick-room visits</div>
            {data.visits.length === 0 ? <div className="text-xs text-slate-400">No visits recorded</div> : data.visits.slice(0, 3).map((v) => (
              <div key={v.id} className="flex items-center justify-between border-b border-indigo-50 py-1.5 text-xs last:border-0">
                <span><b>{fmtDate(v.date)}</b> {v.time_in} · {v.complaint}</span><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${OUT[v.outcome]}`}>{v.outcome}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "visits" && (data.visits.length === 0 ? <Empty text="No sick-room visits" /> : (
        <Table testid="health-visits-table" head={["Date", "Time", "Complaint", "Temp", "Care given", "Outcome", "Nurse", ...(data.can_edit ? [""] : [])]}
          rows={data.visits.map((v) => (
            <tr key={v.id} className="border-b border-indigo-50 align-top" data-testid={`visit-${v.id}`}>
              <td className="py-2 pr-3 whitespace-nowrap">{fmtDate(v.date)}</td><td className="pr-3 whitespace-nowrap">{v.time_in}{v.time_out && `–${v.time_out}`}</td>
              <td className="pr-3 font-medium">{v.complaint}</td><td className="pr-3">{v.temperature_f ? `${v.temperature_f}°F` : "—"}</td>
              <td className="pr-3 text-slate-600">{v.treatment || "—"}</td>
              <td className="pr-3"><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold whitespace-nowrap ${OUT[v.outcome]}`}>{v.outcome}</span></td><td className="text-slate-500">{v.recorded_by}</td><Del kind="visits" id={v.id} />
            </tr>))} />
      ))}

      {tab === "checkups" && (data.checkups.length === 0 ? <Empty text="No check-ups recorded" /> : (
        <Table testid="health-checkups-table" head={["Date", "Type", "Ht / Wt / BMI", "Vision L/R", "Dental", "Hearing", "BP", "Findings", "Doctor", ...(data.can_edit ? [""] : [])]}
          rows={data.checkups.map((c) => (
            <tr key={c.id} className="border-b border-indigo-50 align-top">
              <td className="py-2 pr-3 whitespace-nowrap">{fmtDate(c.date)}</td><td className="pr-3 font-medium">{c.type}</td>
              <td className="pr-3 whitespace-nowrap">{c.height_cm ? `${c.height_cm} / ${c.weight_kg} / ${c.bmi}` : "—"}</td>
              <td className="pr-3">{c.vision_left || c.vision_right ? `${c.vision_left || "—"} / ${c.vision_right || "—"}` : "—"}</td><td className="pr-3">{c.dental || "—"}</td>
              <td className="pr-3">{c.hearing || "—"}</td><td className="pr-3">{c.bp || "—"}</td>
              <td className="pr-3 text-slate-600">{c.findings || "—"}{c.recommendations && <div className="text-indigo-700">→ {c.recommendations}</div>}</td><td className="text-slate-500">{c.doctor || c.recorded_by}</td><Del kind="checkups" id={c.id} />
            </tr>))} />
      ))}

      {tab === "allergies" && (data.allergies.length === 0 ? <Empty text="No known allergies" /> : (
        <div className="grid gap-2 md:grid-cols-2" data-testid="health-allergies-list">
          {data.allergies.map((a) => (
            <div key={a.id} className={`rounded-xl border p-3 ${SEV[a.severity]}`} data-testid={`allergy-${a.id}`}>
              <div className="flex items-start justify-between gap-2">
                <div><div className="text-sm font-bold">{a.allergen} <span className="font-normal">· {a.type}</span></div><div className="text-[11px]">{a.severity}{a.reaction && ` — ${a.reaction}`}</div></div>
                <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${a.status === "Verified" ? "bg-white/70 text-emerald-700" : "bg-white/70 text-amber-700"}`}>{a.status === "Verified" ? <BadgeCheck className="mr-0.5 inline h-3 w-3" /> : null}{a.status}</span>
              </div>
              {a.action_plan && <div className="mt-2 text-[11px] text-slate-700"><b>If exposed:</b> {a.action_plan}</div>}
              <div className="mt-2 flex items-center justify-between text-[10px] text-slate-500">
                <span>Reported by {a.reported_by}{a.verified_by && ` · verified by ${a.verified_by}`}</span>
                <span className="flex gap-1">
                  {data.can_edit && a.status === "Unverified" && <Button size="sm" variant="outline" className="h-6 px-2 text-[10px]" data-testid={`allergy-verify-${a.id}`} onClick={() => verify(a)}>Verify</Button>}
                  {(data.can_edit || (data.can_report && a.status === "Unverified")) && <Button size="sm" variant="ghost" className="h-6 px-1.5" data-testid={`allergy-remove-${a.id}`} onClick={() => remove(a)}><Trash2 className="h-3 w-3" /></Button>}
                </span>
              </div>
            </div>
          ))}
        </div>
      ))}

      {tab === "vaccines" && (data.vaccinations.length === 0 ? <Empty text="No vaccinations recorded" /> : (
        <Table testid="health-vaccines-table" head={["Vaccine", "Dose", "Status", "Given on", "Due", "Given at", ""]}
          rows={data.vaccinations.map((v) => (
            <tr key={v.id} className="border-b border-indigo-50">
              <td className="py-2 pr-3 font-medium">{v.vaccine}</td><td className="pr-3">{v.dose || "—"}</td>
              <td className="pr-3"><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${v.status === "Given" ? "bg-emerald-50 text-emerald-700" : v.status === "Overdue" ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-800"}`}>{v.status}</span></td>
              <td className="pr-3">{fmtDate(v.date_given)}</td><td className="pr-3">{v.due_date ? fmtDate(v.due_date) : "—"}</td><td className="pr-3 text-slate-500">{v.given_at || "—"}</td>
              <td className="whitespace-nowrap">{data.can_edit && <button data-testid={`health-remove-vaccinations-${v.id}`} onClick={() => removeEntry("vaccinations", v.id)} className="mr-1 rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600" aria-label="Remove"><Trash2 className="h-3 w-3" /></button>}{data.can_edit && v.status !== "Given" && <Button size="sm" variant="outline" className="h-6 px-2 text-[10px]" data-testid={`vaccine-given-${v.id}`} onClick={() => vaxGiven(v)}>Mark given</Button>}</td>
            </tr>))} />
      ))}

      {tab === "medicines" && (data.medicines.length === 0 ? <Empty text="No medicines given at school" /> : (
        <Table testid="health-medicines-table" head={["Date", "Time", "Medicine", "Dose", "Reason", "Parent consent", "Given by", ...(data.can_edit ? [""] : [])]}
          rows={data.medicines.map((m) => (
            <tr key={m.id} className="border-b border-indigo-50">
              <td className="py-2 pr-3 whitespace-nowrap">{fmtDate(m.date)}</td><td className="pr-3">{m.time}</td><td className="pr-3 font-medium">{m.medicine}</td>
              <td className="pr-3">{m.dose}</td><td className="pr-3 text-slate-600">{m.reason || "—"}</td><td className="pr-3">{m.parent_consent}</td><td className="text-slate-500">{m.given_by}</td><Del kind="medicines" id={m.id} />
            </tr>))} />
      ))}

      {tab === "growth" && (growth.length === 0 ? <Empty text="No measurements yet" /> : (
        <div data-testid="health-growth">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="h-56">
              <div className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Height & weight</div>
              <ResponsiveContainer>
                <LineChart data={growth}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" /><XAxis dataKey="label" fontSize={10} />
                  <YAxis yAxisId="h" fontSize={10} domain={["auto", "auto"]} /><YAxis yAxisId="w" orientation="right" fontSize={10} domain={["auto", "auto"]} />
                  <Tooltip /><Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line yAxisId="h" dataKey="height_cm" name="Height (cm)" stroke="rgb(var(--ix-600))" strokeWidth={2} />
                  <Line yAxisId="w" dataKey="weight_kg" name="Weight (kg)" stroke="#f59e0b" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div className="h-56">
              <div className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">BMI</div>
              <ResponsiveContainer>
                <LineChart data={growth}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" /><XAxis dataKey="label" fontSize={10} /><YAxis fontSize={10} domain={[10, 30]} />
                  <Tooltip /><Line dataKey="bmi" name="BMI" stroke="#e11d48" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
          <Table head={["Date", "Height", "Weight", "BMI", "Vision", "Notes"]}
            rows={[...growth].reverse().map((g) => (
              <tr key={g.id} className="border-b border-indigo-50"><td className="py-1.5 pr-3">{fmtDate(g.date)}</td><td className="pr-3">{g.height_cm} cm</td><td className="pr-3">{g.weight_kg} kg</td><td className="pr-3">{g.bmi}</td><td className="pr-3">{g.vision || "—"}</td><td className="text-slate-500">{g.notes}</td></tr>
            ))} />
        </div>
      ))}
    </Panel>
  );
}

/** Banner on the family dashboard for sick-room visits in the last 3 days. */
export function HealthAlert({ sid }) {
  const { data } = useApi(sid ? `/health/${sid}/profile` : null);
  if (!data) return null;
  const since = localDate(new Date(Date.now() - 3 * 864e5));
  const recent = data.visits.filter((v) => v.date >= since);
  if (!recent.length) return null;
  const v = recent[0];
  const serious = ["Sent home", "Picked up by parent", "Referred to hospital"].includes(v.outcome);
  return (
    <div data-testid="health-alert" className={`mb-5 flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${serious ? "border-rose-200 bg-rose-50 text-rose-800" : "border-sky-200 bg-sky-50 text-sky-900"}`}>
      <HeartPulse className="mt-0.5 h-4 w-4 shrink-0" />
      <div><b>Health room visit {v.date === localDate() ? "today" : `on ${fmtDate(v.date)}`}</b> at {v.time_in} — {v.complaint}. Outcome: <b>{v.outcome}</b>{v.treatment && `. Care given: ${v.treatment}`}.
        {recent.length > 1 && <span className="ml-1 text-xs">(+{recent.length - 1} more in the last 3 days)</span>}</div>
    </div>
  );
}
