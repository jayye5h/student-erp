import { useState, useEffect } from "react";
import { toast } from "sonner";
import { ArrowUp, ArrowDown, Trash2, Plus, Save, Lock } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { Panel, Loader, Field, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const TYPES = [["text", "Short text"], ["number", "Number"], ["date", "Date"], ["dropdown", "Dropdown"], ["yesno", "Yes / No"]];
let uid = 0;
const withUid = (f) => ({ ...f, _uid: ++uid, optionsText: (f.options || []).join(", ") });

function FieldRow({ f, i, last, upd, move, remove }) {
  return (
    <div className="grid items-center gap-2 border-b border-indigo-50 py-2 text-sm last:border-0 md:grid-cols-[auto_1fr_140px_1fr_auto]" data-testid={`form-field-row-${i}`}>
      <div className="flex gap-0.5">
        <button disabled={i === 0} onClick={() => move(i, -1)} className="rounded p-1 text-slate-400 hover:bg-indigo-50 disabled:opacity-30" data-testid={`form-field-up-${i}`} aria-label="Move up"><ArrowUp className="h-3.5 w-3.5" /></button>
        <button disabled={last} onClick={() => move(i, 1)} className="rounded p-1 text-slate-400 hover:bg-indigo-50 disabled:opacity-30" data-testid={`form-field-down-${i}`} aria-label="Move down"><ArrowDown className="h-3.5 w-3.5" /></button>
      </div>
      <Input className="h-8" value={f.label} placeholder="Question label" onChange={(e) => upd(i, { label: e.target.value })} data-testid={`form-field-label-${i}`} />
      <Select value={f.type} onValueChange={(v) => upd(i, { type: v })}>
        <SelectTrigger className="h-8 text-xs" data-testid={`form-field-type-${i}`}><SelectValue /></SelectTrigger>
        <SelectContent>{TYPES.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent>
      </Select>
      {f.type === "dropdown"
        ? <Input className="h-8" value={f.optionsText} placeholder="Options, comma separated" onChange={(e) => upd(i, { optionsText: e.target.value })} data-testid={`form-field-options-${i}`} />
        : <span className="text-xs text-slate-400">—</span>}
      <div className="flex items-center gap-3 text-xs text-slate-600">
        <label className="flex items-center gap-1">Required <Switch checked={f.required} onCheckedChange={(v) => upd(i, { required: v })} data-testid={`form-field-required-${i}`} /></label>
        <label className="flex items-center gap-1">Show <Switch checked={!f.hidden} onCheckedChange={(v) => upd(i, { hidden: !v })} data-testid={`form-field-show-${i}`} /></label>
        <button onClick={() => remove(i)} className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600" data-testid={`form-field-delete-${i}`} aria-label="Remove field"><Trash2 className="h-4 w-4" /></button>
      </div>
    </div>
  );
}

export function AdmissionFormBuilder({ tenantId }) {
  const path = tenantId ? `/platform/tenants/${tenantId}/admission-form` : "/admissions/form";
  const { data, mutate } = useApi(path);
  const [fields, setFields] = useState(null);
  useEffect(() => {
    if (data) setFields(data.fields.map(withUid));
  }, [data]);
  if (!data || !fields) return <Loader />;
  const upd = (i, patch) => setFields(fields.map((f, j) => (j === i ? { ...f, ...patch } : f)));
  const move = (i, d) => {
    const n = [...fields];
    [n[i], n[i + d]] = [n[i + d], n[i]];
    setFields(n);
  };
  const add = () => setFields([...fields, withUid({ key: "", label: "", type: "text", options: [], required: false, hidden: false })]);
  const save = async () => {
    try {
      const out = fields.map(({ _uid, optionsText, ...f }) => ({ ...f, options: optionsText.split(",").map((s) => s.trim()).filter(Boolean) }));
      await api.put(path, { fields: out });
      toast.success("Admission form saved");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="Online admission form" testid="admission-form-builder" action={<Button size="sm" onClick={save} className="bg-indigo-600" data-testid="form-save-btn"><Save className="mr-1 h-3.5 w-3.5" /> Save form</Button>}>
      <div className="mb-3 flex flex-wrap gap-1.5" data-testid="form-core-fields">
        {data.core.map((c) => <span key={c.key} className="flex items-center gap-1 rounded-md bg-slate-100 px-2 py-1 text-xs text-slate-600"><Lock className="h-3 w-3" />{c.label}</span>)}
        <span className="px-1 py-1 text-xs text-slate-400">Core fields always stay on the form</span>
      </div>
      {fields.length === 0 ? <Empty text="No extra questions yet" /> : fields.map((f, i) => <FieldRow key={f._uid} f={f} i={i} last={i === fields.length - 1} upd={upd} move={move} remove={(j) => setFields(fields.filter((_, k) => k !== j))} />)}
      <Button size="sm" variant="outline" onClick={add} className="mt-3" data-testid="form-add-field-btn"><Plus className="mr-1 h-3.5 w-3.5" /> Add question</Button>
    </Panel>
  );
}

function CustomInput({ f, value, set }) {
  const tid = `custom-${f.key}-input`;
  if (f.type === "dropdown" || f.type === "yesno") {
    const opts = f.type === "yesno" ? ["Yes", "No"] : f.options;
    const v = f.type === "yesno" ? (value === true ? "Yes" : value === false ? "No" : "") : value || "";
    return (
      <Select value={v} onValueChange={(x) => set(f.type === "yesno" ? x === "Yes" : x)}>
        <SelectTrigger data-testid={tid}><SelectValue placeholder="Select" /></SelectTrigger>
        <SelectContent>{opts.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
      </Select>
    );
  }
  return <Input data-testid={tid} type={f.type === "text" ? "text" : f.type} value={value ?? ""} onChange={(e) => set(e.target.value)} />;
}

export function CustomFieldInputs({ fields, value, onChange }) {
  return (fields || []).filter((f) => !f.hidden).map((f) => (
    <Field key={f.key} label={`${f.label}${f.required ? " *" : ""}`}>
      <CustomInput f={f} value={value[f.key]} set={(v) => onChange({ ...value, [f.key]: v })} />
    </Field>
  ));
}

export const missingRequired = (fields, value) => (fields || []).some((f) => !f.hidden && f.required && (value[f.key] === undefined || value[f.key] === ""));

export function CustomAnswers({ answers }) {
  const { data } = useApi("/admissions/form");
  const entries = Object.entries(answers || {});
  if (!entries.length) return null;
  const label = (k) => data?.fields.find((f) => f.key === k)?.label || k.replace(/_/g, " ");
  const show = (v) => (v === true ? "Yes" : v === false ? "No" : String(v));
  return (
    <Panel title="Form answers" testid="applicant-custom-answers">
      <div className="grid gap-3 text-sm sm:grid-cols-2">
        {entries.map(([k, v]) => <div key={k} data-testid={`custom-answer-${k}`}><div className="text-xs text-slate-500">{label(k)}</div>{show(v)}</div>)}
      </div>
    </Panel>
  );
}
