@echo off
rem Checks that Ollama is running and the local model answers in JSON (T-010).
cd /d "%~dp0\.."
call .venv\Scripts\activate.bat
ollama list
python -m analysis.llm
