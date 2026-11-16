const LEGEND = {
  CBSE: "Grading: A1 91-100 · A2 81-90 · B1 71-80 · B2 61-70 · C1 51-60 · C2 41-50 · D 33-40 · E below 33 (needs improvement)",
  UGC: "Grading (UGC 10-point): O 90+ · A+ 80-89 · A 70-79 · B+ 60-69 · B 50-59 · C 45-49 · P 40-44 · F below 40",
};

/** Printable report card. Used by the single-card page and the year-on-year Report Card section. */
export default function ReportSheet({ c }) {
  const exams = c.subjects[0]?.exams || [];
  const icse = c.format === "ICSE";
  const inst = c.institution || {};
  return (
    <div className="print-area relative border-2 border-[#1e1b4b] bg-white p-6 text-slate-900 shadow-xl sm:p-8" data-testid="report-card-sheet">
      {c.in_progress && (
        <div className="pointer-events-none absolute inset-0 grid place-items-center overflow-hidden">
          <span className="-rotate-12 select-none text-6xl font-extrabold uppercase tracking-widest text-indigo-900/[0.06] sm:text-8xl">Provisional</span>
        </div>
      )}
      <div className="border-b-2 border-[#1e1b4b] pb-4 text-center">
        <div className="font-display text-2xl font-extrabold uppercase tracking-wide text-[#1e1b4b]">{inst.name}</div>
        <div className="text-xs">{[inst.address || inst.city, inst.board && (inst.board === "UGC" ? "UGC recognised" : `Affiliated to ${inst.board}`)].filter(Boolean).join(" · ")}</div>
        {inst.motto && <div className="text-xs italic">“{inst.motto}”</div>}
        <div className="mt-3 inline-block bg-[#1e1b4b] px-4 py-1 text-sm font-bold uppercase tracking-widest text-white">
          {c.in_progress ? "Provisional Progress Report" : icse ? "Progress Report" : "Record of Academic Performance"} · {c.academic_year}
        </div>
        {c.external && <div className="mt-2 text-[11px] font-semibold text-emerald-700" data-testid="rc-external-note">Previous-school record · {c.verification || "Verified at admission"}</div>}
        {c.in_progress && <div className="mt-2 text-[11px] font-semibold text-amber-700" data-testid="rc-progress-note">In progress — based on {c.exams_included?.join(", ")}. Not a final result.</div>}
      </div>
      <div className="mt-4 grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-3">
        {[["Student", c.student_name], ["Admission no.", c.admission_no], ["Class", `${c.grade}${c.section ? `-${c.section}` : ""}`], ["Roll no.", c.roll_no ?? "—"], ["Date of birth", c.dob], ["Parent", c.parent_name]].map(([l, v]) => <div key={l}><span className="text-slate-500">{l}: </span><b>{v}</b></div>)}
      </div>
      <div className="mt-5 overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="bg-indigo-50">
              <th className="border border-slate-400 p-2 text-left">Subject</th>
              {exams.map((e) => <th key={e.exam} className="border border-slate-400 p-2">{e.exam}<div className="text-[10px] font-normal">/{e.max}</div></th>)}
              <th className="border border-slate-400 p-2">%</th>
              <th className="border border-slate-400 p-2">{icse ? "Result" : "Grade"}</th>
            </tr>
          </thead>
          <tbody>
            {c.subjects.map((s) => (
              <tr key={s.subject}>
                <td className="border border-slate-400 p-2 font-medium">{s.subject}</td>
                {s.exams.map((e) => <td key={e.exam} className="border border-slate-400 p-2 text-center">{e.absent ? "AB" : e.marks ?? "—"}</td>)}
                <td className="border border-slate-400 p-2 text-center">{s.percentage ?? "—"}</td>
                <td className={`border border-slate-400 p-2 text-center font-bold ${s.grade === "E" || s.grade === "F" || s.result === "Fail" ? "text-rose-600" : ""}`}>{icse ? s.result : s.grade}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
        {[["Overall", `${c.overall.percentage ?? "—"}%`], [icse ? "Result" : "Grade", icse ? c.overall.result : c.overall.grade], [c.format === "UGC" ? "SGPA" : "CGPA", c.overall.cgpa ?? "—"], ["Class rank", c.rank ? `${c.rank}/${c.class_size}` : "—"], ["Attendance", `${c.attendance?.percentage ?? "—"}%`]].map(([l, v]) => (
          <div key={l} className="border border-slate-400 p-2 text-center"><div className="text-[10px] uppercase text-slate-500">{l}</div><div className="font-display text-lg font-extrabold">{v}</div></div>
        ))}
      </div>
      {c.attendance?.counts && (
        <div className="mt-2 text-[11px] text-slate-500" data-testid="rc-attendance-detail">
          Attendance: {Object.entries(c.attendance.counts).map(([k, v]) => `${k} ${v}`).join(" · ")} of {c.attendance.total} working days
        </div>
      )}
      {!c.in_progress && c.incomplete_subjects?.length > 0 && <div className="no-print mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800" data-testid="rc-incomplete-warning">Marks missing for: {c.incomplete_subjects.join(", ")} — percentages use only the exams entered so far.</div>}
      <div className="mt-4 border border-slate-400 p-3 text-sm"><div className="mb-1 text-[10px] font-bold uppercase text-slate-500">Class teacher's remarks</div>{c.ai_remark || c.teacher_remark || "—"}</div>
      {!icse && LEGEND[c.format === "UGC" ? "UGC" : "CBSE"] && <div className="mt-3 text-[10px] text-slate-500">{LEGEND[c.format === "UGC" ? "UGC" : "CBSE"]}</div>}
      <div className="mt-10 flex justify-between text-xs"><span>Class teacher: {c.class_teacher || "—"}</span><span>Parent</span><span>{inst.type && inst.type !== "School" ? "Dean / Director" : "Principal"}</span></div>
    </div>
  );
}
