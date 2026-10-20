function inline(s, key) {
  const parts = s.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, i) => (p.startsWith("**") && p.endsWith("**") ? <strong key={`${key}-${i}`}>{p.slice(2, -2)}</strong> : p));
}

const cells = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

function Table({ rows, k }) {
  const [head, ...body] = rows.filter((r) => !/^\|?\s*:?-{2,}/.test(r.trim()));
  return (
    <div className="overflow-x-auto">
      <table className="my-2 w-full text-xs">
        <thead><tr className="bg-violet-50">{cells(head).map((c, i) => <th key={i} className="border border-violet-100 px-2 py-1 text-left">{inline(c, `${k}h${i}`)}</th>)}</tr></thead>
        <tbody>{body.map((r, j) => <tr key={j}>{cells(r).map((c, i) => <td key={i} className="border border-violet-100 px-2 py-1">{inline(c, `${k}${j}${i}`)}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

export default function MiniMarkdown({ text }) {
  const lines = (text || "").split("\n");
  const out = [];
  for (let i = 0; i < lines.length; i++) {
    const t = lines[i].trim();
    if (!t) continue;
    if (t.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(lines[i++]);
      i--;
      out.push(<Table key={i} rows={rows} k={i} />);
    } else if (/^#{1,4}\s/.test(t)) out.push(<div key={i} className="pt-1 font-semibold text-[#1e1b4b]">{inline(t.replace(/^#+\s/, ""), i)}</div>);
    else if (/^[-*]\s/.test(t)) out.push(<div key={i} className="flex gap-2"><span className="text-violet-500">•</span><span>{inline(t.slice(2), i)}</span></div>);
    else out.push(<p key={i}>{inline(t, i)}</p>);
  }
  return <div className="space-y-1.5 leading-relaxed">{out}</div>;
}
