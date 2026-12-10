import pandas as pd, sys, math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import common
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L

src, tpl, out = sys.argv[1:4]
df = common.read_six(src); common.check_columns(df); META = common.meta(src)
df['w'] = df.marketValueWeight.str.replace(',', '.').astype(float) * 100
code = lambda v: v.split(' : ', 1)[0].strip() if isinstance(v, str) else None
name = lambda v: v.split(' : ', 1)[1].strip() if isinstance(v, str) else None
df['ak'] = df.positionSIXAssetClass.map(code)
df['ccy'] = df.supplierQuotationCurrency.map(code)
df['land'] = df.positionIssuerDomicile.map(name)
df['gics'] = df.positionGICSSectorCode.str[:2]

# ---------------- Zuordnungen (Zeilen der Vorlage) ----------------
CAT = {'CASH': 23, 'FIXED_INCOME': 24, 'EQUITY': 25, 'OTHER': 26, 'FUND': 26, 'REAL_ESTATE': 26}
CORE = {30: 'EUR', 31: 'AUD', 32: 'BRL', 33: 'CAD', 34: 'CNY', 35: 'HKD', 37: 'INR', 38: 'JPY', 39: 'NOK', 40: 'ZAR',
        41: 'KRW', 42: 'SGD', 43: 'CHF', 44: 'TWD', 45: 'GBP', 46: 'USD'}
INFO = {48: 'ARS', 49: 'CLP', 50: 'COP', 51: 'DKK', 52: 'HUF', 53: 'IDR', 54: 'ILS', 55: 'MYR', 56: 'MXN', 57: 'NZD',
        59: 'PKR', 60: 'PEN', 61: 'PHP', 62: 'PLN', 63: 'RUB', 64: 'SEK', 65: 'THB', 66: 'TRY', 67: 'VEF', 68: 'VND'}
CCY_ROW = {v: k for k, v in {**CORE, **INFO}.items()}
def ccy_row(c): return CCY_ROW.get(c, 58)   # nicht gelistet / ohne Angabe -> Other Countries (Teil von DIV)

REG_COUNTRY = {
 76: ['Switzerland'],
 77: ['France','Germany','Netherlands','Ireland','Spain','Italy','Finland','Belgium','Luxembourg','Portugal','Austria','Greece'],
 78: ['United Kingdom'],
 79: ['Israel','Saudi Arabia','United Arab Emirates','Qatar','Kuwait'],
 80: ['United States'],
 81: ['Australia','New Zealand'],
 82: ['Brazil','Mexico','Chile','Colombia'],
 83: ['Poland','Hungary','Czechia','Romania','Turkey'],
 84: ['South Africa'],
 85: ['Japan'],
 87: ['China','India','Taiwan','South Korea','Hong Kong','Singapore','Malaysia','Thailand','Indonesia','Philippines'],
 88: ['Sweden','Denmark','Norway','Iceland'],
 89: ['Canada'],
}
C2REG = {c: r for r, cs in REG_COUNTRY.items() for c in cs}
OFFSHORE = {'Cayman Islands', 'Bermuda', 'Jersey', 'Curacao', 'Liberia'}
CCY2REG = {'USD': 80, 'GBP': 78, 'EUR': 77, 'CHF': 76, 'CAD': 89, 'AUD': 81, 'NZD': 81, 'JPY': 85,
           'NOK': 88, 'SEK': 88, 'DKK': 88, 'ISK': 88, 'BRL': 82, 'MXN': 82, 'CLP': 82, 'COP': 82, 'ZAR': 84,
           'SAR': 79, 'AED': 79, 'QAR': 79, 'KWD': 79, 'ILS': 79, 'PLN': 83, 'HUF': 83, 'CZK': 83, 'RON': 83, 'TRY': 83,
           **{c: 87 for c in ['HKD','CNY','CNH','TWD','KRW','SGD','INR','IDR','MYR','THB','PHP']}}
ASIA_DEV_C = {'Hong Kong', 'Singapore', 'South Korea', 'Taiwan'}; ASIA_DEV_CCY = {'TWD', 'KRW', 'SGD'}
EUROPE_EX_EURO = {76, 88}
SEC = {'25': 100, '30': 101, '10': 103, '40': 104, '60': 105, '35': 106, '20': 107, '45': 108, '15': 109, '50': 111, '55': 112}

