export function Logo({ className = "h-10" }) {
  return <img src="/biglyp-logo.svg" alt="Biglyp" className={className} data-testid="brand-logo" />;
}

export function Wordmark({ dark, size = 36, label = "ERP" }) {
  return (
    <div className="inline-flex flex-col items-end leading-none" data-testid="brand-wordmark">
      <div className="overflow-hidden" style={{ height: size * 0.62, width: size * (104 / 56) }}>
        <img src="/biglyp-logo.svg" alt="Biglyp" style={{ height: size, width: "auto" }} data-testid="brand-logo" />
      </div>
      <span className={`mt-0.5 whitespace-nowrap text-[10px] font-extrabold ${label.length > 3 ? "tracking-[0.12em]" : "tracking-[0.22em]"} ${dark ? "text-white" : "text-[#1e1b4b]"}`} data-testid="brand-erp">{label.toUpperCase()}</span>
    </div>
  );
}
