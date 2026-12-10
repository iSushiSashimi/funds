"""Fonds-Analyse: SIX «Fund Full Holdings»-CSV hochladen, auswerten, Ergebnisse herunterladen.

Start:  streamlit run app.py
"""
import hashlib, io, os, sys, tempfile, zipfile

import pandas as pd
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'analyse'))
import common      # noqa: E402
import run_all     # noqa: E402

DEFAULT_TEMPLATE = os.path.join(HERE, 'vorlage', 'Fund_Splitting_Vorlage.xlsx')
RESULTS = [
    ('Fund_Splitting_alle_Fonds.xlsx', 'Fund Splitting nach Vorlage', 'Ein Reiter pro ISIN im Layout der Fund-Splitting-Vorlage.'),
    ('Fonds_Aufteilung_je_ISIN.pdf', 'PDF-Bericht', 'Titelseite, Fondsseiten, Statistiken, Grafiken, klickbare Links.'),
    ('Fonds_Aufteilung.xlsx', 'Fonds-Aufteilung (Excel)', 'Anlageklasse, Währung, Region, Land, GICS je Fonds.'),
    ('Fonds_Aufteilung_Erfassung.csv', 'Erfassungsliste (CSV)', 'Flache Liste für den Import in ein System.'),
    ('GICS_Statistik_je_Fonds.xlsx', 'GICS-Statistik (Excel)', 'Sektoren, Industriegruppen, Sub-Industrien.'),
]
MIME = {'.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.pdf': 'application/pdf', '.csv': 'text/csv'}
CCY_ORDER = ['EUR', 'AUD', 'BRL', 'CAD', 'HKD', 'INR', 'JPY', 'NOK', 'ZAR', 'KRW', 'SGD', 'CHF', 'TWD', 'GBP', 'USD', 'DIV']
SECTORS = ['Energy', 'Materials', 'Industrials', 'Consumer Discretionary', 'Consumer Staples', 'Health Care', 'Financials',
           'Information Technology', 'Communication Services', 'Utilities', 'Real Estate', 'Ohne GICS']
REGIONS = ['Nordamerika', 'Europa', 'Asien-Pazifik', 'Offshore-Domizile', 'Lateinamerika', 'Naher Osten & Afrika', 'Ohne Angabe']

st.set_page_config(page_title='Fonds-Analyse', page_icon='📊', layout='wide')


# ---------------------------------------------------------------- Hilfsfunktionen
def workdir(key):
    d = os.path.join(tempfile.gettempdir(), 'fonds_analyse', key)
    os.makedirs(d, exist_ok=True)
    return d


def fmt_pct(v):
    return '' if pd.isna(v) else f'{v:.2f} %'


def pivot(e, dim, order, short):
    p = e[e.Dimension == dim].pivot_table(index='Fonds-ISIN', columns='Bezeichnung' if dim != 'Währung' else 'Code',
                                         values='Gewicht in %', aggfunc='sum').fillna(0)
    cols = [c for c in order if c in p.columns] + [c for c in p.columns if c not in order]
    p = p[cols]
    p.insert(0, 'Fonds', [short.get(i, i) for i in p.index])
    return p


def styled(p, highlight_gt=None, col=None):
    num = [c for c in p.columns if c != 'Fonds']
    s = p.style.format({c: '{:.1f}' for c in num}).background_gradient(cmap='Blues', subset=num, vmin=0, vmax=60)
    if highlight_gt is not None and col in p.columns:
        s = s.map(lambda v: 'background-color:#F4B183;font-weight:600' if isinstance(v, float) and v > highlight_gt else '', subset=[col])
    return s


def zip_all(out):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for fn, _, _ in RESULTS:
            p = os.path.join(out, fn)
            if os.path.exists(p): z.write(p, fn)
    return buf.getvalue()


# ---------------------------------------------------------------- Seitenleiste
st.sidebar.title('📊 Fonds-Analyse')
st.sidebar.caption('Für SIX-Lieferungen «Fund Full Holdings» (CSV, Trennzeichen ;).')
up = st.sidebar.file_uploader('1. CSV-Datei mit Fonds-Daten', type=['csv'])
tpl = st.sidebar.file_uploader('2. Fund-Splitting-Vorlage (optional)', type=['xlsx'],
                               help='Ohne eigene Vorlage wird die mitgelieferte Fund_Splitting_Vorlage.xlsx verwendet.')
st.sidebar.divider()
st.sidebar.markdown('**Regeln der Auswertung**\n'
                    '- Währungen: nur die 15 Listenwährungen der Vorlage, CNY → HKD, Rest → *Risk Currency DIV*\n'
                    '- Land = Sitz des Emittenten; Regionen eigene Zuordnung\n'
                    '- GICS «Diverse» über 5 % wird orange markiert')