def region(r):
    if r.ak in ('CASH',): return 73, ''
    if r.ak == 'FIXED_INCOME': return 74, ''
    if r.ak in ('OTHER', 'FUND'): return 75, ''
    if isinstance(r.land, str) and r.land not in OFFSHORE:
        return C2REG.get(r.land, 86), 'Land'
    if r.ccy in CCY2REG: return CCY2REG[r.ccy], 'Währung (Offshore/ohne Land)'
    return 86, 'nicht zuordenbar'
def asia_sub(r, reg):
    if reg != 87: return None
    if isinstance(r.land, str) and r.land not in OFFSHORE: return 'dev' if r.land in ASIA_DEV_C else 'emrg'
    return 'dev' if r.ccy in ASIA_DEV_CCY else 'emrg'
def sector(r):
    if r.ak == 'CASH': return 97
    if r.ak == 'FIXED_INCOME': return 98
    if r.ak in ('OTHER', 'FUND'): return 99
    if isinstance(r.gics, str) and r.gics in SEC: return SEC[r.gics]
    return 105 if r.ak == 'REAL_ESTATE' else 102

df['catRow'] = df.ak.map(lambda a: CAT.get(a, 26))
df['ccyRow'] = df.ccy.map(ccy_row)
rr = [region(r) for r in df.itertuples()]
df['regRow'] = [x[0] for x in rr]; df['regBasis'] = [x[1] for x in rr]
df['asia'] = [asia_sub(r, g) for r, g in zip(df.itertuples(), df.regRow)]
df['secRow'] = [sector(r) for r in df.itertuples()]

def rnd(v): return math.floor(v * 10 + 0.5) / 10
def lr_round(vals, fixed=()):
    """Rundet auf 1 Nachkommastelle, Summe = Summe der Werte (gerundet); 'fixed' werden kaufmaennisch gerundet."""
    target = round(sum(vals) * 10)
    out = [None] * len(vals); free = [i for i in range(len(vals)) if i not in fixed]
    for i in fixed: out[i] = round(rnd(vals[i]) * 10)
    t = {i: vals[i] * 10 for i in free}; base = {i: math.floor(t[i]) for i in free}
    k = int(target - sum(out[i] for i in fixed) - sum(base.values()))
    for i in sorted(free, key=lambda i: t[i] - base[i], reverse=True)[:k]: base[i] += 1
    for i in free: out[i] = base[i]
    return [o / 10 for o in out]

