import { useEffect, useState } from "react";
import { Cake, PartyPopper } from "lucide-react";
import { useApi } from "@/lib/api";
import { Panel, Loader, Empty } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";

const when = (n) => (n === 0 ? "Today" : n === 1 ? "Tomorrow" : `in ${n} days`);

export function BirthdaysPanel({ sectionId }) {
  const { data } = useApi("/birthdays/class");
  const rows = (data?.upcoming || []).filter((b) => !sectionId || b.section_id === sectionId);
  return (
    <Panel title={<span className="flex items-center gap-2"><Cake className="h-4 w-4 text-pink-500" /> Class birthdays</span>} testid="class-birthdays">
      {!data ? <Loader /> : rows.length === 0 ? <Empty text={`No birthdays in the next ${data.window_days} days`} /> : rows.map((b) => (
        <div key={b.id} className={`flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0 ${b.days_until === 0 ? "font-semibold text-pink-600" : ""}`} data-testid={`birthday-row-${b.id}`}>
          <span>{b.name}{b.is_mine && <span className="ml-1.5 rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] text-indigo-600">yours</span>}</span>
          <span className="text-xs text-slate-500">{b.day} · {when(b.days_until)}</span>
        </div>
      ))}
    </Panel>
  );
}

export function BirthdayPopup() {
  const { data } = useApi("/birthdays/class");
  const [open, setOpen] = useState(false);
  const kids = data?.celebrate || [];
  const key = data ? `bday-seen-${data.today}-${kids.map((k) => k.id).join(",")}` : "";
  useEffect(() => {
    if (kids.length && !localStorage.getItem(key)) setOpen(true);
  }, [key, kids.length]);
  const close = () => {
    localStorage.setItem(key, "1");
    setOpen(false);
  };
  if (!kids.length) return null;
  const names = kids.map((k) => k.name.split(" ")[0]).join(" & ");
  return (
    <Dialog open={open} onOpenChange={(o) => !o && close()}>
      <DialogContent className="max-w-sm overflow-hidden text-center" data-testid="birthday-popup">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-pink-100 to-transparent" />
        <PartyPopper className="relative mx-auto h-12 w-12 animate-bounce text-pink-500" />
        <DialogHeader className="relative">
          <DialogTitle className="text-center text-2xl font-extrabold text-[#1e1b4b]" data-testid="birthday-popup-title">Happy Birthday, {names}!</DialogTitle>
          <DialogDescription className="text-center">Wishing you a wonderful day from all your teachers and classmates. A birthday note is on its way to your inbox.</DialogDescription>
        </DialogHeader>
        <Button onClick={close} className="relative bg-pink-500 hover:bg-pink-600" data-testid="birthday-popup-close">Thank you!</Button>
      </DialogContent>
    </Dialog>
  );
}
