@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Starting local companion without checking for updates...
if exist "runtime\python.exe" (
  "runtime\python.exe" companion.py
) else (
  py -3 --version >nul 2>nul
  if errorlevel 1 (
    python companion.py
  ) else (
    py -3 companion.py
  )
)
pause
