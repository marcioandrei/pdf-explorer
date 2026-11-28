@echo off
rem Roda o pdf-explorer direto do codigo (sem gerar .exe). Rode build.bat uma vez antes.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python src\main.py
