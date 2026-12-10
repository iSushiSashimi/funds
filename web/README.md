# Web-Version (Browser, Pyodide)

Die Auswertung läuft im Browser der Besucher (Pyodide 0.27.7 von cdn.jsdelivr.net). Kein Server,
die CSV verlässt den Browser nicht.

- `index.html` – Oberfläche (Upload, Vorschau, Tabs, Downloads)
- `worker.js` – lädt Pyodide, Pakete (pandas, numpy, matplotlib, pillow; per micropip
  openpyxl==3.1.5, reportlab==4.4.4) und die Skripte
- `py/*.py` – Auswertung (gleiche Logik wie `app/analyse/`); `vorlage_build.py` baut die
  Fund-Splitting-Vorlage im Browser nach

## Bereitstellen / lokal testen

`worker.js` lädt die Skripte als `py/<name>.py.txt`, weil Wix keine `.py`-Dateien ausliefert.

```bash
python3 web/build_deploy.py
cd web/dist && python3 -m http.server 8000
```

Dann http://localhost:8000 öffnen. Den Inhalt von `web/dist/` auf den Webspace hochladen.

Live (Wix-Testseite «Fonds-Analyse Test»): https://headless-klmtiarvoip-panda-billard-140d.wix-site-host.com
