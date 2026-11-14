import { useState } from "react";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { ROLES } from "@/lib/roles";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Field, fmtDateTime } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";


function RoleChips({ u, self, update }) {
  const [all, setAll] = useState(false);
  const shown = all ? ROLES : ROLES.filter(([k]) => (u.roles || []).includes(k));
  return (
    <div className="flex flex-wrap items-center gap-1">
      {shown.map(([k, l]) => {
        const on = (u.roles || []).includes(k);
        return <button key={k} data-testid={`toggle-role-${u.user_id}-${k}`} disabled={self && k === "institution_admin"}
          onClick={() => update(u.user_id, { roles: on ? u.roles.filter((r) => r !== k) : [...u.roles, k] })}
          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold transition-colors ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200 text-slate-400 hover:border-indigo-300"}`}>{l}</button>;
      })}
      <button onClick={() => setAll(!all)} className="text-[10px] font-semibold text-indigo-600" data-testid={`edit-roles-${u.user_id}`}>{all ? "Done" : "Edit roles"}</button>
    </div>
  );
}

function NewUser({ onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: "", email: "", roles: [], password: "", student_ids: "", campus_ids: [] });
  const { data: students } = useApi(open ? "/students" : null);
  const { cfg } = useConfig();
  const submit = async () => {
    try {
      await api.post("/users", { ...f, password: f.password || null, student_ids: f.student_ids ? [f.student_ids] : [] });
      toast.success("User created");
      setOpen(false);
      setF({ name: "", email: "", roles: [], password: "", student_ids: "", campus_ids: [] });
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const linkable = f.roles.includes("parent") || f.roles.includes("student");
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="new-user-btn" className="rounded-xl bg-indigo-600"><Plus className="mr-2 h-4 w-4" /> Add user</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Add user</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Full name"><Input data-testid="user-name-input" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Email (Google sign-in uses this)"><Input data-testid="user-email-input" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Field label="Password (optional, min 8)"><Input data-testid="user-password-input" type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
          <Field label="Roles (a user can hold several)">
            <div className="grid grid-cols-2 gap-2">{ROLES.map(([k, l]) => (
              <label key={k} className="flex items-center gap-2 text-sm"><Checkbox data-testid={`user-role-${k}`} checked={f.roles.includes(k)} onCheckedChange={(c) => setF({ ...f, roles: c ? [...f.roles, k] : f.roles.filter((r) => r !== k) })} /> {l}</label>
            ))}</div>
          </Field>
          {f.roles.includes("campus_admin") && (
            <Field label="Campuses this admin manages">
              <div className="flex flex-wrap gap-3">{(cfg?.campuses || []).map((c) => (
                <label key={c.id} className="flex items-center gap-2 text-sm"><Checkbox data-testid={`user-campus-${c.id}`} checked={f.campus_ids.includes(c.id)} onCheckedChange={(v) => setF({ ...f, campus_ids: v ? [...f.campus_ids, c.id] : f.campus_ids.filter((x) => x !== c.id) })} /> {c.name}</label>
              ))}</div>
            </Field>
          )}
          {linkable && (
            <Field label="Link to student">
              <select data-testid="user-student-select" className="h-10 rounded-md border px-2 text-sm" value={f.student_ids} onChange={(e) => setF({ ...f, student_ids: e.target.value })}>
                <option value="">—</option>{(students || []).map((s) => <option key={s.id} value={s.id}>{s.name} ({s.admission_no})</option>)}
              </select>
            </Field>
          )}
          <Button data-testid="user-submit-btn" onClick={submit} disabled={!f.name || !f.email || !f.roles.length} className="bg-indigo-600">Create user</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export default function Users() {
  const { data, mutate } = useApi("/users");
  const { user } = useAuth();
  const update = async (uid, body) => {
    try {
      await api.patch(`/users/${uid}`, body);
      toast.success("Updated");
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  const resetPw = (uid) => {
    const pw = window.prompt("New password (min 8 characters):");
    if (pw) update(uid, { password: pw });
  };
  return (
    <div>
      <PageHeader eyebrow="Access control" title="Users & roles" subtitle="Only people added here can sign in. Roles are composable — tick several for one person." actions={<NewUser onDone={mutate} />} />
      <Panel testid="users-table">
        {!data ? <Loader /> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr className="border-b border-indigo-100 text-left text-xs uppercase tracking-wider text-slate-500"><th className="py-2">Name</th><th>Email</th><th>Roles</th><th>Last login</th><th>Active</th><th /></tr></thead>
              <tbody>
                {data.map((u) => (
                  <tr key={u.user_id} className="border-b border-indigo-50" data-testid={`user-row-${u.user_id}`}>
                    <td className="py-2.5 font-semibold">{u.name}{u.staff_id && <div className="font-mono-ui text-[10px] font-normal text-slate-400" data-testid={`user-staffid-${u.user_id}`}>{u.staff_id}</div>}</td>
                    <td className="text-slate-600">{u.email}</td>
                    <td>
                      <RoleChips u={u} self={u.user_id === user.user_id} update={update} />
                    </td>
                    <td className="text-xs text-slate-500">{fmtDateTime(u.last_login)}</td>
                    <td><Switch data-testid={`user-active-${u.user_id}`} checked={u.active !== false} disabled={u.user_id === user.user_id} onCheckedChange={(v) => update(u.user_id, { active: v })} /></td>
                    <td><Button size="sm" variant="ghost" onClick={() => resetPw(u.user_id)} data-testid={`user-resetpw-${u.user_id}`}>Reset password</Button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
