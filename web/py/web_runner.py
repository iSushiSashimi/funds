"""Führt die Auswertungen im Browser (Pyodide) aus und liefert Ergebnisse für die Web-Oberfläche."""
import base64, contextlib, glob, html, io, json, os, runpy, sys

HERE = '/app'
STEPS = [
    ('Fund Splitting (Vorlage)', 'fund_splitting.py', lambda c, t, o: [c, t, f'{o}/Fund_Splitting_alle_Fonds.xlsx']),
    ('Fonds-Aufteilung (Excel + CSV)', 'fonds_aufteilung.py', lambda c, t, o: [c, f'{o}/Fonds_Aufteilung.xlsx', f'{o}/Fonds_Aufteilung_Erfassung.csv']),
    ('GICS-Statistik', 'gics_statistik.py', lambda c, t, o: [c, f'{o}/GICS_Statistik_je_Fonds.xlsx']),
    ('PDF mit Statistiken und Grafiken', 'pdf_je_isin.py', lambda c, t, o: [c, f'{o}/Fonds_Aufteilung_Erfassung.csv', f'{o}/Fonds_Aufteilung_je_ISIN.pdf']),
]
RESULT_FILES = ['Fund_Splitting_alle_Fonds.xlsx', 'Fonds_Aufteilung_je_ISIN.pdf', 'Fonds_Aufteilung.xlsx',
                'Fonds_Aufteilung_Erfassung.csv', 'GICS_Statistik_je_Fonds.xlsx']
CCY_ORDER = ['EUR', 'AUD', 'BRL', 'CAD', 'HKD', 'INR', 'JPY', 'NOK', 'ZAR', 'KRW', 'SGD', 'CHF', 'TWD', 'GBP', 'USD', 'DIV']
SECTORS = ['Energy', 'Materials', 'Industrials', 'Consumer Discretionary', 'Consumer Staples', 'Health Care', 'Financials',
           'Information Technology', 'Communication Services', 'Utilities', 'Real Estate', 'Ohne GICS']
REGIONS = ['Nordamerika', 'Europa', 'Asien-Pazifik', 'Offshore-Domizile', 'Lateinamerika', 'Naher Osten & Afrika', 'Ohne Angabe']
CHARTS = [('g_gics', 'GICS-Sektoren je Fonds'), ('g_region', 'Regionen je Fonds'), ('g_ccy', 'Währungen je Fonds'),
          ('g_strip', 'Verteilung der Positionsgewichte'), ('g_top10', 'Gewicht der 10 grössten Titel'),
          ('g_effn', 'Effektive Anzahl Titel'), ('g_cum', 'Konzentrationskurve'), ('g_overlap', 'Überschneidung der Fonds'),
          ('g_fx', 'Fremdwährungsanteil')]

if HERE not in sys.path:
    sys.path.insert(0, HERE)


def inspect(csv_path):
    """Datei prüfen und Kennzahlen für die Vorschau liefern."""
    import common, pandas as pd
    df = common.read_six(csv_path)
    common.check_columns(df)
    meta = common.meta(csv_path)
    short = common.short_names(df)
    f = df.drop_duplicates('ISIN').sort_values('ISIN')
    rows = [{'isin': r.ISIN, 'short': short[r.ISIN], 'name': r.fundLongName,
             'ccy': str(r.supplierPortfolioCurrency).split(' : ')[0],
             'date': pd.to_datetime(r.supplierPortfolioValuationDate, format='%Y%m%d', errors='coerce').strftime('%d.%m.%Y'),
             'pos': int((df.ISIN == r.ISIN).sum())} for r in f.itertuples(index=False)]
    return json.dumps({'meta': meta, 'funds': rows})


def run(csv_path, tpl_path, out, step):
    """Einen Schritt ausführen (0..3). Rückgabe: Ausgabe (Hinweise) als Text; Fehler werden geworfen."""
    label, script, args = STEPS[step]
    os.makedirs(out, exist_ok=True)
    buf = io.StringIO()
    old = sys.argv
    sys.argv = [script, *args(csv_path, tpl_path, out)]
    try:
        with contextlib.redirect_stdout(buf):
            runpy.run_path(os.path.join(HERE, script), run_name='__main__')
    finally:
        sys.argv = old
    return buf.getvalue()


def _cell(v, vmax=60, hi=None):
    if v is None or v != v:
        return '<td></td>'
    if hi is not None and v > hi:
        return f'<td class="num hi">{v:.1f}</td>'
    a = max(0.0, min(v / vmax, 1.0)) * 0.85
    color = '#fff' if a > 0.55 else 'inherit'
    return f'<td class="num" style="background:rgba(37,125,224,{a:.2f});color:{color}">{v:.1f}</td>' if v else '<td class="num zero">–</td>'