st.title('Fonds-Analyse')

if not up:
    st.info('Laden Sie links eine CSV-Datei mit Fonds-Daten hoch (SIX «Fund Full Holdings»). '
            'Danach starten Sie die Analyse und erhalten Excel-, CSV- und PDF-Ergebnisse zum Herunterladen.')
    st.stop()

# ---------------------------------------------------------------- Datei prüfen
data = up.getvalue()
key = hashlib.sha256(data + (tpl.getvalue() if tpl else b'')).hexdigest()[:16]
wd = workdir(key)
csv_path = os.path.join(wd, 'input.csv')
with open(csv_path, 'wb') as fh:
    fh.write(data)
tpl_path = DEFAULT_TEMPLATE
if tpl:
    tpl_path = os.path.join(wd, 'vorlage.xlsx')
    with open(tpl_path, 'wb') as fh:
        fh.write(tpl.getvalue())

try:
    df = common.read_six(csv_path)
    common.check_columns(df)
    meta = common.meta(csv_path)
except Exception as exc:  # klare Fehlermeldung statt Absturz
    st.error(f'Die Datei kann nicht gelesen werden: {exc}')
    st.stop()
meta['file'] = up.name
short = common.short_names(df)

c1, c2, c3, c4 = st.columns(4)
c1.metric('Lieferung', meta['delivery'])
c2.metric('Fonds', meta['n_funds'])
c3.metric('Positionen', f"{meta['n_pos']:,}".replace(',', "'"))
c4.metric('Stichtage', len(meta['stichtage'].split(', ')))
if meta['stichtage_differ']:
    st.caption(f"Hinweis: Die Stichtage der Fonds unterscheiden sich ({meta['stichtage']}).")

funds = (df.drop_duplicates('ISIN')[['ISIN', 'fundLongName', 'supplierPortfolioCurrency', 'supplierPortfolioValuationDate']]
         .assign(Kurzname=lambda x: x.ISIN.map(short),
                 Währung=lambda x: x.supplierPortfolioCurrency.str.split(' : ').str[0],
                 Stichtag=lambda x: pd.to_datetime(x.supplierPortfolioValuationDate, format='%Y%m%d', errors='coerce').dt.strftime('%d.%m.%Y'),
                 Positionen=lambda x: x.ISIN.map(df.ISIN.value_counts()))
         .rename(columns={'fundLongName': 'Fondsname'})[['ISIN', 'Kurzname', 'Fondsname', 'Währung', 'Stichtag', 'Positionen']]
         .sort_values('ISIN'))
with st.expander(f'Fonds in der Datei ({len(funds)})', expanded=False):
    st.dataframe(funds, hide_index=True, width='stretch')

# ---------------------------------------------------------------- Analyse
out = os.path.join(wd, 'ergebnis')
done = st.session_state.get('done') == key and os.path.exists(os.path.join(out, RESULTS[0][0]))
if st.button('▶ Analyse starten' if not done else '↻ Analyse neu starten', type='primary'):
    with st.status('Analyse läuft …', expanded=True) as status:
        log = run_all.run(csv_path, tpl_path, out, on_step=lambda k, label: st.write(f'{k + 1}/{len(run_all.STEPS)} · {label}'))
        ok = all(r['ok'] for r in log) and len(log) == len(run_all.STEPS)
        st.session_state['log'] = log
        if ok:
            st.session_state['done'] = key
            status.update(label=f"Analyse fertig ({sum(r['sec'] for r in log):.0f} s)", state='complete', expanded=False)
        else:
            st.session_state.pop('done', None)
            status.update(label='Analyse mit Fehler abgebrochen', state='error')
    done = st.session_state.get('done') == key

for r in st.session_state.get('log', []):
    if not r['ok']:
        st.error(f"Fehler im Schritt «{r['step']}»")
        st.code(r['err'] or r['out'])
    elif r['out'] and 'Hinweis' in r['out']:
        st.warning(r['out'])

if not done:
    st.stop()

# ---------------------------------------------------------------- Ergebnisse
e = pd.read_csv(os.path.join(out, 'Fonds_Aufteilung_Erfassung.csv'), sep=';', decimal=',', dtype={'Code': str})
st.success('Analyse abgeschlossen. Ergebnisse unten ansehen oder herunterladen.')

t_dl, t_ov, t_gics, t_ccy, t_reg, t_fund, t_charts = st.tabs(
    ['⬇ Downloads', 'Übersicht', 'GICS-Sektoren', 'Währungen', 'Regionen', 'Fonds im Detail', 'Grafiken'])

