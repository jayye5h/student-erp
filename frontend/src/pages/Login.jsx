import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight, Loader2, ShieldCheck, Building2, Users, School, GraduationCap, Layers } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errMsg } from "@/lib/api";
import { useAuth, homePath } from "@/context/AuthContext";
import { Wordmark } from "@/components/Brand";
import { usePlayful } from "@/lib/theme";
import { ART, SchoolLogo, PERSONA, studentArt } from "@/components/Playful";
import { KINDS, PRESETS as KIND_PRESETS, DEMO_PASSWORD, getKind, setKind as saveKind, kindFromType } from "@/lib/erpKind";

const KIND_TABS = [["school", "School", School], ["college", "College / University", GraduationCap], ["coaching", "Coaching institute", Layers]];

export default function Login() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const [kind, setKindState] = useState(getKind);
  const [mode, setMode] = useState("staff");
  const [email, setEmail] = useState(KIND_PRESETS[getKind()].staff);
  const [password, setPassword] = useState(DEMO_PASSWORD);
  const K = KINDS[kind];
  const playful = usePlayful();
  const pick = (m, k = kind) => {
    setMode(m);
    setEmail(KIND_PRESETS[k][m]);
    setPassword(DEMO_PASSWORD);
    setError("");
  };
  const chooseKind = (k) => {
    setKindState(k);
    saveKind(k);
    pick(mode, k);
  };
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (user) navigate(homePath(user), { replace: true });
  }, [user, navigate]);

  const google = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + "/app";
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/auth/login", { email, password });
      const real = kindFromType(data.tenant?.type);
      if (real) saveKind(real);
      setUser(data);
      toast.success(`Welcome, ${data.name}`);
      navigate(homePath(data), { replace: true });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {playful ? (
        <div className="relative hidden overflow-hidden bg-[#4766c0] p-12 text-white lg:flex lg:flex-col lg:justify-between" data-testid="login-art-pane">
          <img src={ART.sky} alt="" className="absolute inset-0 h-full w-full object-cover" />
          <Link to="/" className="relative z-10 flex items-center gap-2 text-sm text-white/80 hover:text-white" data-testid="login-back-link"><ArrowLeft className="h-4 w-4" /> Back to Biglyp {K.label}</Link>
          <div className="relative z-10"><SchoolLogo label={K.label} className="text-7xl" /><p className="mt-5 max-w-sm text-white/85">One login for admins, teachers, parents and students. Everyone goes straight to their own dashboard.</p></div>
          <img src={PERSONA[studentArt(kind)].src} alt={PERSONA[studentArt(kind)].alt} data-testid={`login-art-${studentArt(kind)}`} className="playful-float relative z-10 -mb-4 max-h-[42vh] w-[80%] max-w-xl self-start object-contain" />
        </div>
      ) : (
      <div className="relative hidden overflow-hidden bg-[#1e1b4b] p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-indigo-500/30 blur-3xl" />
        <div className="absolute -bottom-32 left-10 h-80 w-80 rounded-full bg-violet-500/20 blur-3xl" />
        <Link to="/" className="relative z-10 flex items-center gap-2 text-sm text-indigo-200 hover:text-white" data-testid="login-back-link">
          <ArrowLeft className="h-4 w-4" /> Back to Biglyp {K.label}
        </Link>
        <div className="relative z-10 max-w-md">
          <div className="mb-6 inline-flex rounded-2xl bg-white p-3"><Wordmark size={48} label={K.label} /></div>
          <h2 className="text-4xl font-extrabold leading-tight">One login. <span className="italic text-indigo-300">Every</span> role.</h2>
          <p className="mt-4 text-indigo-200">
            Admins, principals, teachers, parents and students all sign in here — Biglyp {K.label} takes each person straight to their own dashboard.
          </p>
        </div>
        <div className="relative z-10 flex items-center gap-2 text-xs text-indigo-300">
          <ShieldCheck className="h-4 w-4" /> Accounts are created by your institution. Data stays isolated per institution.
        </div>
      </div>
      )}

      <div className={`relative flex items-center justify-center px-6 py-12 ${playful ? "overflow-hidden pb-40" : ""}`}>
        {playful && <img src={ART.doodle} alt="" className="pointer-events-none absolute bottom-0 left-0 w-full opacity-90" />}
        <div className={`relative w-full max-w-sm fade-up ${playful ? "playful-line" : ""}`}>
          <div className="mb-8 lg:hidden"><Wordmark size={40} label={K.label} /></div>
          <h1 className="text-3xl font-extrabold text-[#1e1b4b]" data-testid="login-title">{playful ? `Hi ${mode === "student" ? "Student" : mode === "parent" ? "Parent" : "there"}` : `Sign in to ${K.label}`}</h1>
          <p className="mt-1 text-sm text-slate-500">{playful ? `Sign in to continue to ${K.label}` : "Pick your institution type, then how you're signing in."}</p>

          <div className="mt-5 grid grid-cols-3 gap-1.5" role="radiogroup" data-testid="login-kind">
            {KIND_TABS.map(([k, l, Icon]) => (
              <button key={k} type="button" role="radio" aria-checked={kind === k} data-testid={`login-kind-${k}`} onClick={() => chooseKind(k)}
                className={`flex flex-col items-center gap-1 rounded-xl border px-2 py-2.5 text-[11px] font-semibold leading-tight transition-colors ${kind === k ? "border-indigo-600 bg-indigo-600 text-white shadow-sm" : "border-indigo-100 bg-white text-slate-600 hover:border-indigo-300"}`}>
                <Icon className="h-4 w-4" /> {l}
              </button>
            ))}
          </div>

          <div className="mt-6 grid grid-cols-2 gap-1 rounded-xl bg-indigo-50 p-1" role="tablist">
            {[["staff", K.staffTab, Building2], ["family", "Parent / Student", Users]].map(([k, l, Icon]) => {
              const active = k === "staff" ? mode === "staff" : mode !== "staff";
              return (
                <button key={k} type="button" role="tab" aria-selected={active} data-testid={`login-mode-${k}`} onClick={() => pick(k === "staff" ? "staff" : "parent")}
                  className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${active ? "bg-white text-indigo-700 shadow-sm" : "text-slate-500 hover:text-indigo-700"}`}>
                  <Icon className="h-3.5 w-3.5" /> {l}
                </button>
              );
            })}
          </div>
          {mode !== "staff" && (
            <div className="mt-3 flex gap-2" data-testid="login-family-switch">
              {[["parent", "I'm a parent"], ["student", "I'm a student"]].map(([k, l]) => (
                <button key={k} type="button" data-testid={`login-as-${k}`} onClick={() => pick(k)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium ${mode === k ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-200 text-indigo-700"}`}>{l}</button>
              ))}
            </div>
          )}

          <Button data-testid="login-google-btn" onClick={google} variant="outline" className="mt-5 h-11 w-full rounded-xl border-indigo-200 font-semibold">
            <svg className="mr-2 h-4 w-4" viewBox="0 0 24 24" aria-hidden><path fill="#EA4335" d="M12 10.2v3.9h5.5c-.2 1.3-1.6 3.8-5.5 3.8-3.3 0-6-2.7-6-6.1s2.7-6.1 6-6.1c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.8 3.2 14.6 2.2 12 2.2 6.6 2.2 2.2 6.6 2.2 12s4.4 9.8 9.8 9.8c5.7 0 9.4-4 9.4-9.6 0-.6-.1-1.1-.2-1.6H12z"/></svg>
            Continue with Google
          </Button>

          <div className="my-5 flex items-center gap-3 text-xs text-slate-400">
            <div className="h-px flex-1 bg-indigo-100" /> or with email <div className="h-px flex-1 bg-indigo-100" />
          </div>

          <form onSubmit={submit} className="grid gap-4">
            <Input data-testid="login-email-input" type="email" required placeholder={K.placeholder} value={email} onChange={(e) => setEmail(e.target.value)} className="h-11 rounded-xl" />
            <Input data-testid="login-password-input" type="password" required placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} className="h-11 rounded-xl" />
            {error && <div data-testid="login-error" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
            <Button data-testid="login-submit-btn" disabled={busy} className="h-11 rounded-xl bg-indigo-600 font-semibold hover:bg-indigo-700">
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} {playful ? <span className="flex w-full items-center justify-between tracking-wider">SIGN IN <ArrowRight className="h-4 w-4" /></span> : "Sign in"}
            </Button>
          </form>
          <p className="mt-6 text-xs text-slate-400">Forgot your password? Ask your institution admin to reset it.</p>
        </div>
      </div>
    </div>
  );
}
