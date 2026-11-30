# paraf-pdf

Adds a paraf (initials) to PDF letters, to the left of the Direktur or Wakil Direktur name in the signature block. Built for RS/FK Universitas Airlangga letters (surat tugas, surat pengantar), where the signer block is a name line above an `NIP` line.

The paraf itself is **not** in this repository. Keep `Paraf Yodi (vektor).pdf` locally.

## Contents

| Path | What it is |
|---|---|
| `skill/` | Claude skill (`SKILL.md` + `scripts/paraf.py`). Claude checks a folder, applies the paraf, verifies each result visually, and offers to delete the originals. |
| `mac/` | Standalone tool for macOS. No Claude needed. |

## Mac tool

1. Put `paraf.py`, `Paraf Tanda tangan.command` and `Paraf Yodi (vektor).pdf` in one folder.
2. Double-click `Paraf Tanda tangan.command`. The first run installs PyMuPDF.
3. For each letter still missing a paraf, it writes `<name> - paraf.pdf`, moves the original to `_asli (belum diparaf)/`, and opens `_preview paraf.png` so you can check the placements.

Nothing is deleted. Files that already have a paraf are skipped.

Command line:

```
python3 paraf.py                         # ~/Downloads/Tanda tangan
python3 paraf.py "/path/to/folder"       # another folder
python3 paraf.py --check                 # report only
python3 paraf.py --source paraf.png      # other paraf source (PDF or PNG/JPG)
python3 paraf.py --role "Dekan"          # other signer label (regex)
```

## How detection works

1. Find each `NIP ...` line.
2. The name block is the lines directly above it, same left edge.
3. The label is the nearest line above the signature gap (e.g. `Direktur,`).
4. A paraf is "present" if small drawings or images sit within ~75 pt left of the name line.

Paraf sources: a paraf-only PDF (whole page is the paraf), a letter that already has a paraf (strokes are lifted, text removed), or a PNG/JPG (placed at 30 pt height).

## Requirements

Python 3.9+ and [PyMuPDF](https://pymupdf.readthedocs.io/).
