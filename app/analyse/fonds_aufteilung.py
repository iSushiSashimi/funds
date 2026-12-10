import pandas as pd, sys
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import common
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L

src, out_xlsx, out_csv = sys.argv[1:4]
df = common.read_six(src); common.check_columns(df); META = common.meta(src)
df['w'] = df.marketValueWeight.str.replace(',', '.').astype(float)
OHNE = 'OHNE'
def split(v):
    if not isinstance(v, str): return OHNE, 'Ohne Angabe'
    c, n = v.split(' : ', 1); return c.strip(), n.strip()

AK_DE = {'EQUITY':'Aktien','REAL_ESTATE':'Immobilien','CASH':'Liquidität','FIXED_INCOME':'Obligationen',
         'FUND':'Fonds','OTHER':'Sonstige'}
SEK = {'10':'Energy','15':'Materials','20':'Industrials','25':'Consumer Discretionary','30':'Consumer Staples',
       '35':'Health Care','40':'Financials','45':'Information Technology','50':'Communication Services',
       '55':'Utilities','60':'Real Estate'}
REG = {
 'Nordamerika': ['United States','Canada'],
 'Lateinamerika': ['Brazil','Mexico','Chile','Colombia'],
 'Europa': ['Switzerland','France','Germany','Netherlands','Ireland','United Kingdom','Spain','Italy','Finland',
            'Sweden','Belgium','Denmark','Luxembourg','Portugal','Austria','Norway','Greece','Poland',
            'Hungary','Iceland','Czechia','Romania','Turkey'],
 'Asien-Pazifik': ['China','Japan','India','Taiwan','South Korea','Australia','Hong Kong','Singapore','Malaysia',
                   'Thailand','New Zealand','Indonesia','Philippines'],
 'Naher Osten & Afrika': ['Saudi Arabia','South Africa','Israel','United Arab Emirates','Qatar','Kuwait'],
 'Offshore-Domizile': ['Cayman Islands','Bermuda','Jersey','Curacao','Liberia'],
}
C2R = {c: r for r, cs in REG.items() for c in cs}

d = pd.DataFrame({'isin': df.ISIN, 'fund': df.fundLongName,
                  'date': pd.to_datetime(df.supplierPortfolioValuationDate, format='%Y%m%d'),
                  'pos': df.positionInstrumentName, 'posisin': df.positionInstrumentISIN, 'w': df.w})
d[['akc','akn']] = [split(v) for v in df.positionSIXAssetClass]
d['akn'] = d.akc.map(lambda c: AK_DE.get(c, c))
# Währungen: nur die Liste der Fund-Splitting-Vorlage; CNY zählt zu HKD (Zeile «Hong Kong + China»), alles andere -> Risk Currency DIV
CCY_LIST = ['EUR','AUD','BRL','CAD','HKD','INR','JPY','NOK','ZAR','KRW','SGD','CHF','TWD','GBP','USD']
CCY_NAME = {'EUR':'Euro','AUD':'Australian Dollar','BRL':'Brazilian Real','CAD':'Canadian Dollar','HKD':'Hong Kong Dollar (inkl. CNY)',
            'INR':'Indian Rupee','JPY':'Yen','NOK':'Norwegian Krone','ZAR':'Rand','KRW':'Won','SGD':'Singapore Dollar',
            'CHF':'Swiss Franc','TWD':'New Taiwan Dollar','GBP':'Pound Sterling','USD':'US Dollar','DIV':'Risk Currency DIV'}
def ccy_map(v):
    c = split(v)[0]
    c = 'HKD' if c == 'CNY' else (c if c in CCY_LIST else 'DIV')
    return c, CCY_NAME[c]
d[['cc','cn']] = [ccy_map(v) for v in df.supplierQuotationCurrency]
d['ccy_orig'] = df.supplierQuotationCurrency.fillna('Ohne Angabe')
d[['lc','ln']] = [split(v) for v in df.positionIssuerDomicile]
UNMAPPED = sorted(set(d.ln) - {'Ohne Angabe'} - set(C2R))
if UNMAPPED: print('Hinweis: Länder ohne Regionszuordnung (-> Ohne Angabe):', ', '.join(UNMAPPED))
d['reg'] = d.ln.map(lambda n: C2R.get(n, 'Ohne Angabe'))
g = df.positionGICSSectorCode.str[:2]
d['gc'] = g.fillna(OHNE); d['gn'] = g.map(lambda c: SEK.get(c, 'Unbekannt') if isinstance(c, str) else None).fillna('Ohne GICS')

