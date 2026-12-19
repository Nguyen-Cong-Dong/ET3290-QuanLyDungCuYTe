@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" -m et3290 --config config.local.toml
