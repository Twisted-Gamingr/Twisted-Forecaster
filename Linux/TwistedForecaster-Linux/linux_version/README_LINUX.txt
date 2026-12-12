TWISTED FORECASTER — LINUX VERSION

Files
- app.py             Linux-adapted Tkinter application
- setup_linux.sh     Checks dependencies and prepares launcher
- run_linux.sh       Runs the app with Python 3
- build_linux.sh     Builds a native Linux executable with PyInstaller

Quick start
1. Open a terminal in this folder.
2. Run: chmod +x setup_linux.sh run_linux.sh build_linux.sh
3. Run: ./setup_linux.sh
4. Run: ./run_linux.sh

Requirements
- Python 3
- Tkinter (usually package python3-tk on Ubuntu/Debian)
- Pillow and pytesseract (installed by setup_linux.sh)
- Tesseract OCR system program for Image Reader

Install Tesseract OCR
- Ubuntu/Debian: sudo apt install tesseract-ocr
- Fedora: sudo dnf install tesseract
- Arch: sudo pacman -S tesseract

Build a native Linux executable
Run: ./build_linux.sh
Output: dist/TwistedForecaster
The executable is Linux-only. Build separately on Windows for Windows EXE.

Saved event history
Linux stores events at:
~/.local/share/twisted-forecaster/TwistedForecaster_events.json
If XDG_DATA_HOME is set, it uses:
$XDG_DATA_HOME/twisted-forecaster/TwistedForecaster_events.json

Notes
- Forecast, Event History, Image Reader and About are retained.
- The Research Library is not included.
- History JSON can be exported/imported between Windows and Linux.
- Linux uses DejaVu Sans and the platform's Tk widgets/fonts.
- Forecasts are community estimates, not guaranteed tornado forecasts.

THIS HAS NOT BEEN TESTED.