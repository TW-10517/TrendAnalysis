@echo off
rem Start the AI Recommendation Monitor on http://127.0.0.1:8765; the browser opens when the server is ready.
cd /d "%~dp0\.."
if not exist .venv\Scripts\activate.bat (
  echo Python environment not found. Run scripts\setup.cmd first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m backend --open
if errorlevel 1 pause
