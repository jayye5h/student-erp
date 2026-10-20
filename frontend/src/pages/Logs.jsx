import { useState } from "react";
import { useApi } from "@/lib/api";
import { PageHeader, Loader, Panel, Empty, fmtDateTime } from "@/components/common";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

function Notifications() {
  const [ch, setCh] = useState("");
  const { data } = useApi(`/logs/notifications${ch ? `?channel=${ch}` : ""}`, { refreshInterval: 8000 });
  const { data: ms } = useApi("/messaging/status");
  return (
    <Panel testid="notifications-log" title="Notification log" action={
      <div className="flex gap-1">{[["", "All"], ["sms", "SMS"], ["email", "Email"], ["in_app", "In-app"]].map(([v, l]) => (
        <button key={l} data-testid={`notif-filter-${l.toLowerCase()}`} onClick={() => setCh(v)} className={`rounded-full px-3 py-1 text-xs ${ch === v ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-600"}`}>{l}</button>
      ))}</div>}>
      <div data-testid="messaging-status" className={`mb-3 rounded-lg px-3 py-2 text-xs ${ms?.sms === "live" ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>
        {ms?.sms === "live" ? "SMS is live via Twilio — parent texts are really sent; delivery status shows on each message." : "SMS is not connected yet (Twilio keys missing) — texts are recorded here only."} Email is not connected yet — emails are recorded only.
      </div>
      {!data ? <Loader /> : data.length === 0 ? <Empty /> : (
        <div className="divide-y divide-indigo-50">
          {data.map((n) => (
            <div key={n.id} className="py-2.5 text-sm">
              <div className="flex flex-wrap items-center gap-2"><span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-bold uppercase text-indigo-700">{n.channel}</span><span className="font-mono-ui text-[11px] text-slate-500">{n.event}</span><span className="text-xs text-slate-400">→ {n.to || "—"}</span></div>
              <div className="mt-1">{n.message}</div>
              <div className="text-[10px] text-slate-400">{fmtDateTime(n.created_at)} · <span className={n.status === "Sent" ? "font-semibold text-emerald-600" : n.status === "Failed" ? "font-semibold text-rose-600" : ""}>{n.status}</span>{n.error ? ` — ${n.error}` : ""}</div>
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}

function Audit() {
  const { data } = useApi("/logs/audit");
  return (
    <Panel testid="audit-log" title="Audit trail">
      {!data ? <Loader /> : data.length === 0 ? <Empty /> : (
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs uppercase tracking-wider text-slate-500"><th className="py-2">When</th><th>Who</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead>
          <tbody>{data.map((a) => (
            <tr key={a.id} className="border-t border-indigo-50"><td className="py-2 text-xs text-slate-500">{fmtDateTime(a.at)}</td><td>{a.user_name}</td><td className="font-mono-ui text-xs">{a.action}</td><td className="text-xs">{a.entity} <span className="text-slate-400">{a.entity_id?.slice(0, 10)}</span></td><td className="max-w-xs truncate text-xs text-slate-500">{a.detail}</td></tr>
          ))}</tbody>
        </table>
      )}
    </Panel>
  );
}

export default function Logs() {
  return (
    <div>
      <PageHeader eyebrow="Compliance" title="Logs & audit" subtitle="Every parent message and every sensitive action — who did what, and when." />
      <Tabs defaultValue="notifications">
        <TabsList className="mb-4 bg-white"><TabsTrigger value="notifications" data-testid="logs-tab-notifications">Notifications</TabsTrigger><TabsTrigger value="audit" data-testid="logs-tab-audit">Audit trail</TabsTrigger></TabsList>
        <TabsContent value="notifications"><Notifications /></TabsContent>
        <TabsContent value="audit"><Audit /></TabsContent>
      </Tabs>
    </div>
  );
}
