@echo off
REM Fonds-Analyse starten (Windows). Beim ersten Start werden die Python-Pakete installiert.
cd /d "%~dp0"
python -m pip install --quiet -r requirements.txt
python -m streamlit run app.py
pause