with t_dl:
    st.download_button('Alle Ergebnisse als ZIP', zip_all(out), file_name=f'Fonds_Analyse_{meta["delivery"].replace(".", "")}.zip',
                       mime='application/zip', type='primary')
    for fn, title, desc in RESULTS:
        p = os.path.join(out, fn)
        if not os.path.exists(p):
            continue
        a, b = st.columns([3, 1])
        a.markdown(f'**{title}**  \n{desc}')
        with open(p, 'rb') as fh:
            b.download_button('Herunterladen', fh.read(), file_name=fn, mime=MIME[os.path.splitext(fn)[1]], key=fn)
    st.caption('Die Excel-Dateien enthalten Formeln (Totale, Prüfungen); Excel berechnet sie beim Öffnen.')

with t_ov:
    g = pivot(e, 'GICS-Sektor', SECTORS, short)
    ov = funds.set_index('ISIN')[['Kurzname', 'Währung', 'Stichtag', 'Positionen']].copy()
    ov['Total GICS %'] = 100 - g.get('Ohne GICS', 0)
    ov['Diverse %'] = g.get('Ohne GICS', 0)
    st.dataframe(ov.style.format({'Total GICS %': '{:.2f}', 'Diverse %': '{:.2f}'})
                 .map(lambda v: 'background-color:#F4B183;font-weight:600' if isinstance(v, float) and v > 5 else '', subset=['Diverse %']),
                 width='stretch')
    st.caption('Diverse = keinem GICS-Sektor zugewiesen (Cash, Futures, Fonds, Titel ohne GICS-Code). Über 5 % orange markiert.')

with t_gics:
    g = pivot(e, 'GICS-Sektor', SECTORS, short).rename(columns={'Ohne GICS': 'Diverse'})
    st.dataframe(styled(g, 5, 'Diverse'), width='stretch')
    st.caption('Anteil in % des Fondsvermögens.')

with t_ccy:
    c = pivot(e, 'Währung', CCY_ORDER, short)
    st.dataframe(styled(c), width='stretch')
    st.caption('Notierungswährung; nur die 15 Listenwährungen. CNY zählt zu HKD, alle übrigen Währungen und Positionen ohne Währung zu DIV (Risk Currency DIV).')

with t_reg:
    rg = pivot(e, 'Region', REGIONS, short)
    st.dataframe(styled(rg), width='stretch')
    st.caption('Region nach Sitz des Emittenten (eigene Zuordnung). Offshore-Domizile: Cayman Islands, Bermuda, Jersey, Curacao, Liberia.')

with t_fund:
    isin = st.selectbox('Fonds', funds.ISIN.tolist(), format_func=lambda i: f'{i} · {short.get(i, i)}')
    sub = e[e['Fonds-ISIN'] == isin]
    st.markdown(f"**{funds.set_index('ISIN').loc[isin, 'Fondsname']}**")
    cols = st.columns(2)
    for k, d in enumerate(['GICS-Sektor', 'Anlageklasse', 'Währung', 'Region', 'Land']):
        t = sub[sub.Dimension == d][['Code', 'Bezeichnung', 'Anzahl Positionen', 'Gewicht in %']].copy()
        if d == 'GICS-Sektor':
            t['Bezeichnung'] = t['Bezeichnung'].replace({'Ohne GICS': 'Diverse (nicht zugewiesen)'})
        most_zero = (t['Anzahl Positionen'] == 0).sum() > len(t) / 2

        def hl(row, d=d, most_zero=most_zero):
            if d == 'GICS-Sektor' and row['Code'] == 'OHNE' and row['Gewicht in %'] > 5:
                return ['background-color:#F4B183;font-weight:600'] * len(row)
            if most_zero:
                return ['background-color:#EAF2FC'] * len(row) if row['Anzahl Positionen'] else ['color:#9a9a9a'] * len(row)
            return [''] * len(row)
        with cols[k % 2]:
            st.markdown(f'**{d}**')
            st.dataframe(t.style.apply(hl, axis=1).format({'Gewicht in %': '{:.2f}'}), hide_index=True, width='stretch')

with t_charts:
    gdir = os.path.join(out, '_grafiken')
    names = [('g_gics', 'GICS-Sektoren je Fonds'), ('g_region', 'Regionen je Fonds'), ('g_ccy', 'Währungen je Fonds'),
             ('g_strip', 'Verteilung der Positionsgewichte'), ('g_top10', 'Gewicht der 10 grössten Titel'),
             ('g_effn', 'Effektive Anzahl Titel'), ('g_cum', 'Konzentrationskurve'), ('g_overlap', 'Überschneidung der Fonds'),
             ('g_fx', 'Fremdwährungsanteil')]
    for n, title in names:
        p = os.path.join(gdir, f'{n}.png')
        if os.path.exists(p):
            st.markdown(f'**{title}**')
            st.image(p, width='stretch')
