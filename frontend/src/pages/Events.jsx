import { useState } from "react";
import { toast } from "sonner";
import { ChevronLeft, ChevronRight, CalendarDays, List, Plus, MapPin, Clock, Pencil, Trash2, Loader2 } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { PageHeader, Loader, Empty, Field } from "@/components/common";
import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

export const CAT = {
  Holiday: "bg-rose-500", Vacation: "bg-rose-300", Examination: "bg-amber-500", "Competitive exam": "bg-orange-500",
  Celebration: "bg-pink-500", Cultural: "bg-violet-500", Sports: "bg-emerald-500", "Inter-house": "bg-teal-500",
  "School opening": "bg-sky-500", "Monthly activity": "bg-indigo-500", Meeting: "bg-slate-500", Other: "bg-slate-400",
};
const sel = "h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm";
const ym = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
const shift = (m, n) => { const d = new Date(`${m}-01T00:00:00`); d.setMonth(d.getMonth() + n); return ym(d); };
const fmt = (s, o = { day: "numeric", month: "short", year: "numeric" }) => new Date(`${s}T00:00:00`).toLocaleDateString("en-IN", o);
const covers = (e, ds) => ds >= e.start_date && ds <= (e.end_date || e.start_date);
const blank = { title: "", category: "Celebration", start_date: "", end_date: "", start_time: "", end_time: "", venue: "", description: "", grade_ids: [], notify: false };

