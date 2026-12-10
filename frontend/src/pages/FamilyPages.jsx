import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { ChevronLeft, ChevronRight, Cake, Mail, UserPlus, Link2, ShieldCheck, Phone, MessageSquare, CheckCircle2, XCircle, Clock3, Wallet, Search, Loader2 } from "lucide-react";
import { useApi, api, errMsg, assetUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Panel, Loader, Empty, Field } from "@/components/common";
import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const sel = "h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm";
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const Avatar = ({ name, photo, size = "h-12 w-12" }) => photo
  ? <img src={assetUrl(photo)} alt={name} className={`${size} shrink-0 rounded-full object-cover`} />
  : <div className={`${size} grid shrink-0 place-items-center rounded-full bg-indigo-100 font-display font-bold text-indigo-700`}>{name.split(" ").map((x) => x[0]).slice(0, 2).join("")}</div>;
const Err = ({ testid }) => <Empty text="Something went wrong loading this page. Please try again." testid={testid} />;

export function Birthdays() {
  const cf = useChildFilter();
  const [m, setM] = useState(new Date().getMonth() + 1);
  const [sec, setSec] = useState("");
  const qs = new URLSearchParams(Object.entries({ month: m, student_id: cf.isParent ? cf.childId : "", section_id: sec }).filter(([, v]) => v)).toString();
  const { data, error } = useApi(cf.ready ? `/birthdays/month?${qs}` : null);
  const today = new Date();
  return (
    <div data-testid="birthdays-page">
      <PageHeader eyebrow="Classmates" title="Birthdays" subtitle="Birthdays of classmates in the same class and section. Only the day and month are shown." />
      <ChildFilter f={cf} />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button size="icon" variant="outline" className="h-9 w-9" onClick={() => setM(m === 1 ? 12 : m - 1)} data-testid="bday-prev"><ChevronLeft className="h-4 w-4" /></Button>
        <div className="min-w-[9rem] text-center font-display text-lg font-semibold text-[#1e1b4b]" data-testid="bday-month">{MONTHS[m - 1]}</div>
        <Button size="icon" variant="outline" className="h-9 w-9" onClick={() => setM(m === 12 ? 1 : m + 1)} data-testid="bday-next"><ChevronRight className="h-4 w-4" /></Button>
        {data && !cf.isParent && data.sections.length > 1 && <select className={sel} value={sec || data.section_id || ""} onChange={(e) => setSec(e.target.value)} data-testid="bday-section">{data.sections.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>}
        {data?.sections?.length === 1 && <span className="text-sm text-slate-500">{data.sections[0].name}</span>}
      </div>
      <div className="mb-4 flex flex-wrap gap-1">{MONTHS.map((x, i) => <button key={x} type="button" onClick={() => setM(i + 1)} className={`rounded-full px-2.5 py-1 text-xs ${m === i + 1 ? "bg-indigo-600 text-white" : "bg-white text-slate-500 hover:text-indigo-700"}`} data-testid={`bday-m-${i + 1}`}>{x.slice(0, 3)}</button>)}</div>
      {error ? <Err testid="bday-error" /> : !data ? <Loader /> : !data.birthdays.length ? <Empty text={`No birthdays in ${MONTHS[m - 1]}`} testid="bday-empty" /> : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" data-testid="bday-list">
          {data.birthdays.map((b) => {
            const isToday = m === today.getMonth() + 1 && b.day === today.getDate();
            return (
              <div key={b.id} className={`surface flex items-center gap-3 p-4 ${isToday ? "ring-2 ring-pink-400" : ""} ${b.is_mine ? "bg-indigo-50/60" : ""}`} data-testid={`bday-${b.id}`}>
                <Avatar name={b.name} photo={b.photo} />
                <div className="min-w-0"><div className="truncate font-semibold text-[#1e1b4b]">{b.name}{b.is_mine && <span className="ml-1 text-xs text-indigo-600">(your child)</span>}</div>
                  <div className="flex items-center gap-1 text-sm text-slate-500"><Cake className="h-3.5 w-3.5 text-pink-500" />{b.label}{isToday && <b className="ml-1 text-pink-600">Today!</b>}</div></div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function TeacherCard({ t, badge }) {
  return (
    <div className="surface flex items-center gap-4 p-4" data-testid={`teacher-${t.id}`}>
      <Avatar name={t.name} photo={t.photo} size="h-14 w-14" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2"><span className="font-semibold text-[#1e1b4b]">{t.name}</span>{badge && <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">{badge}</span>}</div>
        {t.subjects.length > 0 && <div className="text-sm text-slate-600">{t.subjects.join(", ")}</div>}
        <div className="text-xs text-slate-400">{t.designation} · {t.class}</div>
      </div>
      {t.email && <a href={`mailto:${t.email}`} className="text-indigo-600" title={t.email} data-testid={`teacher-mail-${t.id}`}><Mail className="h-4 w-4" /></a>}
    </div>
  );
}

export function MyTeachers() {
  const cf = useChildFilter();
  const { data, error } = useApi(cf.childId ? `/my-teachers/${cf.childId}` : null);
  return (
    <div data-testid="my-teachers-page">
      <PageHeader eyebrow="Class & subjects" title="My teachers" subtitle="The class teacher and subject teachers for this class and section." />
      <ChildFilter f={cf} />
      {cf.ready && !cf.childId ? <Empty text="No student is linked to this account yet" /> : error ? <Err testid="teachers-error" /> : !data ? <Loader /> : (
        <div className="grid gap-5">
          <Panel title={`Class teacher · ${data.student.class}`} testid="class-teacher">{data.class_teacher ? <TeacherCard t={data.class_teacher} badge="Class teacher" /> : <Empty text="The class teacher hasn't been assigned yet" />}</Panel>
          <Panel title="Subject teachers" testid="subject-teachers">{data.subject_teachers.length ? <div className="grid gap-3 md:grid-cols-2">{data.subject_teachers.map((t) => <TeacherCard key={t.id} t={t} />)}</div> : <Empty text="Subject teachers haven't been allocated yet" />}</Panel>
        </div>
      )}
    </div>
  );
}

const Row = ({ k, v, testid }) => <div className="grid grid-cols-[9rem_1fr] gap-2 border-b border-slate-50 py-2 text-sm last:border-0"><span className="text-slate-500">{k}</span><span className="font-medium text-[#1e1b4b]" data-testid={testid}>{v || "—"}</span></div>;

function AddProfile({ onDone }) {
  const [f, setF] = useState({ admission_no: "", dob: "" });
  const [busy, setBusy] = useState(false);
  const go = async (e) => {
    e.preventDefault(); setBusy(true);
    try { const { data } = await api.post("/family/link-child", f); toast.success(`${data.student.name} added to your account`); setF({ admission_no: "", dob: "" }); onDone(); }
    catch (err) { toast.error(errMsg(err)); } finally { setBusy(false); }
  };
  return (
    <form onSubmit={go} className="grid gap-2" data-testid="add-profile-form">
      <p className="text-sm text-slate-500">Link another child studying here. Enter their admission number and date of birth exactly as on school records.</p>
      <div className="grid gap-2 sm:grid-cols-2"><Field label="Admission number"><Input required value={f.admission_no} onChange={(e) => setF({ ...f, admission_no: e.target.value })} placeholder="GISPUN/2025/0012" data-testid="add-profile-adm" /></Field>
        <Field label="Date of birth"><Input type="date" required value={f.dob} onChange={(e) => setF({ ...f, dob: e.target.value })} data-testid="add-profile-dob" /></Field></div>
      <Button disabled={busy} className="w-fit bg-indigo-600" data-testid="add-profile-submit">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <UserPlus className="mr-2 h-4 w-4" />}Add profile</Button>
    </form>
  );
}

function MergeAccount({ onDone }) {
  const [f, setF] = useState({ email: "", password: "" });
  const [busy, setBusy] = useState(false);
  const go = async (e) => {
    e.preventDefault();
    if (!window.confirm("The student login will stop working and everything moves into this parent account. Continue?")) return;
    setBusy(true);
    try { const { data } = await api.post("/family/merge-account", f); toast.success(`Merged: ${data.merged.join(", ")}`); setF({ email: "", password: "" }); onDone(); }
    catch (err) { toast.error(errMsg(err)); } finally { setBusy(false); }
  };
  return (
    <form onSubmit={go} className="grid gap-2" data-testid="merge-form">
      <p className="text-sm text-slate-500">There is one account type: the parent login. If your child has a separate student login, enter it here to merge it into this account. The student login is then switched off.</p>
      <div className="grid gap-2 sm:grid-cols-2"><Field label="Student login email"><Input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} data-testid="merge-email" /></Field>
        <Field label="Its password"><Input type="password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} data-testid="merge-password" /></Field></div>
      <Button disabled={busy} variant="outline" className="w-fit" data-testid="merge-submit">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Link2 className="mr-2 h-4 w-4" />}Merge account</Button>
    </form>
  );
}

export function StudentProfile() {
  const cf = useChildFilter();
  const { has } = useAuth();
  const { data, error, mutate } = useApi(cf.childId ? `/student-profile/${cf.childId}` : null);
  const refresh = () => { mutate(); setTimeout(() => window.location.reload(), 1500); };
  return (
    <div data-testid="student-profile-page">
      <PageHeader eyebrow="Profile" title="Student profile" subtitle="Student and parent details from school records. To correct anything, raise a request under Documents & Forms." />
      <ChildFilter f={cf} />
      {cf.ready && !cf.childId ? null : error ? <Err testid="profile-error" /> : !data ? <Loader /> : (
        <div className="grid gap-5 lg:grid-cols-2">
          <Panel title="Student information" testid="profile-student">
            <div className="mb-3 flex items-center gap-4"><Avatar name={data.name} photo={data.photo} size="h-20 w-20" /><div><div className="font-display text-xl font-semibold text-[#1e1b4b]" data-testid="profile-name">{data.name}</div><div className="text-sm text-slate-500">{data.academic_year} · {data.status}</div></div></div>
            <Row k="Admission no." v={data.admission_no} testid="profile-adm" /><Row k="Class" v={data.class} /><Row k="Section" v={data.section} /><Row k="Roll no." v={data.roll_no} />
            <Row k="Date of birth" v={data.dob && new Date(`${data.dob}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" })} testid="profile-dob" />
            <Row k="Blood group" v={data.blood_group} testid="profile-blood" /><Row k="Address" v={[data.address, data.pincode && !data.address?.includes(data.pincode) ? data.pincode : ""].filter(Boolean).join(", ")} />
          </Panel>
          <Panel title="Parent / guardian information" testid="profile-parents">
            <Row k="Father's name" v={data.father_name} testid="profile-father" /><Row k="Father's mobile" v={data.father_mobile && <a className="text-indigo-700" href={`tel:${data.father_mobile}`}><Phone className="mr-1 inline h-3 w-3" />{data.father_mobile}</a>} />
            <Row k="Mother's name" v={data.mother_name} testid="profile-mother" /><Row k="Mother's mobile" v={data.mother_mobile && <a className="text-indigo-700" href={`tel:${data.mother_mobile}`}><Phone className="mr-1 inline h-3 w-3" />{data.mother_mobile}</a>} />
            <Row k="Email" v={data.parent_email} />
          </Panel>
          <Panel title="Account management" className="lg:col-span-2" testid="profile-account">
            <div className="grid gap-6 lg:grid-cols-3">
              <div><h3 className="mb-2 flex items-center gap-2 font-semibold text-[#1e1b4b]"><UserPlus className="h-4 w-4 text-indigo-600" />Add a profile</h3>{has("parent") ? <AddProfile onDone={refresh} /> : <p className="text-sm text-slate-500">Available on the parent login.</p>}</div>
              <div><h3 className="mb-2 flex items-center gap-2 font-semibold text-[#1e1b4b]"><Link2 className="h-4 w-4 text-indigo-600" />Merge account</h3>{has("parent") ? <MergeAccount onDone={refresh} /> : <p className="text-sm text-slate-500">Ask your parent to merge this login into the parent account.</p>}</div>
              <div><h3 className="mb-2 flex items-center gap-2 font-semibold text-[#1e1b4b]"><ShieldCheck className="h-4 w-4 text-indigo-600" />Security</h3><p className="mb-3 text-sm text-slate-500">Change your password and keep your account safe.</p>
                <Link to="/app/account" data-testid="profile-security-link"><Button variant="outline">Change password</Button></Link></div>
            </div>
          </Panel>
        </div>
      )}
    </div>
  );
}

const DELIV = {
  delivered: ["Delivered", "bg-emerald-50 text-emerald-700", CheckCircle2], failed: ["Failed", "bg-rose-50 text-rose-700", XCircle],
  pending: ["Sending", "bg-amber-50 text-amber-700", Clock3], not_sent: ["Not sent", "bg-slate-100 text-slate-600", Clock3],
};

export function SmsHistory() {
  const cf = useChildFilter();
  const [f, setF] = useState({ category: "", date_from: "", date_to: "", q: "" });
  const qs = new URLSearchParams(Object.entries({ ...f, student_id: cf.isParent ? cf.childId : "" }).filter(([, v]) => v)).toString();
  const { data, error } = useApi(cf.ready ? `/sms-history?${qs}` : null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <div data-testid="sms-history-page">
      <PageHeader eyebrow="Communication" title="SMS history" subtitle="Every SMS the school sent about this student: fees, activities, announcements and events." />
      <ChildFilter f={cf} />
      {data && !data.sms_ready && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-800" data-testid="sms-pending-integration">SMS gateway not connected yet. New messages are recorded here as "Not sent" until the school connects its SMS provider.</div>}
      <div className="mb-4 flex flex-wrap items-center gap-2" data-testid="sms-filters">
        <div className="relative"><Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" /><Input value={f.q} onChange={set("q")} placeholder="Search messages" className="h-9 w-56 pl-8" data-testid="sms-search" /></div>
        <select className={sel} value={f.category} onChange={set("category")} data-testid="sms-category"><option value="">All categories</option>{(data?.categories || []).map((c) => <option key={c}>{c}</option>)}</select>
        <Input type="date" value={f.date_from} onChange={set("date_from")} className="h-9 w-40" data-testid="sms-from" /><span className="text-slate-400">to</span><Input type="date" value={f.date_to} onChange={set("date_to")} className="h-9 w-40" data-testid="sms-to" />
        {Object.values(f).some(Boolean) && <Button size="sm" variant="ghost" onClick={() => setF({ category: "", date_from: "", date_to: "", q: "" })} data-testid="sms-clear">Clear</Button>}
      </div>
      {error ? <Err testid="sms-error" /> : !data ? <Loader /> : !data.messages.length ? <Empty text="No SMS messages match these filters" testid="sms-empty" /> : (
        <div className="grid gap-2" data-testid="sms-list">
          {data.messages.map((x) => { const [l, c, I] = DELIV[x.delivery]; return (
            <div key={x.id} className="surface flex gap-3 p-4" data-testid={`sms-${x.id}`}>
              <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-indigo-50 text-indigo-600"><MessageSquare className="h-4 w-4" /></div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-xs"><span className="rounded-full bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-700">{x.category}</span>
                  <span className="text-slate-400">{new Date(x.created_at).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" })}</span><span className="text-slate-400">to {x.to}</span></div>
                <p className="mt-1 text-sm text-slate-700">{x.message}</p>
              </div>
              <span className={`flex h-fit shrink-0 items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold ${c}`} title={x.status} data-testid={`sms-status-${x.id}`}><I className="h-3.5 w-3.5" />{l}</span>
            </div>); })}
        </div>
      )}
    </div>
  );
}

export function FeeManagement() {
  return (
    <div data-testid="fee-management-page">
      <PageHeader eyebrow="Fees" title="Biglyp Fee Management" />
      <div className="surface flex flex-col items-center gap-3 p-10 text-center">
        <div className="grid h-14 w-14 place-items-center rounded-2xl bg-indigo-50 text-indigo-600"><Wallet className="h-7 w-7" /></div>
        <h2 className="font-display text-xl font-semibold text-[#1e1b4b]">Coming soon</h2>
        <p className="max-w-md text-sm text-slate-500" data-testid="fee-coming-soon">Fee dues, online payments and receipts will appear here once Biglyp Fee Management is switched on for your school.</p>
      </div>
    </div>
  );
}
