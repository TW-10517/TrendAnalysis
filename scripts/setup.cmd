@echo off
rem One-time setup on Windows: Python venv, dependencies, Playwright Chrome, frontend build.
cd /d "%~dp0\.."
if not exist .venv (
  py -3.12 -m venv .venv || python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
cd frontend
call npm install
call npm run build
cd ..
echo.
echo Setup complete. Start the app with scripts\start.cmd
