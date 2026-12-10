# Neon-Datenbank (Projekt «Fund»)

Tabellen in `neondb` (Branch `production`):

| Tabelle | Inhalt |
|---|---|
| `lieferung` | eine Zeile je SIX-Lieferung (Lieferdatum, Datei, Anzahl Fonds/Positionen) |
| `fonds` | je Lieferung und ISIN: Name, Kurzname, Valor, Währung, Stichtag, Fondsvermögen, Total GICS, Diverse |
| `aufteilung` | Anlageklasse, Währung, Region, Land, GICS-Sektor je Fonds (Gewicht in %, Anzahl Positionen) |
| `fund_splitting` | Werte im Layout der Vorlage (`zeile` = Excel-Zeile, `gewicht` = Spalte D, `gewicht_gerundet` = Spalte G) |
| `position` | Einzelpositionen (Gewicht in %) |

Lesezugriff über die Neon Data API mit der Rolle `anonymous` (nur SELECT, RLS-Policy `lesen_oeffentlich`).
Schreiben nur mit dem Datenbank-Besitzer.

## Neue Lieferung laden

1. Ergebnisse mit der App erzeugen (`Fonds_Aufteilung_Erfassung.csv`, `Fund_Splitting_alle_Fonds.xlsx`).
2. SQL erzeugen und laden (eine bereits geladene Lieferung mit gleichem Datum und Dateinamen wird ersetzt):

```bash
python3 db/export_neon.py <SIX.csv> <Fonds_Aufteilung_Erfassung.csv> <Fund_Splitting_alle_Fonds.xlsx> /tmp/neon_sql
DATABASE_URL='postgresql://…' python3 db/load_neon.py /tmp/neon_sql
```

Die Verbindungszeichenfolge steht in der Neon-Konsole; sie gehört nicht ins Repository.