# ---------------- Arbeitsmappe ----------------
wb = load_workbook(tpl)
base = wb['Tabelle1']
TF = base['A4'].font
funds = df.drop_duplicates('ISIN').sort_values('ISIN')
summary = []
for f in funds.itertuples(index=False):
    ws = wb.copy_worksheet(base); ws.title = f.ISIN
    for col, dim in base.column_dimensions.items(): ws.column_dimensions[col].width = dim.width
    # Beispielwerte entfernen
    ws['C1'] = None
    for r in range(4, 20): ws.cell(r, 3).value = None
    for r in range(23, 114):
        for c in range(4, 12):
            if (r, c) != (46, 10): ws.cell(r, c).value = None
    sub = df[df.ISIN == f.ISIN]
    W = lambda col, row: round(sub.loc[sub[col] == row, 'w'].sum(), 5)
    # Stammdaten
    ws['C4'] = f.fundLongName; ws['C5'] = f.ISIN; ws['C6'] = f.swissValorNumber
    ws['C18'] = name(f.supplierPortfolioCurrency)
    ws['C19'] = pd.to_datetime(f.supplierPortfolioValuationDate).to_pydatetime(); ws['C19'].number_format = 'DD.MM.YYYY'
    ws['C19'].alignment = Alignment(horizontal='left')

    def put(row, d, cols='DEFG', g=None):
        if 'D' in cols: ws[f'D{row}'] = d
        if 'E' in cols: ws[f'E{row}'] = d
        if 'F' in cols: ws[f'F{row}'] = d
        if 'G' in cols and g is not None: ws[f'G{row}'] = g
    # --- AA PM Category
    rows = [23, 24, 25, 26]; vals = [W('catRow', r) for r in rows]; gs = lr_round(vals, fixed=(0, 1))
    for r, v, g in zip(rows, vals, gs): put(r, v, 'DEG', g)
    for c in 'DEG': ws[f'{c}27'] = f'=SUM({c}23:{c}26)'
    # --- AA Risk Currency
    core = [30, 31, 32, 33, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46]
    cv = {r: W('ccyRow', r) for r in CORE}; cv[36] = round(cv[34] + cv[35], 5)
    info = {r: W('ccyRow', r) for r in list(INFO) + [58]}
    div = 100 - sum(cv[r] for r in core)
    gs = lr_round([cv[r] for r in core] + [div])
    for r, g in zip(core, gs[:-1]): put(r, cv[r], 'DEFG', g)
    put(34, cv[34], 'D'); put(35, cv[35], 'D')
    for c in 'DEF': ws[f'{c}47'] = f'=100-SUM({c}30:{c}33)-SUM({c}36:{c}46)'
    ws['G47'] = gs[-1]
    for r, v in info.items(): ws[f'D{r}'] = v; ws[f'G{r}'] = 0
    ws['I47'] = '=SUM(D48:D68)'; ws['J47'] = '=D47-I47'; ws['K47'] = '=IF(ABS(J47)<0.01,"OK","PRÜFEN")'
    for c in 'DEFG': ws[f'{c}69'] = f'=SUM({c}30:{c}33)+SUM({c}36:{c}47)'
    ws['H69'] = '=IF(ABS(G69-100)<0.0001,"OK","PRÜFEN")'
    # --- AA PM Region
    rrows = list(range(73, 90)); rv = {r: W('regRow', r) for r in rrows if r != 86}
    rv[86] = 100 - sum(rv.values())
    gs = lr_round([rv[r] for r in rrows], fixed=(0, 1))
    for r, g in zip(rrows, gs):
        if r == 86:
            for c in 'DE': ws[f'{c}86'] = f'=100-SUM({c}73:{c}85)-SUM({c}87:{c}89)'
            ws['F86'] = '=100-SUM(E73:E75)-SUM(F76:F85)-SUM(F87:F89)'
            ws['G86'] = g
        else: put(r, rv[r], 'DEG' if r <= 75 else 'DEFG', g)
    for c in 'DEG': ws[f'{c}90'] = f'=SUM({c}73:{c}89)'
    ws['F90'] = '=SUM(E73:E75)+SUM(F76:F89)'
    ws['H90'] = '=IF(ABS(G90-100)<0.0001,"OK","PRÜFEN")'
    a_dev = round(sub.loc[sub.asia == 'dev', 'w'].sum(), 5); a_em = round(sub.loc[sub.asia == 'emrg', 'w'].sum(), 5)
    exe = round(sum(rv[r] for r in EUROPE_EX_EURO), 5)
    for r, v in ((91, a_dev), (92, a_em), (93, exe)): ws[f'D{r}'] = v; ws[f'E{r}'] = v
    # --- AA MSCI Sector
    srows = list(range(97, 113)); sv = {r: W('secRow', r) for r in srows if r != 102}
    sv[102] = 100 - sum(sv.values())
    gs = lr_round([sv[r] for r in srows], fixed=(0, 1))
    for r, g in zip(srows, gs):
        if r == 102:
            for c in 'DE': ws[f'{c}102'] = f'=100-SUM({c}97:{c}101)-SUM({c}103:{c}112)'
            ws['F102'] = '=100-SUM(E97:E99)-SUM(F100:F101)-SUM(F103:F112)'
            ws['G102'] = g
        else: put(r, sv[r], 'DEG' if r <= 99 else 'DEFG', g)
    for c in 'DEG': ws[f'{c}113'] = f'=SUM({c}97:{c}112)'
    ws['F113'] = '=SUM(E97:E99)+SUM(F100:F112)'
    ws['H113'] = '=IF(ABS(G113-100)<0.0001,"OK","PRÜFEN")'
    summary.append(f)

wb.remove(base)
for n in ('Tabelle2', 'Tabelle3'):
    if n in wb.sheetnames: wb.remove(wb[n])

