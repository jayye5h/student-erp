import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { useState } from "react";
import { toast } from "sonner";
import { Check, X } from "lucide-react";
import { useApi, api, errMsg, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, StatusPill, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { LeaveDialog } from "@/pages/FamilyDashboard";

export default function Leaves() {
  const [status, setStatus] = useState("Pending");
  const { data: raw, mutate } = useApi(`/leaves${status !== "All" ? `?status=${status}` : ""}`);
  const cf = useChildFilter();
  const data = raw && cf.isParent && cf.childId ? raw.filter((l) => l.student_id === cf.childId) : raw;
  const { has } = useAuth();
  const { sectionLabel } = useConfig();
  const canDecide = has("institution_admin", "principal", "teacher");
  const decide = async (id, st) => {
    try {
      await api.post(`/leaves/${id}/decide`, { status: st });
      toast.success(`Leave ${st.toLowerCase()} · parent notified`);
      mutate();
    } catch (e) {
      toast.error(errMsg(e));
    }
  };
  return (
    <div>
      <PageHeader eyebrow="Leave management" title="Leave requests" subtitle={canDecide ? "Approved leave marks the student as On Leave, not Absent." : "Apply and track leave for your children."}
        actions={cf.isParent && cf.child && <div className="flex items-center gap-2 text-sm"><span className="text-slate-500">{cf.child.name.split(" ")[0]}:</span><LeaveDialog studentId={cf.child.id} onDone={mutate} /></div>} />
      <ChildFilter f={cf} />
      <Tabs value={status} onValueChange={setStatus} className="mb-4">
        <TabsList className="bg-white">{["Pending", "Approved", "Rejected", "All"].map((s) => <TabsTrigger key={s} value={s} data-testid={`leave-tab-${s.toLowerCase()}`}>{s}</TabsTrigger>)}</TabsList>
      </Tabs>
      <Panel testid="leaves-list">
        {!data ? <Loader /> : data.length === 0 ? <Empty text="No leave requests" /> : (
          <div className="divide-y divide-indigo-50">
            {data.map((l) => (
              <div key={l.id} className="flex flex-wrap items-center justify-between gap-3 py-3" data-testid={`leave-row-${l.id}`}>
                <div>
                  <div className="font-semibold">{l.student_name} <span className="ml-1 text-xs font-normal text-slate-500">{sectionLabel(l.section_id)}</span></div>
                  <div className="text-sm text-slate-600">{fmtDate(l.from_date)} → {fmtDate(l.to_date)} · {l.type} · {l.reason}</div>
                  <div className="text-xs text-slate-400">Applied by {l.applied_by}{l.decided_by ? ` · decided by ${l.decided_by}` : ""}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusPill status={l.status} testid={`leave-status-${l.id}`} />
                  {canDecide && l.status === "Pending" && <>
                    <Button size="sm" data-testid={`leave-approve-${l.id}`} onClick={() => decide(l.id, "Approved")} className="bg-emerald-600 hover:bg-emerald-700"><Check className="h-4 w-4" /></Button>
                    <Button size="sm" variant="outline" data-testid={`leave-reject-${l.id}`} onClick={() => decide(l.id, "Rejected")}><X className="h-4 w-4" /></Button>
                  </>}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
