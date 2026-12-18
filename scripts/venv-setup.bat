@echo off
rem Create (or reuse) a Python virtualenv at the repo root and install deps.
rem Usage: scripts\venv-setup.bat
setlocal
cd /d "%~dp0.."

if not exist .venv (
  py -m venv .venv
  echo Created .venv
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo Venv ready. Activate with:  .venv\Scripts\activate.bat
endlocal
