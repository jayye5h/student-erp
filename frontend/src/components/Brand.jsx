export function Logo({ className = "h-10" }) {
  return <img src="/biglyp-logo.svg" alt="Biglyp" className={className} data-testid="brand-logo" />;
}

export function Wordmark({ dark }) {
  return (
    <div className="flex items-center gap-3">
      <Logo className="h-9" />
      <div className={`border-l pl-3 leading-tight ${dark ? "border-white/20" : "border-indigo-100"}`}>
        <div className={`font-display text-[15px] font-extrabold ${dark ? "text-white" : "text-[#1e1b4b]"}`}>Enroll</div>
        <div className={`text-[10px] uppercase tracking-[0.16em] ${dark ? "text-indigo-200" : "text-indigo-500"}`}>ERP</div>
      </div>
    </div>
  );
}
