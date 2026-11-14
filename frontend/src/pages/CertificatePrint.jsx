import { useParams } from "react-router-dom";
import { Printer } from "lucide-react";
import { useApi, assetUrl } from "@/lib/api";
import { Loader, Empty, fmtDate } from "@/components/common";
import { Button } from "@/components/ui/button";

export default function CertificatePrint() {
  const { id } = useParams();
  const { data: c, error } = useApi(`/certificates/${id}`, { shouldRetryOnError: false });
  if (error) return <Empty text="Certificate not found" testid="cert-not-found" />;
  if (!c) return <Loader />;
  const i = c.institution;
  const color = i.brand_color || "#1e1b4b";
  return (
    <div>
      <div className="mb-3 flex justify-end print:hidden"><Button onClick={() => window.print()} className="bg-indigo-600" data-testid="cert-print-btn"><Printer className="mr-2 h-4 w-4" /> Print</Button></div>
      <div className="mx-auto max-w-3xl bg-white p-10 shadow-sm print:shadow-none" style={{ border: `6px double ${color}` }} data-testid="certificate-doc">
        <div className="flex items-center gap-4 border-b pb-4" style={{ borderColor: color }}>
          {i.logo && <img src={assetUrl(i.logo)} alt="" className="h-16 w-16 object-contain" />}
          <div className="flex-1 text-center">
            <div className="text-2xl font-extrabold" style={{ color }}>{i.name}</div>
            <div className="text-xs text-slate-600">{i.address}</div>
            <div className="text-xs text-slate-500">{[i.phone, i.email, i.website].filter(Boolean).join(" · ")}</div>
            {i.registration_no && <div className="text-[11px] text-slate-400">Affiliation / Reg. no. {i.registration_no} · {i.board}</div>}
          </div>
        </div>
        <div className="mt-2 flex justify-between text-xs text-slate-500"><span data-testid="cert-number">No. {c.number}</span><span>Date: {fmtDate(c.issued_on)}</span></div>
        <h1 className="my-6 text-center text-xl font-bold uppercase tracking-widest" style={{ color }} data-testid="cert-title">{c.title}</h1>
        <div className="whitespace-pre-line text-[15px] leading-7 text-slate-800" data-testid="cert-body">{c.body}</div>
        <div className="mt-16 flex justify-between text-sm"><div className="text-slate-500">Seal</div><div className="text-center"><div className="border-t border-slate-400 px-8 pt-1">Principal / Authorised signatory</div></div></div>
        {i.motto && <div className="mt-6 text-center text-xs italic text-slate-400">“{i.motto}”</div>}
      </div>
    </div>
  );
}
