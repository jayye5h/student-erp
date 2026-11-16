import { useState } from "react";
import { toast } from "sonner";
import { Monitor, ShieldCheck, LogOut, KeyRound } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { PageHeader, Loader, Panel, Empty, Field, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

function Sessions() {
  const { data, mutate } = useApi("/auth/sessions");
  const revoke = async (sid) => { try { await api.post(`/auth/sessions/${sid}/revoke`); toast.success("Session revoked"); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  const revokeOthers = async () => { try { await api.post("/auth/sessions/revoke-others"); toast.success("Signed out of other devices"); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  if (!data) return <Loader />;
  return (
    <Panel title="Active sessions" testid="sessions-panel"
      action={data.length > 1 && <Button size="sm" variant="outline" data-testid="revoke-others-btn" onClick={revokeOthers}>Sign out other devices</Button>}>
      {data.length === 0 ? <Empty text="No active sessions" /> : (
        <div className="grid gap-2" data-testid="sessions-list">
          {data.map((s) => (
            <div key={s.id} className="flex items-center justify-between rounded-xl border border-indigo-100 px-4 py-3" data-testid={`session-${s.id}`}>
              <div className="flex items-center gap-3">
                <div className="grid h-9 w-9 place-items-center rounded-lg bg-indigo-50 text-indigo-600"><Monitor className="h-4 w-4" /></div>
                <div><div className="text-sm font-semibold text-[#1e1b4b]">{s.device} {s.current && <span className="ml-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700" data-testid={`session-current-${s.id}`}>This device</span>}</div>
                  <div className="text-xs text-slate-500">{s.ip || "—"} · last active {fmtDateTime(s.last_seen)}</div></div>
              </div>
              {!s.current && <Button size="sm" variant="ghost" data-testid={`session-revoke-${s.id}`} onClick={() => revoke(s.id)} className="text-rose-600"><LogOut className="mr-1 h-3.5 w-3.5" /> Revoke</Button>}
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}

function ChangePassword() {
  const [f, setF] = useState({ current: "", new: "", confirm: "" });
  const save = async () => {
    if (f.new !== f.confirm) return toast.error("New passwords do not match");
    try { await api.post("/auth/change-password", { current: f.current, new: f.new }); toast.success("Password changed — other devices signed out"); setF({ current: "", new: "", confirm: "" }); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Panel title="Change password" testid="password-panel">
      <div className="grid max-w-md gap-3">
        <Field label="Current password"><Input type="password" data-testid="pwd-current" value={f.current} onChange={(e) => setF({ ...f, current: e.target.value })} /></Field>
        <Field label="New password"><Input type="password" data-testid="pwd-new" value={f.new} onChange={(e) => setF({ ...f, new: e.target.value })} /></Field>
        <Field label="Confirm new password"><Input type="password" data-testid="pwd-confirm" value={f.confirm} onChange={(e) => setF({ ...f, confirm: e.target.value })} /></Field>
        <p className="text-xs text-slate-400">At least 8 characters with an uppercase letter, a lowercase letter and a number.</p>
        <Button data-testid="pwd-save" onClick={save} disabled={!f.current || !f.new} className="w-fit bg-indigo-600"><KeyRound className="mr-1 h-4 w-4" /> Update password</Button>
      </div>
    </Panel>
  );
}

export default function Account() {
  return (
    <div>
      <PageHeader eyebrow="Account" title={<span className="inline-flex items-center gap-2"><ShieldCheck className="h-5 w-5 text-indigo-500" /> Account & security</span>}
        subtitle="Manage the devices signed in to your account and change your password." />
      <div className="grid gap-6 lg:grid-cols-2">
        <Sessions />
        <ChangePassword />
      </div>
    </div>
  );
}
