"""Erzeugt SQL-Dateien, die eine SIX-Lieferung samt Ergebnissen in die Neon-Datenbank laden.

Aufruf:
  python3 export_neon.py <SIX.csv> <Fonds_Aufteilung_Erfassung.csv> <Fund_Splitting_alle_Fonds.xlsx> <ausgabeordner>

Ergebnis: <ausgabeordner>/01_lieferung.sql, 02_fonds.sql, 03_..._NN.sql (je max. ca. 120 KB).
Die Dateien in Nummernfolge ausführen. Eine bereits geladene Lieferung (gleiches Datum + Dateiname)
wird zuerst gelöscht (ON DELETE CASCADE) und neu geladen.
"""
import json, os, sys, datetime
import pandas as pd, openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app', 'analyse'))
import common  # noqa: E402

CHUNK = 120_000
BLOCKS = [(23, 26, 'Kategorie'), (30, 68, 'Risk Currency'), (73, 89, 'Region'), (91, 93, 'Region (Hilfszeilen)'), (97, 112, 'Sektor')]


def d(s):
    return datetime.datetime.strptime(s, '%d.%m.%Y').date().isoformat() if s else None


def split(code_label):
    if not isinstance(code_label, str) or not code_label.strip():
        return None, None
    c, _, l = code_label.partition(' : ')
    return c.strip(), (l.strip() or None)


def num(x):
    try:
        return None if x is None or (isinstance(x, float) and pd.isna(x)) else round(float(x), 10)
    except (TypeError, ValueError):
        return None


def main(six, erf, fsx, out):
    os.makedirs(out, exist_ok=True)
    m = common.meta(six)
    df = common.read_six(six)
    names = common.short_names(df)
    lief = f"(SELECT id FROM lieferung WHERE lieferdatum = '{d(m['delivery'])}' AND datei = '{m['file']}')"

    files = []

    def write(name, sql):
        p = os.path.join(out, name)
        open(p, 'w', encoding='utf-8').write(sql)
        files.append(p)

    write('01_lieferung.sql',
          f"DELETE FROM lieferung WHERE lieferdatum = '{d(m['delivery'])}' AND datei = '{m['file']}';\n"
          f"INSERT INTO lieferung (lieferdatum, datei, anzahl_fonds, anzahl_positionen) VALUES "
          f"('{d(m['delivery'])}', '{m['file']}', {m['n_funds']}, {m['n_pos']});\n")

    # Aufteilung (aus der Erfassungs-CSV)
    e = pd.read_csv(erf, sep=';', decimal=',', dtype={'Code': str}, encoding='utf-8-sig')
    e['sort'] = e.groupby(['Fonds-ISIN', 'Dimension']).cumcount() + 1
    gics = e[e['Dimension'] == 'GICS-Sektor']
    e.loc[(e['Dimension'] == 'GICS-Sektor') & (e['Code'] == 'OHNE'), 'Bezeichnung'] = 'Diverse (nicht zugewiesen)'

    # Fonds
    fonds = []
    for isin, g in df.groupby('ISIN', sort=False):
        r = g.iloc[0]
        gi = gics[gics['Fonds-ISIN'] == isin]
        tot = round(float(gi[gi['Code'] != 'OHNE']['Gewicht in %'].sum()), 6)
        fonds.append(dict(isin=isin, name=r['fundLongName'], kurzname=names.get(isin), valor=str(r['swissValorNumber']),
                          waehrung=split(r['supplierPortfolioCurrency'])[0],
                          stichtag=pd.to_datetime(str(r['supplierPortfolioValuationDate']), format='%Y%m%d').date().isoformat(),
                          anzahl_positionen=len(g), fondsvermoegen=num(pd.to_numeric(str(r['portfolioTotalMarketValue']).replace(',', '.'), errors='coerce')),
                          total_gics=tot, diverse=round(100 - tot, 6)))
    write('02_fonds.sql', ins('fonds', fonds, lief))

    auf = [dict(isin=r['Fonds-ISIN'], dimension=r['Dimension'], sort=int(r['sort']), code=r['Code'], bezeichnung=r['Bezeichnung'],
                gewicht=num(r['Gewicht in %']), anzahl=int(r['Anzahl Positionen'])) for _, r in e.iterrows()]
    chunks(write, '03_aufteilung', 'aufteilung', auf, lief)

    # Fund Splitting (aus dem Excel, berechnete Werte)
    wb = openpyxl.load_workbook(fsx, data_only=True)
    fs = []
    for isin in [f['isin'] for f in fonds]:
        ws = wb[isin]
        for a, b, block in BLOCKS:
            for z in range(a, b + 1):
                v = [ws.cell(z, c).value for c in range(1, 8)]
                if v[1] is None and v[0] is None:
                    continue
                fs.append(dict(isin=isin, block=block, zeile=z, feld=v[0], bezeichnung=v[1], split_code=v[2],
                               gewicht=num(v[3]), gewicht_gerundet=num(v[6])))
        if ws['D43'].value is None:
            raise SystemExit('Fund_Splitting-Datei ohne berechnete Werte: zuerst in Excel/LibreOffice neu berechnen und speichern.')
    chunks(write, '04_fund_splitting', 'fund_splitting', fs, lief)

    # Positionen
    pos = []
    for isin, g in df.groupby('ISIN', sort=False):
        for i, (_, r) in enumerate(g.iterrows(), 1):
            gc, gl = split(r.get('positionGICSSectorCode'))
            ak, _ = split(r.get('positionSIXAssetClass'))
            la, _ = split(r.get('positionIssuerDomicile'))
            w = pd.to_numeric(str(r['marketValueWeight']).replace(',', '.'), errors='coerce')
            mv = pd.to_numeric(str(r['marketValueInPortfolioCurrency']).replace(',', '.'), errors='coerce')
            pos.append(dict(isin=isin, nr=i, instrument=nz(r.get('positionInstrumentName')), instrument_isin=nz(r.get('positionInstrumentISIN')),
                            anlageklasse=ak, waehrung=nz(r.get('supplierQuotationCurrency')), land=nz(r.get('positionIssuerDomicile')),
                            gics_code=gc, gics_bezeichnung=gl, gewicht=num(w * 100 if pd.notna(w) else None), marktwert=num(mv)))
    chunks(write, '05_position', 'position', pos, lief)
    print(f"{len(files)} Dateien in {out}: fonds {len(fonds)}, aufteilung {len(auf)}, fund_splitting {len(fs)}, position {len(pos)}")


def nz(x):
    return None if x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip() == '' else str(x).strip()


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
