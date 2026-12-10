import pandas as pd, sys
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import common
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter as L

src, out = sys.argv[1], sys.argv[2]
df = common.read_six(src); common.check_columns(df); META = common.meta(src)
num = lambda s: s.str.replace(',', '.').astype(float)
df['w'] = num(df.marketValueWeight)
df['mv'] = num(df.marketValueInPortfolioCurrency)

SEK = {'10':'Energy','15':'Materials','20':'Industrials','25':'Consumer Discretionary','30':'Consumer Staples',
       '35':'Health Care','40':'Financials','45':'Information Technology','50':'Communication Services',
       '55':'Utilities','60':'Real Estate'}
IG = {'1010':'Energy','1510':'Materials','2010':'Capital Goods','2020':'Commercial & Professional Services',
      '2030':'Transportation','2510':'Automobiles & Components','2520':'Consumer Durables & Apparel',
      '2530':'Consumer Services','2550':'Consumer Discretionary Distribution & Retail',
      '3010':'Consumer Staples Distribution & Retail','3020':'Food, Beverage & Tobacco',
      '3030':'Household & Personal Products','3510':'Health Care Equipment & Services',
      '3520':'Pharmaceuticals, Biotechnology & Life Sciences','4010':'Banks','4020':'Financial Services',
      '4030':'Insurance','4510':'Software & Services','4520':'Technology Hardware & Equipment',
      '4530':'Semiconductors & Semiconductor Equipment','5010':'Telecommunication Services',
      '5020':'Media & Entertainment','5510':'Utilities','6010':'Equity Real Estate Investment Trusts (REITs)',
      '6020':'Real Estate Management & Development'}
NA = 'Ohne GICS'
g = df.positionGICSSectorCode
code = g.str[:8]
df['sek'] = code.str[:2].map(lambda c: f'{c} {SEK.get(c, "Unbekannt")}' if isinstance(c,str) else NA)
df['ig'] = code.str[:4].map(lambda c: f'{c} {IG.get(c, "Unbekannt")}' if isinstance(c,str) else NA)
df['sub'] = g.fillna(NA).str.replace(' : ', ' ', regex=False)

F = 'Arial'
hdr_font = Font(name=F, bold=True, color='FFFFFF'); hdr_fill = PatternFill('solid', fgColor='1F3864')
base = Font(name=F); bold = Font(name=F, bold=True)
thin = Side(style='thin', color='BFBFBF')
def header(ws, row, vals, wrap=False):
    for j, v in enumerate(vals, 1):
        c = ws.cell(row, j, v); c.font = hdr_font; c.fill = hdr_fill
        c.alignment = Alignment(wrap_text=wrap, vertical='center', horizontal='center' if j>2 else 'left')
def fontall(ws):
    for r in ws.iter_rows():
        for c in r:
            if c.font is None or c.font.name != F or (not c.font.bold and c.font.color is None):
                if not (c.font and c.font.bold): c.font = base

wb = Workbook()
# ---------- Daten ----------
wd = wb.active; wd.title = 'Daten'
cols = [('Fonds-ISIN','ISIN'),('Fondsname','fundLongName'),('Positionsname','positionInstrumentName'),
        ('Positions-ISIN','positionInstrumentISIN'),('SIX-Assetklasse','positionSIXAssetClass'),
        ('GICS (Original)','positionGICSSectorCode'),('GICS-Sektor','sek'),('GICS-Industriegruppe','ig'),
        ('GICS-Sub-Industrie','sub'),('Marktwert (Portfoliowährung)','mv'),('Gewicht','w')]
header(wd, 1, [c[0] for c in cols])
for i, row in enumerate(df[[c[1] for c in cols]].itertuples(index=False), 2):
    for j, v in enumerate(row, 1):
        wd.cell(i, j, None if (isinstance(v,float) and pd.isna(v)) else v)
N = len(df) + 1
for i in range(2, N+1):
    wd.cell(i, 10).number_format = '#,##0'; wd.cell(i, 11).number_format = '0.0000%'
for j, w in enumerate([15,55,38,15,26,45,28,42,55,20,11], 1): wd.column_dimensions[L(j)].width = w
wd.freeze_panes = 'A2'; wd.auto_filter.ref = f'A1:K{N}'
R = lambda col: f'Daten!${col}$2:${col}${N}'
ISIN, SEKC, IGC, SUBC, W = R('A'), R('G'), R('H'), R('I'), R('K')

funds = df.drop_duplicates('ISIN')[['ISIN','fundLongName','supplierPortfolioCurrency','supplierPortfolioValuationDate']].sort_values('ISIN')
sectors = [f'{k} {v}' for k, v in SEK.items()] + [NA]

# ---------- Sektor matrices ----------
def matrix(title, fn, fmt, note):
    ws = wb.create_sheet(title)
    ws['A1'] = note; ws['A1'].font = Font(name=F, italic=True, color='595959')
    header(ws, 3, ['Fonds-ISIN','Fondsname'] + sectors + ['Summe'], wrap=True)
    ws.row_dimensions[3].height = 45
    for i, f in enumerate(funds.itertuples(index=False), 4):
        ws.cell(i, 1, f.ISIN); ws.cell(i, 2, f.fundLongName)
        for j in range(3, 3+len(sectors)):
            c = ws.cell(i, j, fn(f'$A{i}', f'{L(j)}$3')); c.number_format = fmt
        c = ws.cell(i, 3+len(sectors), f'=SUM(C{i}:{L(2+len(sectors))}{i})'); c.number_format = fmt; c.font = bold
    last = 3 + len(funds)
    ws.column_dimensions['A'].width = 15; ws.column_dimensions['B'].width = 52
    for j in range(3, 4+len(sectors)): ws.column_dimensions[L(j)].width = 13
    ws.conditional_formatting.add(f'C4:{L(1+len(sectors))}{last}',
        ColorScaleRule(start_type='num', start_value=0, start_color='FFFFFF', end_type='max', end_color='5B9BD5'))
    ws.freeze_panes = 'C4'
    return ws
