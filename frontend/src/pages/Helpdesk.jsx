import { useState } from "react";
import { toast } from "sonner";
import { LifeBuoy, Plus, Send } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field, StatusPill, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

function NewTicket({ categories, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ subject: "", category: categories[0], message: "" });
  const submit = async () => {
    try { await api.post("/helpdesk/tickets", f); toast.success("Ticket raised"); setOpen(false); setF({ subject: "", category: categories[0], message: "" }); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-ticket-btn" className="bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> New ticket</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Raise a support ticket</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Subject"><Input data-testid="ticket-subject" value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })} /></Field>
          <Field label="Category"><Select value={f.category} onValueChange={(v) => setF({ ...f, category: v })}><SelectTrigger data-testid="ticket-category"><SelectValue /></SelectTrigger><SelectContent>{categories.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Message"><Textarea data-testid="ticket-message" value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} rows={4} /></Field>
          <Button data-testid="ticket-submit" onClick={submit} disabled={!f.subject.trim() || !f.message.trim()} className="bg-indigo-600">Submit</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function Ticket({ t, canManage, onDone }) {
  const [msg, setMsg] = useState("");
  const reply = async () => { if (!msg.trim()) return; try { await api.post(`/helpdesk/tickets/${t.id}/reply`, { message: msg }); setMsg(""); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  const setStatus = async (status) => { try { await api.post(`/helpdesk/tickets/${t.id}/status`, { status }); toast.success(`Marked ${status}`); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="surface p-4" data-testid={`ticket-${t.id}`}>
      <div className="flex items-start justify-between gap-2">
        <div><div className="font-semibold text-[#1e1b4b]">{t.subject}</div>
          <div className="text-xs text-slate-500">{t.category} · {t.created_by} · {fmtDateTime(t.updated_at)}</div></div>
        <StatusPill status={t.status} testid={`ticket-status-${t.id}`} />
      </div>
      <div className="mt-3 grid gap-2">
        {t.replies.map((r, i) => (
          <div key={i} className={`rounded-lg px-3 py-2 text-sm ${r.staff ? "bg-indigo-50 text-indigo-900" : "bg-slate-50"}`} data-testid={`ticket-${t.id}-reply-${i}`}>
            <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">{r.by}{r.staff ? " · staff" : ""} · {fmtDateTime(r.at)}</div>{r.message}
          </div>
        ))}
      </div>
      {t.status !== "Closed" && (
        <div className="mt-3 flex gap-2">
          <Input data-testid={`ticket-reply-${t.id}`} value={msg} onChange={(e) => setMsg(e.target.value)} placeholder="Write a reply…" onKeyDown={(e) => e.key === "Enter" && reply()} className="h-9" />
          <Button size="sm" data-testid={`ticket-send-${t.id}`} onClick={reply} className="bg-indigo-600"><Send className="h-4 w-4" /></Button>
        </div>
      )}
      {canManage && (
        <div className="mt-2 flex gap-2">
          {["In Progress", "Resolved", "Closed"].map((s) => <Button key={s} size="sm" variant="outline" data-testid={`ticket-${t.id}-${s.replace(" ", "-").toLowerCase()}`} onClick={() => setStatus(s)}>{s}</Button>)}
        </div>
      )}
    </div>
  );
}

export default function Helpdesk() {
  const { has } = useAuth();
  const { data, mutate } = useApi("/helpdesk/tickets");
  if (!data) return <Loader />;
  return (
    <div>
      <PageHeader eyebrow="Support" title={<span className="inline-flex items-center gap-2"><LifeBuoy className="h-5 w-5 text-indigo-500" /> Helpdesk</span>}
        subtitle={data.can_manage ? "Respond to tickets raised by parents, students and staff." : "Raise a request or question and track our response."}
        actions={<NewTicket categories={data.categories} onDone={mutate} />} />
      {data.tickets.length === 0 ? <Empty text="No tickets yet" testid="helpdesk-empty" /> : (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="tickets-list">
          {data.tickets.map((t) => <Ticket key={t.id} t={t} canManage={data.can_manage} onDone={mutate} />)}
        </div>
      )}
    </div>
  );
}
