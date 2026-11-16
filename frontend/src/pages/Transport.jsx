import { useState } from "react";
import { toast } from "sonner";
import { Bus, Plus, Trash2, MapPin, UserCheck, Phone } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

function AddRoute({ onDone }) {
  const [open, setOpen] = useState(false);
  const blank = { name: "", vehicle_no: "", driver_name: "", driver_phone: "", helper_name: "", helper_phone: "", stopsText: "" };
  const [f, setF] = useState(blank);
  const save = async () => {
    const stops = f.stopsText.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => { const [name, time] = l.split("@").map((x) => x.trim()); return { name, time: time || "" }; });
    try { await api.post("/transport/routes", { ...f, stops }); toast.success("Route added"); setOpen(false); setF(blank); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="add-route-btn" className="bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> Add route</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Add a bus route</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Route name"><Input data-testid="route-name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Vehicle no."><Input data-testid="route-vehicle" value={f.vehicle_no} onChange={(e) => setF({ ...f, vehicle_no: e.target.value })} /></Field>
          <Field label="Driver name"><Input data-testid="route-driver" value={f.driver_name} onChange={(e) => setF({ ...f, driver_name: e.target.value })} /></Field>
          <Field label="Driver phone"><Input data-testid="route-driver-phone" value={f.driver_phone} onChange={(e) => setF({ ...f, driver_phone: e.target.value })} /></Field>
          <Field label="Helper name"><Input data-testid="route-helper" value={f.helper_name} onChange={(e) => setF({ ...f, helper_name: e.target.value })} /></Field>
          <Field label="Helper phone"><Input data-testid="route-helper-phone" value={f.helper_phone} onChange={(e) => setF({ ...f, helper_phone: e.target.value })} /></Field>
        </div>
        <Field label="Stops (one per line, as  Stop name @ time)"><textarea data-testid="route-stops" value={f.stopsText} onChange={(e) => setF({ ...f, stopsText: e.target.value })} rows={4} className="rounded-md border border-slate-200 p-2 text-sm" placeholder={"Green Park @ 07:10\nCity Center @ 07:25"} /></Field>
        <Button data-testid="route-save" onClick={save} disabled={!f.name.trim()} className="bg-indigo-600">Add route</Button>
      </DialogContent>
    </Dialog>
  );
}