# ---------------- Übersicht ----------------
F_ = TF.name
B = Font(name=F_, bold=True); N = Font(name=F_)
HF = Font(name=F_, bold=True, color='FFFFFF'); HFILL = PatternFill('solid', fgColor='1F3864')
wo = wb.create_sheet('Übersicht', 0)
wo['A1'] = f'Fund Splitting – {META["n_funds"]} Fonds aus SIX «Fund Full Holdings», Lieferung {META["delivery"]}'; wo['A1'].font = Font(name=F_, bold=True, size=13)
hdr = ['ISIN', 'Name', 'Stichtag', 'Category Total', 'Risk Currency Total', 'Region Total', 'Sector Total', 'Prüfung DIV', 'Status']
for j, h in enumerate(hdr, 1):
    c = wo.cell(3, j, h); c.font = HF; c.fill = HFILL
for i, f in enumerate(summary, 4):
    s = f"'{f.ISIN}'" if False else f.ISIN
    wo.cell(i, 1, f.ISIN).font = N; wo.cell(i, 2, f.fundLongName).font = N
    c = wo.cell(i, 3, f'={s}!C19'); c.number_format = 'DD.MM.YYYY'; c.font = N
    for j, ref in enumerate(['G27', 'G69', 'G90', 'G113'], 4):
        c = wo.cell(i, j, f'={s}!{ref}'); c.number_format = '0.0'; c.font = N
    wo.cell(i, 8, f'={s}!K47').font = N
    wo.cell(i, 9, f'=IF(AND(ABS(D{i}-100)<0.0001,{s}!H69="OK",{s}!H90="OK",{s}!H113="OK",H{i}="OK"),"OK","PRÜFEN")').font = B
for j, w in enumerate([15, 62, 11, 14, 18, 12, 12, 12, 9], 1): wo.column_dimensions[L(j)].width = w
notes = [
 ('Aufbau', True),
 ('Ein Reiter pro ISIN im unveränderten Layout der Fund_Splitting_Vorlage. Die Beispielwerte (Amundi) wurden entfernt.', False),
 ('Spalte D = exakter Wert in % (Summe marketValueWeight). E und F = D (keine Korrektur). G = auf 1 Nachkommastelle gerundet, Rundungsdifferenz so verteilt, dass jeder Block 100.0 ergibt.', False),
 ('Totale, Restzeilen (Risk Currency DIV, Region Others, Sector Diversified) und Prüfungen (H, K47) sind Formeln. Alle übrigen Werte sind berechnete Festwerte.', False),
 ('', False),
 ('Stammdaten', True),
 ('Gefüllt aus SIX: Name, ISIN, Valor, Portfolio_Cur, Port_Date (Stichtag). Leer gelassen (nicht in der SIX-Datei): Morningstar-Code/Bloomberg (C1), SecId, FundId, Primary/Oldest Share, Global_Cat, Broad_Cat_Group, Inv_Type, Investment_Area, Base_CUR, Cur_Hedged, Cur_Hedged_To.', False),
 ('', False),
 ('AA PM Category', True),
 ('Money Market = SIX-Anlageklasse CASH; Bonds = FIXED_INCOME; Equity = EQUITY; Miscellaneous = OTHER, FUND und REAL_ESTATE (Immobilienfonds).', False),
 ('', False),
 ('AA Risk Currency', True),
 ('Basis = Notierungswährung der Position (supplierQuotationCurrency). HKD+China = CNY + HKD. Währungen, die nicht in der Liste stehen (z. B. SAR, AED, QAR, KWD, CZK, RON, ISK, CNH) sowie Positionen ohne Währung gehen in Risk Currency DIV und sind in der Info-Zeile «Other Countries / Diverse» (Zeile 58) ausgewiesen.', False),
 ('Zeile 53 (Eq_Country_Indonesia, Code in der Vorlage «INR») enthält die indonesische Rupiah (IDR), nicht die indische Rupie. I47 = Summe Info-Zeilen, J47 = Differenz zu DIV, K47 = Prüfung.', False),
 ('', False),
 ('AA PM Region', True),
 ('Money Market / Bonds / Miscellaneous wie bei Category, Miscellaneous hier ohne Immobilienfonds (OTHER, FUND). Aktien und Immobilienfonds werden über das Emittentendomizil (positionIssuerDomicile) einer Region zugeordnet.', False),
 ('Offshore-Domizile (Cayman Islands, Bermuda, Jersey, Curacao, Liberia) und Titel ohne Domizil werden über die Notierungswährung zugeordnet (z. B. HKD/CNY → Asia, USD → USA, GBP → UK).', False),
 ('Länderzuordnung (Annahme Claude): CH = Schweiz; EU = Eurozone (inkl. Griechenland); UK; ME = Israel, Saudi-Arabien, VAE, Katar, Kuwait; US; PC = Australien, Neuseeland; LA = Brasilien, Mexiko, Chile, Kolumbien; EE = Polen, Ungarn, Tschechien, Rumänien, Türkei; AF = Südafrika; JP; AS = übriges Asien; ND = Schweden, Dänemark, Norwegen, Island; CA = Kanada; OT = Rest auf 100.', False),
 ('Hilfszeilen 91–93: Asia dev = Hongkong, Singapur, Südkorea, Taiwan (bzw. TWD/KRW/SGD); Asia emrg = übriges Asien (inkl. HKD/CNY über Offshore-Domizil); Europe ex-euro = CH + ND.', False),
 ('', False),
 ('AA MSCI Sector', True),
 ('Sektoren aus positionGICSSectorCode (erste 2 Stellen). Communication Services → Telecomunication Services (TC). Immobilienfonds ohne GICS-Code → Real Estate. Aktien ohne GICS-Code → Diversified (Rest auf 100). Miscellaneous (MI) = 0.', False),
 ('', False),
 ('Hinweise zur Vorlage (unverändert übernommen)', True),
 ('Zeile 53 Code «INR» für Indonesien; bei Financials (C104) und Real Estate (C105) fehlen die SPLIT-Codes.', False),
 (f'Stichtage der Fonds: {META["stichtage"]}. Reiter «Zuordnung» zeigt für jede Position, in welche Zeile sie gezählt wurde.', False),
]
for k, (t, b) in enumerate(notes, 17):
    c = wo.cell(k, 1, t); c.font = B if b else N

