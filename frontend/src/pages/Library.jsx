import { ChildFilter, useChildFilter } from "@/components/ChildFilter";
import { useState, useEffect } from "react";
import { toast } from "sonner";
import { BookMarked, Plus, Trash2, RotateCw, Undo2, Search } from "lucide-react";
import { useApi, api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, Loader, Panel, Empty, Field, StatusPill } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const plus14 = () => { const d = new Date(); d.setDate(d.getDate() + 14); return d.toISOString().slice(0, 10); };

function AddBook({ onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ title: "", author: "", isbn: "", category: "General", copies: 1 });
  const save = async () => {
    try { await api.post("/library/books", { ...f, copies: Number(f.copies) }); toast.success("Book added"); setOpen(false); setF({ title: "", author: "", isbn: "", category: "General", copies: 1 }); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button data-testid="add-book-btn" className="bg-indigo-600"><Plus className="mr-1 h-4 w-4" /> Add book</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Add a book</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Title"><Input data-testid="book-title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="Author"><Input data-testid="book-author" value={f.author} onChange={(e) => setF({ ...f, author: e.target.value })} /></Field>
          <Field label="ISBN"><Input data-testid="book-isbn" value={f.isbn} onChange={(e) => setF({ ...f, isbn: e.target.value })} /></Field>
          <Field label="Category"><Input data-testid="book-category" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} /></Field>
          <Field label="Copies"><Input type="number" min="1" data-testid="book-copies" value={f.copies} onChange={(e) => setF({ ...f, copies: e.target.value })} /></Field>
        </div>
        <Button data-testid="book-save" onClick={save} disabled={!f.title.trim()} className="bg-indigo-600">Add book</Button>
      </DialogContent>
    </Dialog>
  );
}