# ---------- dimension definitions ----------
DIMS = [  # name, code col, name col, data-sheet code column letter, fixed categories or None
 ('Anlageklasse','akc','akn','F',[(k, v) for k, v in AK_DE.items()]),
 ('Währung','cc','cn','H',[(c, CCY_NAME[c]) for c in CCY_LIST + ['DIV']]),
 ('Region','reg','reg','L',[(r, r) for r in REG] + [('Ohne Angabe','Ohne Angabe')]),
 ('Land','lc','ln','J',None),
 ('GICS-Sektor','gc','gn','M',[(k, v) for k, v in SEK.items()] + [(OHNE,'Ohne GICS')]),
]
funds = d.drop_duplicates('isin')[['isin','fund','date']].sort_values('isin')

def cats(sub, dim):
    name, cc, cn, col, fixed = dim
    keys = list(dict.fromkeys([cc, cn]))
    agg = sub.groupby(keys).w.agg(['sum','size']).reset_index()
    if fixed:
        m = {r[cc]: r for _, r in agg.iterrows()}
        return [(c, n, m[c]['sum'] if c in m else 0.0, int(m[c]['size']) if c in m else 0) for c, n in fixed]
    agg = agg.sort_values('sum', ascending=False)
    return [(r[cc], r[cn], r['sum'], int(r['size'])) for _, r in agg.iterrows()]

# ---------- workbook ----------
F = 'Arial'
HF = Font(name=F, bold=True, color='FFFFFF'); HFILL = PatternFill('solid', fgColor='1F3864')
SUBF = PatternFill('solid', fgColor='D9E1F2'); B = Font(name=F, bold=True); N = Font(name=F)
TOP = Border(top=Side(style='thin', color='1F3864'))
def hdr(ws, r, vals, c0=1):
    for j, v in enumerate(vals):
        c = ws.cell(r, c0 + j, v); c.font = HF; c.fill = HFILL
        c.alignment = Alignment(horizontal='left' if j < 2 else 'right', vertical='center', wrap_text=True)

wb = Workbook()
wa = wb.active; wa.title = 'Anleitung'
# data sheet first (needed for ranges)
wd = wb.create_sheet('Positionen')
dcols = ['Fonds-ISIN','Fondsname','Stichtag','Positionsname','Positions-ISIN','Anlageklasse-Code','Anlageklasse',
         'Währung-Code','Währung (Original SIX)','Land-Code','Land (Emittentendomizil)','Region','GICS-Sektor-Code','GICS-Sektor','Gewicht']
hdr(wd, 1, dcols)
for i, r in enumerate(d[['isin','fund','date','pos','posisin','akc','akn','cc','ccy_orig','lc','ln','reg','gc','gn','w']].itertuples(index=False), 2):
    for j, v in enumerate(r, 1):
        if isinstance(v, float) and pd.isna(v): v = None
        if j == 3: v = v.date()
        wd.cell(i, j, v)
    wd.cell(i, 3).number_format = 'DD.MM.YYYY'; wd.cell(i, 15).number_format = '0.0000%'
NR = len(d) + 1
for j, w in enumerate([15,50,11,36,15,14,13,12,22,10,22,22,12,24,10], 1): wd.column_dimensions[L(j)].width = w
wd.freeze_panes = 'A2'; wd.auto_filter.ref = f'A1:O{NR}'
R = lambda c: f'Positionen!${c}$2:${c}${NR}'

# ---------- Erfassung (long format) ----------
we = wb.create_sheet('Erfassung', 1)
ecols = ['Fonds-ISIN','Fondsname','Stichtag','Dimension','Code','Bezeichnung','Gewicht','Anzahl Positionen']
hdr(we, 1, ecols)
csv_rows = []; r = 2
for f in funds.itertuples(index=False):
    sub = d[d['isin'] == f.isin]
    for dim in DIMS:
        for code, name, wsum, n in cats(sub, dim):
            vals = [f.isin, f.fund, f.date.date(), dim[0], code, name,
                    f'=SUMIFS({R("O")},{R("A")},$A{r},{R(dim[3])},$E{r})',
                    f'=COUNTIFS({R("A")},$A{r},{R(dim[3])},$E{r})']
            for j, v in enumerate(vals, 1): we.cell(r, j, v)
            we.cell(r, 3).number_format = 'DD.MM.YYYY'; we.cell(r, 7).number_format = '0.00%'
            csv_rows.append([f.isin, f.fund, f.date.strftime('%d.%m.%Y'), dim[0], code, name, round(wsum*100, 4), n])
            r += 1
