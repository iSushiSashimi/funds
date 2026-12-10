# Fonds-Analyse / Fund Splitting

Auswertung einer SIX-Lieferung «Fund Full Holdings» (CSV) je Fonds-ISIN: Aufteilung nach
Anlageklasse, Währung, Region, Land und GICS-Sektor, Ausgabe im Fund-Splitting-Schema,
PDF-Bericht mit Statistiken und Grafiken.

## Inhalt

| Ordner | Inhalt |
|---|---|
| `app/` | Streamlit-App (lokal im Browser): CSV hochladen → Analyse → Downloads. Start: `start_windows.bat` bzw. `start_mac.command` (siehe `app/README.md`) |
| `web/` | Browser-Version (Pyodide), läuft ohne Server, z. B. auf Wix (siehe `web/README.md`) |
| `daten/` | SIX-Lieferung `FundHoldingmitGICS.csv` (12.11.2026) und `Fund_Splitting_Vorlage.xlsx` |
| `ergebnisse/` | Ergebnisse zu dieser Lieferung |

## Ergebnisdateien

- `Fund_Splitting_alle_Fonds.xlsx` – ein Reiter pro ISIN im Layout der Vorlage
- `Fonds_Aufteilung.xlsx` / `Fonds_Aufteilung_Erfassung.csv` – Aufteilungen für die Erfassung im System
- `GICS_Statistik_je_Fonds.xlsx` – GICS-Sektoren, Industriegruppen, Sub-Industrien
- `Fonds_Aufteilung_je_ISIN.pdf` – Titelseite, eine Seite je ISIN, Statistiken, Grafiken, klickbare Links

## Regeln

- CSV: Trennzeichen `;`, Dezimalkomma; Kopfzeile beginnt mit `identifierScheme;`
- Gewicht = Summe `marketValueWeight`
- Währung = `supplierQuotationCurrency`, nur EUR, AUD, BRL, CAD, HKD, INR, JPY, NOK, ZAR, KRW, SGD,
  CHF, TWD, GBP, USD; CNY → HKD (Vorlage «Hong Kong + China»); alle anderen und leer → Risk Currency DIV
- Land = `positionIssuerDomicile` (Sitz des Emittenten); Regionen = eigene Zuordnung nach Kontinent.
  Im Fund Splitting werden Offshore-Domizile (Cayman Islands, Bermuda …) über die Notierungswährung zugeordnet
- GICS-Sektor = erste 2 Stellen von `positionGICSSectorCode`; Rest = «Diverse», orange markiert wenn > 5 %
- Fund-Splitting-Vorlage unverändert übernommen (bekannt: Zeile 53 «INR» enthält IDR;
  SPLIT-Codes bei Financials und Real Estate fehlen)
- Werte ungleich 0 fein markiert, wenn die Mehrheit einer Tabelle 0 ist