matrix('Sektoren Gewicht', lambda a, h: f'=SUMIFS({W},{ISIN},{a},{SEKC},{h})', '0.0%;-0.0%;-',
       'Anteil am Fondsvermögen je GICS-Sektor (Summe marketValueWeight). "Ohne GICS" = Cash, Futures, Immobilienfonds, Aktien ohne GICS-Code.')
matrix('Sektoren Anzahl', lambda a, h: f'=COUNTIFS({ISIN},{a},{SEKC},{h})', '0;-0;-',
       'Anzahl Positionen je GICS-Sektor.')

# ---------- long tables ----------
def long(title, col, rng, label):
    ws = wb.create_sheet(title)
    header(ws, 1, ['Fonds-ISIN','Fondsname',label,'Anzahl Positionen','Gewicht','Rang im Fonds'])
    combos = (df.groupby(['ISIN','fundLongName',col]).w.sum().reset_index()
                .sort_values(['ISIN','w'], ascending=[True, False]))
    r = 2
    for isin, grp in combos.groupby('ISIN', sort=True):
        first = r
        for k, row in enumerate(grp.itertuples(index=False), 1):
            ws.cell(r, 1, row.ISIN); ws.cell(r, 2, row.fundLongName); ws.cell(r, 3, getattr(row, col))
            ws.cell(r, 4, f'=COUNTIFS({ISIN},$A{r},{rng},$C{r})')
            c = ws.cell(r, 5, f'=SUMIFS({W},{ISIN},$A{r},{rng},$C{r})'); c.number_format = '0.00%'
            ws.cell(r, 6, k)
            r += 1
        for c in ws[r-1]: c.border = Border(bottom=Side(style='medium', color='1F3864'))
    for j, w in enumerate([15,52,55,18,11,14], 1): ws.column_dimensions[L(j)].width = w
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = f'A1:F{r-1}'
long('Industriegruppen', 'ig', IGC, 'GICS-Industriegruppe')
long('Sub-Industrien', 'sub', SUBC, 'GICS-Sub-Industrie')

# ---------- Übersicht ----------
wo = wb.create_sheet('Übersicht', 0)
wo['A1'] = 'GICS-Statistik je Fonds'; wo['A1'].font = Font(name=F, bold=True, size=14)
wo['A2'] = f'Quelle: SIX Fund Full Holdings, Lieferung {META["delivery"]} ({META["file"]}). GICS-Sektor- und Industriegruppen-Namen ergänzt gemäss GICS-Struktur von MSCI/S&P.'
wo['A2'].font = Font(name=F, italic=True, color='595959')
header(wo, 4, ['Fonds-ISIN','Fondsname','Währung','Stichtag','Positionen','davon mit GICS','GICS-Abdeckung (Gewicht)',
               'Anzahl Sektoren','Grösster Sektor','Gewicht grösster Sektor'], wrap=True)
wo.row_dimensions[4].height = 32
nS = len(sectors) - 1  # ohne "Ohne GICS"
for i, f in enumerate(funds.itertuples(index=False), 5):
    m = i - 1  # row in matrix sheets
    rngS = f"'Sektoren Gewicht'!$C${m}:${L(2+nS)}${m}"
    vals = [f.ISIN, f.fundLongName, f.supplierPortfolioCurrency.split(' : ')[0],
            pd.to_datetime(f.supplierPortfolioValuationDate).date(),
            f'=COUNTIFS({ISIN},$A{i})', f'=COUNTIFS({ISIN},$A{i},{SEKC},"<>{NA}")',
            f'=SUMIFS({W},{ISIN},$A{i},{SEKC},"<>{NA}")',
            f"=COUNTIF('Sektoren Anzahl'!$C${m}:${L(2+nS)}${m},\">0\")",
            f"=INDEX('Sektoren Gewicht'!$C$3:${L(2+nS)}$3,MATCH(MAX({rngS}),{rngS},0))",
            f'=MAX({rngS})']
    for j, v in enumerate(vals, 1): wo.cell(i, j, v)
    wo.cell(i, 4).number_format = 'DD.MM.YYYY'; wo.cell(i, 7).number_format = '0.0%'; wo.cell(i, 10).number_format = '0.0%'
for j, w in enumerate([15,52,9,11,11,11,13,10,28,12], 1): wo.column_dimensions[L(j)].width = w
wo.freeze_panes = 'C5'

for ws in wb.worksheets:
    for row in ws.iter_rows():
        for c in row:
            if c.font.name != F:
                c.font = Font(name=F, bold=c.font.bold, italic=c.font.italic, color=c.font.color, size=c.font.size)
wb.calculation.fullCalcOnLoad = True  # Excel rechnet die Formeln beim Öffnen
wb.save(out)