ER = r - 1
for j, w in enumerate([15,52,11,13,12,40,10,10], 1): we.column_dimensions[L(j)].width = w
we.freeze_panes = 'A2'; we.auto_filter.ref = f'A1:H{ER}'
pd.DataFrame(csv_rows, columns=['Fonds-ISIN','Fondsname','Stichtag','Dimension','Code','Bezeichnung','Gewicht in %','Anzahl Positionen']) \
  .to_csv(out_csv, sep=';', decimal=',', index=False, encoding='utf-8-sig')

# ---------- one sheet per fund ----------
for f in funds.itertuples(index=False):
    ws = wb.create_sheet(f.isin)
    sub = d[d['isin'] == f.isin]
    ws['A1'] = f.fund; ws['A1'].font = Font(name=F, bold=True, size=13)
    info = [('Fonds-ISIN', f.isin), ('Stichtag', f.date.date()),
            ('Fondswährung', df.loc[df.ISIN == f.isin, 'supplierPortfolioCurrency'].iloc[0].split(' : ')[0]),
            ('Anzahl Positionen', f'=COUNTIFS({R("A")},$B$2)')]
    for k, (a, b) in enumerate(info, 2):
        ws.cell(k, 1, a).font = B; ws.cell(k, 2, b)
    ws['B2'].font = N; ws['B3'].number_format = 'DD.MM.YYYY'; ws['B3'].alignment = Alignment(horizontal='left')
    ws['B5'].alignment = Alignment(horizontal='left')
    ws['A6'] = 'Die fünf Aufteilungen stehen nebeneinander (nach rechts scrollen): Anlageklasse | Währung | Region | Land | GICS-Sektor.'
    ws['A6'].font = Font(name=F, italic=True, color='595959')
    for b, dim in enumerate(DIMS):
        c0 = 1 + b * 5; r = 8
        CL = lambda k: L(c0 + k)
        c = ws.cell(r, c0, dim[0]); c.font = Font(name=F, bold=True, size=12); r += 1
        hdr(ws, r, ['Code', 'Bezeichnung', 'Gewicht', 'Positionen'], c0); r += 1
        first = r
        cl = cats(sub, dim); most_zero = sum(1 for x in cl if x[3] == 0) > len(cl) / 2
        for code, name, wsum, n in cl:
            if most_zero and n != 0:   # die meisten Werte 0 -> Zeilen mit Wert fein hellblau hinterlegen
                for k in range(4): ws.cell(r, c0 + k).fill = PatternFill('solid', fgColor='EAF2FC')
            ws.cell(r, c0, code); ws.cell(r, c0 + 1, name)
            ws.cell(r, c0 + 2, f'=SUMIFS({R("O")},{R("A")},$B$2,{R(dim[3])},${CL(0)}{r})').number_format = '0.00%'
            ws.cell(r, c0 + 3, f'=COUNTIFS({R("A")},$B$2,{R(dim[3])},${CL(0)}{r})')
            if n == 0:
                for k in range(4): ws.cell(r, c0 + k).font = Font(name=F, color='808080')
            r += 1
        ws.cell(r, c0 + 1, 'Total').font = B
        t = ws.cell(r, c0 + 2, f'=SUM({CL(2)}{first}:{CL(2)}{r-1})'); t.number_format = '0.00%'; t.font = B
        t = ws.cell(r, c0 + 3, f'=SUM({CL(3)}{first}:{CL(3)}{r-1})'); t.font = B
        for k in range(4): ws.cell(r, c0 + k).border = TOP; ws.cell(r, c0 + k).fill = SUBF
        for k, w in enumerate([13 if b else 18, 30, 10, 10, 3]): ws.column_dimensions[L(c0 + k)].width = w
    ws.freeze_panes = 'A11'

# ---------- Kontrolle ----------
wk = wb.create_sheet('Kontrolle')
hdr(wk, 1, ['Fonds-ISIN', 'Fondsname'] + [x[0] for x in DIMS] + ['Alle = 100 %?'])
for i, f in enumerate(funds.itertuples(index=False), 2):
    wk.cell(i, 1, f.isin); wk.cell(i, 2, f.fund)
    for j, dim in enumerate(DIMS, 3):
        c = wk.cell(i, j, f'=SUMIFS(Erfassung!$G$2:$G${ER},Erfassung!$A$2:$A${ER},$A{i},Erfassung!$D$2:$D${ER},{L(j)}$1)')
        c.number_format = '0.00%'
    wk.cell(i, 3 + len(DIMS), f'=IF(AND(' + ','.join(f'ABS({L(j)}{i}-1)<0.000001' for j in range(3, 3 + len(DIMS))) + '),"OK","PRÜFEN")')
