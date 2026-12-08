@echo off
setlocal
title Build Twisted Forecaster
echo Installing smth required for Image Reader.
python -m pip install pillow pytesseract
echo Building Twisted Forecaster without manually editing PATH...
where python >nul 2>nul
if errorlevel 1 (
  echo The python command is not available.
  echo Open Command Prompt and check: python --version
  pause
  exit /b 1
)
python --version
python -m pip --version
if errorlevel 1 (
  echo pip is missing. Trying to enable it...
  python -m ensurepip --upgrade
  if errorlevel 1 goto failed
)
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto failed
python -m PyInstaller --noconfirm --clean --onefile --windowed --name TwistedForecaster app.py
if errorlevel 1 goto failed
echo.
echo SUCCESS! Your EXE is in dist\TwistedForecaster.exe
pause
exit /b 0
:failed
echo.
echo BUILD FAILED. Copy the error above and send it for help.
pause
exit /b 1
