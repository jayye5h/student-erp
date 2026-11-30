import { useState, useEffect } from "react";
import { toast } from "sonner";
import { Plus, Trash2, Save } from "lucide-react";
import { api, errMsg, useConfig } from "@/lib/api";
import { PageHeader, Panel, Loader, Field, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Checkbox } from "@/components/ui/checkbox";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { AdmissionFormBuilder } from "@/components/AdmissionForm";
import { NumberingPanel, CertTemplatesPanel, CommTemplatesPanel, GoLivePanel } from "@/components/InstitutionConfig";

function FieldInput({ f, value, onChange, cfg, kind }) {
  const tid = `cfg-${kind}-${f.key}-input`;
  if (f.type === "bool") return <Switch data-testid={tid} checked={!!value} onCheckedChange={onChange} />;
  if (f.type === "select") {
    const opts = f.options(cfg);
    return (
      <Select value={value || ""} onValueChange={onChange}>
        <SelectTrigger data-testid={tid}><SelectValue placeholder="Select" /></SelectTrigger>
        <SelectContent>{opts.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}</SelectContent>
      </Select>
    );
  }
  if (f.type === "multi") {
    return (
      <div className="flex flex-wrap gap-3 pt-1">
        {f.options(cfg).map((o) => (
          <label key={o.value} className="flex items-center gap-1.5 text-xs">
            <Checkbox checked={(value || []).includes(o.value)} onCheckedChange={(c) => onChange(c ? [...(value || []), o.value] : (value || []).filter((x) => x !== o.value))} /> {o.label}
          </label>
        ))}
      </div>
    );
  }
  return <Input data-testid={tid} type={f.type || "text"} value={value ?? ""} onChange={(e) => onChange(f.type === "number" ? Number(e.target.value) : e.target.value)} />;
}

