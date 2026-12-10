# Neon-Datenbank (Projekt «Fund»)

Tabellen in `neondb` (Branch `production`):

| Tabelle | Inhalt |
|---|---|
| `lieferung` | eine Zeile je SIX-Lieferung (Lieferdatum, Datei, Anzahl Fonds/Positionen) |
| `fonds` | je Lieferung und ISIN: Name, Kurzname, Valor, Währung, Stichtag, Fondsvermögen, Total GICS, Diverse |
| `aufteilung` | Anlageklasse, Währung, Region, Land, GICS-Sektor je Fonds (Gewicht in %, Anzahl Positionen) |
| `fund_splitting` | Werte im Layout der Vorlage (`zeile` = Excel-Zeile, `gewicht` = Spalte D, `gewicht_gerundet` = Spalte G) |
| `position` | Einzelpositionen (Gewicht in %) |

Lesezugriff nur für angemeldete Benutzer: Anmeldung über Neon Auth (E-Mail + Passwort, Registrierung deaktiviert),
Abfrage über die Neon Data API mit dem JWT aus `/auth/token` (Rolle `authenticated`, RLS-Policy `lesen_angemeldet`, nur SELECT).
Kein anonymer Zugriff. Schreiben nur mit dem Datenbank-Besitzer.

Benutzer werden in der Neon-Konsole unter «Auth» angelegt. Das Passwort setzt der Benutzer selbst über
«Passwort festlegen / vergessen» auf der Web-Seite (`web/db.js`).

## Neue Lieferung laden

**Über die Web-Seite (empfohlen):** anmelden, CSV hochladen, «Analyse starten», dann «Lieferung speichern».
Die Seite ruft die Funktion `lieferung_laden(daten jsonb)` auf (eine Transaktion; gleiches Lieferdatum + Dateiname
wird ersetzt). «Lieferung löschen» ruft `lieferung_loeschen(lieferung_id)` auf. Beide Funktionen prüfen
`darf_schreiben()`: Nur Benutzer in der Tabelle `schreibrecht` (user_id aus Neon Auth) dürfen schreiben.
Weitere Berechtigung erteilen:

```sql
INSERT INTO schreibrecht (user_id, bemerkung) VALUES ('<Neon-Auth-User-ID>', '<Bemerkung>');
```

**Per Skript:**

1. Ergebnisse mit der App erzeugen (`Fonds_Aufteilung_Erfassung.csv`, `Fund_Splitting_alle_Fonds.xlsx`).
2. SQL erzeugen und laden (eine bereits geladene Lieferung mit gleichem Datum und Dateinamen wird ersetzt):

```bash
python3 db/export_neon.py <SIX.csv> <Fonds_Aufteilung_Erfassung.csv> <Fund_Splitting_alle_Fonds.xlsx> /tmp/neon_sql
DATABASE_URL='postgresql://…' python3 db/load_neon.py /tmp/neon_sql
```

Die Verbindungszeichenfolge steht in der Neon-Konsole; sie gehört nicht ins Repository.
