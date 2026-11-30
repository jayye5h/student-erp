import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Plus, Trash2, Clock, Users, ArrowLeft, UserPlus, Save } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Panel, Loader, Field, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const NEW_BATCH = { course_id: "", name: "", days: [], start_time: "07:00", end_time: "09:00", teacher_id: "", capacity: 30, start_date: "" };
const today = () => new Date().toISOString().slice(0, 10);

function NewBatch({ courses, onDone }) {
  const { cfg } = useConfig();
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(NEW_BATCH);
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? e.target.value : e });
  const submit = async () => {
    try {
      await api.post("/coaching/batches", { ...f, capacity: Number(f.capacity) });
      toast.success("Batch created");
      setOpen(false);
      setF(NEW_BATCH);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-batch-btn" disabled={!courses.length} className="bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> New batch</Button></DialogTrigger>
      <DialogContent className="max-w-xl">
        <DialogHeader><DialogTitle>New batch</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Course"><Select value={f.course_id} onValueChange={set("course_id")}><SelectTrigger data-testid="batch-course-select"><SelectValue placeholder="Select" /></SelectTrigger>
            <SelectContent>{courses.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Batch name"><Input data-testid="batch-name-input" value={f.name} onChange={set("name")} placeholder="e.g. JEE Evening B2" /></Field>
          <Field label="Teacher"><Select value={f.teacher_id} onValueChange={set("teacher_id")}><SelectTrigger data-testid="batch-teacher-select"><SelectValue placeholder="Select" /></SelectTrigger>
            <SelectContent>{(cfg?.teachers || []).map((t) => <SelectItem key={t.user_id} value={t.user_id}>{t.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Seat limit"><Input data-testid="batch-capacity-input" type="number" value={f.capacity} onChange={set("capacity")} /></Field>
          <Field label="Starts at"><Input data-testid="batch-start-input" type="time" value={f.start_time} onChange={set("start_time")} /></Field>
          <Field label="Ends at"><Input data-testid="batch-end-input" type="time" value={f.end_time} onChange={set("end_time")} /></Field>
          <Field label="Start date"><Input data-testid="batch-start-date-input" type="date" value={f.start_date} onChange={set("start_date")} /></Field>
          <Field label="Days">
            <div className="flex flex-wrap gap-2 pt-1">{DAYS.map((d) => (
              <label key={d} className="flex items-center gap-1 text-xs"><Checkbox data-testid={`batch-day-${d}`} checked={f.days.includes(d)} onCheckedChange={(c) => setF({ ...f, days: c ? [...f.days, d] : f.days.filter((x) => x !== d) })} />{d}</label>
            ))}</div>
          </Field>
        </div>
        <Button data-testid="batch-submit-btn" onClick={submit} disabled={!f.course_id || !f.name || !f.teacher_id || !f.days.length} className="mt-2 bg-indigo-600">Create batch</Button>
      </DialogContent>
    </Dialog>
  );
}

function BatchCard({ b }) {
  const pct = Math.min(100, (100 * b.enrolled) / b.capacity);
  return (
    <Link to={`/app/coaching/${b.id}`} className="lift surface block p-4" data-testid={`batch-card-${b.id}`}>
      <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600">{b.course_name}</div>
      <div className="mt-0.5 text-base font-bold text-[#1e1b4b]">{b.name}</div>
      <div className="mt-2 flex items-center gap-1.5 text-xs text-slate-500"><Clock className="h-3.5 w-3.5" />{b.days.join(", ")} · {b.start_time}–{b.end_time}</div>
      <div className="mt-1 text-xs text-slate-500">{b.teacher_name}</div>
      <div className="mt-3 flex items-center gap-2 text-xs text-slate-500"><Users className="h-3.5 w-3.5" /><span data-testid={`batch-seats-${b.id}`}>{b.enrolled}/{b.capacity} seats</span>
        <div className="h-1.5 flex-1 rounded-full bg-indigo-50"><div className="h-1.5 rounded-full bg-indigo-500" style={{ width: `${pct}%` }} /></div></div>
    </Link>
  );
}

function Courses({ courses, reload, manage }) {
  const [f, setF] = useState({ name: "", duration_months: 12, subjects: "" });
  const add = async () => {
    try {
      await api.post("/coaching/courses", { ...f, duration_months: Number(f.duration_months), subjects: f.subjects.split(",") });
      setF({ name: "", duration_months: 12, subjects: "" });
      toast.success("Course added");
      reload();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const del = async (id) => {
    if (!window.confirm("Delete this course?")) return;
    await api.delete(`/coaching/courses/${id}`).then(reload).catch((e) => toast.error(errMsg(e)));
  };
  return (
    <Panel title="Courses" testid="courses-panel">
      {manage && (
        <div className="mb-4 grid items-end gap-2 rounded-xl bg-indigo-50/40 p-3 sm:grid-cols-[2fr_1fr_2fr_auto]">
          <Field label="Course name"><Input data-testid="course-name-input" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Duration (months)"><Input data-testid="course-duration-input" type="number" value={f.duration_months} onChange={(e) => setF({ ...f, duration_months: e.target.value })} /></Field>
          <Field label="Subjects (comma separated)"><Input data-testid="course-subjects-input" value={f.subjects} onChange={(e) => setF({ ...f, subjects: e.target.value })} /></Field>
          <Button data-testid="course-add-btn" onClick={add} disabled={!f.name} className="bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> Add</Button>
        </div>
      )}
      {courses.length === 0 ? <Empty text="No courses yet" /> : courses.map((c) => (
        <div key={c.id} className="flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0" data-testid={`course-row-${c.id}`}>
          <div><b>{c.name}</b> <span className="text-slate-500">· {c.duration_months} months · {c.subjects.join(", ")} · {c.batches} batches</span></div>
          {manage && <button onClick={() => del(c.id)} className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" data-testid={`course-del-${c.id}`} aria-label="Delete course"><Trash2 className="h-4 w-4" /></button>}
        </div>
      ))}
    </Panel>
  );
}

export default function CoachingPage() {
  const { has, user } = useAuth();
  const manage = has("institution_admin", "principal");
  const { data: batches, mutate } = useApi("/coaching/batches");
  const { data: courses, mutate: reloadCourses } = useApi("/coaching/courses");
  if (!batches || !courses) return <Loader />;
  const family = !has("institution_admin", "principal", "admission_staff", "teacher");
  return (
    <div>
      <PageHeader hero={family} art="coaching" eyebrow="Coaching" title={family ? `Hi ${user?.name?.split(" ")[0]}, your batches` : "Courses & batches"} subtitle={family ? "Your classes, timings, teachers and attendance — keep the streak going." : "Each batch has its own timing, teacher, seat limit, roster and attendance register."}
        actions={manage && <NewBatch courses={courses} onDone={() => { mutate(); reloadCourses(); }} />} />
      <Tabs defaultValue="batches">
        {!family && <TabsList className="mb-4 bg-white p-1"><TabsTrigger value="batches" data-testid="coaching-tab-batches">Batches</TabsTrigger><TabsTrigger value="courses" data-testid="coaching-tab-courses">Courses</TabsTrigger></TabsList>}
        <TabsContent value="batches">
          {batches.length === 0 ? <Empty text="No batches yet" testid="batches-empty" /> : <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" data-testid="batch-list">{batches.map((b) => <BatchCard key={b.id} b={b} />)}</div>}
        </TabsContent>
        <TabsContent value="courses"><Courses courses={courses} reload={() => { reloadCourses(); mutate(); }} manage={manage} /></TabsContent>
      </Tabs>
    </div>
  );
}

function EnrolDialog({ bid, roster, onDone }) {
  const [open, setOpen] = useState(false);
  const [sid, setSid] = useState("");
  const [f, setF] = useState({ name: "", dob: "", parent_name: "", parent_mobile: "", parent_email: "" });
  const { data: students } = useApi(open ? "/students" : null);
  const list = (Array.isArray(students) ? students : students?.items || []).filter((s) => !roster.some((r) => r.id === s.id));
  const go = async (body) => {
    try {
      await api.post(`/coaching/batches/${bid}/enrol`, body);
      toast.success("Student enrolled");
      setOpen(false);
      setSid("");
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button size="sm" data-testid="enrol-student-btn" className="bg-indigo-600"><UserPlus className="mr-1 h-4 w-4" /> Enrol student</Button></DialogTrigger>
      <DialogContent className="max-w-lg">
        <DialogHeader><DialogTitle>Enrol into batch</DialogTitle></DialogHeader>
        <Tabs defaultValue="new">
          <TabsList className="mb-3"><TabsTrigger value="new" data-testid="enrol-tab-new">New student</TabsTrigger><TabsTrigger value="existing" data-testid="enrol-tab-existing">Existing student</TabsTrigger></TabsList>
          <TabsContent value="new">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Student name"><Input data-testid="enrol-name-input" value={f.name} onChange={set("name")} /></Field>
              <Field label="Date of birth"><Input data-testid="enrol-dob-input" type="date" value={f.dob} onChange={set("dob")} /></Field>
              <Field label="Parent name"><Input data-testid="enrol-parent-name-input" value={f.parent_name} onChange={set("parent_name")} /></Field>
              <Field label="Parent mobile"><Input data-testid="enrol-parent-mobile-input" value={f.parent_mobile} onChange={set("parent_mobile")} placeholder="+91" /></Field>
              <Field label="Parent email (portal access)"><Input data-testid="enrol-parent-email-input" value={f.parent_email} onChange={set("parent_email")} /></Field>
            </div>
            <Button data-testid="enrol-new-submit-btn" onClick={() => go(f)} disabled={!f.name || !f.dob || !f.parent_name || !f.parent_mobile} className="mt-3 w-full bg-indigo-600">Enrol</Button>
          </TabsContent>
          <TabsContent value="existing">
            <Select value={sid} onValueChange={setSid}><SelectTrigger data-testid="enrol-existing-select"><SelectValue placeholder="Choose student" /></SelectTrigger>
              <SelectContent>{list.map((s) => <SelectItem key={s.id} value={s.id}>{s.name} · {s.admission_no}</SelectItem>)}</SelectContent></Select>
            <Button data-testid="enrol-existing-submit-btn" onClick={() => go({ student_id: sid })} disabled={!sid} className="mt-3 w-full bg-indigo-600">Enrol</Button>
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}

function Register({ b }) {
  const [date, setDate] = useState(today());
  const { data, mutate } = useApi(`/coaching/batches/${b.id}/attendance?date_=${date}`);
  const [edits, setEdits] = useState({});
  const recs = { ...Object.fromEntries(b.roster.map((s) => [s.id, "P"])), ...(data?.records || {}), ...edits };
  const save = async () => {
    try {
      await api.put(`/coaching/batches/${b.id}/attendance`, { date, records: recs });
      toast.success("Attendance saved");
      setEdits({});
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Panel title="Batch attendance" testid="batch-register" action={<Input type="date" max={today()} value={date} onChange={(e) => { setDate(e.target.value); setEdits({}); }} className="h-8 w-40" data-testid="register-date-input" />}>
      {!data ? <Loader /> : b.roster.length === 0 ? <Empty text="No students in this batch" /> : (
        <>
          {b.roster.map((s) => (
            <div key={s.id} className="flex items-center justify-between border-b border-indigo-50 py-1.5 text-sm last:border-0">
              <span>{s.name}</span>
              <div className="flex gap-1">{["P", "A", "L"].map((v) => (
                <button key={v} onClick={() => setEdits({ ...edits, [s.id]: v })} data-testid={`register-${s.id}-${v}`}
                  className={`h-7 w-7 rounded-md text-xs font-bold transition-colors ${recs[s.id] === v ? (v === "A" ? "bg-rose-500 text-white" : v === "L" ? "bg-amber-500 text-white" : "bg-emerald-500 text-white") : "bg-slate-100 text-slate-500 hover:bg-slate-200"}`}>{v}</button>
              ))}</div>
            </div>
          ))}
          <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
            <span data-testid="register-status">{data.saved ? "Saved earlier — edits overwrite" : "Not marked yet"}</span>
            <Button size="sm" onClick={save} className="bg-indigo-600" data-testid="register-save-btn"><Save className="mr-1 h-3.5 w-3.5" /> Save</Button>
          </div>
        </>
      )}
    </Panel>
  );
}

export function BatchDetail() {
  const { id } = useParams();
  const { data: b, mutate, error } = useApi(`/coaching/batches/${id}`, { shouldRetryOnError: false });
  if (error) return <Empty text="Batch not found" testid="batch-not-found" />;
  if (!b) return <Loader />;
  const remove = async (sid) => {
    if (!window.confirm("Remove this student from the batch?")) return;
    await api.post(`/coaching/batches/${id}/remove/${sid}`).then(() => mutate()).catch((e) => toast.error(errMsg(e)));
  };
  return (
    <div>
      <Link to="/app/coaching" className="mb-3 inline-flex items-center gap-1 text-sm text-indigo-600" data-testid="back-to-batches"><ArrowLeft className="h-4 w-4" /> Batches</Link>
      <PageHeader eyebrow={b.course_name} title={b.name} subtitle={`${b.days.join(", ")} · ${b.start_time}–${b.end_time} · ${b.teacher_name} · ${b.enrolled}/${b.capacity} seats`} />
      <div className="grid gap-4 lg:grid-cols-3">
        <Panel className="lg:col-span-2" title="Students" testid="batch-roster" action={b.can_manage && <EnrolDialog bid={id} roster={b.roster} onDone={mutate} />}>
          {b.roster.length === 0 ? <Empty text="No students enrolled" /> : (
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs text-slate-500"><th className="py-1.5">Student</th><th>Adm. no</th><th>Attendance</th>{b.can_manage && <th />}</tr></thead>
              <tbody>{b.roster.map((s) => (
                <tr key={s.id} className="border-t border-indigo-50" data-testid={`roster-row-${s.id}`}>
                  <td className="py-2 font-medium">{s.name}</td>
                  <td className="font-mono-ui text-xs text-slate-500">{s.admission_no}</td>
                  <td data-testid={`roster-att-${s.id}`} className={s.attendance_pct != null && s.attendance_pct < 75 ? "font-semibold text-rose-600" : ""}>{s.attendance_pct != null ? `${s.attendance_pct}% · ${s.classes} classes` : "—"}</td>
                  {b.can_manage && <td className="text-right"><button onClick={() => remove(s.id)} className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" data-testid={`roster-remove-${s.id}`} aria-label="Remove"><Trash2 className="h-4 w-4" /></button></td>}
                </tr>
              ))}</tbody>
            </table>
          )}
        </Panel>
        {b.can_mark && <Register b={b} key={b.roster.length} />}
      </div>
    </div>
  );
}
