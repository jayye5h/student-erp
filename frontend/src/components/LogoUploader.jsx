import { useState, useRef } from "react";
import { toast } from "sonner";
import { UploadCloud, Loader2 } from "lucide-react";
import { api, errMsg, assetUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";

export function LogoUploader({ currentLogo, onUploaded }) {
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState(currentLogo || "");
  const ref = useRef();
  const onFile = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 1_000_000) {
      toast.error("Logo must be under 1 MB");
      e.target.value = "";
      return;
    }
    const fd = new FormData();
    fd.append("file", file);
    setBusy(true);
    try {
      const { data } = await api.post("/branding/logo", fd, { headers: { "Content-Type": "multipart/form-data" } });
      setPreview(data.logo);
      toast.success("Logo updated");
      onUploaded?.(data.logo);
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };
  return (
    <div className="flex items-center gap-4" data-testid="logo-uploader">
      <div className="grid h-20 w-20 place-items-center rounded-xl border border-indigo-100 bg-white">
        {preview ? <img src={assetUrl(preview)} alt="Institution logo" className="h-full w-full rounded-xl object-contain p-1.5" data-testid="logo-preview" /> : <span className="text-[10px] text-slate-400">No logo</span>}
      </div>
      <div>
        <input ref={ref} type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="hidden" onChange={onFile} data-testid="logo-file-input" />
        <Button type="button" onClick={() => ref.current?.click()} disabled={busy} data-testid="logo-upload-btn" className="bg-indigo-600">
          {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <UploadCloud className="mr-2 h-4 w-4" />} Upload logo
        </Button>
        <p className="mt-1 text-[11px] text-slate-400">PNG, JPG, WEBP or GIF · under 1 MB</p>
      </div>
    </div>
  );
}
