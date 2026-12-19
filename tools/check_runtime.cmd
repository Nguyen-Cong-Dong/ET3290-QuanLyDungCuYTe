@echo off
cd /d "%~dp0.."
whoami
".venv\Scripts\python.exe" -X utf8 "tools\check_runtime.py"
echo Runtime check exit code: %ERRORLEVEL%