function IssueBook({ books, onDone }) {
  const [open, setOpen] = useState(false);
  const { data: students } = useApi(open ? "/students" : null);
  const [f, setF] = useState({ book_id: "", student_id: "", due_date: plus14() });
  const issue = async () => {
    try { await api.post("/library/issue", f); toast.success("Book issued"); setOpen(false); setF({ book_id: "", student_id: "", due_date: plus14() }); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button variant="outline" data-testid="issue-book-btn"><BookMarked className="mr-1 h-4 w-4" /> Issue book</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Issue a book</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Book"><Select value={f.book_id} onValueChange={(v) => setF({ ...f, book_id: v })}><SelectTrigger data-testid="issue-book"><SelectValue placeholder="Select book" /></SelectTrigger><SelectContent>{books.filter((b) => b.available > 0).map((b) => <SelectItem key={b.id} value={b.id}>{b.title} ({b.available} left)</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Student"><Select value={f.student_id} onValueChange={(v) => setF({ ...f, student_id: v })}><SelectTrigger data-testid="issue-student"><SelectValue placeholder="Select student" /></SelectTrigger><SelectContent>{(students || []).map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Due date"><Input type="date" data-testid="issue-due" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} /></Field>
          <Button data-testid="issue-confirm" onClick={issue} disabled={!f.book_id || !f.student_id} className="bg-indigo-600">Issue</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function RequestBook({ onDone, studentId = "" }) {
  const [open, setOpen] = useState(false);
  const { data: students } = useApi(open ? "/students" : null);
  const [f, setF] = useState({ title: "", author: "", student_id: studentId, note: "" });
  useEffect(() => { setF((x) => ({ ...x, student_id: studentId })); }, [studentId]);
  const submit = async () => {
    try { await api.post("/library/requests", f); toast.success("Request sent to the librarian"); setOpen(false); setF({ title: "", author: "", student_id: studentId, note: "" }); onDone && onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button variant="outline" data-testid="request-book-btn"><Plus className="mr-1 h-4 w-4" /> Request a book</Button></DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>Request a book</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Student"><Select value={f.student_id} onValueChange={(v) => setF({ ...f, student_id: v })}><SelectTrigger data-testid="bookreq-student"><SelectValue placeholder="Select student" /></SelectTrigger><SelectContent>{(students || []).map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select></Field>
          <Field label="Book title"><Input data-testid="bookreq-title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="Author (optional)"><Input data-testid="bookreq-author" value={f.author} onChange={(e) => setF({ ...f, author: e.target.value })} /></Field>
          <Button data-testid="bookreq-submit" onClick={submit} disabled={!f.student_id || !f.title.trim()} className="bg-indigo-600">Send request</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function Loans({ canManage, data, mutate, refreshBooks }) {
  const ret = async (id) => { try { const { data } = await api.post(`/library/loans/${id}/return`); toast.success(data.fine ? `Returned · fine ₹${data.fine}` : "Returned"); mutate(); refreshBooks(); } catch (e) { toast.error(errMsg(e)); } };
  const renew = async (id) => { const due = window.prompt("New due date (YYYY-MM-DD):", plus14()); if (!due) return; try { await api.post(`/library/loans/${id}/renew`, { due_date: due }); toast.success("Renewed"); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  if (!data) return <Loader />;
  if (!data.length) return <Empty text="No loans" testid="loans-empty" />;
  return (
    <table className="w-full text-sm" data-testid="loans-table">
      <thead><tr className="text-left text-xs text-slate-500"><th className="py-1">Book</th><th>Student</th><th>Due</th><th>Status</th><th>Fine</th>{canManage && <th />}</tr></thead>
      <tbody>{data.map((l) => (
        <tr key={l.id} className="border-t border-indigo-50" data-testid={`loan-${l.id}`}>
          <td className="py-2 font-medium">{l.book_title}</td><td>{l.student_name}</td><td className={l.overdue ? "text-rose-600 font-semibold" : ""}>{l.due_date}</td>
          <td><StatusPill status={l.status} /></td><td>{l.fine ? `₹${l.fine}` : "—"}</td>
          {canManage && <td className="text-right">{l.status === "Issued" && <span className="flex justify-end gap-1">
            <Button size="sm" variant="outline" data-testid={`loan-renew-${l.id}`} onClick={() => renew(l.id)}><RotateCw className="h-3.5 w-3.5" /></Button>
            <Button size="sm" data-testid={`loan-return-${l.id}`} onClick={() => ret(l.id)} className="bg-emerald-600"><Undo2 className="mr-1 h-3.5 w-3.5" /> Return</Button></span>}</td>}
        </tr>))}</tbody>
    </table>
  );
}

export default function Library() {
  const { has } = useAuth();
  const canManage = has("institution_admin", "principal", "librarian");
  const [q, setQ] = useState("");
  const { data, mutate } = useApi(`/library/books${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  const cf = useChildFilter();
  const { data: loans, mutate: mutateLoans } = useApi(cf.ready ? `/library/loans${cf.isParent && cf.childId ? `?student_id=${cf.childId}` : ""}` : null);
  const { data: reqs, mutate: mutateReqs } = useApi(canManage ? "/library/requests" : null);
  if (!data) return <Loader />;
  const books = data.books;
  const delBook = async (id) => { if (!window.confirm("Delete this book?")) return; try { await api.delete(`/library/books/${id}`); toast.success("Deleted"); mutate(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div>
      <PageHeader eyebrow="Library" title="Library"
        subtitle={canManage ? "Manage the catalogue, issue and return books and track fines." : "Search the catalogue, see your borrowed books and request new titles."}
        actions={canManage ? <div className="flex gap-2"><IssueBook books={books} onDone={() => { mutate(); mutateLoans(); }} /><AddBook onDone={mutate} /></div> : <RequestBook studentId={cf.childId} />} />
      <ChildFilter f={cf} />
      <div className="mb-4 flex items-center gap-2">
        <div className="relative w-full max-w-sm"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <Input data-testid="book-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by title, author or ISBN" className="h-10 bg-white pl-9" /></div>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Catalogue" testid="books-panel">
          {books.length === 0 ? <Empty text="No books" testid="books-empty" /> : (
            <table className="w-full text-sm" data-testid="books-table">
              <thead><tr className="text-left text-xs text-slate-500"><th className="py-1">Title</th><th>Author</th><th>Avail.</th>{canManage && <th />}</tr></thead>
              <tbody>{books.map((b) => (
                <tr key={b.id} className="border-t border-indigo-50" data-testid={`book-${b.id}`}>
                  <td className="py-2 font-medium">{b.title}<div className="text-[10px] text-slate-400">{b.category} · {b.isbn || "—"}</div></td>
                  <td>{b.author || "—"}</td><td><span className={b.available ? "text-emerald-600 font-semibold" : "text-rose-500"}>{b.available}/{b.copies}</span></td>
                  {canManage && <td className="text-right"><Button size="sm" variant="ghost" data-testid={`book-del-${b.id}`} onClick={() => delBook(b.id)} className="text-slate-400 hover:text-rose-600"><Trash2 className="h-4 w-4" /></Button></td>}
                </tr>))}</tbody>
            </table>
          )}
        </Panel>
        <Panel title={canManage ? "Loans" : cf.child ? `${cf.child.name.split(" ")[0]}'s borrowed books` : "My borrowed books"} testid="loans-panel"><Loans canManage={canManage} data={loans} mutate={mutateLoans} refreshBooks={mutate} /></Panel>
        {canManage && (
          <Panel title="Book requests from families" testid="bookreqs-panel" className="lg:col-span-2">
            {!reqs ? <Loader /> : reqs.length === 0 ? <Empty text="No requests" /> : reqs.map((r) => (
              <div key={r.id} className="flex items-center justify-between border-b border-indigo-50 py-2 text-sm last:border-0" data-testid={`bookreq-${r.id}`}>
                <span><b>{r.title}</b> {r.author && `· ${r.author}`} <span className="text-xs text-slate-400">— {r.student_name} ({r.requested_by})</span></span>
                {r.status === "Open" ? <Button size="sm" variant="outline" data-testid={`bookreq-close-${r.id}`} onClick={async () => { await api.post(`/library/requests/${r.id}/close`); mutateReqs(); }}>Mark reviewed</Button> : <StatusPill status="Verified" />}
              </div>
            ))}
          </Panel>
        )}
      </div>
    </div>
  );
}
