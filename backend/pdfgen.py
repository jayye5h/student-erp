"""Tiny dependency-free PDF writer (Helvetica text, auto page breaks)."""


def _esc(t):
    return str(t).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", "replace").decode("latin-1")


def wrap(t, n=92):
    out, line = [], ""
    for w in str(t).split():
        if len(line) + len(w) + 1 > n:
            out.append(line)
            line = w
        else:
            line = f"{line} {w}".strip()
    return out + ([line] if line else [])


def build_pdf(lines):
    """lines: list of (font, size, text, x) where font in F1 regular, F2 bold, F3 italic."""
    pages, cur, y = [], [], 800
    for ln in lines:
        f, s, t = ln[:3]
        x = ln[3] if len(ln) > 3 else 48
        if y < 60:
            pages.append(cur)
            cur, y = [], 800
        cur.append((f, s, x, y, t))
        if len(ln) < 5 or not ln[4]:
            y -= s + 6
    pages.append(cur)
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None,
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique >>"]
    kids = []
    for n, pg in enumerate(pages, 1):
        body = "".join(f"BT /{f} {s} Tf {x} {y} Td ({_esc(t)}) Tj ET\n" for f, s, x, y, t in pg)
        body += f"BT /F1 8 Tf 280 30 Td (Page {n} of {len(pages)}) Tj ET\n"
        objs.append(f"<< /Length {len(body.encode('latin-1'))} >>\nstream\n{body}endstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> /Contents {len(objs)} 0 R >>")
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF".encode()
    return out
