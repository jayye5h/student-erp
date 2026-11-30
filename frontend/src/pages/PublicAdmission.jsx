import { useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { CheckCircle2, Upload } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { Loader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

function Shell({ inst, children, title }) {
  return (
    <div className="min-h-screen bg-gradient-to-b from-indigo-50 to-white px-4 py-10">
      <div className="mx-auto max-w-2xl">
        <div className="mb-6 text-center"><div className="font-display text-2xl font-extrabold text-[#1e1b4b]">{inst?.name}</div>{inst?.motto && <div className="text-xs italic text-slate-500">“{inst.motto}”</div>}<div className="mt-2 text-sm font-semibold text-indigo-700">{title}</div></div>
        <div className="rounded-2xl border border-indigo-100 bg-white p-6 shadow-sm">{children}</div>
        <div className="mt-4 text-center text-[11px] text-slate-400">Powered by Biglyp ERP</div>
      </div>
    </div>
  );
}
const Done = ({ text }) => <div className="py-8 text-center" data-testid="public-done"><CheckCircle2 className="mx-auto h-12 w-12 text-emerald-500" /><div className="mt-3 text-lg font-bold">{text}</div></div>;
const L = ({ label, req, children }) => <label className="block text-sm"><span className="mb-1 block font-medium">{label}{req && <span className="text-rose-500"> *</span>}</span>{children}</label>;

export function PublicApply() {
  const { slug } = useParams();
  const { data, error } = useApi(`/public/crm/forms/${slug}`);
  const [v, setV] = useState({ custom: {} });
  const [done, setDone] = useState(null);
  if (error) return <Shell title="Admissions"><div className="text-center text-sm text-slate-500">This form is not accepting responses.</div></Shell>;
  if (!data) return <Loader full />;
  const setC = (k, val) => setV({ ...v, custom: { ...v.custom, [k]: val } });
  const submit = async (e) => { e.preventDefault(); try { const { data: r } = await api.post(`/public/crm/forms/${slug}/submit`, v); setDone(r.app_no); } catch (er) { toast.error(errMsg(er)); } };
  if (done) return <Shell inst={data.institution} title={data.form.label}><Done text={`Thank you! Your enquiry number is ${done}. We'll be in touch shortly.`} /></Shell>;
  return (
    <Shell inst={data.institution} title={data.form.label || data.form.name}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" data-testid="apply-form">
        {[["student_name", "Student name"], ["dob", "Date of birth", "date"], ["parent_name", "Parent name"], ["phone", "Phone", "tel"], ["email", "Email", "email"]].map(([k, l, t]) => (
          <L key={k} label={l} req><Input required type={t || "text"} value={v[k] || ""} onChange={(e) => setV({ ...v, [k]: e.target.value })} data-testid={`apply-${k}`} /></L>))}
        <L label="Grade applying for" req><select required className="h-9 w-full rounded-lg border border-slate-200 px-2 text-sm" value={v.grade_id || ""} onChange={(e) => setV({ ...v, grade_id: e.target.value })} data-testid="apply-grade"><option value="">Choose</option>{data.grades.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}</select></L>
        {data.form.fields.map((f) => (
          <L key={f.key} label={f.label} req={f.required}>
            {f.type === "dropdown" ? <select className="h-9 w-full rounded-lg border border-slate-200 px-2 text-sm" value={v.custom[f.key] || ""} onChange={(e) => setC(f.key, e.target.value)} data-testid={`apply-c-${f.key}`}><option value="">Choose</option>{f.options.map((o) => <option key={o}>{o}</option>)}</select>
              : f.type === "multi-select" ? <div className="flex flex-wrap gap-1">{f.options.map((o) => { const cur = v.custom[f.key] || []; return <button type="button" key={o} onClick={() => setC(f.key, cur.includes(o) ? cur.filter((x) => x !== o) : [...cur, o])} className={`rounded-full border px-2 py-0.5 text-xs ${cur.includes(o) ? "border-indigo-600 bg-indigo-600 text-white" : ""}`}>{o}</button>; })}</div>
                : f.type === "checkbox" ? <input type="checkbox" checked={!!v.custom[f.key]} onChange={(e) => setC(f.key, e.target.checked)} />
                  : f.type === "textarea" ? <Textarea value={v.custom[f.key] || ""} onChange={(e) => setC(f.key, e.target.value)} />
                    : f.type === "file" ? <div className="text-xs text-slate-500">You can upload this after submitting — we'll send you a secure upload link.</div>
                      : <Input type={f.type === "number" ? "number" : f.type === "date" ? "date" : "text"} value={v.custom[f.key] || ""} onChange={(e) => setC(f.key, e.target.value)} data-testid={`apply-c-${f.key}`} />}
          </L>))}
        <input className="hidden" tabIndex={-1} autoComplete="off" value={v.website || ""} onChange={(e) => setV({ ...v, website: e.target.value })} />
        <Button type="submit" className="bg-indigo-600 sm:col-span-2" data-testid="apply-submit">Submit enquiry</Button>
      </form>
    </Shell>
  );
}

export function PublicDocs() {
  const { token } = useParams();
  const { data, error, mutate } = useApi(`/public/crm/docs/${token}`);
  if (error) return <Shell title="Documents"><div className="text-center text-sm text-slate-500">This link is no longer active.</div></Shell>;
  if (!data) return <Loader full />;
  const up = async (name, file) => { const fd = new FormData(); fd.append("file", file); try { await api.post(`/public/crm/docs/${token}/upload?name=${encodeURIComponent(name)}`, fd); toast.success(`${name} uploaded`); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Shell inst={data.institution} title={`Documents for ${data.student} · ${data.app_no}`}>
      <div className="space-y-2" data-testid="docs-list">{data.documents.map((d) => (
        <div key={d.name} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-sm">
          <span>{d.name}{d.mandatory && <span className="text-rose-500"> *</span>}<div className={`text-xs ${d.status === "Rejected" ? "text-rose-600" : d.status === "Verified" ? "text-emerald-600" : "text-slate-500"}`}>{d.status}{d.remarks && ` — ${d.remarks}`}</div></span>
          {d.status !== "Verified" && <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-indigo-200 px-3 py-1.5 text-xs font-semibold text-indigo-700"><Upload className="h-3.5 w-3.5" /> {d.uploaded ? "Replace" : "Upload"}<input type="file" accept="image/*,application/pdf" hidden onChange={(e) => e.target.files[0] && up(d.name, e.target.files[0])} data-testid={`docs-up-${d.name}`} /></label>}
        </div>))}</div>
      <div className="mt-3 text-xs text-slate-400">PDF or image, up to 5 MB each. No login needed — keep this link private.</div>
    </Shell>
  );
}

export function PublicOffer() {
  const { token } = useParams();
  const { data, error, mutate } = useApi(`/public/crm/offer/${token}`);
  const [reason, setReason] = useState("");
  const [declining, setDeclining] = useState(false);
  if (error) return <Shell title="Offer"><div className="text-center text-sm text-slate-500">Offer not found.</div></Shell>;
  if (!data) return <Loader full />;
  const o = data.offer;
  const respond = async (accept) => { try { const { data: r } = await api.post(`/public/crm/offer/${token}/respond`, { accept, reason }); if (accept && r.payment_token) window.location.href = `/admission-pay/${r.payment_token}`; else mutate(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Shell inst={data.institution} title={`Offer of admission · ${o.academic_year}`}>
      <div className="text-sm leading-relaxed" data-testid="offer-letter">
        <p>Dear {data.parent_name},</p>
        <p className="mt-3">We are delighted to offer <b>{data.student.name}</b> admission to <b>{o.grade}</b> at {data.institution?.name} for the academic year <b>{o.academic_year}</b> (application {data.app_no}).</p>
        <table className="mt-4 w-full text-sm"><tbody>{o.fee_heads.map((h) => <tr key={h.name} className="border-b border-slate-100"><td className="py-1">{h.name} <span className="text-xs text-slate-400">{h.type === "one_time" ? "one-time" : "per year"}</span></td><td className="text-right">₹{Number(h.amount).toLocaleString("en-IN")}</td></tr>)}
          <tr className="font-bold"><td className="py-1">Payable on acceptance</td><td className="text-right">₹{Number(o.admission_fee).toLocaleString("en-IN")}</td></tr></tbody></table>
        <p className="mt-3 text-xs text-slate-500">This offer is valid until {o.expires_on}. Annual fees can be paid annually, by semester, quarterly or monthly — you'll choose a plan during onboarding.</p>
      </div>
      <div className="mt-5" data-testid="offer-status">
        {o.status === "Accepted" ? <><Done text={`Accepted on ${(o.accepted_at || "").slice(0, 10)}`} />{data.payment_token && <a href={`/admission-pay/${data.payment_token}`}><Button className="w-full bg-indigo-600">Pay admission fee</Button></a>}</>
          : o.status === "Declined" ? <div className="text-center text-sm text-slate-500">You declined this offer. Thank you for letting us know.</div>
            : ["Expired", "Withdrawn"].includes(o.status) ? <div className="text-center text-sm text-slate-500">This offer has {o.status.toLowerCase()}.</div>
              : declining ? <div className="space-y-2"><Textarea placeholder="Please tell us why you're declining" value={reason} onChange={(e) => setReason(e.target.value)} data-testid="offer-reason" /><Button variant="outline" onClick={() => respond(false)} data-testid="offer-decline-confirm">Confirm decline</Button></div>
                : <div className="flex gap-2"><Button className="flex-1 bg-emerald-600" onClick={() => respond(true)} data-testid="offer-accept">Accept offer</Button><Button variant="outline" onClick={() => setDeclining(true)} data-testid="offer-decline">Decline</Button></div>}
      </div>
    </Shell>
  );
}

const loadRzp = () => new Promise((res) => { if (window.Razorpay) return res(true); const s = document.createElement("script"); s.src = "https://checkout.razorpay.com/v1/checkout.js"; s.onload = () => res(true); s.onerror = () => res(false); document.body.appendChild(s); });

export function PublicPay() {
  const { token } = useParams();
  const { data, error, mutate } = useApi(`/public/crm/pay/${token}`);
  if (error) return <Shell title="Payment"><div className="text-center text-sm text-slate-500">Payment link not found.</div></Shell>;
  if (!data) return <Loader full />;
  const pay = async () => {
    try {
      if (!(await loadRzp())) return toast.error("Couldn't load the payment window");
      const { data: o } = await api.post(`/public/crm/pay/${token}/order`);
      new window.Razorpay({ key: o.key_id, order_id: o.order_id, amount: o.amount, currency: o.currency, name: o.name, description: o.description, prefill: o.prefill, theme: { color: "rgb(var(--ix-600))" },
        handler: async (resp) => { try { await api.post(`/public/crm/pay/${token}/verify`, resp); toast.success("Payment successful"); mutate(); } catch (e) { toast.error(errMsg(e)); } } }).open();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Shell inst={data.institution} title={`Admission fee · ${data.app_no}`}>
      {data.status === "Completed" ? <Done text={`Payment received — welcome! Admission no. ${data.admission_no || "will be shared shortly"}`} /> : (
        <div className="space-y-4 text-sm" data-testid="pay-box">
          <div className="flex justify-between"><span>{data.student} · {data.grade}</span><span className="rounded-full bg-amber-100 px-2 text-xs font-semibold text-amber-800" data-testid="pay-status">{data.status}</span></div>
          <div className="text-3xl font-extrabold text-[#1e1b4b]">₹{data.due.toLocaleString("en-IN")} <span className="text-sm font-normal text-slate-500">due{data.paid ? ` (₹${data.paid.toLocaleString("en-IN")} received)` : ""}</span></div>
          {data.status === "Expired" ? <div className="text-rose-600">This link has expired — please contact the admissions office.</div> : <>
            {data.online ? <Button className="w-full bg-indigo-600" onClick={pay} data-testid="pay-online">Pay online (UPI / card / netbanking)</Button> : <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">Online payment isn't enabled yet — please pay by bank transfer or cheque.</div>}
            <div className="rounded-xl border border-slate-100 p-3 text-xs"><b>Bank transfer (NEFT / IMPS / RTGS)</b><div>{data.bank.account_name} · A/c {data.bank.account_no} · IFSC {data.bank.ifsc} · {data.bank.bank}</div><div className="mt-1 text-slate-500">Use <b>{data.app_no}</b> as the reference and share the UTR with the office. Cheques / DDs payable to “{data.bank.account_name}”.</div></div></>}
        </div>)}
    </Shell>
  );
}
