#!/usr/bin/env python3
"""Paraf tool: add Yodi's paraf next to the Direktur / Wakil Direktur name in PDF letters.

  python3 paraf.py                      # process ~/Downloads/Tanda tangan
  python3 paraf.py "/path/to/folder"    # process another folder
  options: --source FILE  (paraf PDF/PNG; default "Paraf Yodi (vektor).pdf" next to this script or in the folder)
           --role REGEX   (default: Direktur or Wakil Direktur)
           --check        (only report, change nothing)

For each PDF still missing a paraf: writes "<name> - paraf.pdf", moves the original to
"_asli (belum diparaf)/", and builds one preview image "_preview paraf.png".
Nothing is ever deleted.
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

SOURCE_NAME = "Paraf Yodi (vektor).pdf"

def is_paraf_only(path):
    try:
        d = fitz.open(path)
        return len(d) == 1 and d[0].rect.width < 120 and not d[0].get_text().strip()
    except Exception:
        return False

def unique(path):
    base, ext = os.path.splitext(path); n = 2
    while os.path.exists(path):
        path = f"{base} ({n}){ext}"; n += 1
    return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default=os.path.expanduser("~/Downloads/Tanda tangan"))
    ap.add_argument("--source"); ap.add_argument("--role", default=ROLE_DEFAULT)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    folder = os.path.abspath(os.path.expanduser(a.folder))
    here = os.path.dirname(os.path.abspath(__file__))
    src = a.source or next((p for p in (os.path.join(here, SOURCE_NAME), os.path.join(folder, SOURCE_NAME)) if os.path.exists(p)), None)
    if not src and not a.check:
        sys.exit(f"Paraf source not found. Put '{SOURCE_NAME}' next to this script or use --source.")

    pdfs = sorted(f for f in os.listdir(folder) if f.lower().endswith(".pdf") and not f.startswith("."))
    todo = []
    for f in pdfs:
        p = os.path.join(folder, f)
        if (src and os.path.abspath(p) == os.path.abspath(src)) or is_paraf_only(p):
            continue
        d = fitz.open(p); hits = find_signer(d, a.role)
        if len(hits) != 1:
            print(f"  ?      {f}  (signer block not found: check by hand)"); continue
        pn, name, _ = hits[0]
        if marks_near(d[pn], name):
            print(f"  PARAF  {f}")
        else:
            print(f"  KOSONG {f}"); todo.append(f)
    if a.check or not todo:
        print("\nNothing to do." if not todo else ""); return

    kind, s, clip, off = load_source(src, a.role)
    keep = os.path.join(folder, "_asli (belum diparaf)"); os.makedirs(keep, exist_ok=True)
    previews = []
    print()
    for f in todo:
        p = os.path.join(folder, f); d = fitz.open(p)
        pn, name, _ = find_signer(d, a.role)[0]; pg = d[pn]
        if kind == "pdf":
            dest = fitz.Rect(name.x0 + off[0], name.y0 + off[1], name.x0 + off[0] + clip.width, name.y0 + off[1] + clip.height)
            pg.show_pdf_page(dest, s, 0, clip=clip)
        else:
            pm = fitz.Pixmap(s); h = 30.0; w = h * pm.width / pm.height
            dest = fitz.Rect(name.x0 - w - 2, name.y0 - 6, name.x0 - 2, name.y0 - 6 + h)
            pg.insert_image(dest, filename=s, keep_proportion=True)
        out = unique(os.path.join(folder, os.path.splitext(f)[0] + " - paraf.pdf"))
        pw = pg.rect.width
        d.save(out, garbage=3, deflate=True); d.close()
        chk = fitz.open(out)
        if not marks_near(chk[pn], name):
            print(f"  FAILED {f}"); os.remove(out); continue
        previews.append((f, chk[pn].get_pixmap(dpi=110, clip=fitz.Rect(20, dest.y0 - 40, pw - 20, dest.y1 + 30))))
        os.rename(p, unique(os.path.join(keep, f)))
        print(f"  OK     {os.path.basename(out)}")

    if previews:
        W = max(px.width for _, px in previews); H = sum(px.height + 24 for _, px in previews)
        doc = fitz.open(); page = doc.new_page(width=W, height=H); y = 0
        for f, px in previews:
            page.insert_text((6, y + 16), f, fontsize=11, color=(0.08, 0.29, 0.5)); y += 24
            page.insert_image(fitz.Rect(0, y, px.width, y + px.height), pixmap=px); y += px.height
        prev = os.path.join(folder, "_preview paraf.png")
        page.get_pixmap(dpi=72).save(prev)
        print(f"\n{len(previews)} letter(s) parafed. Originals moved to '_asli (belum diparaf)'.")
        print(f"Check the preview: {prev}")
        if sys.platform == "darwin":
            os.system(f'open "{prev}"')

if __name__ == "__main__":
    main()
