import { useState, useEffect } from "react";
import { toast } from "sonner";
import { Check, X, Save, CalendarPlus } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, StatusPill, Field, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ROLE_LABEL } from "@/lib/roles";

const ATT = ["Present", "Absent", "Half-Day", "On Leave", "Holiday", "Week Off"];
const LEAVE_TYPES = ["Casual", "Sick", "Earned", "Maternity/Paternity", "Unpaid", "Duty"];
const todayISO = () => new Date().toISOString().slice(0, 10);

function AttendanceTab() {
  const [date, setDate] = useState(todayISO());
  const { data, mutate } = useApi(`/staff/attendance?date=${date}`);
  const [vals, setVals] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (data) setVals(Object.fromEntries(data.staff.map((s) => [s.user_id, { status: s.status || "Present", note: s.note || "" }])));
  }, [data]);
  const save = async () => {
    setBusy(true);
    try {
      await api.post("/staff/attendance", { date, records: data.staff.map((s) => ({ user_id: s.user_id, status: vals[s.user_id]?.status || "Present", note: vals[s.user_id]?.note || "" })) });
      toast.success("Staff attendance saved");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel testid="staff-attendance-panel" title="Daily attendance" action={<Input data-testid="staff-att-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} className="h-9 w-40" />}>
      {!data ? <Loader /> : data.staff.length === 0 ? <Empty text="No staff found" /> : (
        <>
          <div className="divide-y divide-indigo-50">
            {data.staff.map((s) => {
              const v = vals[s.user_id] || { status: "Present", note: "" };
              return (
                <div key={s.user_id} className="flex flex-wrap items-center justify-between gap-3 py-2.5" data-testid={`staff-row-${s.user_id}`}>
                  <div className="min-w-[160px]"><div className="text-sm font-semibold">{s.name}</div><div className="text-xs text-slate-500">{(s.roles || []).map((r) => ROLE_LABEL[r] || r).join(", ")}</div></div>
                  <div className="flex items-center gap-2">
                    <Select value={v.status} onValueChange={(val) => setVals({ ...vals, [s.user_id]: { ...v, status: val } })}><SelectTrigger data-testid={`staff-status-${s.user_id}`} className="h-8 w-32 text-xs"><SelectValue /></SelectTrigger><SelectContent>{ATT.map((a) => <SelectItem key={a} value={a}>{a}</SelectItem>)}</SelectContent></Select>
                    <Input data-testid={`staff-note-${s.user_id}`} value={v.note} onChange={(e) => setVals({ ...vals, [s.user_id]: { ...v, note: e.target.value } })} placeholder="Note" className="h-8 w-40 text-xs" />
                  </div>
                </div>
              );
            })}
          </div>
          <Button data-testid="staff-att-save" onClick={save} disabled={busy} className="mt-4 bg-indigo-600"><Save className="mr-2 h-4 w-4" /> Save attendance</Button>
        </>
      )}
    </Panel>
  );
}

function ApplyLeave({ onDone }) {
  const [open, setOpen] = useState(false);
  const blank = { from_date: "", to_date: "", type: "Casual", reason: "" };
  const [f, setF] = useState(blank);
  const submit = async () => {
    try {
      await api.post("/staff/leaves", f);
      toast.success("Leave request submitted");
      setOpen(false);
      setF(blank);
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="staff-apply-leave-btn" className="rounded-xl bg-indigo-600"><CalendarPlus className="mr-2 h-4 w-4" /> Apply for leave</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Apply for leave</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <div className="grid grid-cols-2 gap-3">
            <Field label="From"><Input data-testid="staff-leave-from" type="date" value={f.from_date} onChange={(e) => setF({ ...f, from_date: e.target.value })} /></Field>
            <Field label="To"><Input data-testid="staff-leave-to" type="date" value={f.to_date} onChange={(e) => setF({ ...f, to_date: e.target.value })} /></Field>
          </div>
          <Field label="Type"><Select value={f.type} onValueChange={(v) => setF({ ...f, type: v })}><SelectTrigger data-testid="staff-leave-type"><SelectValue /></SelectTrigger><SelectContent>{LEAVE_TYPES.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Reason"><Textarea data-testid="staff-leave-reason" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></Field>
          <Button data-testid="staff-leave-submit" onClick={submit} disabled={!f.from_date || !f.to_date || !f.reason} className="bg-indigo-600">Submit request</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function LeaveTab({ canManage }) {
  const [status, setStatus] = useState("Pending");
  const { data, mutate } = useApi(`/staff/leaves${status !== "All" ? `?status=${status}` : ""}`);
  const decide = async (id, st) => {
    try { await api.post(`/staff/leaves/${id}/decide`, { status: st }); toast.success(`Leave ${st.toLowerCase()}`); mutate(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Tabs value={status} onValueChange={setStatus}><TabsList className="bg-white">{["Pending", "Approved", "Rejected", "All"].map((s) => <TabsTrigger key={s} value={s} data-testid={`staff-leave-tab-${s.toLowerCase()}`}>{s}</TabsTrigger>)}</TabsList></Tabs>
        <ApplyLeave onDone={mutate} />
      </div>
      <Panel testid="staff-leaves-list">
        {!data ? <Loader /> : data.length === 0 ? <Empty text="No leave requests" /> : (
          <div className="divide-y divide-indigo-50">
            {data.map((l) => (
              <div key={l.id} className="flex flex-wrap items-center justify-between gap-3 py-3" data-testid={`staff-leave-row-${l.id}`}>
                <div>
                  <div className="font-semibold">{l.name} <span className="ml-1 text-xs font-normal text-slate-500">{l.type}</span></div>
                  <div className="text-sm text-slate-600">{fmtDate(l.from_date)} → {fmtDate(l.to_date)} · {l.days} day(s) · {l.reason}</div>
                  {l.decided_by && <div className="text-xs text-slate-400">Decided by {l.decided_by}{l.remarks ? ` · ${l.remarks}` : ""}</div>}
                </div>
                <div className="flex items-center gap-2">
                  <StatusPill status={l.status} testid={`staff-leave-status-${l.id}`} />
                  {canManage && l.status === "Pending" && <>
                    <Button size="sm" data-testid={`staff-leave-approve-${l.id}`} onClick={() => decide(l.id, "Approved")} className="bg-emerald-600 hover:bg-emerald-700"><Check className="h-4 w-4" /></Button>
                    <Button size="sm" variant="outline" data-testid={`staff-leave-reject-${l.id}`} onClick={() => decide(l.id, "Rejected")}><X className="h-4 w-4" /></Button>
                  </>}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}

export default function StaffAttendance() {
  const { has } = useAuth();
  const canManage = has("institution_admin", "principal", "hr_staff", "campus_admin");
  return (
    <div>
      <PageHeader eyebrow="Staff" title="Staff attendance & leave" subtitle={canManage ? "Mark daily staff attendance and action leave requests." : "Apply for leave and track your requests."} />
      <Tabs defaultValue={canManage ? "attendance" : "leave"}>
        <TabsList className="mb-4 bg-white">
          {canManage && <TabsTrigger value="attendance" data-testid="staff-tab-attendance">Attendance</TabsTrigger>}
          <TabsTrigger value="leave" data-testid="staff-tab-leave">Leave</TabsTrigger>
        </TabsList>
        {canManage && <TabsContent value="attendance"><AttendanceTab /></TabsContent>}
        <TabsContent value="leave"><LeaveTab canManage={canManage} /></TabsContent>
      </Tabs>
    </div>
  );
}
