import { useRef, useState } from "react";
import { toast } from "sonner";
import { Paperclip, Link2, X, FileText, Upload } from "lucide-react";
import { api, errMsg, assetUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function AttachmentInput({ attachments, setAttachments, testid = "attach" }) {
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  const addLink = () => {
    const url = link.trim();
    if (!url) return;
    if (!/^https?:\/\//.test(url)) return toast.error("Links must start with http:// or https://");
    setAttachments([...attachments, { name: url.replace(/^https?:\/\//, "").slice(0, 40), url, kind: "link" }]);
    setLink("");
  };

  const upload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const { data } = await api.post("/uploads", fd, { headers: { "Content-Type": "multipart/form-data" } });
      setAttachments([...attachments, data]);
      toast.success("File attached");
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  return (
    <div className="grid gap-2" data-testid={`${testid}-input`}>
      <div className="flex gap-2">
        <Input data-testid={`${testid}-link`} value={link} onChange={(e) => setLink(e.target.value)} placeholder="Paste a link (https://…)"
          onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addLink())} className="h-9" />
        <Button type="button" variant="outline" size="sm" data-testid={`${testid}-add-link`} onClick={addLink}><Link2 className="h-4 w-4" /></Button>
        <input ref={fileRef} type="file" className="hidden" onChange={upload} accept=".pdf,image/*" data-testid={`${testid}-file`} />
        <Button type="button" variant="outline" size="sm" data-testid={`${testid}-upload`} disabled={busy} onClick={() => fileRef.current?.click()}>
          <Upload className="h-4 w-4" />
        </Button>
      </div>
      {attachments.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {attachments.map((a, i) => (
            <span key={i} data-testid={`${testid}-chip-${i}`} className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-1 text-xs text-indigo-700">
              {a.kind === "file" ? <FileText className="h-3 w-3" /> : <Link2 className="h-3 w-3" />}{a.name || "file"}
              <button type="button" onClick={() => setAttachments(attachments.filter((_, j) => j !== i))} data-testid={`${testid}-remove-${i}`}><X className="h-3 w-3" /></button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export function AttachmentList({ attachments, testid = "attachments" }) {
  if (!attachments?.length) return null;
  return (
    <div className="mt-2 flex flex-wrap gap-1.5" data-testid={testid}>
      {attachments.map((a, i) => (
        <a key={i} href={assetUrl(a.url)} target="_blank" rel="noreferrer" data-testid={`${testid}-${i}`}
          className="inline-flex items-center gap-1 rounded-full border border-indigo-100 bg-white px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-50">
          <Paperclip className="h-3 w-3" />{a.name || "Attachment"}
        </a>
      ))}
    </div>
  );
}
