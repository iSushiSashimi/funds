"""Bereitet eine SIX-Lieferung samt Ergebnissen für die Neon-Datenbank auf (Tabellen lieferung, fonds,
aufteilung, fund_splitting, position). Wird von db/export_neon.py (SQL-Dateien) und von der Web-Seite
(Speichern über die Data-API-Funktion lieferung_laden) verwendet.

Das Fund-Splitting-Excel muss nicht neu berechnet sein: Formeln der Form =100-SUM(..)+SUM(..) werden hier
ausgewertet."""
import datetime, json, re
import pandas as pd, openpyxl
from openpyxl.utils import range_boundaries
import common

BLOCKS = [(23, 26, 'Kategorie'), (30, 68, 'Risk Currency'), (73, 89, 'Region'), (91, 93, 'Region (Hilfszeilen)'), (97, 112, 'Sektor')]
_F = re.compile(r'([+-]?)\s*(SUM\(([A-Z]+\d+):([A-Z]+\d+)\)|\d+(?:\.\d+)?)')


def _iso(s):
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


def nz(x):
    return None if x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip() == '' else str(x).strip()


def _value(ws, ref, depth=0):
    """Zellwert; einfache Summen-Formeln werden ausgewertet."""
    v = ws[ref].value
    if not (isinstance(v, str) and v.startswith('=')):
        return v
    if depth > 5:
        raise ValueError(f'Formel zu tief verschachtelt: {ref}')
    body = v[1:].replace(' ', '')
    parts = _F.findall(body)
    if ''.join(s + t for s, t, _, _ in parts) != body:
        raise ValueError(f'Formel nicht unterstützt in {ws.title}!{ref}: {v}')
    total = 0.0
    for sign, term, a, b in parts:
        if a:
            c1, r1, c2, r2 = range_boundaries(f'{a}:{b}')
            x = sum(float(_value(ws, ws.cell(r, c).coordinate, depth + 1) or 0) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1))
        else:
            x = float(term)
        total += -x if sign == '-' else x
    return total


def build(six, erf, fsx, datei=None):
    """Alle Zeilen als dict. six = SIX-CSV, erf = Erfassungs-CSV, fsx = Fund-Splitting-Excel, datei = Original-Dateiname."""
    m = common.meta(six)
    df = common.read_six(six)
    names = common.short_names(df)
    lieferung = dict(lieferdatum=_iso(m['delivery']), datei=datei or m['file'], anzahl_fonds=int(m['n_funds']), anzahl_positionen=int(m['n_pos']))
    if not lieferung['lieferdatum']:
        raise ValueError('Lieferdatum fehlt in der Datei (Kopfzeile der SIX-Lieferung).')

    e = pd.read_csv(erf, sep=';', decimal=',', dtype={'Code': str}, encoding='utf-8-sig')
    e['sort'] = e.groupby(['Fonds-ISIN', 'Dimension']).cumcount() + 1
    gics = e[e['Dimension'] == 'GICS-Sektor']
    e.loc[(e['Dimension'] == 'GICS-Sektor') & (e['Code'] == 'OHNE'), 'Bezeichnung'] = 'Diverse (nicht zugewiesen)'

    fonds = []
    for isin, g in df.groupby('ISIN', sort=False):
        r = g.iloc[0]
        gi = gics[gics['Fonds-ISIN'] == isin]
        tot = round(float(gi[gi['Code'] != 'OHNE']['Gewicht in %'].sum()), 6)
        st = pd.to_datetime(str(r['supplierPortfolioValuationDate']), format='%Y%m%d', errors='coerce')
        fonds.append(dict(isin=isin, name=nz(r['fundLongName']), kurzname=names.get(isin), valor=nz(str(r['swissValorNumber'])),
                          waehrung=split(r['supplierPortfolioCurrency'])[0],
                          stichtag=None if pd.isna(st) else st.date().isoformat(),
                          anzahl_positionen=int(len(g)),
                          fondsvermoegen=num(pd.to_numeric(str(r['portfolioTotalMarketValue']).replace(',', '.'), errors='coerce')),
                          total_gics=tot, diverse=round(100 - tot, 6)))

    auf = [dict(isin=r['Fonds-ISIN'], dimension=r['Dimension'], sort=int(r['sort']), code=nz(r['Code']), bezeichnung=nz(r['Bezeichnung']),
                gewicht=num(r['Gewicht in %']), anzahl=int(r['Anzahl Positionen'])) for _, r in e.iterrows()]

    wb = openpyxl.load_workbook(fsx)
    fs = []
    for isin in [f['isin'] for f in fonds]:
        ws = wb[isin]
        for a, b, block in BLOCKS:
            for z in range(a, b + 1):
                feld, bez = ws.cell(z, 1).value, ws.cell(z, 2).value
                if feld is None and bez is None:
                    continue
                fs.append(dict(isin=isin, block=block, zeile=z, feld=nz(feld), bezeichnung=nz(bez), split_code=nz(ws.cell(z, 3).value),
                               gewicht=num(_value(ws, f'D{z}')), gewicht_gerundet=num(_value(ws, f'G{z}'))))

    pos = []
    for isin, g in df.groupby('ISIN', sort=False):
        for i, (_, r) in enumerate(g.iterrows(), 1):
            gc, gl = split(r.get('positionGICSSectorCode'))
            ak, _ = split(r.get('positionSIXAssetClass'))
            w = pd.to_numeric(str(r['marketValueWeight']).replace(',', '.'), errors='coerce')
            mv = pd.to_numeric(str(r['marketValueInPortfolioCurrency']).replace(',', '.'), errors='coerce')
            pos.append(dict(isin=isin, nr=i, instrument=nz(r.get('positionInstrumentName')), instrument_isin=nz(r.get('positionInstrumentISIN')),
                            anlageklasse=ak, waehrung=nz(r.get('supplierQuotationCurrency')), land=nz(r.get('positionIssuerDomicile')),
                            gics_code=gc, gics_bezeichnung=gl, gewicht=num(w * 100 if pd.notna(w) else None), marktwert=num(mv)))
    return dict(lieferung=lieferung, fonds=fonds, aufteilung=auf, fund_splitting=fs, position=pos)


def build_json(six, erf, fsx, datei=None):
    return json.dumps(build(six, erf, fsx, datei), ensure_ascii=False, separators=(',', ':'))
