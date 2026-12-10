#!/bin/bash
# Fonds-Analyse starten (Mac). Beim ersten Start werden die Python-Pakete installiert.
cd "$(dirname "$0")"
python3 -m pip install --quiet -r requirements.txt
python3 -m streamlit run app.py
