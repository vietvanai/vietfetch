@echo off
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
  py -3 -m vietfetch
) else (
  python -m vietfetch
)
if errorlevel 1 pause
