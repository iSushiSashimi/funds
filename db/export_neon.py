"""Erzeugt SQL-Dateien, die eine SIX-Lieferung samt Ergebnissen in die Neon-Datenbank laden.

Aufruf:
  python3 export_neon.py <SIX.csv> <Fonds_Aufteilung_Erfassung.csv> <Fund_Splitting_alle_Fonds.xlsx> <ausgabeordner>

Ergebnis: <ausgabeordner>/01_lieferung.sql, 02_fonds.sql, 03_..._NN.sql (je max. ca. 120 KB).
Das Fund-Splitting-Excel muss nicht neu berechnet sein.
Die Dateien in Nummernfolge ausführen. Eine bereits geladene Lieferung (gleiches Datum + Dateiname)
wird zuerst gelöscht (ON DELETE CASCADE) und neu geladen.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app', 'analyse'))
import neon_daten  # noqa: E402

CHUNK = 120_000


def main(six, erf, fsx, out):
    os.makedirs(out, exist_ok=True)
    d = neon_daten.build(six, erf, fsx)
    l = d['lieferung']
    lief = f"(SELECT id FROM lieferung WHERE lieferdatum = '{l['lieferdatum']}' AND datei = '{l['datei']}')"
    files = []

    def write(name, sql):
        p = os.path.join(out, name)
        open(p, 'w', encoding='utf-8').write(sql)
        files.append(p)

    write('01_lieferung.sql',
          f"DELETE FROM lieferung WHERE lieferdatum = '{l['lieferdatum']}' AND datei = '{l['datei']}';\n"
          f"INSERT INTO lieferung (lieferdatum, datei, anzahl_fonds, anzahl_positionen) VALUES "
          f"('{l['lieferdatum']}', '{l['datei']}', {l['anzahl_fonds']}, {l['anzahl_positionen']});\n")
    write('02_fonds.sql', ins('fonds', d['fonds'], lief))
    chunks(write, '03_aufteilung', 'aufteilung', d['aufteilung'], lief)
    chunks(write, '04_fund_splitting', 'fund_splitting', d['fund_splitting'], lief)
    chunks(write, '05_position', 'position', d['position'], lief)
    print(f"{len(files)} Dateien in {out}: " + ', '.join(f"{k} {len(d[k])}" for k in ('fonds', 'aufteilung', 'fund_splitting', 'position')))


def ins(table, rows, lief):
    cols = [k for k in rows[0]]
    types = {'sort': 'int', 'zeile': 'int', 'nr': 'int', 'anzahl': 'int', 'anzahl_positionen': 'int',
             'gewicht': 'numeric', 'gewicht_gerundet': 'numeric', 'marktwert': 'numeric', 'fondsvermoegen': 'numeric',
             'total_gics': 'numeric', 'diverse': 'numeric', 'stichtag': 'date'}
    spec = ', '.join(f'{c} {types.get(c, "text")}' for c in cols)
    j = json.dumps(rows, ensure_ascii=False, separators=(',', ':'))
    assert '$J$' not in j
    return (f"INSERT INTO {table} (lieferung_id, {', '.join(cols)})\nSELECT {lief}, {', '.join('x.' + c for c in cols)}\n"
            f"FROM json_to_recordset($J${j}$J$::json) AS x({spec});\n")


def chunks(write, prefix, table, rows, lief):
    part, size, n = [], 0, 1
    for r in rows:
        s = len(json.dumps(r, ensure_ascii=False))
        if part and size + s > CHUNK:
            write(f'{prefix}_{n:02d}.sql', ins(table, part, lief)); part, size, n = [], 0, n + 1
        part.append(r); size += s
    if part:
        write(f'{prefix}_{n:02d}.sql', ins(table, part, lief))


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
