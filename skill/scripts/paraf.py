#!/usr/bin/env python3
"""Detect and apply a paraf (initials) next to the Direktur / Wakil Direktur signer block in PDFs.

Usage:
  paraf.py check  FILE.pdf [...]                     # which files already have a paraf
  paraf.py apply  --source SRC --out-dir DIR FILE.pdf [...]
        SRC = a PDF that already carries the paraf, or a PNG/JPG of the paraf
  options: --role "Direktur|Wakil Direktur" (regex, default both)  --suffix " - paraf"
Writes one preview PNG per output (<name>.preview.png) for visual checking.
"""
import argparse, os, re, sys
import pymupdf as fitz

ROLE_DEFAULT = r"^(Wakil\s+)?Direktur\b"

def lines(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            t = "".join(s["text"] for s in l["spans"]).strip()
            if t:
                out.append((fitz.Rect(l["bbox"]), t))
    return sorted(out, key=lambda x: (x[0].y0, x[0].x0))

def signer_lines(page, role_re):
    """Return name-line rects of signer blocks whose label matches role_re.
    A block = lines above an 'NIP' line, same left edge; label = nearest line above with a gap >= 25pt."""
    L = lines(page); found = []
    for i, (r, t) in enumerate(L):
        if not t.upper().startswith("NIP"):
            continue
        col = [(rr, tt) for rr, tt in L if abs(rr.x0 - r.x0) < 6 and rr.y1 <= r.y0 + 1]
        col.sort(key=lambda x: x[0].y0)
        if not col: continue
        # walk upward from NIP while gaps are small -> name block
        block_top = r; j = len(col) - 1
        while j >= 0 and block_top.y0 - col[j][0].y1 < 8:
            block_top = col[j][0]; j -= 1
        # label: nearest line above with big gap, roughly same column
        above = [(rr, tt) for rr, tt in L if rr.y1 < block_top.y0 - 20 and abs(rr.x0 - r.x0) < 40]
        if not above: continue
        lab_r, lab_t = max(above, key=lambda x: x[0].y1)
        if re.search(role_re, lab_t, re.I):
            # exact name line rect (full line incl. 'Dr.')
            name = [rr for rr, tt in L if abs(rr.y0 - block_top.y0) < 1 and rr.x0 >= block_top.x0 - 1]
            found.append((min(name, key=lambda x: x.x0) if name else block_top, lab_t))
    return found

def window(name):
    return fitz.Rect(name.x0 - 75, name.y0 - 30, name.x0 + 3, name.y1 + 30)

def marks_near(page, name):
    w = window(name); rects = []
    for d in page.get_drawings():
        r = d["rect"]
        if r.intersects(w) and r.width < 70 and r.height < 70: rects.append(r)
    for im in page.get_image_info():
        r = fitz.Rect(im["bbox"])
        if r.intersects(w) and r.width < 70 and r.height < 70: rects.append(r)
    return rects

def find_signer(doc, role_re):
    hits = [(p.number, r, t) for p in doc for r, t in signer_lines(p, role_re)]
    return hits

def cmd_check(a):
    for f in a.files:
        d = fitz.open(f); hits = find_signer(d, a.role)
        if not hits: print(f"[?] {os.path.basename(f)}: signer block not found"); continue
        for pn, r, lab in hits:
            has = bool(marks_near(d[pn], r))
            print(f"[{'PARAF' if has else 'KOSONG'}] {os.path.basename(f)}  p{pn+1}  label='{lab}'")

def load_source(src, role_re):
    ext = os.path.splitext(src)[1].lower()
    if ext != ".pdf":
        return ("image", src, None, None)
    d = fitz.open(src); hits = find_signer(d, role_re)
    for pn, name, _ in hits:
        m = marks_near(d[pn], name)
        if m:
            u = fitz.Rect(m[0])
            for r in m[1:]: u |= r
            u = fitz.Rect(u.x0 - 1, u.y0 - 1, u.x1 + 1, u.y1 + 1)
            # strip text from a copy so only the paraf strokes/images are carried over
            c = fitz.open(); c.insert_pdf(d, from_page=pn, to_page=pn); p = c[0]
            p.add_redact_annot(p.rect); p.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                graphics=fitz.PDF_REDACT_LINE_ART_NONE, text=fitz.PDF_REDACT_TEXT_REMOVE)
            return ("pdf", c, u, (u.x0 - name.x0, u.y0 - name.y0))
    # paraf-only PDF (e.g. archived "Paraf Yodi (vektor).pdf"): small page, no text -> whole page is the paraf
    if not hits and len(d) == 1 and d[0].rect.width < 120 and d[0].rect.height < 120 and not d[0].get_text().strip():
        u = fitz.Rect(d[0].rect)
        return ("pdf", d, u, (-u.width + 1.0, -5.8))
    sys.exit("No paraf found next to the Direktur/Wakil Direktur name in the source PDF.")

def cmd_apply(a):
    kind, src, clip, off = load_source(a.source, a.role)
    os.makedirs(a.out_dir, exist_ok=True)
    for f in a.files:
        d = fitz.open(f); hits = find_signer(d, a.role)
        if len(hits) != 1:
            print(f"[SKIP] {os.path.basename(f)}: {len(hits)} signer blocks found"); continue
        pn, name, lab = hits[0]; p = d[pn]
        if marks_near(p, name):
            print(f"[SKIP] {os.path.basename(f)}: already has a paraf"); continue
        if kind == "pdf":
            dest = fitz.Rect(name.x0 + off[0], name.y0 + off[1], name.x0 + off[0] + clip.width, name.y0 + off[1] + clip.height)
            p.show_pdf_page(dest, src, 0, clip=clip)
        else:
            pm = fitz.Pixmap(src); h = 30.0; w = h * pm.width / pm.height
            dest = fitz.Rect(name.x0 - w - 2, name.y0 - 6, name.x0 - 2, name.y0 - 6 + h)
            p.insert_image(dest, filename=src, keep_proportion=True)
        base = os.path.splitext(os.path.basename(f))[0]
        out = os.path.join(a.out_dir, base + a.suffix + ".pdf")
        d.save(out, garbage=3, deflate=True)
        prev = fitz.open(out)[pn].get_pixmap(dpi=150, clip=fitz.Rect(20, dest.y0 - 50, p.rect.width - 20, dest.y1 + 40))
        prev.save(os.path.join(a.out_dir, base + a.suffix + ".preview.png"))
        print(f"[OK] {os.path.basename(out)}  p{pn+1}  label='{lab}'")

ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
c = sp.add_parser("check"); c.add_argument("files", nargs="+"); c.add_argument("--role", default=ROLE_DEFAULT)
x = sp.add_parser("apply"); x.add_argument("files", nargs="+"); x.add_argument("--source", required=True)
x.add_argument("--out-dir", required=True); x.add_argument("--role", default=ROLE_DEFAULT); x.add_argument("--suffix", default=" - paraf")
a = ap.parse_args(); cmd_check(a) if a.cmd == "check" else cmd_apply(a)
