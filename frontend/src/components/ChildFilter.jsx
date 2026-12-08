import { useEffect, useState } from "react";
import { useApi, useConfig } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const KEY = "erp_selected_child";
const EVT = "erp-child-change";

export function useChildFilter() {
  const { has } = useAuth();
  const isParent = has("parent", "student") && !has("institution_admin", "principal", "vice_principal", "campus_admin", "teacher", "librarian", "department_head");
  const { data } = useApi(isParent ? "/students" : null);
  const kids = Array.isArray(data) ? data : data?.students || [];
  const [stored, setStored] = useState(() => localStorage.getItem(KEY) || "");
  useEffect(() => {
    const on = () => setStored(localStorage.getItem(KEY) || "");
    window.addEventListener(EVT, on);
    return () => window.removeEventListener(EVT, on);
  }, []);
  const child = kids.find((k) => k.id === stored) || kids[0] || null;
  const setChild = (id) => { localStorage.setItem(KEY, id); window.dispatchEvent(new Event(EVT)); };
  return { isParent, kids, child, childId: child?.id || "", setChild, ready: !isParent || !!data };
}

export function ChildFilter({ f }) {
  const { sectionLabel } = useConfig();
  if (!f.isParent || f.kids.length === 0) return null;
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2" data-testid="child-filter">
      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Showing for</span>
      {f.kids.map((k) => {
        const on = k.id === f.childId;
        return (
          <button key={k.id} type="button" data-testid={`child-filter-${k.id}`} aria-pressed={on} onClick={() => f.setChild(k.id)}
            className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm transition-colors ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-indigo-100 bg-white text-slate-700 hover:border-indigo-300"}`}>
            <span className={`grid h-6 w-6 place-items-center rounded-full text-[11px] font-bold ${on ? "bg-white/20" : "bg-indigo-50 text-indigo-700"}`}>{k.name[0]}</span>
            <span className="font-semibold">{k.name.split(" ")[0]}</span>
            {k.current?.section_id && <span className={`text-xs ${on ? "text-white/80" : "text-slate-400"}`}>{sectionLabel(k.current.section_id)}</span>}
          </button>
        );
      })}
    </div>
  );
}
