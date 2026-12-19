@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" -X utf8 "tools\prepare_demo_access.py"
