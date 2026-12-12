import { useState } from "react";
import ReactMarkdownLite from "@/components/MiniMarkdown";
import { Sparkles, Send, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { streamAI } from "@/lib/api";

const SUGGEST = [
  "Which students are below 75% attendance?",
  "Who are the top 3 students in Class 10-B by overall percentage?",
  "Which subject has the lowest average in the Mid-Term?",
  "How many admission leads came from referrals?",
];

export function AIQueryBox() {
  const [q, setQ] = useState("");
  const [answer, setAnswer] = useState("");
  const [asked, setAsked] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ask = async (text) => {
    const question = (text ?? q).trim();
    if (!question || busy) return;
    setBusy(true);
    setAnswer("");
    setError("");
    setAsked(question);
    try {
      await streamAI(question, (t) => setAnswer((a) => a + t));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section data-testid="ai-query-box" className="rounded-2xl border border-violet-200 bg-gradient-to-r from-violet-500/5 via-indigo-500/5 to-emerald-500/5 p-5 ring-2 ring-violet-500/10">
      <div className="mb-3 flex items-center gap-2">
        <div className="grid h-8 w-8 place-items-center rounded-xl bg-violet-600 text-white"><Sparkles className="h-4 w-4" /></div>
        <div>
          <div className="font-display text-base font-bold text-[#1e1b4b]">Ask your institution data</div>
          <div className="text-xs text-slate-500">Answers come from live records (AI currently disabled)</div>
        </div>
      </div>
      <form onSubmit={(e) => { e.preventDefault(); ask(); }} className="flex gap-2">
        <Input data-testid="ai-query-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. Show chronic absentees in Class 10-A" className="h-11 rounded-xl border-violet-200 bg-white" />
        <Button data-testid="ai-query-submit-btn" disabled={busy} className="h-11 rounded-xl bg-violet-600 hover:bg-violet-700">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
        </Button>
      </form>
      <div className="mt-3 flex flex-wrap gap-2">
        {SUGGEST.map((s, i) => (
          <button key={s} data-testid={`ai-suggestion-${i}`} onClick={() => { setQ(s); ask(s); }} className="rounded-full border border-violet-200 bg-white px-3 py-1 text-xs text-violet-700 transition-colors hover:bg-violet-50">{s}</button>
        ))}
      </div>
      {(answer || busy || error) && (
        <div data-testid="ai-query-answer" className="mt-4 rounded-xl border border-violet-100 bg-white p-4 text-sm text-slate-700">
          <div className="mb-2 text-xs font-semibold text-violet-600">› {asked}</div>
          {error ? <div className="text-rose-600">{error}</div> : <ReactMarkdownLite text={answer} />}
          {busy && !answer && <div className="flex items-center gap-2 text-slate-400"><Loader2 className="h-3 w-3 animate-spin" /> Reading your records…</div>}
        </div>
      )}
    </section>
  );
}
