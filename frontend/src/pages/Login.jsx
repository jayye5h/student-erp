import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Loader2, ShieldCheck, Building2, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errMsg } from "@/lib/api";
import { useAuth, homePath } from "@/context/AuthContext";
import { Logo } from "@/components/Brand";

const PRESETS = {
  staff: { email: "admin@greenfield.demo", password: "Demo@1234" },
  parent: { email: "parent@greenfield.demo", password: "Demo@1234" },
  student: { email: "student@greenfield.demo", password: "Demo@1234" },
};

export default function Login() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("staff");
  const [email, setEmail] = useState(PRESETS.staff.email);
  const [password, setPassword] = useState(PRESETS.staff.password);
  const pick = (m) => {
    setMode(m);
    setEmail(PRESETS[m].email);
    setPassword(PRESETS[m].password);
    setError("");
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
      <div className="relative hidden overflow-hidden bg-[#1e1b4b] p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-indigo-500/30 blur-3xl" />
        <div className="absolute -bottom-32 left-10 h-80 w-80 rounded-full bg-violet-500/20 blur-3xl" />
        <Link to="/" className="relative z-10 flex items-center gap-2 text-sm text-indigo-200 hover:text-white" data-testid="login-back-link">
          <ArrowLeft className="h-4 w-4" /> Back to BiglypEnroll
        </Link>
        <div className="relative z-10 max-w-md">
          <div className="mb-6 inline-flex rounded-2xl bg-white p-3"><Logo className="h-12" /></div>
          <h2 className="text-4xl font-extrabold leading-tight">One login. <span className="italic text-indigo-300">Every</span> role.</h2>
          <p className="mt-4 text-indigo-200">
            Admins, principals, teachers, parents and students all sign in here — BiglypEnroll takes each person straight to their own dashboard.
          </p>
        </div>
        <div className="relative z-10 flex items-center gap-2 text-xs text-indigo-300">
          <ShieldCheck className="h-4 w-4" /> Accounts are created by your institution. Data stays isolated per institution.
        </div>
      </div>

      <div className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm fade-up">
          <div className="mb-8 lg:hidden"><Logo className="h-10" /></div>
          <h1 className="text-3xl font-extrabold text-[#1e1b4b]">Sign in</h1>
          <p className="mt-1 text-sm text-slate-500">Choose how you're signing in.</p>

          <div className="mt-6 grid grid-cols-2 gap-1 rounded-xl bg-indigo-50 p-1" role="tablist">
            {[["staff", "School admin / staff", Building2], ["family", "Parent / Student", Users]].map(([k, l, Icon]) => {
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
            <Input data-testid="login-email-input" type="email" required placeholder="you@school.edu" value={email} onChange={(e) => setEmail(e.target.value)} className="h-11 rounded-xl" />
            <Input data-testid="login-password-input" type="password" required placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} className="h-11 rounded-xl" />
            {error && <div data-testid="login-error" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
            <Button data-testid="login-submit-btn" disabled={busy} className="h-11 rounded-xl bg-indigo-600 font-semibold hover:bg-indigo-700">
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Sign in
            </Button>
          </form>
          <p className="mt-6 text-xs text-slate-400">Forgot your password? Ask your institution admin to reset it.</p>
        </div>
      </div>
    </div>
  );
}
