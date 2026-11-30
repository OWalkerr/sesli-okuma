@echo off
REM Kurulum (Windows)
cd /d "%~dp0\.."
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -U pip
pip install -r requirements.txt
python scripts\sesleri_indir.py
echo Kurulum tamam. Baslatmak icin: baslat.bat
pause
