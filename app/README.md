# Fonds-Analyse – Test-Applikation

Web-App im Browser: SIX-Lieferung «Fund Full Holdings» (CSV) hochladen → Analyse starten → Ergebnisse ansehen und herunterladen.

## Ergebnisse
| Datei | Inhalt |
|---|---|
| Fund_Splitting_alle_Fonds.xlsx | Ein Reiter pro ISIN im Layout der Fund-Splitting-Vorlage (Category, Risk Currency, Region, MSCI Sector) |
| Fonds_Aufteilung_je_ISIN.pdf | Titelseite mit Zusammenfassung, Fondsseiten, Statistiken, Grafiken, klickbare Links |
| Fonds_Aufteilung.xlsx | Anlageklasse, Währung, Region, Land, GICS-Sektor je Fonds |
| Fonds_Aufteilung_Erfassung.csv | Flache Liste für Import/Systemeingabe |
| GICS_Statistik_je_Fonds.xlsx | GICS-Sektoren, Industriegruppen, Sub-Industrien |

In der App zusätzlich: Übersicht, Tabellen zu GICS/Währungen/Regionen, Detailansicht je Fonds, alle Grafiken.

## Installation (einmalig)
1. Python 3.10 oder neuer installieren: https://www.python.org/downloads/ (Windows: Häkchen «Add Python to PATH» setzen).
2. Ordner entpacken.

## Starten
- **Windows:** Doppelklick auf `start_windows.bat`
- **Mac:** Doppelklick auf `start_mac.command` (beim ersten Mal ggf. Rechtsklick → Öffnen)
- **Terminal:** `pip install -r requirements.txt` und danach `streamlit run app.py`

Der Browser öffnet sich mit http://localhost:8501. Die Daten bleiben auf dem eigenen Computer.

## Regeln der Auswertung
- Gewicht = Summe `marketValueWeight` je Kategorie (in % des Fondsvermögens).
- Währungen: nur EUR, AUD, BRL, CAD, HKD, INR, JPY, NOK, ZAR, KRW, SGD, CHF, TWD, GBP, USD; CNY zählt zu HKD (Vorlage «Hong Kong + China»); alle anderen → Risk Currency DIV.
- Land = Sitz des Emittenten (`positionIssuerDomicile`); Regionen = eigene Zuordnung nach Kontinent, Offshore-Domizile separat.
- GICS: Sektor aus den ersten 2 Stellen von `positionGICSSectorCode`; nicht zugewiesen = «Diverse», über 5 % orange markiert.
- Fund Splitting: Spalte G auf 1 Nachkommastelle gerundet, Summe je Block = 100.0.

## Aufbau
- `app.py` – Oberfläche (Streamlit)
- `analyse/` – Auswertungsskripte (auch einzeln per Kommandozeile nutzbar, siehe `analyse/run_all.py`)
- `vorlage/Fund_Splitting_Vorlage.xlsx` – Standard-Vorlage (eigene Vorlage kann in der App hochgeladen werden)
