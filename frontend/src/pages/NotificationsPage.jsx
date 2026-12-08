import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Bell, BellRing, CheckCheck, Settings2, Send, ChevronRight, Loader2 } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { PageHeader, Panel, Loader, Empty } from "@/components/common";
import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";

const CH = { in_app: "In-app", sms: "SMS", email: "Email", whatsapp: "WhatsApp" };
const ago = (s) => { const m = Math.round((Date.now() - new Date(s)) / 60000); return m < 60 ? `${Math.max(m, 1)} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : new Date(s).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }); };

function Centre() {
  const cf = useChildFilter();
  const nav = useNavigate();
  const [unread, setUnread] = useState(false);
  const qs = new URLSearchParams(Object.entries({ student_id: cf.isParent ? cf.childId : "", unread: unread ? "true" : "" }).filter(([, v]) => v)).toString();
  const { data, error, mutate } = useApi(cf.ready ? `/notifications/centre${qs ? `?${qs}` : ""}` : null);
  const read = async (body) => { try { await api.post("/notifications/read", body); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  const open = async (n) => { if (!n.read) await read({ ids: [n.id] }); if (n.link) nav(n.link); };
  return (
    <>
      <ChildFilter f={cf} />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {[[false, "All"], [true, "Unread"]].map(([k, l]) => <Button key={l} size="sm" variant={unread === k ? "default" : "outline"} className={unread === k ? "bg-indigo-600" : ""} onClick={() => setUnread(k)} data-testid={`notif-filter-${l.toLowerCase()}`}>{l}</Button>)}
        {data && <span className="text-sm text-slate-500" data-testid="notif-unread-count">{data.unread} unread</span>}
        {data?.unread > 0 && <Button size="sm" variant="ghost" className="ml-auto" onClick={() => read({ all: true })} data-testid="notif-read-all"><CheckCheck className="mr-1 h-4 w-4" />Mark all as read</Button>}
      </div>
      {error ? <Empty text="Couldn't load notifications. Please try again." testid="notif-error" /> : !data ? <Loader /> : !data.notifications.length ? <Empty text={unread ? "You're all caught up" : "No notifications yet"} testid="notif-empty" /> : (
        <div className="grid gap-1.5" data-testid="notif-list">
          {data.notifications.map((n) => (
            <button key={n.id} type="button" onClick={() => open(n)} data-testid={`notif-${n.id}`} data-read={n.read}
              className={`flex items-start gap-3 rounded-xl border p-3 text-left transition-colors ${n.read ? "border-slate-100 bg-white" : "border-indigo-200 bg-indigo-50/70 hover:bg-indigo-50"}`}>
              <span className={`mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full ${n.read ? "bg-slate-100 text-slate-400" : "bg-indigo-600 text-white"}`}>{n.read ? <Bell className="h-4 w-4" /> : <BellRing className="h-4 w-4" />}</span>
              <span className="min-w-0 flex-1"><span className={`block text-sm ${n.read ? "text-slate-600" : "font-semibold text-[#1e1b4b]"}`}>{n.message}</span>
                <span className="mt-0.5 block text-xs text-slate-400">{n.student_name} · <span className="capitalize">{n.type}</span> · {ago(n.created_at)}</span></span>
              {n.link && <ChevronRight className="mt-2 h-4 w-4 shrink-0 text-slate-300" />}
            </button>
          ))}
        </div>
      )}
    </>
  );
}

function RuleRow({ r, channels, audiences, onSaved }) {
  const [f, setF] = useState(r);
  const [busy, setBusy] = useState(false);
  const save = async (patch = {}) => {
    const body = { ...f, ...patch };
    setF(body); setBusy(true);
    try { await api.put(`/notification-rules/${r.type}`, { label: body.label, audience: body.audience, channels: body.channels, active: body.active, template: body.template || "" }); toast.success(`${body.label} saved`); onSaved(); }
    catch (e) { toast.error(errMsg(e)); setF(r); } finally { setBusy(false); }
  };
  return (
    <div className={`grid gap-3 rounded-xl border p-4 md:grid-cols-[1.2fr_1fr_1.4fr_auto] md:items-center ${f.active ? "border-slate-100 bg-white" : "border-dashed border-slate-200 bg-slate-50"}`} data-testid={`rule-${r.type}`}>
      <div><div className="font-semibold text-[#1e1b4b]">{f.label}</div><div className="text-xs text-slate-400">Type: {r.type}</div></div>
      <select className="h-9 rounded-lg border border-slate-200 bg-white px-2 text-sm" value={f.audience} onChange={(e) => save({ audience: e.target.value })} data-testid={`rule-audience-${r.type}`}>{audiences.map((a) => <option key={a}>{a}</option>)}</select>
      <div className="flex flex-wrap gap-1">{channels.map((c) => { const on = f.channels.includes(c); return (
        <button key={c} type="button" disabled={busy} onClick={() => save({ channels: on ? f.channels.filter((x) => x !== c) : [...f.channels, c] })} data-testid={`rule-ch-${r.type}-${c}`}
          className={`rounded-full border px-2.5 py-1 text-xs ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200 text-slate-500"}`}>{CH[c]}</button>); })}</div>
      <div className="flex items-center gap-2 text-xs text-slate-500">{f.active ? "On" : "Off"}<Switch checked={f.active} disabled={busy} onCheckedChange={(v) => save({ active: v })} data-testid={`rule-active-${r.type}`} /></div>
    </div>
  );
}