function EventForm({ open, init, categories, onClose, onDone }) {
  const { cfg } = useConfig();
  const [f, setF] = useState(init || blank);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (init?.id) await api.put(`/events/${init.id}`, f); else await api.post("/events", f);
      toast.success(init?.id ? "Event updated" : "Event added"); onDone(); onClose();
    } catch (err) { toast.error(errMsg(err)); } finally { setBusy(false); }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-lg overflow-y-auto" data-testid="event-dialog">
        <DialogHeader><DialogTitle>{init?.id ? "Edit event" : "Add event"}</DialogTitle></DialogHeader>
        <form onSubmit={save} className="grid gap-3">
          <Field label="Title"><Input required value={f.title} onChange={set("title")} data-testid="event-title" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Category"><select className={sel} value={f.category} onChange={set("category")} data-testid="event-category">{categories.map((c) => <option key={c}>{c}</option>)}</select></Field>
            <Field label="Venue"><Input value={f.venue} onChange={set("venue")} data-testid="event-venue" /></Field>
            <Field label="Start date"><Input type="date" required value={f.start_date} onChange={set("start_date")} data-testid="event-start" /></Field>
            <Field label="End date (optional)"><Input type="date" value={f.end_date} min={f.start_date} onChange={set("end_date")} data-testid="event-end" /></Field>
            <Field label="Start time"><Input type="time" value={f.start_time} onChange={set("start_time")} data-testid="event-start-time" /></Field>
            <Field label="End time"><Input type="time" value={f.end_time} onChange={set("end_time")} data-testid="event-end-time" /></Field>
          </div>
          <Field label="Description"><Textarea rows={3} value={f.description} onChange={set("description")} data-testid="event-desc" /></Field>
          <Field label="For classes (none = whole school)">
            <div className="flex flex-wrap gap-1.5">{(cfg?.grades || []).map((g) => { const on = f.grade_ids.includes(g.id); return (
              <button key={g.id} type="button" onClick={() => setF({ ...f, grade_ids: on ? f.grade_ids.filter((x) => x !== g.id) : [...f.grade_ids, g.id] })} data-testid={`event-grade-${g.id}`}
                className={`rounded-full border px-2.5 py-1 text-xs ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200"}`}>{g.name}</button>); })}</div>
          </Field>
          {!init?.id && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.notify} onChange={(e) => setF({ ...f, notify: e.target.checked })} data-testid="event-notify" /> Notify parents now (uses the notification settings)</label>}
          <Button disabled={busy} className="bg-indigo-600" data-testid="event-save">{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Save</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function EventRow({ e, manage, onEdit, onDelete }) {
  return (
    <div className={`flex gap-3 rounded-xl border border-slate-100 bg-white p-3 ${e.is_past ? "opacity-70" : ""}`} data-testid={`event-${e.id}`}>
      <div className="w-14 shrink-0 rounded-lg bg-indigo-50 py-1.5 text-center text-indigo-700"><div className="text-[10px] font-bold uppercase">{fmt(e.start_date, { month: "short" })}</div><div className="font-display text-xl font-bold leading-none">{Number(e.start_date.slice(8))}</div></div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2"><span className="font-semibold text-[#1e1b4b]">{e.title}</span><span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase text-white ${CAT[e.category] || "bg-slate-400"}`}>{e.category}</span></div>
        <div className="mt-1 flex flex-wrap gap-x-3 text-xs text-slate-500">
          <span>{fmt(e.start_date)}{e.end_date && e.end_date !== e.start_date ? ` – ${fmt(e.end_date)}` : ""}</span>
          {e.start_time && <span className="flex items-center gap-1"><Clock className="h-3 w-3" />{e.start_time}{e.end_time ? `–${e.end_time}` : ""}</span>}
          {e.venue && <span className="flex items-center gap-1"><MapPin className="h-3 w-3" />{e.venue}</span>}
          <span>{e.audience}</span>
        </div>
        {e.description && <p className="mt-1 text-sm text-slate-600">{e.description}</p>}
      </div>
      {manage && <div className="flex shrink-0 gap-1"><Button size="icon" variant="ghost" className="h-8 w-8" onClick={() => onEdit(e)} data-testid={`event-edit-${e.id}`}><Pencil className="h-3.5 w-3.5" /></Button>
        <Button size="icon" variant="ghost" className="h-8 w-8 text-rose-600" onClick={() => onDelete(e)} data-testid={`event-delete-${e.id}`}><Trash2 className="h-3.5 w-3.5" /></Button></div>}
    </div>
  );
}

function MonthCal({ month, events, day, setDay }) {
  const first = new Date(`${month}-01T00:00:00`);
  const lead = (first.getDay() + 6) % 7;
  const n = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  const t = new Date().toISOString().slice(0, 10);
  const cells = [...Array(lead).fill(null), ...Array.from({ length: n }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`)];
  return (
    <div className="grid grid-cols-7 gap-1" data-testid="events-cal">
      {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((w) => <div key={w} className="pb-1 text-center text-[10px] font-semibold uppercase tracking-wider text-slate-400">{w}</div>)}
      {cells.map((ds, i) => {
        if (!ds) return <div key={i} />;
        const list = events.filter((e) => covers(e, ds));
        const hol = list.some((e) => ["Holiday", "Vacation"].includes(e.category));
        return (
          <button key={ds} type="button" onClick={() => setDay(ds)} data-testid={`events-day-${ds}`}
            className={`flex min-h-[3.5rem] flex-col items-stretch rounded-lg border p-1 text-left transition-colors sm:min-h-[5.5rem] ${day === ds ? "border-indigo-500 bg-indigo-50" : hol ? "border-rose-100 bg-rose-50/60" : "border-slate-100 bg-white hover:border-indigo-200"}`}>
            <span className={`text-xs font-semibold ${ds === t ? "grid h-5 w-5 place-items-center rounded-full bg-indigo-600 text-white" : "text-slate-600"}`}>{Number(ds.slice(8))}</span>
            <span className="mt-0.5 hidden flex-col gap-0.5 sm:flex">{list.slice(0, 2).map((e) => <span key={e.id} className={`truncate rounded px-1 text-[10px] font-medium text-white ${CAT[e.category] || "bg-slate-400"}`}>{e.title}</span>)}{list.length > 2 && <span className="text-[10px] text-slate-400">+{list.length - 2} more</span>}</span>
            <span className="mt-auto flex gap-0.5 sm:hidden">{list.slice(0, 3).map((e) => <span key={e.id} className={`h-1.5 w-1.5 rounded-full ${CAT[e.category]}`} />)}</span>
          </button>
        );
      })}
    </div>
  );
}

export default function Events() {
  const cf = useChildFilter();
  const [view, setView] = useState("calendar");
  const [month, setMonth] = useState(ym(new Date()));
  const [scope, setScope] = useState("upcoming");
  const [cat, setCat] = useState("");
  const [day, setDay] = useState("");
  const [edit, setEdit] = useState(null);
  const qs = new URLSearchParams(Object.entries({ month: view === "calendar" ? month : "", scope: view === "list" ? scope : "", category: cat, student_id: cf.isParent ? cf.childId : "" }).filter(([, v]) => v)).toString();
  const { data, error, mutate } = useApi(cf.ready ? `/events?${qs}` : null);
  const del = async (e) => {
    if (!window.confirm(`Remove "${e.title}"?`)) return;
    try { await api.delete(`/events/${e.id}`); toast.success("Event removed"); mutate(); } catch (err) { toast.error(errMsg(err)); }
  };
  const dayList = day && data ? data.events.filter((e) => covers(e, day)) : [];
  return (
    <div data-testid="events-page">
      <PageHeader eyebrow="School calendar" title="Events & calendar" subtitle="Celebrations, sports, exams, holidays and every school activity in one place."
        actions={data?.can_manage && <Button className="bg-indigo-600" onClick={() => setEdit({ ...blank, start_date: day || new Date().toISOString().slice(0, 10) })} data-testid="event-add-btn"><Plus className="mr-1 h-4 w-4" />Add event</Button>} />
      <ChildFilter f={cf} />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="flex rounded-full bg-indigo-50 p-1">{[["calendar", "Calendar", CalendarDays], ["list", "List", List]].map(([k, l, I]) => (
          <button key={k} type="button" onClick={() => setView(k)} data-testid={`events-view-${k}`} className={`flex items-center gap-1 rounded-full px-3 py-1 text-sm font-medium ${view === k ? "bg-white text-indigo-700 shadow-sm" : "text-slate-500"}`}><I className="h-3.5 w-3.5" />{l}</button>))}</div>
        <select className={sel} value={cat} onChange={(e) => setCat(e.target.value)} data-testid="events-category-filter"><option value="">All categories</option>{(data?.categories || Object.keys(CAT)).map((c) => <option key={c}>{c}</option>)}</select>
        {view === "list" && <div className="flex gap-1">{["upcoming", "past"].map((s) => <Button key={s} size="sm" variant={scope === s ? "default" : "outline"} className={scope === s ? "bg-indigo-600" : ""} onClick={() => setScope(s)} data-testid={`events-scope-${s}`}>{s === "upcoming" ? "Upcoming" : "Past"}</Button>)}</div>}
      </div>
      {error ? <Empty text="Couldn't load events. Please try again." testid="events-error" /> : !data ? <Loader /> : view === "calendar" ? (
        <div className="grid gap-5 lg:grid-cols-12">
          <div className="surface p-4 lg:col-span-8">
            <div className="mb-3 flex items-center gap-2">
              <h2 className="font-display text-lg font-semibold text-[#1e1b4b]" data-testid="events-month-label">{fmt(`${month}-01`, { month: "long", year: "numeric" })}</h2>
              <div className="ml-auto flex gap-1"><Button size="icon" variant="outline" className="h-8 w-8" onClick={() => setMonth(shift(month, -1))} data-testid="events-prev"><ChevronLeft className="h-4 w-4" /></Button>
                <Button size="sm" variant="outline" className="h-8" onClick={() => setMonth(ym(new Date()))} data-testid="events-today">Today</Button>
                <Button size="icon" variant="outline" className="h-8 w-8" onClick={() => setMonth(shift(month, 1))} data-testid="events-next"><ChevronRight className="h-4 w-4" /></Button></div>
            </div>
            <MonthCal month={month} events={data.events} day={day} setDay={setDay} />
            <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-slate-500">{Object.entries(CAT).map(([k, c]) => <span key={k} className="flex items-center gap-1"><span className={`h-2 w-2 rounded-full ${c}`} />{k}</span>)}</div>
          </div>
          <div className="grid content-start gap-2 lg:col-span-4" data-testid="events-side">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">{day ? fmt(day, { weekday: "long", day: "numeric", month: "long" }) : "This month"}</div>
            {(day ? dayList : data.events).length ? (day ? dayList : data.events).map((e) => <EventRow key={e.id} e={e} manage={data.can_manage} onEdit={setEdit} onDelete={del} />) : <Empty text={day ? "Nothing scheduled on this day" : "No events this month"} />}
          </div>
        </div>
      ) : (
        <div className="grid gap-2" data-testid="events-list">{data.events.length ? data.events.map((e) => <EventRow key={e.id} e={e} manage={data.can_manage} onEdit={setEdit} onDelete={del} />) : <Empty text={`No ${scope} events`} />}</div>
      )}
      {edit && <EventForm key={edit.id || "new"} open init={edit} categories={data?.categories || []} onClose={() => setEdit(null)} onDone={mutate} />}
    </div>
  );
}