def _matrix(e, dim, order, short, col_label='Bezeichnung', rename=None, hi_col=None):
    sub = e[e.Dimension == dim]
    p = sub.pivot_table(index='Fonds-ISIN', columns=col_label, values='Gewicht in %', aggfunc='sum').fillna(0)
    cols = [c for c in order if c in p.columns] + [c for c in p.columns if c not in order]
    head = ''.join(f'<th>{html.escape((rename or {}).get(c, c))}</th>' for c in cols)
    body = ''
    for isin in p.index:
        cells = ''.join(_cell(p.loc[isin, c], hi=5 if c == hi_col else None) for c in cols)
        body += f'<tr><th class="fund"><span>{html.escape(short.get(isin, isin))}</span><small>{isin}</small></th>{cells}</tr>'
    return f'<table class="mx"><thead><tr><th>Fonds</th>{head}</tr></thead><tbody>{body}</tbody></table>'


def _detail(e, isin):
    out = ''
    for d in ['GICS-Sektor', 'Anlageklasse', 'Währung', 'Region', 'Land']:
        t = e[(e['Fonds-ISIN'] == isin) & (e.Dimension == d)]
        most_zero = (t['Anzahl Positionen'] == 0).sum() > len(t) / 2
        rows = ''
        for r in t.itertuples(index=False):
            name = 'Diverse (nicht zugewiesen)' if (d == 'GICS-Sektor' and r.Code == 'OHNE') else r.Bezeichnung
            w, n = r[6], int(r[7])
            cls = ''
            if d == 'GICS-Sektor' and r.Code == 'OHNE' and w > 5:
                cls = 'hi'
            elif most_zero:
                cls = 'mark' if n else 'zero'
            rows += (f'<tr class="{cls}"><td>{html.escape(str(r.Code))}</td><td>{html.escape(str(name))}</td>'
                     f'<td class="num">{n}</td><td class="num">{w:.2f} %</td></tr>')
        tot = t['Gewicht in %'].sum()
        out += (f'<div class="dt"><h4>{d}</h4><table class="list"><thead><tr><th>Code</th><th>Bezeichnung</th>'
                f'<th class="num">Pos.</th><th class="num">Gewicht</th></tr></thead><tbody>{rows}</tbody>'
                f'<tfoot><tr><td></td><td>Total</td><td class="num">{int(t["Anzahl Positionen"].sum())}</td>'
                f'<td class="num">{tot:.2f} %</td></tr></tfoot></table></div>')
    return out


def summary(csv_path, out):
    """HTML-Bausteine, Grafiken (PNG base64) und die Liste der Ergebnisdateien."""
    import common, pandas as pd
    df = common.read_six(csv_path)
    short = common.short_names(df)
    e = pd.read_csv(f'{out}/Fonds_Aufteilung_Erfassung.csv', sep=';', decimal=',', dtype={'Code': str})
    g = e[e.Dimension == 'GICS-Sektor'].pivot_table(index='Fonds-ISIN', columns='Bezeichnung', values='Gewicht in %', aggfunc='sum').fillna(0)
    ov = ''
    for isin in sorted(g.index):
        div = float(g.loc[isin].get('Ohne GICS', 0.0))
        cls = ' class="num hi"' if div > 5 else ' class="num"'
        ov += (f'<tr><td>{isin}</td><td>{html.escape(short.get(isin, isin))}</td>'
               f'<td class="num">{100 - div:.2f}</td><td{cls}>{div:.2f}</td></tr>')
    overview = ('<table class="list"><thead><tr><th>ISIN</th><th>Fonds</th><th class="num">Total GICS %</th>'
                f'<th class="num">Diverse %</th></tr></thead><tbody>{ov}</tbody></table>')
    charts = []
    for n, title in CHARTS:
        p = f'{out}/_grafiken/{n}.png'
        if os.path.exists(p):
            with open(p, 'rb') as fh:
                charts.append({'title': title, 'png': base64.b64encode(fh.read()).decode()})
    return json.dumps({
        'overview': overview,
        'gics': _matrix(e, 'GICS-Sektor', SECTORS, short, rename={'Ohne GICS': 'Diverse'}, hi_col='Ohne GICS'),
        'ccy': _matrix(e, 'Währung', CCY_ORDER, short, col_label='Code'),
        'region': _matrix(e, 'Region', REGIONS, short),
        'details': {isin: _detail(e, isin) for isin in sorted(e['Fonds-ISIN'].unique())},
        'names': {isin: short.get(isin, isin) for isin in sorted(e['Fonds-ISIN'].unique())},
        'charts': charts,
        'files': [f for f in RESULT_FILES if os.path.exists(f'{out}/{f}')],
    })
