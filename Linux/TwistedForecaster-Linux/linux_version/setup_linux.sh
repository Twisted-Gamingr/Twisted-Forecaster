#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

printf '\n=== Twisted Forecaster — Linux setup ===\n'

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required. Install it with your distribution's package manager."
  exit 1
fi

# Tkinter and Tesseract are OS packages, not pip packages.
if ! python3 -c 'import tkinter' >/dev/null 2>&1; then
  echo "Tkinter is missing. Install the package for your distribution:"
  echo "  Ubuntu/Debian: sudo apt install python3-tk"
  echo "  Fedora:        sudo dnf install python3-tkinter"
  echo "  Arch:          sudo pacman -S tk"
  exit 1
fi

python3 -m pip install --user --upgrade pillow pytesseract pyinstaller

if ! command -v tesseract >/dev/null 2>&1; then
  echo
  echo "Tesseract OCR isn't installed. Image Reader will need it:"
  echo "  Ubuntu/Debian: sudo apt install tesseract-ocr"
  echo "  Fedora:        sudo dnf install tesseract"
  echo "  Arch:          sudo pacman -S tesseract"
fi

cat > TwistedForecaster.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Twisted Forecaster
Comment=Twisted thermodynamics and event analysis
Exec=$(pwd)/run_linux.sh
Path=$(pwd)
Terminal=false
Categories=Utility;Education;
EOF
chmod +x run_linux.sh
chmod +x TwistedForecaster.desktop

echo
echo "Setup complete. Run: ./run_linux.sh"
echo "Your event history will be stored in ~/.local/share/twisted-forecaster/"
