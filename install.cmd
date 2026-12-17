@echo off
setlocal
cd /d "%~dp0"
where npm.cmd >nul 2>nul || (echo Install Node.js 22.12+ first. & goto fail)
where py.exe >nul 2>nul
if errorlevel 1 (
  python -m venv .venv || goto fail
) else (
  py -3 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe -m playwright install chromium || goto fail
call npm.cmd --prefix web ci || goto fail
call npm.cmd --prefix web run build || goto fail
echo Setup complete. Place trusted ciadpi.exe in bin and run start.cmd.
pause
exit /b 0
:fail
echo Setup failed. Check the message above.
pause
exit /b 1
