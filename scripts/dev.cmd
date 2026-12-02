@echo off
rem Development: backend with auto-reload on 8765, Vite dev server on 5173.
cd /d "%~dp0\.."
call .venv\Scripts\activate.bat
start "backend" cmd /k "uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8765 --reload"
cd frontend
start "" http://127.0.0.1:5173
call npm run dev
