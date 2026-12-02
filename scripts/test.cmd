@echo off
cd /d "%~dp0\.."
call .venv\Scripts\activate.bat
python -m pytest -q || exit /b 1
cd frontend
call npm test
