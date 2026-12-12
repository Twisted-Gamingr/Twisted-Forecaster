#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! python3 -c 'import tkinter' >/dev/null 2>&1; then
  echo "Tkinter is missing. Install python3-tk (Ubuntu/Debian) or your distro's equivalent."
  exit 1
fi

python3 -m pip install --user --upgrade pillow pytesseract pyinstaller
python3 -m PyInstaller --noconfirm --clean --onefile --windowed \
  --name TwistedForecaster app.py

echo
echo "Build complete: dist/TwistedForecaster"
echo "This executable is for Linux; it is not a Windows EXE."