function Config() {
  const { data, error, mutate } = useApi("/notification-rules");
  const [s, setS] = useState({ type: "announcement", message: "" });
  const [busy, setBusy] = useState(false);
  const send = async (e) => {
    e.preventDefault(); setBusy(true);
    try { const { data: r } = await api.post("/notifications/send", s); r.students ? toast.success(`Sent to ${r.students} students' families`) : toast.warning(r.note); setS({ ...s, message: "" }); }
    catch (err) { toast.error(errMsg(err)); } finally { setBusy(false); }
  };
  if (error) return <Empty text="Couldn't load notification settings." testid="rules-error" />;
  if (!data) return <Loader />;
  return (
    <div className="grid gap-5">
      {!data.sms_ready && <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-800" data-testid="rules-sms-pending">SMS gateway not connected yet. SMS is recorded but not sent until the provider is connected. WhatsApp is also pending.</div>}
      <Panel title="Notification types" testid="rules-panel"><div className="grid gap-2">{data.rules.map((r) => <RuleRow key={r.type} r={r} channels={data.channels} audiences={data.audiences} onSaved={mutate} />)}</div></Panel>
      <Panel title="Send an announcement now" testid="send-panel">
        <form onSubmit={send} className="flex flex-wrap gap-2">
          <select className="h-10 rounded-lg border border-slate-200 bg-white px-2 text-sm" value={s.type} onChange={(e) => setS({ ...s, type: e.target.value })} data-testid="send-type">{data.rules.map((r) => <option key={r.type} value={r.type}>{r.label}</option>)}</select>
          <Input required minLength={3} maxLength={500} value={s.message} onChange={(e) => setS({ ...s, message: e.target.value })} placeholder="Message to all parents and students" className="min-w-[16rem] flex-1" data-testid="send-message" />
          <Button disabled={busy} className="bg-indigo-600" data-testid="send-btn">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Send className="mr-2 h-4 w-4" />}Send</Button>
        </form>
      </Panel>
    </div>
  );
}

export default function NotificationsPage() {
  const cf = useChildFilter();
  const { data: rules } = useApi(!cf.isParent ? "/notification-rules" : null, { shouldRetryOnError: false });
  const [tab, setTab] = useState("centre");
  const manage = !!rules;
  return (
    <div data-testid="notifications-page">
      <PageHeader eyebrow="Notifications" title={tab === "config" ? "Notification settings" : "Notification centre"} subtitle={tab === "config" ? "Choose which notifications go out, to whom and on which channel." : "Everything the school sent you, newest first. Tap one to open it."}
        actions={manage && <div className="flex rounded-full bg-indigo-50 p-1">{[["centre", "Centre", Bell], ["config", "Settings", Settings2]].map(([k, l, I]) => (
          <button key={k} type="button" onClick={() => setTab(k)} data-testid={`notif-tab-${k}`} className={`flex items-center gap-1 rounded-full px-3 py-1 text-sm ${tab === k ? "bg-white text-indigo-700 shadow-sm" : "text-slate-500"}`}><I className="h-3.5 w-3.5" />{l}</button>))}</div>} />
      {tab === "config" && manage ? <Config /> : <Centre />}
    </div>
  );
}