# ---------------- Zuordnung ----------------
wz = wb.create_sheet('Zuordnung')
lab = lambda ws_row: base_labels.get(ws_row, '')
tplwb = load_workbook(tpl); tw = tplwb['Tabelle1']
base_labels = {r: tw.cell(r, 2).value for r in range(23, 114)}
cols = ['Fonds-ISIN', 'Position', 'Positions-ISIN', 'Anlageklasse', 'Währung', 'Land (Domizil)', 'GICS', 'Gewicht %',
        'Category-Zeile', 'Currency-Zeile', 'Region-Zeile', 'Region-Basis', 'Sector-Zeile']
for j, h in enumerate(cols, 1):
    c = wz.cell(1, j, h); c.font = HF; c.fill = HFILL
for i, r in enumerate(df.sort_values(['ISIN', 'w'], ascending=[True, False]).itertuples(), 2):
    vals = [r.ISIN, r.positionInstrumentName, r.positionInstrumentISIN if isinstance(r.positionInstrumentISIN, str) else None,
            r.ak, r.ccy, r.land, r.gics, r.w,
            f'{r.catRow} {base_labels[r.catRow]}', f'{r.ccyRow} {base_labels[r.ccyRow]}' + (' (IDR)' if r.ccyRow == 53 else ''),
            f'{r.regRow} {base_labels[r.regRow]}', r.regBasis, f'{r.secRow} {base_labels[r.secRow]}']
    for j, v in enumerate(vals, 1):
        c = wz.cell(i, j, v); c.font = N
    wz.cell(i, 8).number_format = '0.00000'
for j, w in enumerate([15, 34, 15, 14, 9, 18, 7, 11, 26, 30, 40, 28, 44], 1): wz.column_dimensions[L(j)].width = w
wz.freeze_panes = 'A2'; wz.auto_filter.ref = f'A1:M{len(df)+1}'
wb.active = 0
wb.calculation.fullCalcOnLoad = True  # Excel rechnet die Formeln beim Öffnen
wb.save(out)
print('ok', [ws.title for ws in wb.worksheets])
