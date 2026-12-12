import { useState, useEffect } from "react";
import { toast } from "sonner";
import { CalendarDays, Repeat2, Settings2, Trash2, Plus, Save, ChevronLeft, ChevronRight } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const ALL_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const iso = (d) => d.toLocaleDateString("en-CA");
const shift = (s, n) => { const d = new Date(s); d.setDate(d.getDate() + n); return iso(d); };
const todayKey = () => ALL_DAYS[(new Date().getDay() + 6) % 7];

function Pick({ value, onChange, items, placeholder, testid, className = "w-48" }) {
  return (
    <Select value={value || ""} onValueChange={onChange}>
      <SelectTrigger data-testid={testid} className={`h-10 rounded-xl bg-white ${className}`}><SelectValue placeholder={placeholder} /></SelectTrigger>
      <SelectContent>{items.map((i) => <SelectItem key={i.value} value={i.value}>{i.label}</SelectItem>)}</SelectContent>
    </Select>
  );
}

function WeekNav({ date, setDate }) {
  return (
    <div className="flex items-center gap-1">
      <Button size="icon" variant="outline" className="h-10 w-10 rounded-xl" onClick={() => setDate(shift(date, -7))} data-testid="tt-prev-week" aria-label="Previous week"><ChevronLeft className="h-4 w-4" /></Button>
      <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="h-10 w-40 rounded-xl bg-white" data-testid="tt-week-date" />
      <Button size="icon" variant="outline" className="h-10 w-10 rounded-xl" onClick={() => setDate(shift(date, 7))} data-testid="tt-next-week" aria-label="Next week"><ChevronRight className="h-4 w-4" /></Button>
    </div>
  );
}

