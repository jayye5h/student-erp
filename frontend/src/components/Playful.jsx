export const ART = { sky: "/playful/sky.webp", kid: "/playful/kid.webp", doodle: "/playful/doodle.webp", pro: "/playful/professional.webp" };

export const PERSONA = {
  kid: { src: "/playful/kid.webp", alt: "Cartoon school student riding a flying pencil" },
  college: { src: "/playful/college.webp", alt: "University student riding a flying graduation cap" },
  coaching: { src: "/playful/coaching.webp", alt: "Exam aspirant riding a rocket of textbooks" },
  pro: { src: "/playful/professional.webp", alt: "Principal with a laptop showing school reports" },
};
export const studentArt = (kind) => (kind === "college" || kind === "coaching" ? kind : "kid");

export function SchoolLogo({ label = "School ERP", className = "" }) {
  const [a, ...b] = label.split(" ");
  return (
    <div className={`select-none font-[Fredoka] font-bold italic leading-[0.85] text-white drop-shadow-[0_4px_0_rgba(29,40,71,0.25)] ${className}`} data-testid="playful-logo">
      <div className="text-[0.62em]">{a}</div>
      <div className="-skew-x-6 text-[1em] tracking-tight">{b.join(" ") || "ERP"}</div>
    </div>
  );
}

export function PlayfulHero({ eyebrow, title, subtitle, actions, badge, art = "pro" }) {
  const P = PERSONA[art] || PERSONA.pro;
  const kid = art !== "pro" && PERSONA[art];
  return (
    <div className="relative mb-5 overflow-hidden rounded-[1.75rem] bg-[#4766c0] text-white shadow-[0_18px_40px_-18px_rgba(71,102,192,0.7)] fade-up" data-testid="playful-hero">
      <img src={ART.sky} alt="" className="absolute inset-0 h-full w-full object-cover" />
      <div className="absolute inset-0 bg-gradient-to-r from-[#4766c0] via-[#4766c0]/70 to-transparent" />
      <div className="pointer-events-none absolute inset-y-5 right-6 hidden items-center md:flex"><img src={P.src} alt={P.alt} data-testid={`playful-hero-art-${PERSONA[art] ? art : "pro"}`} className={`h-full object-contain ${kid ? "playful-float max-h-48" : "max-h-44 self-end"}`} /></div>
      <div className="relative flex min-h-[13rem] flex-col justify-center gap-3 px-6 pb-11 pt-7 sm:px-9 md:max-w-[62%]">
        {eyebrow && <div className="w-fit rounded-full bg-white/20 px-3 py-1 text-[11px] font-bold uppercase tracking-[0.16em] backdrop-blur">{eyebrow}</div>}
        <h1 data-testid="page-title" className="font-[Fredoka] text-3xl font-semibold leading-tight sm:text-4xl">{title}</h1>
        {subtitle && <p className="max-w-xl text-sm text-white/85">{subtitle}</p>}
        {(actions || badge) && <div className="mt-1 flex flex-wrap items-center gap-2">{badge}{actions}</div>}
      </div>
      <svg className="absolute bottom-0 left-0 w-full text-[hsl(var(--background))]" viewBox="0 0 1200 40" preserveAspectRatio="none" aria-hidden><path fill="currentColor" d="M0 40V22c120-18 260-22 420-8s300 18 460 0 240-14 320-4v30z" /></svg>
    </div>
  );
}

export function GradeRing({ pct, grade }) {
  return (
    <div className="relative grid h-20 w-20 shrink-0 place-items-center rounded-full border-[5px] border-white/70 bg-white text-[#2d3e6e] shadow-lg" data-testid="playful-grade-ring">
      <div className="text-center leading-none"><div className="font-[Fredoka] text-xl font-bold">{pct}%</div>{grade && <div className="mt-0.5 text-[9px] font-bold uppercase">Grade {grade}</div>}</div>
      <span className="absolute -bottom-1 -left-1 grid h-7 w-7 place-items-center rounded-full bg-gradient-to-br from-amber-400 to-orange-500 text-sm text-white shadow">★</span>
    </div>
  );
}
