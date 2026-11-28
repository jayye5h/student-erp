import { useState, useEffect } from "react";
import { toast } from "sonner";
import { AlertTriangle, Printer, Download, Copy, Send } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { PageHeader, Panel, Loader, Empty, StatCard, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const ST = { "Eaten-full": "bg-emerald-600 text-white", "Eaten-partial": "bg-amber-400 text-white", Skipped: "bg-rose-500 text-white", Absent: "bg-slate-300 text-slate-700", "Opted out": "bg-slate-200 text-slate-600" };
const CAT = { Veg: "border-emerald-500 text-emerald-700", "Non-veg": "border-rose-500 text-rose-700", Egg: "border-amber-500 text-amber-700" };
const monday = (d = new Date()) => { const x = new Date(d); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x.toISOString().slice(0, 10); };
const todayStr = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const Badges = ({ b }) => <>{[...(b?.allergies || []), ...(b?.intolerances || [])].map((a, i) => <span key={`${a}-${i}`} className="ml-1 rounded-full bg-rose-600 px-1.5 py-0.5 text-[9px] font-bold uppercase text-white">{a}</span>)}{b?.preference && <span className="ml-1 rounded-full bg-indigo-50 px-1.5 text-[9px] font-semibold text-indigo-700">{b.preference}</span>}</>;
const Dish = ({ d, avoid = [] }) => { const clash = (d.allergens || []).some((x) => avoid.some((y) => { const a = x.toLowerCase(), b = y.toLowerCase(); return a.includes(b) || b.includes(a); })); return <div className={`mb-1 rounded-lg border-l-4 px-2 py-1 text-[11px] ${clash ? "bg-rose-50 ring-1 ring-rose-400" : "bg-white"} ${CAT[d.category]}`} data-testid={clash ? "dish-clash" : undefined}><b>{d.dish}</b>{clash && <span className="ml-1 rounded bg-rose-600 px-1 text-[9px] font-bold text-white">ALLERGY</span>}<div className="text-[10px] text-slate-500">{d.category}{d.allergens?.length ? ` · ${d.allergens.join(", ")}` : ""}</div></div>; };

export function TodayMeals() {
  const { data: cfg } = useApi("/config/all");
  const [sec, setSec] = useState("");
  const [day, setDay] = useState(todayStr());
  const [slot, setSlot] = useState("");
  const { data, mutate } = useApi(sec ? `/meals/log?section_id=${sec}&day=${day}${slot ? `&slot=${slot}` : ""}` : null);
  const [rows, setRows] = useState([]);
  useEffect(() => { if (data) setRows(data.students); }, [data]);
  useEffect(() => { if (!sec && cfg?.sections?.length) setSec(cfg.sections[0].id); }, [cfg, sec]);
  const set = (i, patch) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const save = async () => { try { const { data: r } = await api.post("/meals/log", { section_id: sec, date: day, slot: data.slot, rows: rows.map((r) => ({ student_id: r.student_id, status: r.status, tiffin: r.tiffin, note: r.note })) }); toast.success(`${r.saved} entries saved`); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div>
      <PageHeader eyebrow="Meals" title="Today's meals" subtitle="Present students default to Eaten-full — mark only the exceptions, then save." />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <select data-testid="meal-section" value={sec} onChange={(e) => setSec(e.target.value)} className="h-9 rounded-lg border border-indigo-100 px-2 text-sm">{(cfg?.sections || []).map((s) => <option key={s.id} value={s.id}>{`${(cfg.grades.find((g) => g.id === s.grade_id) || {}).name}-${s.name}`}</option>)}</select>
        <Input type="date" value={day} max={todayStr()} onChange={(e) => setDay(e.target.value)} className="h-9 w-40" data-testid="meal-date" />
        {data?.slots.map((s) => <Button key={s.key} size="sm" variant={data.slot === s.key ? "default" : "outline"} className={data.slot === s.key ? "bg-indigo-600" : ""} onClick={() => setSlot(s.key)} data-testid={`meal-slot-${s.key}`}>{s.label}</Button>)}
      </div>
      {!data ? <Loader /> : <>
        <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">On the menu: {data.dishes.length ? data.dishes.map((d) => <span key={d.dish} className={`rounded-full border px-2 py-0.5 ${CAT[d.category]}`}>{d.dish}{d.allergens?.length ? ` (${d.allergens.join(", ")})` : ""}</span>) : <span className="text-slate-400">no menu published</span>}
          <span className="ml-auto flex gap-1">{["Eaten-full", "Skipped"].map((s) => <Button key={s} size="sm" variant="outline" data-testid={`meal-bulk-${s}`} onClick={() => setRows(rows.map((r) => (r.status === "Absent" || r.opted_out ? r : { ...r, status: s })))}>All present → {s}</Button>)}</span></div>
        <div className="overflow-x-auto rounded-2xl border border-indigo-100 bg-white" data-testid="meal-log-table">
          <table className="w-full text-xs"><thead><tr className="border-b border-indigo-100 text-left text-[11px] uppercase text-slate-500"><th className="px-3 py-2">Student</th><th>Attendance</th><th>Status</th><th>Tiffin</th><th>Note</th></tr></thead>
            <tbody>{rows.map((r, i) => (
              <tr key={r.student_id} className={`border-b border-indigo-50 ${r.allergen_clash.length ? "bg-rose-50" : ""}`} data-testid={`meal-row-${r.student_id}`}>
                <td className="px-3 py-1.5"><b>{r.roll_no}. {r.name}</b><Badges b={r.badges} />{r.allergen_clash.length > 0 && <div className="text-[10px] font-semibold text-rose-700"><AlertTriangle className="mr-0.5 inline h-3 w-3" />Allergen in {r.allergen_clash.join(", ")} — serve alternative</div>}</td>
                <td className="text-slate-500">{r.attendance}</td>
                <td><div className="flex gap-0.5">{data.statuses.map((s) => <button key={s} onClick={() => set(i, { status: s })} className={`rounded px-1.5 py-0.5 text-[10px] ${r.status === s ? ST[s] : "bg-slate-50 text-slate-400"}`}>{s.replace("Eaten-", "")}</button>)}</div></td>
                <td>{r.mode === "tiffin" ? ["brought", "eaten", "returned"].map((k) => <label key={k} className="mr-1 text-[10px]"><input type="checkbox" checked={!!r.tiffin[k]} onChange={() => set(i, { tiffin: { ...r.tiffin, [k]: !r.tiffin[k] } })} /> {k}</label>) : <span className="text-slate-300">school</span>}</td>
                <td><Input value={r.note} onChange={(e) => set(i, { note: e.target.value })} className="h-7 text-xs" /></td>
              </tr>))}</tbody></table>
        </div>
        <Button className="mt-3 bg-indigo-600" onClick={save} data-testid="meal-save">Save {rows.length} entries</Button>
      </>}
    </div>
  );
}

export function WeeklyMenu() {
  const [ws, setWs] = useState(monday());
  const { data, mutate } = useApi(`/meals/menu?week_start=${ws}`);
  const [days, setDays] = useState(null);
  useEffect(() => { if (data) setDays(data.menu?.days || {}); }, [data]);
  if (!data || !days) return <Loader />;
  const st = data.settings;
  const shift = (n) => { const d = new Date(ws); d.setDate(d.getDate() + n); setWs(d.toISOString().slice(0, 10)); };
  const add = (d, slot) => { const dish = window.prompt("Dish name"); if (!dish) return; const category = window.prompt("Category: Veg / Non-veg / Egg", "Veg") || "Veg"; const al = window.prompt(`Allergens (comma): ${st.allergens.join(", ")}`, "") || "";
    setDays({ ...days, [d]: { ...(days[d] || {}), [slot]: [...((days[d] || {})[slot] || []), { dish, category, allergens: al.split(",").map((x) => x.trim()).filter(Boolean) }] } }); };
  const run = async (fn, msg) => { try { await fn(); toast.success(msg); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div>
      <PageHeader eyebrow="Meals" title="Weekly menu" subtitle={`Week of ${fmtDate(ws)} · ${data.menu?.published ? "published to parents" : "draft"}`}
        actions={<div className="flex flex-wrap gap-2"><Button variant="outline" onClick={() => shift(-7)}>←</Button><Button variant="outline" onClick={() => shift(7)} data-testid="menu-next">→</Button>
          <Button variant="outline" onClick={() => run(() => api.post(`/meals/menu/copy?week_start=${ws}`), "Copied last week")} data-testid="menu-copy"><Copy className="mr-1 h-4 w-4" />Copy last week</Button>
          <Button variant="outline" onClick={() => run(() => api.put("/meals/menu", { week_start: ws, group: "all", days, special: data.menu?.special || {} }), "Menu saved")} data-testid="menu-save">Save</Button>
          <Button className="bg-indigo-600" onClick={() => run(async () => { await api.put("/meals/menu", { week_start: ws, group: "all", days, special: data.menu?.special || {} }); await api.post(`/meals/menu/publish?week_start=${ws}`); }, "Published to parents")} data-testid="menu-publish"><Send className="mr-1 h-4 w-4" />Publish</Button></div>} />
      <div className="grid gap-2 md:grid-cols-6" data-testid="menu-grid">{st.days.map((d) => (
        <div key={d} className="rounded-2xl bg-indigo-50/60 p-2"><div className="mb-1 text-xs font-bold">{d}{data.menu?.special?.[d] && <div className="text-[10px] font-semibold text-violet-700">★ {data.menu.special[d]}</div>}</div>
          {st.slots.map((s) => <div key={s.key} className="mb-2"><div className="text-[10px] font-semibold uppercase text-slate-500">{s.label}</div>
            {((days[d] || {})[s.key] || []).map((x, i) => <div key={i} onDoubleClick={() => setDays({ ...days, [d]: { ...days[d], [s.key]: days[d][s.key].filter((_, j) => j !== i) } })} title="Double-click to remove"><Dish d={x} /></div>)}
            <button onClick={() => add(d, s.key)} className="text-[10px] text-indigo-600">+ dish</button></div>)}
        </div>))}</div>
    </div>
  );
}

export function DietaryProfiles() {
  const [al, setAl] = useState("");
  const { data, mutate } = useApi(`/meals/dietary${al ? `?allergen=${al}` : ""}`);
  const { data: st } = useApi("/meals/settings");
  if (!data || !st) return <Loader />;
  const edit = async (s) => {
    const pref = window.prompt("Preference: Veg / Non-veg / Egg / Vegan / Jain", s.dietary?.preference || "") ?? null; if (pref === null) return;
    const allergies = window.prompt(`Allergies (comma): ${st.allergens.join(", ")}`, (s.dietary?.allergies || []).join(", ")) || "";
    try { await api.put(`/meals/dietary/${s.id}`, { ...(s.dietary || {}), preference: pref, allergies: allergies.split(",").map((x) => x.trim()).filter(Boolean) }); toast.success("Saved"); mutate(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div>
      <PageHeader eyebrow="Meals" title="Dietary profiles" subtitle="Preferences, allergies, intolerances and parent instructions — food allergies from Health records are included." />
      <div className="mb-3 flex flex-wrap gap-1">{["", ...st.allergens, ...st.intolerances].map((a) => <Button key={a || "all"} size="sm" variant={al === a ? "default" : "outline"} className={al === a ? "bg-indigo-600" : ""} onClick={() => setAl(a)} data-testid={`diet-f-${a || "all"}`}>{a || "All"}</Button>)}</div>
      <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3" data-testid="diet-list">{data.map((s) => (
        <div key={s.id} className="rounded-xl border border-indigo-100 bg-white p-3 text-xs"><div className="flex justify-between"><b>{s.name}</b><button className="text-indigo-600" onClick={() => edit(s)}>Edit</button></div><Badges b={s.badges} />
          {s.dietary?.medical && <div className="mt-1 text-rose-700">Medical: {s.dietary.medical}</div>}{s.dietary?.instructions && <div className="mt-1 text-slate-500">Parent: {s.dietary.instructions}</div>}</div>))}</div>
    </div>
  );
}

export function MealsDashboard() {
  const { data } = useApi("/meals/dashboard");
  if (!data) return <Loader />;
  const t = data.totals;
  const Bar = ({ r, k }) => <div className="mb-1 text-xs"><div className="flex justify-between"><span>{r[k]}</span><b>{r.intake_pct ?? "—"}%</b></div><div className="h-2 rounded-full bg-indigo-50"><div className="h-2 rounded-full bg-emerald-500" style={{ width: `${r.intake_pct || 0}%` }} /></div></div>;
  return (
    <div>
      <PageHeader eyebrow="Meals" title="Meals dashboard" subtitle="Last 30 days of consumption" />
      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <StatCard testid="md-served" label="Meals served" value={t.served} /><StatCard testid="md-intake" label="Consumption" value={`${t.intake_pct ?? 0}%`} tone="emerald" />
        <StatCard testid="md-waste" label="Waste indicator" value={`${t.waste_pct ?? 0}%`} tone="amber" hint="partial + skipped" /><StatCard label="Skipped" value={t.skipped} tone="rose" /><StatCard label="Low-intake students" value={data.low_intake.length} tone="rose" hint={`below ${data.threshold}%`} />
      </div>
      <div className="grid gap-5 lg:grid-cols-3">
        <Panel title="By grade">{data.by_grade.map((r) => <Bar key={r.grade} r={r} k="grade" />)}</Panel>
        <Panel title="By section">{data.by_section.map((r) => <Bar key={r.section} r={r} k="section" />)}</Panel>
        <Panel title="Daily trend">{data.trend.slice(-14).map((r) => <Bar key={r.date} r={{ ...r, d: fmtDate(r.date) }} k="d" />)}</Panel>
        <Panel title="Low-intake alerts" testid="md-low">{data.low_intake.length === 0 ? <Empty text="None" /> : data.low_intake.map((r) => <div key={r.student_id} className="flex justify-between border-b border-indigo-50 py-1 text-xs"><span><b>{r.name}</b> {r.class}</span><span className="text-rose-600">{r.intake_pct}% · {r.skipped} skipped</span></div>)}</Panel>
        <Panel title="Allergy registry" className="lg:col-span-2" testid="md-allergy">{data.allergy_registry.map((s) => <div key={s.id} className="flex justify-between border-b border-indigo-50 py-1 text-xs"><b>{s.name}</b><span><Badges b={s.badges} /></span></div>)}</Panel>
      </div>
    </div>
  );
}

export function MealsReports() {
  const [day, setDay] = useState(todayStr());
  const { data: dc } = useApi(`/meals/reports/daily?day=${day}`);
  const { data: mo } = useApi("/meals/reports/monthly");
  const { data: ac } = useApi("/meals/reports/allergy-compliance");
  const csv = (rows, name) => { if (!rows?.length) return; const h = Object.keys(rows[0]); const blob = new Blob([[h.join(","), ...rows.map((r) => h.map((k) => `"${r[k] ?? ""}"`).join(","))].join("\n")], { type: "text/csv" }); const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `${name}.csv`; a.click(); };
  if (!dc || !mo || !ac) return <Loader />;
  const T = ({ rows, testid }) => rows.length ? <div className="overflow-x-auto" data-testid={testid}><table className="w-full text-xs"><thead><tr className="border-b text-left text-[11px] uppercase text-slate-500">{Object.keys(rows[0]).map((k) => <th key={k} className="py-1.5 pr-3">{k.replace("_", " ")}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i} className="border-b border-indigo-50">{Object.values(r).map((v, j) => <td key={j} className="py-1 pr-3">{v ?? "—"}</td>)}</tr>)}</tbody></table></div> : <Empty text="No data" />;
  return (
    <div>
      <PageHeader eyebrow="Meals" title="Meals reports" actions={<Button variant="outline" className="no-print" onClick={() => window.print()} data-testid="mr-pdf"><Printer className="mr-1 h-4 w-4" />PDF</Button>} />
      <Panel title={<span>Daily meal count (kitchen planning) <Input type="date" value={day} onChange={(e) => setDay(e.target.value)} className="ml-2 inline-block h-7 w-36" /></span>} action={<Button size="sm" variant="ghost" onClick={() => csv(dc.rows, `meal-count-${day}`)}><Download className="h-4 w-4" /></Button>} className="mb-5"><T rows={dc.rows} testid="mr-daily" /></Panel>
      <Panel title={`Monthly per-student summary · ${mo.month}`} action={<Button size="sm" variant="ghost" onClick={() => csv(mo.rows, `meals-${mo.month}`)}><Download className="h-4 w-4" /></Button>} className="mb-5"><T rows={mo.rows} testid="mr-monthly" /></Panel>
      <Panel title={`Allergy compliance · ${ac.compliance_pct}% (${ac.issues.length} issues in ${ac.checked} allergy-student meals)`} action={<Button size="sm" variant="ghost" onClick={() => csv(ac.issues, "allergy-compliance")}><Download className="h-4 w-4" /></Button>}><T rows={ac.issues} testid="mr-allergy" /></Panel>
    </div>
  );
}

export function MealsSettings() {
  const { data, mutate } = useApi("/meals/settings");
  if (!data) return <Loader />;
  const save = async (patch) => { try { await api.put("/meals/settings", patch); toast.success("Saved"); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  const list = (k) => <Input defaultValue={data[k].join(", ")} onBlur={(e) => save({ [k]: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })} data-testid={`ms-${k}`} />;
  return (
    <div>
      <PageHeader eyebrow="Meals" title="Meals settings" />
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Meal slots (label · time)">{data.slots.map((s, i) => <div key={s.key} className="mb-1 flex gap-2"><Input defaultValue={s.label} onBlur={(e) => save({ slots: data.slots.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)) })} /><Input type="time" defaultValue={s.time} className="w-32" onBlur={(e) => save({ slots: data.slots.map((x, j) => (j === i ? { ...x, time: e.target.value } : x)) })} /></div>)}
          <Button size="sm" variant="outline" onClick={() => { const l = window.prompt("Slot name"); if (l) save({ slots: [...data.slots, { key: l.toLowerCase().replace(/\W+/g, "_"), label: l, time: "15:30" }] }); }}>+ Slot</Button></Panel>
        <Panel title="Meal type & days"><div className="flex gap-1">{[["school", "School-provided"], ["tiffin", "Tiffin from home"], ["hybrid", "Hybrid"]].map(([k, l]) => <Button key={k} size="sm" variant={data.meal_type === k ? "default" : "outline"} className={data.meal_type === k ? "bg-indigo-600" : ""} onClick={() => save({ meal_type: k })} data-testid={`ms-type-${k}`}>{l}</Button>)}</div>
          <div className="mt-2 flex gap-1">{DAYS.map((d) => <button key={d} onClick={() => save({ days: data.days.includes(d) ? data.days.filter((x) => x !== d) : DAYS.filter((x) => data.days.includes(x) || x === d) })} className={`rounded-full border px-2 py-0.5 text-xs ${data.days.includes(d) ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-100"}`}>{d}</button>)}</div></Panel>
        <Panel title="Allergen tags">{list("allergens")}</Panel><Panel title="Intolerances">{list("intolerances")}</Panel>
        <Panel title="Parents & alerts"><div className="grid grid-cols-2 gap-2 text-xs">
          <label>Low-intake threshold %<Input type="number" defaultValue={data.low_intake_threshold} onBlur={(e) => save({ low_intake_threshold: Number(e.target.value) })} /></label>
          <label>Skip-pattern alert after (days)<Input type="number" defaultValue={data.skip_alert_days} onBlur={(e) => save({ skip_alert_days: Number(e.target.value) })} /></label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={data.parent_optout} onChange={() => save({ parent_optout: !data.parent_optout })} /> Parents may opt out of days</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={data.skip_push} onChange={() => save({ skip_push: !data.skip_push })} /> Notify parent when a meal is skipped</label></div></Panel>
      </div>
    </div>
  );
}

export function ParentMeals() {
  const { data: fam } = useApi("/dashboard/family");
  const [idx, setIdx] = useState(0);
  const kid = fam?.children?.[idx];
  const { data, mutate } = useApi(kid ? `/meals/child/${kid.id}` : null);
  const [note, setNote] = useState("");
  if (!fam) return <Loader />;
  if (!kid) return <Empty text="No child linked" />;
  const run = async (fn, msg) => { try { await fn(); toast.success(msg); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  const todayKey = DAYS[(new Date().getDay() + 6) % 7];
  return (
    <div>
      <PageHeader eyebrow="Parent portal" title="Meals" subtitle="This week's menu, what your child ate, and their dietary profile" />
      {fam.children.length > 1 && <div className="mb-4 flex gap-2">{fam.children.map((k, i) => <Button key={k.id} variant={i === idx ? "default" : "outline"} className={i === idx ? "bg-indigo-600" : ""} onClick={() => setIdx(i)} data-testid={`pm-child-${i}`}>{k.name}</Button>)}</div>}
      {!data ? <Loader /> : <>
        {data.alerts.map((a) => <div key={a} className="mb-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-800" data-testid="pm-alert"><AlertTriangle className="mr-1 inline h-4 w-4" />{data.student.name}: {a}</div>)}
        <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard testid="pm-week" label="This week eaten" value={`${data.week.intake_pct ?? "—"}%`} tone="emerald" hint={`${data.week.full} full · ${data.week.partial} partial · ${data.week.skipped} skipped`} />
          <StatCard testid="pm-month" label="Last 30 days" value={`${data.month.intake_pct ?? "—"}%`} hint={`${data.month.served} meals`} />
          <StatCard label="Today" value={data.today.length ? data.today.map((x) => x.status.replace("Eaten-", "")).join(" · ") : "Not logged yet"} tone="sky" />
          <StatCard label="Dietary" value={data.dietary.preference || "—"} tone="violet" hint={[...(data.badges.allergies || [])].join(", ") || "no allergies"} />
        </div>
        <Panel title="This week's menu" className="mb-5" testid="pm-menu">{!data.menu ? <Empty text="Menu not published yet" /> : <div className="grid gap-2 md:grid-cols-6">{data.settings.days.map((d) => (
          <div key={d} className={`rounded-xl p-2 ${d === todayKey ? "bg-indigo-100" : "bg-indigo-50/50"}`}><div className="mb-1 text-xs font-bold">{d}{d === todayKey && " · today"}</div>
            {data.settings.slots.map((s) => ((data.menu.days[d] || {})[s.key] || []).map((x, i) => <div key={s.key + i}><div className="text-[9px] uppercase text-slate-400">{s.label}</div><Dish d={x} avoid={[...(data.badges?.allergies || []), ...(data.badges?.intolerances || [])]} /></div>))}</div>))}</div>}</Panel>
        <div className="grid gap-5 lg:grid-cols-2">
          <Panel title="Daily log" testid="pm-log">{data.logs.length === 0 ? <Empty text="No meals logged yet" /> : data.logs.slice(0, 20).map((x) => <div key={x.id} className="flex justify-between border-b border-indigo-50 py-1 text-xs"><span>{fmtDate(x.date)} · {x.slot}{x.note && <span className="text-slate-500"> — {x.note}</span>}</span><span className={`rounded px-1.5 text-[10px] ${ST[x.status]}`}>{x.status}</span></div>)}</Panel>
          <div className="space-y-5">
            <Panel title="Dietary profile" testid="pm-diet" action={<Button size="sm" variant="outline" data-testid="pm-diet-edit" onClick={() => { const pref = window.prompt(`Preference: ${data.prefs.join(" / ")}`, data.dietary.preference || ""); if (pref === null) return; const al = window.prompt(`Allergies (comma): ${data.settings.allergens.join(", ")}`, (data.dietary.allergies || []).join(", ")) || ""; const ins = window.prompt("Instructions for the school", data.dietary.instructions || "") || "";
              run(() => api.put(`/meals/dietary/${kid.id}`, { ...data.dietary, preference: pref, allergies: al.split(",").map((x) => x.trim()).filter(Boolean), instructions: ins }), "Dietary profile updated"); }}>Update</Button>}>
              <div className="text-xs">Preference: <b>{data.dietary.preference || "—"}</b> <Badges b={data.badges} /><div className="mt-1 text-slate-500">{data.dietary.instructions || "No instructions"}</div></div></Panel>
            {data.settings.parent_optout && <Panel title="Skip meals on specific days" testid="pm-optout">
              {data.optouts.filter((o) => o.slot !== "cancelled").map((o) => <div key={o.id} className="flex justify-between text-xs">{fmtDate(o.date)} · {o.slot} · {o.reason}<button className="text-rose-600" onClick={() => run(() => api.delete(`/meals/child/${kid.id}/optout/${o.id}`), "Cancelled")}>cancel</button></div>)}
              <Button size="sm" variant="outline" className="mt-2" data-testid="pm-optout-btn" onClick={() => { const d = window.prompt("Date (YYYY-MM-DD)"); if (d) run(() => api.post(`/meals/child/${kid.id}/optout`, { date: d, slot: "all", reason: window.prompt("Reason") || "" }), "Opted out"); }}>Opt out of a day</Button></Panel>}
            <Panel title="Note to class teacher"><div className="flex gap-2"><Input value={note} onChange={(e) => setNote(e.target.value)} data-testid="pm-note" /><Button size="sm" disabled={!note} onClick={() => { run(() => api.post(`/meals/child/${kid.id}/note`, { text: note }), "Sent"); setNote(""); }} data-testid="pm-note-btn">Send</Button></div>
              {data.notes.map((n) => <div key={n.id} className="mt-1 text-xs text-slate-500">{fmtDate(n.created_at)} · {n.by}: {n.text}</div>)}</Panel>
          </div>
        </div>
      </>}
    </div>
  );
}