export function WeekGrid({ structure, dates, cell, onCell, testid = "tt-grid" }) {
  const tk = todayKey();
  return (
    <div className="overflow-x-auto rounded-2xl border border-indigo-100 bg-white" data-testid={testid}>
      <table className="w-full min-w-[760px] table-fixed border-collapse text-sm">
        <thead>
          <tr className="bg-[#1e1b4b] text-white">
            <th className="w-32 p-3 text-left text-xs font-semibold">Period</th>
            {structure.days.map((d) => (
              <th key={d} className={`p-3 text-left text-xs font-semibold ${d === tk && dates?.[d] === iso(new Date()) ? "bg-indigo-600" : ""}`}>
                {d}{dates?.[d] && <div className="font-normal text-indigo-200">{new Date(dates[d]).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}</div>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {structure.periods.map((p) => p.type === "break" ? (
            <tr key={p.id} className="bg-amber-50/60"><td className="p-2 text-xs font-semibold text-amber-800">{p.name}<div className="font-normal">{p.start}–{p.end}</div></td><td colSpan={structure.days.length} className="p-2 text-center text-xs uppercase tracking-widest text-amber-700">{p.name}</td></tr>
          ) : (
            <tr key={p.id} className="border-t border-indigo-50">
              <td className="p-2 align-top text-xs"><div className="font-semibold text-[#1e1b4b]">{p.name}</div><div className="text-slate-400">{p.start}–{p.end}</div></td>
              {structure.days.map((d) => {
                const c = cell(d, p.id);
                return (
                  <td key={d} className="p-1 align-top">
                    <button type="button" disabled={!onCell} onClick={() => onCell?.(d, p)} data-testid={`tt-cell-${d}-${p.id}`}
                      className={`min-h-[58px] w-full rounded-xl border p-2 text-left transition-colors ${c?.tone || "border-dashed border-slate-200 text-slate-300"} ${onCell ? "hover:border-indigo-400" : "cursor-default"}`}>
                      {c ? c.body : onCell ? <Plus className="h-3 w-3" /> : "—"}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function slotCell(s, sub) {
  if (!s) return null;
  const tone = sub ? "border-violet-300 bg-violet-50" : s.subject_id ? "border-indigo-100 bg-indigo-50/50" : "border-emerald-100 bg-emerald-50/60";
  return {
    tone,
    body: (
      <>
        <div className="text-xs font-semibold text-[#1e1b4b]">{s.subject}</div>
        {sub ? <div className="text-[10px] font-semibold text-violet-700">Sub: {sub.substitute}<span className="ml-1 font-normal line-through text-slate-400">{s.teacher}</span></div>
          : <div className="text-[10px] text-slate-500">{s.teacher}</div>}
        {s.room && <div className="text-[10px] text-slate-400">{s.room}</div>}
      </>
    ),
  };
}

function SlotDialog({ open, onClose, sectionId, slot, cfg, onSaved }) {
  const [f, setF] = useState({});
  useEffect(() => {
    if (slot) setF({ subject_id: slot.existing?.subject_id || "", teacher_id: slot.existing?.teacher_id || "", label: slot.existing?.label || "", room: slot.existing?.room || "" });
  }, [slot]);
  if (!slot) return null;
  const sec = cfg.sections.find((s) => s.id === sectionId);
  const subs = cfg.subjects.filter((s) => (s.grade_ids || []).includes(sec?.grade_id));
  const mapped = cfg.assignments.find((a) => a.section_id === sectionId && a.subject_id === f.subject_id)?.teacher_id;
  const save = async (clear) => {
    try {
      await api.put(`/timetable/section/${sectionId}/slot`, clear ? { day: slot.day, period_id: slot.period.id } :
        { day: slot.day, period_id: slot.period.id, subject_id: f.subject_id || null, teacher_id: f.subject_id ? f.teacher_id || null : null, label: f.subject_id ? null : f.label || null, room: f.room });
      toast.success(clear ? "Period cleared" : "Period saved");
      onSaved();
      onClose();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{slot.day} · {slot.period.name} ({slot.period.start}–{slot.period.end})</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Subject"><Pick testid="slot-subject-select" className="w-full" value={f.subject_id} onChange={(v) => setF({ ...f, subject_id: v, teacher_id: cfg.assignments.find((a) => a.section_id === sectionId && a.subject_id === v)?.teacher_id || f.teacher_id })} placeholder="Choose subject" items={subs.map((s) => ({ value: s.id, label: s.name }))} /></Field>
          {f.subject_id ? (
            <Field label={`Teacher${mapped ? " (mapped teacher pre-selected)" : ""}`}><Pick testid="slot-teacher-select" className="w-full" value={f.teacher_id} onChange={(v) => setF({ ...f, teacher_id: v })} placeholder="Choose teacher" items={cfg.teachers.map((t) => ({ value: t.user_id, label: t.name }))} /></Field>
          ) : (
            <Field label="Or an activity without a subject (e.g. Library, Games)"><Input data-testid="slot-label-input" value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} /></Field>
          )}
          <Field label="Room"><Input data-testid="slot-room-input" value={f.room} onChange={(e) => setF({ ...f, room: e.target.value })} /></Field>
          <div className="flex gap-2">
            <Button data-testid="slot-save-btn" onClick={() => save(false)} disabled={!f.subject_id && !f.label} className="flex-1 bg-indigo-600"><Save className="mr-2 h-4 w-4" /> Save</Button>
            {slot.existing && <Button data-testid="slot-clear-btn" variant="outline" onClick={() => save(true)}><Trash2 className="h-4 w-4" /></Button>}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function SectionView({ sectionId, date, editable }) {
  const { cfg } = useConfig();
  const { data, mutate } = useApi(sectionId ? `/timetable/section/${sectionId}?date=${date}` : null);
  const [slot, setSlot] = useState(null);
  if (!sectionId) return <Empty text="Choose a section" />;
  if (!data || !cfg) return <Loader />;
  const find = (d, pid) => data.slots.find((s) => s.day === d && s.period_id === pid);
  const autoGen = async () => {
    try {
      const { data: r } = await api.post(`/timetable/section/${sectionId}/auto-generate`);
      toast.success(`Auto-generated ${r.placed} periods${r.unfilled ? ` · ${r.unfilled} left empty (no free mapped teacher)` : ""}`);
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const subFor = (d, pid) => data.substitutions.find((s) => s.date === data.dates[d] && s.period_id === pid);
  return (
    <>
      {editable && <div className="mb-3 flex items-center gap-2"><Button size="sm" data-testid="tt-autogen-btn" onClick={autoGen} className="bg-indigo-600">Auto-generate empty periods</Button><span className="text-xs text-slate-500">Uses teacher mapping, avoids teacher clashes and spreads subjects across the week.</span></div>}
      <WeekGrid structure={data.structure} dates={data.dates} cell={(d, pid) => slotCell(find(d, pid), subFor(d, pid))}
        onCell={editable ? (d, p) => setSlot({ day: d, period: p, existing: find(d, p.id) }) : null} />
      <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-500">
        <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-indigo-100" /> Subject</span>
        <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-emerald-100" /> Activity</span>
        <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-violet-200" /> Substitution this week</span>
      </div>
      {editable && <SlotDialog open={!!slot} slot={slot} onClose={() => setSlot(null)} sectionId={sectionId} cfg={cfg} onSaved={mutate} />}
    </>
  );
}

function MyWeek({ date }) {
  const { data } = useApi(`/timetable/teacher/me?date=${date}`);
  if (!data) return <Loader />;
  const covered = new Set(data.covered.map((c) => c.join("|")));
  const cell = (d, pid) => {
    const duty = data.duties.find((x) => x.date === data.dates[d] && x.period_id === pid);
    if (duty) return { tone: "border-violet-300 bg-violet-50", body: <><div className="text-xs font-bold text-violet-800">Substitution</div><div className="text-[10px] text-violet-700">{duty.section} · for {duty.original}</div></> };
    const s = data.slots.find((x) => x.day === d && x.period_id === pid);
    if (!s) return null;
    const off = covered.has(`${data.dates[d]}|${s.section_id}|${pid}`);
    return { tone: off ? "border-slate-200 bg-slate-50 opacity-60" : "border-indigo-100 bg-indigo-50/50", body: <><div className="text-xs font-semibold">{s.section}</div><div className="text-[10px] text-slate-500">{s.subject}{off ? " · covered by substitute" : ""}</div>{s.room && <div className="text-[10px] text-slate-400">{s.room}</div>}</> };
  };
  return (
    <>
      {data.duties.length > 0 && <div className="mb-4 rounded-xl bg-violet-50 px-4 py-3 text-sm text-violet-800" data-testid="my-duties-banner">You have {data.duties.length} substitution duty(ies) this week — highlighted in violet.</div>}
      <WeekGrid structure={data.structure} dates={data.dates} cell={cell} testid="my-week-grid" />
    </>
  );
}

function Substitutions() {
  const [date, setDate] = useState(iso(new Date()));
  const [teacher, setTeacher] = useState("");
  const [reason, setReason] = useState("");
  const { data, mutate } = useApi(`/timetable/day?date=${date}${teacher ? `&teacher_id=${teacher}` : ""}`);
  const assign = async (p, sub) => {
    try {
      await api.post("/timetable/substitutions", { date, section_id: p.section_id, period_id: p.period_id, substitute_teacher_id: sub, reason });
      toast.success("Substitute assigned · teacher notified in-app");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const cancel = async (id) => {
    await api.delete(`/timetable/substitutions/${id}`).then(() => toast.success("Substitution cancelled")).catch((e) => toast.error(errMsg(e)));
    mutate();
  };
  const pname = (pid) => data?.structure.periods.find((x) => x.id === pid);
  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <Panel title="Arrange cover for an absent teacher" className="lg:col-span-3" testid="sub-arrange">
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <Field label="Date"><Input data-testid="sub-date-input" type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
          <Field label="Absent teacher"><Pick testid="sub-teacher-select" className="w-full" value={teacher} onChange={setTeacher} placeholder="Choose teacher" items={(data?.teachers || []).map((t) => ({ value: t.user_id, label: t.name }))} /></Field>
          <Field label="Reason"><Input data-testid="sub-reason-input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. On leave" /></Field>
        </div>
        {!data ? <Loader /> : !teacher ? <Empty text="Choose the absent teacher to see their periods" /> : data.periods.length === 0 ? <Empty text={`No periods scheduled on ${data.day}`} /> : (
          <div className="divide-y divide-indigo-50">
            {data.periods.map((p) => (
              <div key={`${p.section_id}-${p.period_id}`} className="flex flex-wrap items-center justify-between gap-3 py-3" data-testid={`sub-period-${p.period_id}`}>
                <div><div className="font-semibold">{pname(p.period_id)?.name} · {p.section}</div><div className="text-xs text-slate-500">{pname(p.period_id)?.start}–{pname(p.period_id)?.end} · {p.subject}</div></div>
                {p.substitution ? <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-semibold text-violet-700">Covered by {p.substitution.substitute}</span> : (
                  p.free_teachers.length === 0 ? <span className="text-xs text-rose-600">No free teacher</span> :
                    <Pick testid={`sub-assign-${p.period_id}`} value="" onChange={(v) => assign(p, v)} placeholder="Assign free teacher" items={p.free_teachers.map((t) => ({ value: t.user_id, label: t.name }))} />
                )}
              </div>
            ))}
          </div>
        )}
      </Panel>
      <Panel title={`Substitutions on ${date}`} className="lg:col-span-2" testid="sub-list">
        {!data ? <Loader /> : data.substitutions.length === 0 ? <Empty text="None" /> : data.substitutions.map((s) => (
          <div key={s.id} className="flex items-center justify-between border-b border-indigo-50 py-2.5 text-sm last:border-0" data-testid={`sub-row-${s.id}`}>
            <div><div className="font-medium">{pname(s.period_id)?.name} · {s.section}</div><div className="text-xs text-slate-500">{s.original} → <b className="text-violet-700">{s.substitute}</b>{s.reason ? ` · ${s.reason}` : ""}</div></div>
            <button onClick={() => cancel(s.id)} className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" data-testid={`sub-cancel-${s.id}`} aria-label="Cancel substitution"><Trash2 className="h-4 w-4" /></button>
          </div>
        ))}
      </Panel>
    </div>
  );
}

function StructureEditor() {
  const { data, mutate } = useApi("/timetable/structure");
  const [f, setF] = useState(null);
  useEffect(() => { if (data) setF(JSON.parse(JSON.stringify(data))); }, [data]);
  if (!f) return <Loader />;
  const setP = (i, k, v) => setF({ ...f, periods: f.periods.map((p, j) => (j === i ? { ...p, [k]: v } : p)) });
  const save = async () => {
    try {
      const { data: r } = await api.put("/timetable/structure", f);
      toast.success(`Timetable structure saved${r.cleared_slots ? ` · ${r.cleared_slots} orphaned periods cleared` : ""}`);
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="School days & periods" testid="tt-structure">
      <div className="mb-5 flex flex-wrap gap-4">
        {ALL_DAYS.map((d) => (
          <label key={d} className="flex items-center gap-2 text-sm"><Checkbox data-testid={`tt-day-${d}`} checked={f.days.includes(d)} onCheckedChange={(c) => setF({ ...f, days: c ? [...f.days, d] : f.days.filter((x) => x !== d) })} /> {d}</label>
        ))}
      </div>
      <div className="space-y-2">
        {f.periods.map((p, i) => (
          <div key={p.id || i} className="grid grid-cols-2 items-center gap-2 sm:grid-cols-[1fr_120px_120px_140px_40px]" data-testid={`tt-period-row-${i}`}>
            <Input data-testid={`tt-period-name-${i}`} value={p.name} onChange={(e) => setP(i, "name", e.target.value)} />
            <Input data-testid={`tt-period-start-${i}`} type="time" value={p.start} onChange={(e) => setP(i, "start", e.target.value)} />
            <Input data-testid={`tt-period-end-${i}`} type="time" value={p.end} onChange={(e) => setP(i, "end", e.target.value)} />
            <Pick testid={`tt-period-type-${i}`} className="w-full" value={p.type} onChange={(v) => setP(i, "type", v)} items={[{ value: "class", label: "Class period" }, { value: "break", label: "Break" }]} />
            <button onClick={() => setF({ ...f, periods: f.periods.filter((_, j) => j !== i) })} className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" data-testid={`tt-period-del-${i}`} aria-label="Remove period"><Trash2 className="h-4 w-4" /></button>
          </div>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="outline" data-testid="tt-add-period-btn" onClick={() => { const last = f.periods[f.periods.length - 1]; const st = last?.end || "08:00"; const [h, m] = st.split(":").map(Number); const t = h * 60 + m + 40; const en = `${String(Math.floor(t / 60) % 24).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`; setF({ ...f, periods: [...f.periods, { name: `Period ${f.periods.filter((x) => x.type === "class").length + 1}`, start: st, end: en, type: "class" }] }); }}><Plus className="mr-1 h-4 w-4" /> Add period</Button>
        <Button data-testid="tt-structure-save-btn" onClick={save} className="bg-indigo-600"><Save className="mr-2 h-4 w-4" /> Save structure</Button>
      </div>
      <p className="mt-3 text-xs text-slate-500">Removing a period or a day also clears the timetable entries scheduled in it.</p>
    </Panel>
  );
}

function FamilyView({ date }) {
  const { data } = useApi("/dashboard/family");
  const [idx, setIdx] = useState(0);
  if (!data) return <Loader />;
  if (!data.children.length) return <Empty text="No student linked to your account" />;
  const c = data.children[idx];
  return (
    <>
      {data.children.length > 1 && (
        <div className="mb-4 flex gap-2" data-testid="tt-child-selector">
          {data.children.map((k, i) => <button key={k.id} data-testid={`tt-child-${i}`} onClick={() => setIdx(i)} className={`rounded-xl border px-4 py-2 text-sm ${i === idx ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-100 bg-white"}`}>{k.name} · {k.class}</button>)}
        </div>
      )}
      <SectionView sectionId={c.section_id} date={date} editable={false} key={c.section_id} />
    </>
  );
}

export default function Timetable() {
  const { has } = useAuth();
  const { sortedSections, sectionLabel } = useConfig();
  const [date, setDate] = useState(iso(new Date()));
  const [section, setSection] = useState("");
  useEffect(() => {
    if (!section && sortedSections?.length) setSection(sortedSections[0].id);
  }, [section, sortedSections]);
  const manager = has("institution_admin", "principal");
  const teacher = has("teacher");
  const staff = manager || teacher || has("admission_staff");
  const [tab, setTab] = useState(teacher && !manager ? "mine" : "class");
  const sectionPicker = <Pick testid="tt-section-select" value={section} onChange={setSection} placeholder="Choose section" items={(sortedSections || []).map((s) => ({ value: s.id, label: sectionLabel(s.id) }))} />;
  return (
    <div>
      <PageHeader eyebrow="Timetable" title="Weekly timetable" subtitle={manager ? "Click any period to schedule it. Teacher clashes are blocked; substitutions show for the chosen week." : "Each day's periods, with substitutions for this week."}
        actions={(!staff || tab === "class" || tab === "mine") && <WeekNav date={date} setDate={setDate} />} />
      {!staff ? <FamilyView date={date} /> : (
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList className="mb-6 flex h-auto flex-wrap justify-start bg-white p-1">
            {teacher && <TabsTrigger value="mine" data-testid="tt-tab-mine" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white"><CalendarDays className="mr-1 h-4 w-4" /> My week</TabsTrigger>}
            <TabsTrigger value="class" data-testid="tt-tab-class" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white"><CalendarDays className="mr-1 h-4 w-4" /> Class timetable</TabsTrigger>
            {manager && <TabsTrigger value="subs" data-testid="tt-tab-subs" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white"><Repeat2 className="mr-1 h-4 w-4" /> Substitutions</TabsTrigger>}
            {manager && <TabsTrigger value="structure" data-testid="tt-tab-structure" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white"><Settings2 className="mr-1 h-4 w-4" /> Periods & days</TabsTrigger>}
          </TabsList>
          {teacher && <TabsContent value="mine"><MyWeek date={date} /></TabsContent>}
          <TabsContent value="class"><div className="mb-4">{sectionPicker}</div><SectionView sectionId={section} date={date} editable={manager} key={section} /></TabsContent>
          {manager && <TabsContent value="subs"><Substitutions /></TabsContent>}
          {manager && <TabsContent value="structure"><StructureEditor /></TabsContent>}
        </Tabs>
      )}
    </div>
  );
}
