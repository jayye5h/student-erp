import { useAuth } from "@/context/AuthContext";
import { userKind } from "@/lib/erpKind";
import { useState } from "react";
import { toast } from "sonner";
import { Download, Plus, Trophy, HeartPulse, Video, Megaphone, ExternalLink } from "lucide-react";
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { useApi, api, errMsg, API } from "@/lib/api";
import { Panel, Empty, Loader, StatusPill, Field, fmtDate, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export function Pick({ value, onChange, items, placeholder, testid, className = "w-full" }) {
  return (
    <Select value={value || ""} onValueChange={onChange}>
      <SelectTrigger data-testid={testid} className={className}><SelectValue placeholder={placeholder} /></SelectTrigger>
      <SelectContent>{items.map((i) => <SelectItem key={i} value={i}>{i}</SelectItem>)}</SelectContent>
    </Select>
  );
}

function FormDialog({ trigger, title, fields, onSubmit, testid }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(Object.fromEntries(fields.map((x) => [x.key, x.default ?? ""])));
  const submit = async () => {
    try {
      await onSubmit(f);
      setOpen(false);
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          {fields.map((x) => (
            <div key={x.key} className={x.wide ? "sm:col-span-2" : ""}>
              <Field label={x.label}>
                {x.options ? <Pick testid={`${testid}-${x.key}`} value={f[x.key]} onChange={(v) => setF({ ...f, [x.key]: v })} items={x.options} placeholder="Select" />
                  : x.area ? <Textarea data-testid={`${testid}-${x.key}`} value={f[x.key]} onChange={(e) => setF({ ...f, [x.key]: e.target.value })} />
                    : <Input data-testid={`${testid}-${x.key}`} type={x.type || "text"} value={f[x.key]} onChange={(e) => setF({ ...f, [x.key]: e.target.value })} />}
              </Field>
            </div>
          ))}
        </div>
        <Button data-testid={`${testid}-submit`} onClick={submit} className="bg-indigo-600">Save</Button>
      </DialogContent>
    </Dialog>
  );
}

export function HealthPanel({ sid }) {
  const { data, mutate, error } = useApi(`/health/${sid}`);
  if (error) return <Panel title="Health & growth"><Empty text="Restricted to health staff and administrators" /></Panel>;
  if (!data) return <Loader />;
  const add = async (f) => {
    await api.post(`/health/${sid}`, { ...f, height_cm: Number(f.height_cm), weight_kg: Number(f.weight_kg) });
    toast.success("Measurement saved");
    mutate();
  };
  return (
    <Panel testid="health-panel" title={<span className="flex items-center gap-2"><HeartPulse className="h-4 w-4 text-rose-500" /> Health & growth</span>}
      action={data.can_edit && <div className="flex gap-2">
        <a href={`${API}/health/${sid}/export`} data-testid="health-export-btn"><Button size="sm" variant="outline"><Download className="mr-1 h-3 w-3" /> Export</Button></a>
        <FormDialog testid="health-form" title="Add measurement" onSubmit={add} trigger={<Button size="sm" data-testid="health-add-btn" className="bg-indigo-600"><Plus className="mr-1 h-3 w-3" /> Add</Button>}
          fields={[{ key: "date", label: "Date", type: "date" }, { key: "height_cm", label: "Height (cm)", type: "number" }, { key: "weight_kg", label: "Weight (kg)", type: "number" }, { key: "vision", label: "Vision" }, { key: "notes", label: "Notes", wide: true }]} />
      </div>}>
      {data.medical !== undefined && <div className="mb-3 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-800" data-testid="health-medical">Medical: {data.medical || "No known conditions"} (restricted)</div>}
      {data.records.length === 0 ? <Empty text="No measurements yet" /> : (
        <>
          <div className="h-44">
            <ResponsiveContainer>
              <LineChart data={data.records}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eef0ff" />
                <XAxis dataKey="academic_year" fontSize={10} />
                <YAxis yAxisId="h" fontSize={10} /><YAxis yAxisId="w" orientation="right" fontSize={10} />
                <Tooltip />
                <Line yAxisId="h" dataKey="height_cm" name="Height cm" stroke="rgb(var(--ix-600))" strokeWidth={2} />
                <Line yAxisId="w" dataKey="weight_kg" name="Weight kg" stroke="#f59e0b" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <table className="mt-2 w-full text-xs"><thead><tr className="text-left text-slate-500"><th className="py-1">Year</th><th>Date</th><th>Height</th><th>Weight</th><th>BMI</th><th>Vision</th></tr></thead>
            <tbody>{data.records.map((x) => <tr key={x.id} className="border-t border-indigo-50"><td className="py-1">{x.academic_year}</td><td>{fmtDate(x.date)}</td><td>{x.height_cm} cm</td><td>{x.weight_kg} kg</td><td>{x.bmi}</td><td>{x.vision || "—"}</td></tr>)}</tbody></table>
        </>
      )}
    </Panel>
  );
}

export function ActivitiesPanel({ sid, canRecord }) {
  const { data, mutate } = useApi(`/students/${sid}/activities`);
  if (!data) return <Loader />;
  const addAct = async (f) => { await api.post(`/students/${sid}/activities`, f); toast.success("Activity recorded"); mutate(); };
  const addAch = async (f) => { await api.post("/achievements", { ...f, student_id: sid }); toast.success("Achievement submitted for verification"); mutate(); };
  return (
    <Panel testid="activities-panel" title={<span className="flex items-center gap-2"><Trophy className="h-4 w-4 text-amber-500" /> Activities & achievements</span>}
      action={<div className="flex gap-2">
        {canRecord && <FormDialog testid="activity-form" title="Record activity" onSubmit={addAct} trigger={<Button size="sm" variant="outline" data-testid="activity-add-btn">+ Activity</Button>}
          fields={[{ key: "kind", label: "Kind", options: ["Internal", "External"], default: "Internal" }, { key: "category", label: "Category", options: ["Sports", "Cultural", "Academic", "Club", "Community service"], default: "Sports" }, { key: "name", label: "Event / activity" }, { key: "level", label: "Level", options: ["House", "School", "Inter-school", "District", "State", "National", "International"], default: "School" }, { key: "position", label: "Position", options: ["Participant", "Winner", "1st", "2nd", "3rd", "Captain"], default: "Participant" }, { key: "date", label: "Date", type: "date" }]} />}
        <FormDialog testid="achievement-form" title="Submit an achievement" onSubmit={addAch} trigger={<Button size="sm" data-testid="achievement-add-btn" className="bg-indigo-600">+ Achievement</Button>}
          fields={[{ key: "title", label: "Title", wide: true }, { key: "category", label: "Category", options: ["Sports", "Academic", "Olympiad", "Cultural", "Arts", "Community"], default: "Academic" }, { key: "level", label: "Level", options: ["School", "District", "State", "National", "International"], default: "District" }, { key: "date", label: "Date", type: "date" }, { key: "evidence_url", label: "Certificate link (optional)" }, { key: "description", label: "Description", area: true, wide: true }]} />
      </div>}>
      <div className="grid gap-4 md:grid-cols-2">
        {["Internal", "External"].map((k) => (
          <div key={k}>
            <div className="mb-1 text-[11px] font-bold uppercase tracking-wider text-slate-500">{k} participation</div>
            {data.activities.filter((a) => a.kind === k).length === 0 ? <div className="text-xs text-slate-400">None recorded</div> : data.activities.filter((a) => a.kind === k).map((a) => (
              <div key={a.id} className="border-b border-indigo-50 py-1.5 text-xs" data-testid={`activity-${a.id}`}><b>{a.name}</b> · {a.category} · {a.level} · {a.position}<span className="float-right text-slate-400">{fmtDate(a.date)}</span></div>
            ))}
          </div>
        ))}
      </div>
      <div className="mt-4 mb-1 text-[11px] font-bold uppercase tracking-wider text-slate-500">Achievements</div>
      {data.achievements.length === 0 ? <div className="text-xs text-slate-400">None yet</div> : data.achievements.map((a) => (
        <div key={a.id} className="flex items-center justify-between border-b border-indigo-50 py-1.5 text-xs" data-testid={`achievement-${a.id}`}>
          <span><b>{a.title}</b> · {a.level} · {fmtDate(a.date)}</span><StatusPill status={a.status} />
        </div>
      ))}
    </Panel>
  );
}

export function OnlineClassesPanel({ limit = 5, sectionId }) {
  const { data, mutate } = useApi("/online-classes");
  const join = async (c) => {
    try {
      const { data: r } = await api.post(`/online-classes/${c.id}/join`);
      window.open(r.meeting_link, "_blank", "noopener");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const now = new Date().toISOString().slice(0, 16);
  const rows = (data || []).filter((c) => c.start_at >= now.slice(0, 10) && (!sectionId || c.section_id === sectionId)).sort((a, b) => a.start_at.localeCompare(b.start_at)).slice(0, limit);
  return (
    <Panel testid="online-classes-panel" title={<span className="flex items-center gap-2"><Video className="h-4 w-4 text-sky-500" /> Online classes</span>}>
      {!data ? <Loader /> : rows.length === 0 ? <Empty text="No upcoming online classes" /> : rows.map((c) => (
        <div key={c.id} className="flex items-center justify-between gap-2 border-b border-indigo-50 py-2 text-sm last:border-0" data-testid={`online-class-${c.id}`}>
          <div><div className="font-medium">{c.title}</div><div className="text-xs text-slate-500">{fmtDateTime(c.start_at)} · {c.provider} · {c.teacher}{c.recording_status === "Available" && c.recording_url ? " · recording available" : ""}</div></div>
          <div className="flex gap-1">
            {c.recording_status === "Available" && c.recording_url && <a href={c.recording_url} target="_blank" rel="noreferrer"><Button size="sm" variant="outline">Recording</Button></a>}
            <Button size="sm" data-testid={`join-class-${c.id}`} onClick={() => join(c)} className="bg-sky-600 hover:bg-sky-700"><ExternalLink className="mr-1 h-3 w-3" /> Join</Button>
          </div>
        </div>
      ))}
    </Panel>
  );
}

export function MessagesPanel({ limit = 3 }) {
  const { data } = useApi("/principal-messages");
  const { user } = useAuth();
  return (
    <Panel testid="principal-messages-panel" title={<span className="flex items-center gap-2"><Megaphone className="h-4 w-4 text-violet-500" /> {userKind(user) === "school" ? "Principal's desk" : "Director's desk"}</span>}>
      {!data ? <Loader /> : data.length === 0 ? <Empty text="No messages" /> : data.slice(0, limit).map((m) => (
        <div key={m.id} className="border-b border-indigo-50 py-2 last:border-0" data-testid={`pmsg-${m.id}`}>
          <div className="text-sm font-semibold text-[#1e1b4b]">{m.title}</div>
          <p className="mt-0.5 whitespace-pre-line text-xs text-slate-600">{m.body}</p>
          {m.audio_url && <audio controls src={m.audio_url} className="mt-2 h-8 w-full" data-testid={`pmsg-audio-${m.id}`} />}
          {m.video_url && <a href={m.video_url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-xs font-semibold text-indigo-600" data-testid={`pmsg-video-${m.id}`}>▶ Watch video message</a>}
          <div className="mt-1 text-[10px] text-slate-400">{m.author} · {fmtDateTime(m.published_at)} · to {m.audience}</div>
        </div>
      ))}
    </Panel>
  );
}
