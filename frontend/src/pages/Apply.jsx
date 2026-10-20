import { useState, useEffect } from "react";
import { useParams } from "react-router-dom";
import { CheckCircle2, Loader2 } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Loader, Field } from "@/components/common";
import { Wordmark } from "@/components/Brand";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { CustomFieldInputs, missingRequired } from "@/components/AdmissionForm";

const EMPTY = { student_name: "", dob: "", grade_id: "", parent_name: "", parent_mobile: "", parent_email: "" };

function Done({ res }) {
  return (
    <div className="surface p-8 text-center" data-testid="apply-success">
      <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-500" />
      <h2 className="mt-3 text-xl font-bold text-[#1e1b4b]">Application received</h2>
      <p className="mt-1 text-sm text-slate-600">{res.institution} will contact you shortly.</p>
      <p className="mt-3 font-mono-ui text-sm text-indigo-700" data-testid="apply-ref">Reference: {res.ref}</p>
    </div>
  );
}

export default function Apply() {
  const { code } = useParams();
  const [form, setForm] = useState(null);
  const [err, setErr] = useState("");
  const [f, setF] = useState(EMPTY);
  const [custom, setCustom] = useState({});
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState(null);
  useEffect(() => {
    api.get(`/public/admission-form/${code}`).then((r) => setForm(r.data)).catch((e) => setErr(errMsg(e)));
  }, [code]);
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? e.target.value : e });
  const submit = async () => {
    setBusy(true);
    setErr("");
    try {
      const { data } = await api.post(`/public/apply/${code}`, { ...f, custom });
      setRes(data);
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  const ready = f.student_name && f.dob && f.grade_id && f.parent_name && f.parent_mobile && !missingRequired(form?.fields, custom);
  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8">
      <div className="mx-auto max-w-2xl">
        <div className="mb-5 flex items-center justify-between"><Wordmark /><span className="text-xs text-slate-500">Online admission</span></div>
        {!form && !err ? <Loader /> : !form ? <div className="surface p-6 text-sm text-rose-600" data-testid="apply-error">{err}</div> : res ? <Done res={res} /> : (
          <div className="surface p-6" data-testid="apply-form">
            <h1 className="text-2xl font-extrabold text-[#1e1b4b]" data-testid="apply-institution">{form.institution.name}</h1>
            <p className="mb-5 text-sm text-slate-500">{form.institution.city} · Admission application</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Student name *"><Input data-testid="apply-student-name-input" value={f.student_name} onChange={set("student_name")} /></Field>
              <Field label="Date of birth *"><Input data-testid="apply-dob-input" type="date" value={f.dob} onChange={set("dob")} /></Field>
              <Field label="Class applied for *">
                <Select value={f.grade_id} onValueChange={set("grade_id")}><SelectTrigger data-testid="apply-grade-select"><SelectValue placeholder="Select" /></SelectTrigger>
                  <SelectContent>{form.grades.map((g) => <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>)}</SelectContent></Select>
              </Field>
              <Field label="Parent / guardian name *"><Input data-testid="apply-parent-name-input" value={f.parent_name} onChange={set("parent_name")} /></Field>
              <Field label="Parent mobile *"><Input data-testid="apply-parent-mobile-input" value={f.parent_mobile} onChange={set("parent_mobile")} placeholder="+91" /></Field>
              <Field label="Parent email"><Input data-testid="apply-parent-email-input" type="email" value={f.parent_email} onChange={set("parent_email")} /></Field>
              <CustomFieldInputs fields={form.fields} value={custom} onChange={setCustom} />
            </div>
            {err && <p className="mt-3 text-sm text-rose-600" data-testid="apply-submit-error">{err}</p>}
            <Button data-testid="apply-submit-btn" onClick={submit} disabled={!ready || busy} className="mt-4 w-full bg-indigo-600">{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Submit application</Button>
          </div>
        )}
      </div>
    </div>
  );
}
