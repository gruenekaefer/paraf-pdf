#!/bin/bash
# Double-click to paraf every unparafed letter in ~/Downloads/Tanda tangan
cd "$(dirname "$0")"
if ! python3 -c "import pymupdf" 2>/dev/null; then
  echo "Installing PyMuPDF (one time only)..."
  python3 -m pip install --user --quiet pymupdf || { echo "Install failed. Run: python3 -m pip install --user pymupdf"; read -p "Press Enter to close"; exit 1; }
fi
python3 paraf.py "$HOME/Downloads/Tanda tangan"
echo
read -p "Press Enter to close"