for j, w in enumerate([15, 52, 13, 13, 13, 13, 13, 14], 1): wk.column_dimensions[L(j)].width = w

# ---------- Anleitung ----------
notes = [
 ('Fonds-Aufteilung nach Anlageklasse, Währung, Geografie und GICS-Sektor', Font(name=F, bold=True, size=14)),
 (f'Quelle: SIX «Fund Full Holdings», Lieferung {META["delivery"]} ({META["file"]}), {META["n_funds"]} Fonds, {META["n_pos"]} Positionen.', None),
 ('', None),
 ('Blätter', B),
 ('Erfassung – alle Aufteilungen aller Fonds in einer flachen Liste (eine Zeile = Fonds × Dimension × Kategorie). Für Import / Systemeingabe. Gleicher Inhalt als CSV-Datei.', None),
 ('<Fonds-ISIN> – ein Blatt pro Fonds; die fünf Aufteilungen stehen nebeneinander (Spalten A–D Anlageklasse, F–I Währung, K–N Region, P–S Land, U–X GICS-Sektor), jeweils mit Total. Für die manuelle Eingabe.', None),
 ('Kontrolle – Summe je Fonds und Dimension; muss überall 100 % ergeben.', None),
 ('Positionen – Rohdaten (alle Positionen mit abgeleiteten Merkmalen). Alle Werte werden per Formel daraus berechnet.', None),
 ('', None),
 ('Dimensionen und Quellfelder', B),
 ('Anlageklasse: SIX-Feld positionSIXAssetClass. Deutsche Bezeichnungen (Aktien, Immobilien, Liquidität …) von Claude übersetzt. Code = SIX-Code.', None),
 ('Währung: SIX-Feld supplierQuotationCurrency (Notierungswährung der Position), nur die 15 Währungen der Fund-Splitting-Vorlage: EUR, AUD, BRL, CAD, HKD, INR, JPY, NOK, ZAR, KRW, SGD, CHF, TWD, GBP, USD. CNY (Yuan) wird zu HKD gezählt (Vorlage: «Hong Kong + China»). Alle anderen Währungen und Positionen ohne Währung -> «Risk Currency DIV».', None),
 ('Land: SIX-Feld positionIssuerDomicile (Domizil des Emittenten). Code = SIX-Ländercode. Achtung: Domizil ≠ Risikoland (z. B. chinesische Firmen mit Sitz auf den Cayman Islands).', None),
 ('Region: von Claude aus dem Land abgeleitet (Zuordnung nach Kontinent, siehe unten). Keine offizielle Indexanbieter-Klassifikation. Offshore-Domizile (Cayman Islands, Bermuda, Jersey, Curacao, Liberia) separat, da diese Firmen ihr Geschäft meist anderswo haben.', None),
 ('GICS-Sektor: erste zwei Stellen von positionGICSSectorCode; Sektornamen gemäss GICS-Struktur ergänzt.', None),
 ('', None),
 ('Hinweise', B),
 ('Gewicht = Summe marketValueWeight (Anteil am Fondsvermögen). Cash-/Forderungspositionen können negativ sein.', None),
 ('«Ohne Angabe» / «Ohne GICS»: Feld in der Lieferung leer – v. a. Cash, Gebühren, Futures sowie China-A-Aktien ohne ISIN (keine SIX-Anreicherung von Domizil).', None),
 ('Anlageklasse, Währung und GICS-Sektor haben feste Kategorien (inkl. 0 %, grau), Land nur vorhandene Kategorien, absteigend nach Gewicht.', None),
 ('Feine Markierung: Sind in einem Block die meisten Werte 0, sind die Zeilen mit einem Wert hellblau hinterlegt (Nullzeilen grau).', None),
 (f'Stichtage der Fonds: {META["stichtage"]}.', None),
 ('', None),
 ('Regionenzuordnung (Annahme Claude)', B),
] + [(f'{reg}: ' + ', '.join(cs), None) for reg, cs in REG.items()]
for i, (t, fnt) in enumerate(notes, 1):
    c = wa.cell(i, 1, t); c.font = fnt or N
wa.column_dimensions['A'].width = 160
wb.calculation.fullCalcOnLoad = True  # Excel rechnet die Formeln beim Öffnen
wb.save(out_xlsx)
print('rows', ER - 1)
