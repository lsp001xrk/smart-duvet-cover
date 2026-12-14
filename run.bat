@echo off
setlocal
cd /d "%~dp0"
python -u simulate.py --out my_run
if errorlevel 1 (
  echo Please check Python and NumPy. See README.md for details.
  pause
  exit /b 1
)
start "" "%~dp0my_run\report.html"
