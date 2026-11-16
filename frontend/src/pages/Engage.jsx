import { userKind } from "@/lib/erpKind";
import { useState } from "react";
import { toast } from "sonner";
import { Trophy, Check, X, Send, Plus } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, StatusPill, Field, fmtDate, fmtDateTime } from "@/components/common";
import { MessagesPanel } from "@/components/StudentExtras";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

function HallOfFame() {
  const { data } = useApi("/hall-of-fame");
  if (!data) return <Loader />;
  return data.length === 0 ? <Empty text="No Hall of Fame entries yet" /> : (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" data-testid="hall-of-fame">
      {data.map((a) => (
        <div key={a.id} className="surface lift p-4" data-testid={`hof-${a.id}`}>
          <Trophy className="h-5 w-5 text-amber-500" />
          <div className="mt-2 font-display font-bold text-[#1e1b4b]">{a.title}</div>
          <div className="text-xs text-slate-500">{a.student_name} · {a.class} · {a.level} · {fmtDate(a.date)}</div>
          {a.description && <p className="mt-1 text-xs text-slate-600">{a.description}</p>}
        </div>
      ))}
    </div>
  );
}

function Queue() {
  const [status, setStatus] = useState("Submitted");
  const { data, mutate } = useApi(`/achievements?status=${status}`);
  const { has } = useAuth();
  const act = async (a, action, hall_of_fame = false) => {
    try {
      await api.post(`/achievements/${a.id}/action`, { action, hall_of_fame });
      toast.success(`Achievement ${{ reject: "rejected", verify: "verified", approve: "approved", publish: "published" }[action] || action}`);
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const mgr = has("institution_admin", "principal");
  return (
    <Panel testid="achievement-queue" action={<div className="flex gap-1">{["Submitted", "Verified", "Approved", "Published", "Rejected"].map((s) => <button key={s} onClick={() => setStatus(s)} data-testid={`ach-filter-${s.toLowerCase()}`} className={`rounded-full px-3 py-1 text-xs ${status === s ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-600"}`}>{s}</button>)}</div>} title="Approval workflow: Submitted → Verified → Approved → Published">
      {!data ? <Loader /> : data.length === 0 ? <Empty /> : data.map((a) => (
        <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-indigo-50 py-2.5 text-sm last:border-0" data-testid={`ach-row-${a.id}`}>
          <div><div className="font-semibold">{a.title} <span className="font-normal text-slate-500">· {a.student_name}</span></div><div className="text-xs text-slate-500">{a.category} · {a.level} · {fmtDate(a.date)} · by {a.submitted_by}{a.evidence_url && <> · <a href={a.evidence_url} target="_blank" rel="noreferrer" className="text-indigo-600">evidence</a></>}</div></div>
          <div className="flex items-center gap-1.5">
            <StatusPill status={a.status} />
            {a.status === "Submitted" && <Button size="sm" data-testid={`ach-verify-${a.id}`} onClick={() => act(a, "verify")}>Verify</Button>}
            {a.status === "Verified" && mgr && <Button size="sm" data-testid={`ach-approve-${a.id}`} onClick={() => act(a, "approve")} className="bg-emerald-600"><Check className="h-3 w-3" /></Button>}
            {a.status === "Approved" && mgr && <>
              <Button size="sm" data-testid={`ach-publish-${a.id}`} onClick={() => act(a, "publish")}>Publish</Button>
              <Button size="sm" data-testid={`ach-publish-hof-${a.id}`} onClick={() => act(a, "publish", true)} className="bg-amber-500 hover:bg-amber-600"><Trophy className="mr-1 h-3 w-3" /> + Hall of Fame</Button>
            </>}
            {["Submitted", "Verified", "Approved"].includes(a.status) && <Button size="sm" variant="outline" data-testid={`ach-reject-${a.id}`} onClick={() => act(a, "reject")}><X className="h-3 w-3" /></Button>}
          </div>
        </div>
      ))}
    </Panel>
  );
}

export function AchievementsPage() {
  const { has } = useAuth();
  const staff = has("institution_admin", "principal", "teacher");
  return (
    <div>
      <PageHeader eyebrow="Recognition" title="Achievements & Hall of Fame" subtitle="Parents, students and teachers submit; class teachers verify; principal approves and publishes." />
      <Tabs defaultValue={staff ? "queue" : "hof"}>
        <TabsList className="mb-4 bg-white">{staff && <TabsTrigger value="queue" data-testid="ach-tab-queue">Approvals</TabsTrigger>}<TabsTrigger value="hof" data-testid="ach-tab-hof">Hall of Fame</TabsTrigger></TabsList>
        {staff && <TabsContent value="queue"><Queue /></TabsContent>}
        <TabsContent value="hof"><HallOfFame /></TabsContent>
      </Tabs>
    </div>
  );
}

export function OnlineClassesPage() {
  const { data, mutate } = useApi("/online-classes");
  const { cfg, sortedSections, sectionLabel } = useConfig();
  const { has } = useAuth();
  const [f, setF] = useState({ section_id: "", subject_id: "", title: "", start_at: "", duration_min: 40, provider: "Google Meet", meeting_link: "" });
  const canSchedule = has("institution_admin", "principal", "teacher");
  const create = async () => {
    try {
      await api.post("/online-classes", { ...f, duration_min: Number(f.duration_min) });
      toast.success("Online class scheduled · students notified");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const upd = async (c, body) => { await api.patch(`/online-classes/${c.id}`, body).catch((e) => toast.error(errMsg(e))); mutate(); };
  const sel = (k, items, ph) => (
    <Select value={f[k]} onValueChange={(v) => setF({ ...f, [k]: v })}><SelectTrigger data-testid={`oc-${k}`}><SelectValue placeholder={ph} /></SelectTrigger><SelectContent>{items.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent></Select>
  );
  return (
    <div>
      <PageHeader eyebrow="Online learning" title="Online classes" subtitle="Attendance is recorded when a student joins from the portal. Provider sync (Zoom/Meet/Teams) is not connected, so recording status is set by the teacher." />
      {canSchedule && cfg && (
        <Panel title="Schedule a class" className="mb-4" testid="oc-form">
          <div className="grid items-end gap-3 sm:grid-cols-3 lg:grid-cols-4">
            <Field label="Section">{sel("section_id", sortedSections.map((s) => [s.id, sectionLabel(s.id)]), "Section")}</Field>
            <Field label="Subject">{sel("subject_id", cfg.subjects.map((s) => [s.id, s.name]), "Subject")}</Field>
            <Field label="Title"><Input data-testid="oc-title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
            <Field label="Starts"><Input data-testid="oc-start" type="datetime-local" value={f.start_at} onChange={(e) => setF({ ...f, start_at: e.target.value })} /></Field>
            <Field label="Provider">{sel("provider", ["Google Meet", "Zoom", "Microsoft Teams", "Jitsi"].map((x) => [x, x]), "Provider")}</Field>
            <Field label="Meeting link"><Input data-testid="oc-link" value={f.meeting_link} onChange={(e) => setF({ ...f, meeting_link: e.target.value })} placeholder="https://" /></Field>
            <Field label="Duration (min)"><Input type="number" value={f.duration_min} onChange={(e) => setF({ ...f, duration_min: e.target.value })} /></Field>
            <Button data-testid="oc-submit" onClick={create} disabled={!f.section_id || !f.subject_id || !f.title || !f.start_at || !f.meeting_link} className="bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> Schedule</Button>
          </div>
        </Panel>
      )}
      <Panel title="All classes" testid="oc-list">
        {!data ? <Loader /> : data.length === 0 ? <Empty /> : data.map((c) => (
          <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-indigo-50 py-2.5 text-sm last:border-0" data-testid={`oc-row-${c.id}`}>
            <div><div className="font-semibold">{c.title} <span className="font-normal text-slate-500">· {sectionLabel(c.section_id)}</span></div><div className="text-xs text-slate-500">{fmtDateTime(c.start_at)} · {c.provider} · {c.teacher} · {c.attended_count} joined · recording: {c.recording_status}</div></div>
            <div className="flex items-center gap-2">
              <a href={c.meeting_link} target="_blank" rel="noreferrer"><Button size="sm" variant="outline">Open link</Button></a>
              {canSchedule && <Select value={c.recording_status} onValueChange={(v) => upd(c, { recording_status: v, recording_url: v === "Available" ? window.prompt("Recording link (https://)") || "" : c.recording_url })}>
                <SelectTrigger className="h-8 w-36 text-xs" data-testid={`oc-rec-${c.id}`}><SelectValue /></SelectTrigger><SelectContent>{["Not available", "Processing", "Available"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent></Select>}
            </div>
          </div>
        ))}
      </Panel>
    </div>
  );
}

export function PrincipalDeskPage() {
  const { has, user } = useAuth();
  const { cfg, sortedSections, sectionLabel } = useConfig();
  const [f, setF] = useState({ title: "", body: "", audio_url: "", video_url: "", audience: "all", target_ids: [] });
  const [key, setKey] = useState(0);
  const pub = async () => {
    try {
      await api.post("/principal-messages", f);
      toast.success("Message published");
      setF({ title: "", body: "", audio_url: "", video_url: "", audience: "all", target_ids: [] });
      setKey(key + 1);
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const targets = f.audience === "grade" ? (cfg?.grades || []).map((g) => [g.id, g.name]) : f.audience === "section" ? (sortedSections || []).map((s) => [s.id, sectionLabel(s.id)]) : [];
  const deskTitle = userKind(user) === "school" ? "Principal's desk" : "Director's desk";
  return (
    <div>
      <PageHeader eyebrow="Communication" title={deskTitle} subtitle="Publish text, audio and video messages to chosen audiences." />
      <div className="grid gap-4 lg:grid-cols-5">
        {has("institution_admin", "principal") && (
          <Panel title="New message" className="lg:col-span-3" testid="pmsg-form">
            <div className="grid gap-3">
              <Input data-testid="pmsg-title" placeholder="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
              <Textarea data-testid="pmsg-body" placeholder="Message" value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} className="min-h-[110px]" />
              <div className="grid gap-3 sm:grid-cols-2">
                <Input data-testid="pmsg-audio" placeholder="Audio link (https://…mp3, optional)" value={f.audio_url} onChange={(e) => setF({ ...f, audio_url: e.target.value })} />
                <Input data-testid="pmsg-video" placeholder="Video link (https://, optional)" value={f.video_url} onChange={(e) => setF({ ...f, video_url: e.target.value })} />
              </div>
              <Select value={f.audience} onValueChange={(v) => setF({ ...f, audience: v, target_ids: [] })}><SelectTrigger data-testid="pmsg-audience"><SelectValue /></SelectTrigger>
                <SelectContent>{[["all", "Everyone"], ["staff", "All staff"], ["parents", "All parents"], ["students", "All students"], ["grade", "Specific grades"], ["section", "Specific sections"]].map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent></Select>
              {targets.length > 0 && <div className="flex flex-wrap gap-3">{targets.map(([v, l]) => <label key={v} className="flex items-center gap-1.5 text-xs"><Switch checked={f.target_ids.includes(v)} onCheckedChange={(c) => setF({ ...f, target_ids: c ? [...f.target_ids, v] : f.target_ids.filter((x) => x !== v) })} data-testid={`pmsg-target-${v}`} />{l}</label>)}</div>}
              <Button data-testid="pmsg-publish" onClick={pub} disabled={!f.title || !f.body} className="bg-indigo-600"><Send className="mr-2 h-4 w-4" /> Publish</Button>
            </div>
          </Panel>
        )}
        <div className="lg:col-span-2" key={key}><MessagesPanel limit={20} /></div>
      </div>
    </div>
  );
}
