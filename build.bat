@echo off
rem Build FacilityCheck.exe (see build.py)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo .venv not found. Run: python -m venv .venv  then  .venv\Scripts\python -m pip install -r requirements.txt
  exit /b 1
)
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" build.py
