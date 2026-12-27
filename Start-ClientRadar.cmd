@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
where py >nul 2>&1
if errorlevel 1 (
  python -B -m clientradar.server3 %*
) else (
  py -3 -B -m clientradar.server3 %*
)
exit /b %errorlevel%
