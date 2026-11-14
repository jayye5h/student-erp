import { useParams, useNavigate } from "react-router-dom";
import { ArrowLeft, Printer, UserRound } from "lucide-react";
import { useApi, assetUrl } from "@/lib/api";
import { Loader, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";

export default function AdmitCard() {
  const { eid, sid } = useParams();
  const navigate = useNavigate();
  const { data, error } = useApi(`/exams/${eid}/admit-card/${sid}`);
  if (error) return <div data-testid="admit-not-found" className="text-slate-500">Admit card not available.</div>;
  if (!data) return <Loader />;
  const { exam, entries, student, institution } = data;
  return (
    <div>
      <div className="no-print mb-4 flex items-center justify-between">
        <button onClick={() => navigate(-1)} className="inline-flex items-center gap-1 text-sm text-indigo-600" data-testid="admit-back-btn"><ArrowLeft className="h-4 w-4" /> Back</button>
        <Button data-testid="admit-print-btn" variant="outline" onClick={() => window.print()}><Printer className="mr-2 h-4 w-4" /> Print admit card</Button>
      </div>
      <div className="print-area mx-auto max-w-3xl border-2 border-[#1e1b4b] bg-white p-6 text-slate-900 shadow-xl sm:p-8" data-testid="admit-card-sheet">
        <div className="flex items-center gap-4 border-b-2 border-[#1e1b4b] pb-4">
          {institution?.logo ? <img src={assetUrl(institution.logo)} alt="" className="h-16 w-16 rounded bg-white object-contain" data-testid="admit-logo" /> : null}
          <div className="flex-1 text-center">
            <div className="font-display text-2xl font-extrabold uppercase tracking-wide text-[#1e1b4b]">{institution?.name}</div>
            <div className="text-xs">{[institution?.address, institution?.city && !(institution?.address || "").includes(institution.city) ? institution.city : null].filter(Boolean).join(", ")}{institution?.board && institution.board !== "None" ? ` · ${institution.board}` : ""}</div>
            {institution?.motto && <div className="text-xs italic">“{institution.motto}”</div>}
          </div>
        </div>
        <div className="mt-3 text-center"><span className="inline-block bg-[#1e1b4b] px-4 py-1 text-sm font-bold uppercase tracking-widest text-white">Admit Card · {exam.name}</span></div>
        <div className="mt-4 flex items-start justify-between gap-4">
          <div className="grid flex-1 grid-cols-2 gap-x-6 gap-y-1 text-sm">
            {[["Student", student.name], ["Admission no.", student.admission_no || "—"], ["Class", `${student.grade}${student.section ? "-" + student.section : ""}`], ["Roll no.", student.roll_no || "—"], ["Date of birth", student.dob || "—"], ["Parent", student.parent_name || "—"]].map(([l, v]) => <div key={l}><span className="text-slate-500">{l}: </span><b>{v}</b></div>)}
          </div>
          <div className="grid h-24 w-20 shrink-0 place-items-center overflow-hidden rounded border border-slate-400 bg-slate-50">
            {student.photo ? <img src={assetUrl(student.photo)} alt="" className="h-full w-full object-cover" data-testid="admit-photo" /> : <UserRound className="h-8 w-8 text-slate-300" />}
          </div>
        </div>
        <div className="mt-5 overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead><tr className="bg-indigo-50"><th className="border border-slate-400 p-2 text-left">Subject</th><th className="border border-slate-400 p-2">Date</th><th className="border border-slate-400 p-2">Time</th><th className="border border-slate-400 p-2">Duration</th><th className="border border-slate-400 p-2">Room</th></tr></thead>
            <tbody>
              {entries.map((e, i) => (
                <tr key={i}><td className="border border-slate-400 p-2 font-medium">{e.subject}</td><td className="border border-slate-400 p-2 text-center">{e.date ? fmtDate(e.date) : "—"}</td><td className="border border-slate-400 p-2 text-center">{e.time || "—"}</td><td className="border border-slate-400 p-2 text-center">{e.duration_min ? `${e.duration_min} min` : "—"}</td><td className="border border-slate-400 p-2 text-center">{e.room || "—"}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-3 text-[10px] text-slate-500">Candidates must carry this admit card to every paper. Report at least 15 minutes before the scheduled time.</div>
        <div className="mt-12 flex justify-between gap-8 text-xs">
          <div className="flex-1 border-t border-slate-500 pt-1 text-center">Candidate's signature</div>
          <div className="flex-1 border-t border-slate-500 pt-1 text-center">Principal / Exam Controller</div>
        </div>
      </div>
    </div>
  );
}