function ConfigList({ kind, title, fields, render, cfg, reload }) {
  const [draft, setDraft] = useState({});
  const add = async () => {
    try {
      await api.post(`/config/${kind}`, draft);
      setDraft({});
      toast.success(`${title} added`);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const del = async (id) => {
    if (!window.confirm("Delete this item?")) return;
    try {
      await api.delete(`/config/${kind}/${id}`);
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title={title} testid={`cfg-panel-${kind}`}>
      <div className="mb-5 grid items-end gap-3 rounded-xl bg-indigo-50/40 p-4 sm:grid-cols-2 lg:grid-cols-4">
        {fields.map((f) => <Field key={f.key} label={f.label}><FieldInput f={f} kind={kind} cfg={cfg} value={draft[f.key]} onChange={(v) => setDraft({ ...draft, [f.key]: v })} /></Field>)}
        <Button data-testid={`cfg-add-${kind}-btn`} onClick={add} className="bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> Add</Button>
      </div>
      {cfg[kind].length === 0 ? <Empty /> : (
        <div className="divide-y divide-indigo-50">
          {cfg[kind].map((x) => (
            <div key={x.id} className="flex items-center justify-between py-2.5 text-sm" data-testid={`cfg-row-${kind}-${x.id}`}>
              <div>{render(x)}</div>
              <button onClick={() => del(x.id)} className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" data-testid={`cfg-del-${kind}-${x.id}`} aria-label="Delete"><Trash2 className="h-4 w-4" /></button>
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}

function Profile({ cfg, reload }) {
  const [f, setF] = useState({});
  useEffect(() => {
    setF({ ...cfg.tenant, attendance_threshold: cfg.tenant.settings?.attendance_threshold ?? 75 });
  }, [cfg.tenant]);
  const save = async () => {
    try {
      await api.put("/config/tenant", f);
      toast.success("Profile saved");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const keys = [["name", "Institution name"], ["legal_name", "Legal entity"], ["registration_no", "Registration no."], ["board", "Board"], ["city", "City"], ["address", "Address"], ["phone", "Phone"], ["email", "Email"], ["website", "Website"], ["motto", "Motto"], ["code", "SMS sender code"], ["trust_name", "Trust / society"], ["accreditation", "Accreditation (NAAC / NIRF)"]];
  const onLogo = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 300 * 1024) {
      toast.error("Logo must be under 300 KB");
      return;
    }
    const rd = new FileReader();
    rd.onload = () => setF((x) => ({ ...x, logo: rd.result }));
    rd.readAsDataURL(file);
  };
  return (
    <Panel title="Institution profile" testid="cfg-profile">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {keys.map(([k, l]) => <Field key={k} label={l}><Input data-testid={`profile-${k}-input`} value={f[k] || ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></Field>)}
        <Field label="Chronic absence threshold (%)"><Input data-testid="profile-threshold-input" type="number" value={f.attendance_threshold ?? ""} onChange={(e) => setF({ ...f, attendance_threshold: e.target.value })} /></Field>
        <Field label="Academic year pattern">
          <Select value={f.year_pattern || "April-March"} onValueChange={(v) => setF({ ...f, year_pattern: v })}><SelectTrigger data-testid="profile-year-pattern"><SelectValue /></SelectTrigger>
            <SelectContent>{["April-March", "June-May", "January-December", "Custom"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select>
        </Field>
        <Field label="Brand colour"><div className="flex gap-2"><input type="color" value={f.brand_color || "rgb(var(--ix-600))"} onChange={(e) => setF({ ...f, brand_color: e.target.value })} className="h-10 w-12 rounded border" data-testid="profile-brand-color" /><Input value={f.brand_color || ""} onChange={(e) => setF({ ...f, brand_color: e.target.value })} placeholder="rgb(var(--ix-600))" /></div></Field>
        <Field label="Logo (PNG/JPG, under 300 KB)"><div className="flex items-center gap-2">{f.logo && <img src={f.logo} alt="logo" className="h-10 w-10 rounded border object-contain" data-testid="profile-logo-preview" />}<Input type="file" accept="image/png,image/jpeg" onChange={onLogo} data-testid="profile-logo-input" /></div></Field>
      </div>
      <Button data-testid="profile-save-btn" onClick={save} className="mt-5 bg-indigo-600"><Save className="mr-2 h-4 w-4" /> Save profile</Button>
    </Panel>
  );
}

function Mapping({ cfg, reload, sectionLabel, sortedSections }) {
  const current = (sec, sub) => cfg.assignments.find((a) => a.section_id === sec && a.subject_id === sub)?.teacher_id || "";
  const set = async (section_id, subject_id, teacher_id) => {
    try {
      await api.post("/config/assignments", { section_id, subject_id, teacher_id });
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="Subject-teacher mapping" testid="cfg-mapping">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs text-slate-500"><th className="py-2 pr-3">Section</th>{cfg.subjects.map((s) => <th key={s.id} className="px-2 py-2">{s.name}</th>)}</tr></thead>
          <tbody>
            {sortedSections.map((sec) => (
              <tr key={sec.id} className="border-t border-indigo-50">
                <td className="py-2 pr-3 font-medium">{sectionLabel(sec.id)}</td>
                {cfg.subjects.map((sub) => (
                  <td key={sub.id} className="px-2 py-2">
                    <Select value={current(sec.id, sub.id)} onValueChange={(v) => set(sec.id, sub.id, v)}>
                      <SelectTrigger className="h-8 min-w-[130px] text-xs" data-testid={`map-${sec.id}-${sub.id}`}><SelectValue placeholder="—" /></SelectTrigger>
                      <SelectContent>{cfg.teachers.map((t) => <SelectItem key={t.user_id} value={t.user_id}>{t.name}</SelectItem>)}</SelectContent>
                    </Select>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

export default function Setup() {
  const c = useConfig();
  const { cfg, mutate } = c;
  if (!cfg) return <Loader />;
  const gradeOpts = (x) => x.grades.map((g) => ({ value: g.id, label: g.name }));
  const props = { cfg, reload: mutate };
  return (
    <div>
      <PageHeader eyebrow="Configuration" title="Institution setup" subtitle="The foundation layer — every module reads from these settings." />
      <Tabs defaultValue="profile">
        <TabsList className="mb-6 flex h-auto flex-wrap justify-start bg-white p-1">
          {[["profile", "Profile"], ["campuses", "Campuses"], ["years", "Academic years"], ["grades", "Grades & sections"], ["subjects", "Subjects"], ["mapping", "Teacher mapping"], ["admission-form", "Admission form"], ["numbering", "Numbering"], ["certificates", "Certificates"], ["templates", "Message templates"], ["golive", "Go-live"]].map(([v, l]) => (
            <TabsTrigger key={v} value={v} data-testid={`setup-tab-${v}`} className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">{l}</TabsTrigger>
          ))}
        </TabsList>
        <TabsContent value="profile"><Profile {...props} /></TabsContent>
        <TabsContent value="campuses">
          <ConfigList {...props} kind="campuses" title="Campus" fields={[{ key: "name", label: "Name" }, { key: "address", label: "Address" }, { key: "phone", label: "Phone" }]} render={(x) => <><b>{x.name}</b> <span className="text-slate-500">· {x.address}</span></>} />
        </TabsContent>
        <TabsContent value="years">
          <ConfigList {...props} kind="academic_years" title="Academic year" fields={[{ key: "name", label: "Name (e.g. 2027-28)" }, { key: "start_date", label: "Start", type: "date" }, { key: "end_date", label: "End", type: "date" }, { key: "is_current", label: "Current year", type: "bool" }]}
            render={(x) => <><b>{x.name}</b> <span className="text-slate-500">· {x.start_date} → {x.end_date}</span> {x.is_current && <span className="ml-2 rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">Current</span>}</>} />
        </TabsContent>
        <TabsContent value="grades" className="grid gap-6 lg:grid-cols-2">
          <ConfigList {...props} kind="grades" title="Grade" fields={[{ key: "name", label: "Name" }, { key: "order", label: "Order", type: "number" }, { key: "band", label: "Band" }]} render={(x) => <><b>{x.name}</b> <span className="text-slate-500">· {x.band}</span></>} />
          <ConfigList {...props} kind="sections" title="Section" fields={[{ key: "grade_id", label: "Grade", type: "select", options: gradeOpts }, { key: "name", label: "Section name" }, { key: "capacity", label: "Capacity", type: "number" },
            { key: "class_teacher_id", label: "Class teacher", type: "select", options: (x) => x.teachers.map((t) => ({ value: t.user_id, label: t.name })) }]}
            render={(x) => <><b>{c.sectionLabel(x.id)}</b> <span className="text-slate-500">· {c.teacherName(x.class_teacher_id) || "No class teacher"} · cap {x.capacity || 40}</span></>} />
        </TabsContent>
        <TabsContent value="subjects">
          <ConfigList {...props} kind="subjects" title="Subject" fields={[{ key: "name", label: "Name" }, { key: "code", label: "Code" }, { key: "type", label: "Type (Core, Language…)" }, { key: "grade_ids", label: "Grades", type: "multi", options: gradeOpts }]}
            render={(x) => <><b>{x.name}</b> <span className="text-slate-500">· {x.code} · {x.type} · {(x.grade_ids || []).map(c.gradeName).join(", ")}</span></>} />
        </TabsContent>
        <TabsContent value="mapping"><Mapping {...props} sectionLabel={c.sectionLabel} sortedSections={c.sortedSections} /></TabsContent>
        <TabsContent value="admission-form"><AdmissionFormBuilder /></TabsContent>
        <TabsContent value="numbering"><NumberingPanel /></TabsContent>
        <TabsContent value="certificates"><CertTemplatesPanel /></TabsContent>
        <TabsContent value="templates"><CommTemplatesPanel /></TabsContent>
        <TabsContent value="golive"><GoLivePanel /></TabsContent>
      </Tabs>
    </div>
  );
}
