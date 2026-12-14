@echo off
cd /d "%~dp0"
if exist "%~dp0runtime\python.exe" (
  set "COMPANION_PY=%~dp0runtime\python.exe"
) else (
  py -3 --version >nul 2>nul
  if errorlevel 1 (
    set "COMPANION_PY=python"
  ) else (
    set "COMPANION_PY=py"
  )
)
if "%COMPANION_PY%"=="py" (
  py -3 update.py
  if not errorlevel 1 py -3 companion.py
) else (
  "%COMPANION_PY%" update.py
  if not errorlevel 1 "%COMPANION_PY%" companion.py
)
pause
