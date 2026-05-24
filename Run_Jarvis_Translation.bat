@echo off
cd /d "%~dp0"
python "%~dp0jarvis_translation.py" web
if errorlevel 1 pause