function AssignDialog({ routes, onDone }) {
  const [open, setOpen] = useState(false);
  const { data: students } = useApi(open ? "/students" : null);
  const [f, setF] = useState({ student_id: "", route_id: "", stop: "" });
  const route = routes.find((r) => r.id === f.route_id);
  const assign = async () => {
    try { await api.post("/transport/assign", f); toast.success("Student assigned"); setOpen(false); setF({ student_id: "", route_id: "", stop: "" }); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button variant="outline" data-testid="assign-btn"><UserCheck className="mr-1 h-4 w-4" /> Assign student</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Assign a student to a route</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Student"><Select value={f.student_id} onValueChange={(v) => setF({ ...f, student_id: v })}><SelectTrigger data-testid="assign-student"><SelectValue placeholder="Select student" /></SelectTrigger><SelectContent>{(students || []).map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Route"><Select value={f.route_id} onValueChange={(v) => setF({ ...f, route_id: v, stop: "" })}><SelectTrigger data-testid="assign-route"><SelectValue placeholder="Select route" /></SelectTrigger><SelectContent>{routes.map((r) => <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>)}</SelectContent></Select></Field>
          {route && <Field label="Stop"><Select value={f.stop} onValueChange={(v) => setF({ ...f, stop: v })}><SelectTrigger data-testid="assign-stop"><SelectValue placeholder="Select stop" /></SelectTrigger><SelectContent>{route.stops.map((s) => <SelectItem key={s.name} value={s.name}>{s.name} {s.time && `· ${s.time}`}</SelectItem>)}</SelectContent></Select></Field>}
          <Button data-testid="assign-confirm" onClick={assign} disabled={!f.student_id || !f.route_id} className="bg-indigo-600">Assign</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function RouteCard({ r, canManage, onDone }) {
  const del = async () => { if (!window.confirm("Delete this route?")) return; try { await api.delete(`/transport/routes/${r.id}`); toast.success("Deleted"); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="surface p-4" data-testid={`route-${r.id}`}>
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-2 font-semibold text-[#1e1b4b]"><Bus className="h-4 w-4 text-indigo-500" /> {r.name}</div>
        {canManage && <button onClick={del} data-testid={`route-del-${r.id}`} className="text-slate-400 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>}
      </div>
      <div className="mt-1 text-xs text-slate-500">{r.vehicle_no || "—"} · {r.assigned_count ?? 0} student(s)</div>
      <div className="mt-2 grid gap-1 text-sm">
        <span className="flex items-center gap-1 text-slate-600"><Phone className="h-3 w-3" /> Driver: <b>{r.driver_name || "—"}</b> {r.driver_phone}</span>
        <span className="flex items-center gap-1 text-slate-600"><Phone className="h-3 w-3" /> Helper: <b>{r.helper_name || "—"}</b> {r.helper_phone}</span>
      </div>
      {r.stops?.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5">{r.stops.map((s, i) => <span key={i} className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] text-indigo-700"><MapPin className="h-3 w-3" />{s.name}{s.time && ` ${s.time}`}</span>)}</div>}
    </div>
  );
}

export function TransportStudentCard({ sid }) {
  const { data } = useApi(`/transport/student/${sid}`);
  if (!data) return <Loader />;
  if (!data.assigned) return <Empty text="No transport assigned" testid="transport-none" />;
  const r = data.route || {};
  return (
    <div className="grid gap-2 text-sm" data-testid="transport-detail">
      <div className="flex items-center gap-2 text-base font-semibold text-[#1e1b4b]"><Bus className="h-4 w-4 text-indigo-500" /> {r.name}</div>
      {[["Vehicle", r.vehicle_no], ["Your stop", data.stop], ["Driver", `${r.driver_name || "—"} ${r.driver_phone || ""}`], ["Helper", `${r.helper_name || "—"} ${r.helper_phone || ""}`]].map(([l, v]) => (
        <div key={l} className="flex justify-between border-b border-indigo-50 py-1"><span className="text-slate-500">{l}</span><b>{v || "—"}</b></div>
      ))}
      {r.stops?.length > 0 && <div className="mt-1 flex flex-wrap gap-1.5">{r.stops.map((s, i) => <span key={i} className={`rounded-full px-2 py-0.5 text-[11px] ${s.name === data.stop ? "bg-indigo-600 text-white" : "bg-indigo-50 text-indigo-700"}`}>{s.name} {s.time}</span>)}</div>}
    </div>
  );
}

export default function Transport() {
  const { has } = useAuth();
  const canManage = has("institution_admin", "principal", "transport_coordinator");
  const isFamily = has("parent", "student") && !canManage;
  const { data, mutate } = useApi("/transport/routes");
  const { data: students } = useApi(isFamily ? "/students" : null);
  if (!data) return <Loader />;
  return (
    <div>
      <PageHeader eyebrow="Facilities" title="Transport"
        subtitle={canManage ? "Manage bus routes, drivers and student stop assignments." : "Your child's bus route, stop and driver details."}
        actions={canManage && <div className="flex gap-2"><AssignDialog routes={data.routes} onDone={mutate} /><AddRoute onDone={mutate} /></div>} />
      {isFamily ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {(students || []).map((s) => <Panel key={s.id} title={s.name} testid={`transport-student-${s.id}`}><TransportStudentCard sid={s.id} /></Panel>)}
          {students && students.length === 0 && <Empty text="No students linked" />}
        </div>
      ) : data.routes.length === 0 ? <Empty text="No routes yet" testid="routes-empty" /> : (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="routes-list">
          {data.routes.map((r) => <RouteCard key={r.id} r={r} canManage={canManage} onDone={mutate} />)}
        </div>
      )}
    </div>
  );
}
