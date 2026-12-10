import pandas as pd, sys, math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import common
from xml.sax.saxutils import escape as X
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
                                PageBreak, KeepTogether, CondPageBreak, NextPageTemplate)
import numpy as np, os
from reportlab.platypus import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import charts as CH
from reportlab.graphics.shapes import Drawing, Rect

src, erf, out = sys.argv[1:4]
raw = common.read_six(src); common.check_columns(raw); META = common.meta(src)
e = pd.read_csv(erf, sep=';', decimal=',', dtype={'Code': str})
e.loc[(e.Dimension == 'GICS-Sektor') & (e.Code == 'OHNE'), 'Bezeichnung'] = 'Diverse'

NAVY = colors.HexColor('#1F3864'); BAR = colors.HexColor('#4472C4'); MUTED = colors.HexColor('#A6A6A6')
HILITE = colors.HexColor('#EAF2FC'); ORANGE = colors.HexColor('#F4B183'); ORANGE_BAR = colors.HexColor('#ED7D31'); LIMIT = 5.0
ALT = colors.HexColor('#F2F4F8'); GRID = colors.HexColor('#D0D5DD'); GREY = colors.HexColor('#7F7F7F')
SUB = colors.HexColor('#D9E1F2')
st = lambda name, **kw: ParagraphStyle(name, fontName=kw.pop('font', 'Helvetica'), **kw)
H1 = st('h1', font='Helvetica-Bold', fontSize=18, leading=22, textColor=NAVY, spaceAfter=4)
H2 = st('h2', font='Helvetica-Bold', fontSize=11, leading=14, textColor=NAVY, spaceBefore=8, spaceAfter=4)
TX = st('tx', fontSize=8.5, leading=11.5)
SM = st('sm', fontSize=7.5, leading=9.5, textColor=GREY)
CELL = st('cell', fontSize=7.5, leading=9)
CELLB = st('cellb', font='Helvetica-Bold', fontSize=7.5, leading=9)

def pct(v): return f'{v:.2f} %'
def bar(v, vmax, w, muted=False, color=None):
    d = Drawing(w, 7)
    if vmax > 0 and v > 0:
        d.add(Rect(0, 0.5, max(0.6, w * v / vmax), 6, fillColor=color or (MUTED if muted else BAR), strokeColor=None))
    return d

def style(n_rows, total_rows=(), zero_rows=(), extra=()):
    s = [('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 7.5), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
         ('BACKGROUND', (0, 0), (-1, 0), NAVY), ('FONT', (0, 1), (-1, -1), 'Helvetica', 7.5),
         ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('TOPPADDING', (0, 0), (-1, -1), 2.2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.2),
         ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3),
         ('LINEBELOW', (0, 1), (-1, -1), 0.25, GRID)]
    for r in total_rows:
        s += [('FONT', (0, r), (-1, r), 'Helvetica-Bold', 7.5), ('BACKGROUND', (0, r), (-1, r), SUB),
              ('LINEABOVE', (0, r), (-1, r), 0.8, NAVY)]
    for r in zero_rows: s.append(('TEXTCOLOR', (0, r), (-1, r), GREY))
    return TableStyle(s + list(extra))

def dim(isin, d):
    return e[(e['Fonds-ISIN'] == isin) & (e.Dimension == d)]

# ---------- fund-level tables ----------
def gics_table(isin):
    g = dim(isin, 'GICS-Sektor')
    sec = g[g.Code != 'OHNE']; tot = sec['Gewicht in %'].sum(); nicht = 100 - tot
    vmax = max(g['Gewicht in %'].max(), 1)
    W = [14*mm, 62*mm, 16*mm, 22*mm, 66*mm]
    rows = [['Code', 'GICS-Sektor', 'Positionen', 'Gewicht', '']]
    zero = []
    for r in sec.itertuples():
        rows.append([r.Code, r.Bezeichnung, r._8, pct(r._7), bar(r._7, vmax, W[4] - 6)])
        if r._8 == 0: zero.append(len(rows) - 1)
    t1 = len(rows); rows.append(['', 'Total GICS-Sektoren', int(sec['Anzahl Positionen'].sum()), pct(tot), ''])
    o = g[g.Code == 'OHNE']; on = int(o['Anzahl Positionen'].sum())
    hi = nicht > LIMIT
    rows.append(['–', 'Diverse (nicht zugewiesen)', on, pct(nicht), bar(nicht, vmax, W[4] - 6, True, ORANGE_BAR if hi else None)])
    rd = len(rows) - 1
    t2 = len(rows); rows.append(['', 'Total', int(g['Anzahl Positionen'].sum()), pct(100), ''])
    t = Table(rows, colWidths=W, repeatRows=1)
    extra = [('ALIGN', (2, 0), (3, -1), 'RIGHT')]
    if hi: extra += [('BACKGROUND', (0, rd), (-1, rd), ORANGE), ('FONT', (0, rd), (3, rd), 'Helvetica-Bold', 7.5)]
    t.setStyle(style(len(rows), (t1, t2), zero, extra))
    return t, tot, nicht

def simple_table(isin, d, label, W, with_code=True, with_bar=True, fixed_zero=True):
    g = dim(isin, d)
    vmax = max(g['Gewicht in %'].max(), 1)
    head = ([label] + (['Code'] if with_code else []) + ['Pos.', 'Gewicht'] + ([''] if with_bar else []))
    rows = [head]; zero = []
    for r in g.itertuples():
        row = [Paragraph(X(r.Bezeichnung), CELL)] + ([r.Code] if with_code else []) + [r._8, pct(r._7)]
        if with_bar: row.append(bar(r._7, vmax, W[-1] - 6, r.Code in ('OHNE', 'Ohne Angabe')))
        rows.append(row)
        if r._8 == 0: zero.append(len(rows) - 1)
    rows.append(['Total'] + ([''] if with_code else []) + [int(g['Anzahl Positionen'].sum()), pct(g['Gewicht in %'].sum())] + ([''] if with_bar else []))
    nc = 2 if with_code else 1
    t = Table(rows, colWidths=W, repeatRows=1)
    t.setStyle(style(len(rows), (len(rows) - 1,), zero, [('ALIGN', (nc, 0), (nc + 1, -1), 'RIGHT')]))
    return t

def twoup_table(isin, d, label):
    g = dim(isin, d).reset_index(drop=True); n = len(g); h = math.ceil(n / 2)
    W = [13*mm, 45*mm, 10*mm, 19*mm, 6*mm, 13*mm, 45*mm, 10*mm, 19*mm]
    rows = [['Code', label, 'Pos.', 'Gewicht', '', 'Code', label, 'Pos.', 'Gewicht']]
    nonzero = (g['Anzahl Positionen'] != 0) | (g['Gewicht in %'].abs() >= 0.00005)
    mark = (~nonzero).sum() > n / 2          # die meisten Werte sind 0 -> Nicht-null-Zeilen fein hervorheben
    CELLG = st('cellg', fontSize=7.5, leading=9, textColor=GREY)
    extra = []
    for i in range(h):
        row = []
        for side, j in enumerate((i, i + h)):
            c0 = 0 if side == 0 else 5
            if j < n:
                r = g.iloc[j]; nz = bool(nonzero.iloc[j])
                row += [r.Code, Paragraph(X(r.Bezeichnung), CELL if (nz or not mark) else CELLG), int(r['Anzahl Positionen']), pct(r['Gewicht in %'])]
                if mark and nz:
                    extra += [('BACKGROUND', (c0, i + 1), (c0 + 3, i + 1), HILITE), ('LINEBEFORE', (c0, i + 1), (c0, i + 1), 1.2, BAR)]
                elif mark:
                    extra += [('TEXTCOLOR', (c0, i + 1), (c0 + 3, i + 1), GREY)]
            else: row += ['', '', '', '']
            if side == 0: row.append('')
        rows.append(row)
    rows.append(['', 'Total', int(g['Anzahl Positionen'].sum()), pct(g['Gewicht in %'].sum()), '', '', '', '', ''])
    t = Table(rows, colWidths=W, repeatRows=1)
    t.setStyle(style(len(rows), (), (), [
        ('ALIGN', (2, 0), (3, -1), 'RIGHT'), ('ALIGN', (7, 0), (8, -1), 'RIGHT'),
        ('BACKGROUND', (4, 0), (4, -1), colors.white), ('LINEBELOW', (4, 0), (4, -1), 0, colors.white),
        ('FONT', (0, -1), (3, -1), 'Helvetica-Bold', 7.5), ('BACKGROUND', (0, -1), (3, -1), SUB),
        ('LINEABOVE', (0, -1), (3, -1), 0.8, NAVY), ('LINEBELOW', (5, -2), (8, -1), 0, colors.white)] + extra))
    return t

# ---------- Kennzahlen für Statistik und Titelseite ----------
SHORT = common.short_names(raw)
NF = raw.ISIN.nunique()
raw['w'] = raw.marketValueWeight.str.replace(',', '.').astype(float)
raw['ak'] = raw.positionSIXAssetClass.str.split(' : ').str[0]
CCY_LIST = ['EUR','AUD','BRL','CAD','HKD','INR','JPY','NOK','ZAR','KRW','SGD','CHF','TWD','GBP','USD']
raw['ccy'] = raw.supplierQuotationCurrency.str.split(' : ').str[0].map(
    lambda c: c if not isinstance(c, str) else ('HKD' if c == 'CNY' else (c if c in CCY_LIST else 'DIV')))
raw['fccy'] = raw.supplierPortfolioCurrency.str.split(' : ').str[0]
raw['pname'] = raw.positionIssuerLongName.fillna(raw.positionInstrumentName)
inv = raw[raw.ak != 'CASH']
conc = []
for isin, g in inv.groupby('ISIN'):
    w = g.w[g.w > 0].sort_values(ascending=False); hhi = ((w / w.sum()) ** 2).sum()
    conc.append({'ISIN': isin, 'n': len(w), 'top1': w.iloc[0] * 100, 'top10': w.head(10).sum() * 100,
                 'hhi': hhi * 10000, 'effN': 1 / hhi})
conc = pd.DataFrame(conc).set_index('ISIN')
top5 = {isin: g.sort_values('w', ascending=False).head(5) for isin, g in inv.groupby('ISIN')}
pm = raw[raw.positionInstrumentISIN.notna()].groupby(['ISIN', 'positionInstrumentISIN']).w.sum().unstack(fill_value=0).clip(lower=0)
ISINS = sorted(pm.index)
ovl = pd.DataFrame({a: {b: np.minimum(pm.loc[a], pm.loc[b]).sum() * 100 for b in ISINS} for a in ISINS})
held = raw[raw.positionInstrumentISIN.notna() & (raw.ak == 'EQUITY')]
wh = held.groupby('positionInstrumentISIN').agg(name=('pname', 'first'), inst=('positionInstrumentName', 'first'),
        nf=('ISIN', 'nunique'), avg=('w', 'mean'), mx=('w', 'max'), funds=('ISIN', lambda x: sorted(set(x)))).reset_index()
wh['avg'] *= 100; wh['mx'] *= 100
wh = wh.sort_values(['nf', 'avg'], ascending=False)
fxs = []
for isin, g in raw.groupby('ISIN'):
    fc = g.fccy.iloc[0]
    other = g[g.ccy.notna() & (g.ccy != fc)].groupby('ccy').w.sum().sort_values(ascending=False) * 100
    fxs.append({'ISIN': isin, 'fccy': fc, 'foreign': other.sum(), 'nccy': g.ccy.nunique(),
                'top': ', '.join(f'{c} {v:.1f} %' for c, v in other[other >= 0.05].head(3).items())
                       or ('nur Kleinstbeträge (< 0.1 %)' if other.sum() > 0 else '–')})
fxs = pd.DataFrame(fxs).set_index('ISIN')
gics = e[e.Dimension == 'GICS-Sektor']
def gics_of(isin, code): return float(gics[(gics['Fonds-ISIN'] == isin) & (gics.Code == code)]['Gewicht in %'].sum())
diverse = {i: gics_of(i, 'OHNE') for i in ISINS}
best_sec = gics[gics.Code != 'OHNE'].sort_values('Gewicht in %', ascending=False).iloc[0]

def fmt(v, d=1): return f'{v:.{d}f}'.replace('.', '.')

# ---------- Grafiken erzeugen ----------
CDIR = os.path.join(os.path.dirname(os.path.abspath(out)), '_grafiken'); os.makedirs(CDIR, exist_ok=True)
SECN = [('10','Energy'),('15','Materials'),('20','Industrials'),('25','Consumer Discr.'),('30','Consumer Staples'),
        ('35','Health Care'),('40','Financials'),('45','Information Techn.'),('50','Comm. Services'),('55','Utilities'),
        ('60','Real Estate'),('OHNE','Diverse')]
gm = np.array([[gics_of(i, c) for c, _ in SECN] for i in ISINS])
CH.heatmap(f'{CDIR}/g_gics.png', gm, [SHORT[i] for i in ISINS], [n for _, n in SECN], vmax=50)
CH.stacked(f'{CDIR}/g_region.png', e, ISINS, SHORT, 'Region',
           [('Nordamerika','Nordamerika'),('Europa','Europa'),('Asien-Pazifik','Asien-Pazifik'),('Offshore-Domizile','Offshore-Domizile'),
            ('Lateinamerika','Lateinamerika'),('Naher Osten & Afrika','Naher Osten & Afrika'),('Ohne Angabe','Ohne Angabe')],
           CH.CAT[:6] + [CH.GRAY])
CH.stacked(f'{CDIR}/g_ccy.png', e, ISINS, SHORT, 'Währung',
           [('US Dollar','USD'),('Euro','EUR'),('Swiss Franc','CHF'),('Hong Kong Dollar (inkl. CNY)','HKD inkl. CNY'),('Yen','JPY'),
            ('Pound Sterling','GBP'),('_rest','übrige Listenwährungen'),('Risk Currency DIV','Risk Currency DIV')],
           CH.CAT[:6] + ['#d4d4d4', '#8c8c8c'])
CH.strip(f'{CDIR}/g_strip.png', raw, ISINS, SHORT)
CH.hbars(f'{CDIR}/g_top10.png', [conc.loc[i, 'top10'] for i in ISINS], [SHORT[i] for i in ISINS], 'Top-10-Gewicht (%)',
         lambda v: f'{v:.1f} %', xmax=100)
CH.hbars(f'{CDIR}/g_effn.png', [conc.loc[i, 'effN'] for i in ISINS], [SHORT[i] for i in ISINS], 'Effektive Anzahl Titel (log. Skala)',
         lambda v: f'{v:.0f}', log=True, color=CH.CAT[2])
_byc = conc.sort_values('top10', ascending=False).index.tolist()
_pick = list(dict.fromkeys([_byc[0], _byc[len(_byc) // 3], _byc[(2 * len(_byc)) // 3], _byc[-1]]))
CH.cumcurve(f'{CDIR}/g_cum.png', raw, ISINS, SHORT, _pick)
CH.heatmap(f'{CDIR}/g_overlap.png', ovl.loc[ISINS, ISINS].values, [SHORT[i] for i in ISINS], [SHORT[i] for i in ISINS],
           vmax=65, diag_blank=True, extra=1.75)
CH.hbars(f'{CDIR}/g_fx.png', [fxs.loc[i, 'foreign'] for i in ISINS], [SHORT[i] for i in ISINS], 'Fremdwährungsanteil (%)',
         lambda v: f'{v:.1f} %', xmax=100, color=CH.CAT[1], hf=0.22)
from PIL import Image as PILImage
def img(name, width=180*mm):
    pth = f'{CDIR}/{name}.png'; wpx, hpx = PILImage.open(pth).size
    return Image(pth, width=width, height=width * hpx / wpx)

# ---------- Bausteine ----------
TITLE = st('title', font='Helvetica-Bold', fontSize=30, leading=36, textColor=colors.white)
TSUB = st('tsub', fontSize=12, leading=16, textColor=colors.white)
BUL = st('bul', fontSize=9.5, leading=13.5, leftIndent=10, bulletIndent=0, spaceAfter=4)
H2B = st('h2b', font='Helvetica-Bold', fontSize=13, leading=16, textColor=NAVY, spaceBefore=4, spaceAfter=6)

def cover_band(c, doc):
    c.showOutline()
    c.saveState(); c.setFillColor(NAVY); c.rect(0, A4[1] - 95*mm, A4[0], 95*mm, stroke=0, fill=1)
    c.setFillColor(BAR); c.rect(0, A4[1] - 97*mm, A4[0], 2*mm, stroke=0, fill=1)
    c.restoreState()
    footer(c, doc)

class Mark(Spacer):
    """Sprungziel: merkt sich die Seite, setzt ein PDF-Ziel (für Links) und optional ein Lesezeichen."""
    def __init__(self, key, marks, title=None, level=0):
        super().__init__(0, 0); self.key = key; self.marks = marks; self.title = title; self.level = level
    def draw(self):
        self.marks[self.key] = self.canv.getPageNumber()
        self.canv.bookmarkPage(self.key, fit='XYZ', top=None)
        if self.title: self.canv.addOutlineEntry(self.title, self.key, level=self.level, closed=False)

LINKC = '#1F5FBF'
CELLL = st('celll', fontSize=7.5, leading=9)
HDRL = st('hdrl', font='Helvetica-Bold', fontSize=7.5, leading=9, textColor=colors.white)
NAV = st('nav', fontSize=7.5, leading=9, alignment=2)
TOCS = st('tocs', fontSize=9.5, leading=12)
def L(text, key, style=CELLL, color=LINKC):
    """Klickbarer Text, der zum Sprungziel 'key' springt."""
    return Paragraph(f'<link href="#{key}" color="{color}">{text}</link>', style)
def nav():
    return Paragraph(' · '.join([f'<link href="#cover" color="{LINKC}">Titelseite</link>', f'<link href="#overview" color="{LINKC}">Übersicht</link>',
                                 f'<link href="#stats" color="{LINKC}">Statistiken</link>', f'<link href="#charts" color="{LINKC}">Grafiken</link>']), NAV)

def build_story(marks, pages):
    funds = raw.drop_duplicates('ISIN').sort_values('ISIN')
    story = []
    # ===== Titelseite =====
    n_ccy = funds.supplierPortfolioCurrency.str.split(' : ').str[0].value_counts()
    dates = sorted(pd.to_datetime(funds.supplierPortfolioValuationDate).dt.strftime('%d.%m.%Y').unique(),
                   key=lambda x: pd.to_datetime(x, dayfirst=True))
    story += [Mark('cover', marks, 'Titelseite'), Spacer(1, 22*mm), Paragraph('Fonds-Aufteilung', TITLE), Spacer(1, 4),
              Paragraph(f'Anlageklasse, Währung, Region, Land, GICS-Sektor und Kennzahlen für {NF} Fonds', TSUB), Spacer(1, 3),
              Paragraph(f'Datenquelle: SIX «Fund Full Holdings», Lieferung vom {DATE_SRC}', TSUB),
              Spacer(1, 44*mm), Paragraph('Das Wichtigste in Kürze', H2B)]
    most = conc.sort_values('top10', ascending=False).index[0]; least = conc.sort_values('effN', ascending=False).index[0]
    pairs = [(a, b, ovl.loc[a, b]) for i, a in enumerate(ISINS) for b in ISINS[i + 1:]]
    hi_div = [(i, v) for i, v in diverse.items() if v > LIMIT]
    fx_hi = fxs.sort_values('foreign', ascending=False)
    eqf = [i for i in ISINS if 100 - diverse[i] > 50]
    bullets = [
        f'<b>Umfang:</b> {NF} Fonds mit zusammen {len(raw):,} Positionen; Fondswährungen '.replace(',', "'") +
        ', '.join(f'{k} ({v})' for k, v in n_ccy.items()) + (f'; Stichtage {dates[0]} bis {dates[-1]}.' if len(dates) > 1 else f'; Stichtag {dates[0]}.'),
        f'<b>Sektoren:</b> Den höchsten Einzelsektor hat {X(SHORT[best_sec["Fonds-ISIN"]])} mit {fmt(best_sec["Gewicht in %"])} % {X(best_sec.Bezeichnung)}.' +
        (f' Information Technology reicht von {fmt(min(gics_of(i, "45") for i in eqf))} % ({X(SHORT[min(eqf, key=lambda i: gics_of(i, "45"))])}) '
         f'bis {fmt(max(gics_of(i, "45") for i in eqf))} % ({X(SHORT[max(eqf, key=lambda i: gics_of(i, "45"))])}).' if len(eqf) > 1 else ''),
        f'<b>Konzentration:</b> Am konzentriertesten ist {X(SHORT[most])}: Die 10 grössten Titel machen {fmt(conc.loc[most, "top10"])} % aus '
        f'(effektiv {fmt(conc.loc[most, "effN"])} Titel). Am breitesten gestreut ist {X(SHORT[least])} '
        f'(Top 10 = {fmt(conc.loc[least, "top10"])} %, effektiv {conc.loc[least, "effN"]:.0f} Titel).',
    ]
    if pairs:
        pa, pb, pv = max(pairs, key=lambda x: x[2]); nzero = sum(1 for p in pairs if p[2] < 0.5)
        bullets.append(f'<b>Überschneidung:</b> Am stärksten überschneiden sich {X(SHORT[pa])} und {X(SHORT[pb])} mit {fmt(pv)} % gemeinsamen Gewichts. '
                       f'{nzero} von {len(pairs)} Fondspaaren haben praktisch keine gemeinsamen Titel.' if pv >= 0.5 else
                       '<b>Überschneidung:</b> Die Fonds haben praktisch keine gemeinsamen Titel.')
    if len(wh) >= 3 and NF > 1 and int(wh.nf.max()) > 1:
        n_max = int(wh.nf.max()); n_in_max = int((wh.nf == n_max).sum())
        bullets.append(f'<b>Gemeinsame Titel:</b> {n_in_max} Aktien sind in {n_max} der {NF} Fonds enthalten, z. B. {X(wh.iloc[0]["name"])}, '
                       f'{X(wh.iloc[1]["name"])} und {X(wh.iloc[2]["name"])}.')
    if len(fx_hi) >= 1 and fx_hi.iloc[0].foreign >= 0.05:
        bullets.append(f'<b>Währung:</b> Den höchsten Fremdwährungsanteil gegenüber der Fondswährung hat {X(SHORT[fx_hi.index[0]])} '
                       f'({fmt(fx_hi.iloc[0].foreign)} %, v. a. {fx_hi.iloc[0].top.split(",")[0]})' +
                       (f', gefolgt von {X(SHORT[fx_hi.index[1]])} ({fmt(fx_hi.iloc[1].foreign)} %).' if len(fx_hi) > 1 and fx_hi.iloc[1].foreign >= 0.05 else '.'))
    bullets.append('<b>Diverse über 5 %</b> (nicht einem GICS-Sektor zugewiesen, z. B. Cash, Futures, Fonds oder Titel ohne GICS-Code): ' +
                   ('; '.join(f'{X(SHORT[i])} {fmt(v)} %' for i, v in hi_div) + '.' if hi_div else 'kein Fonds.'))
    for b in bullets: story.append(Paragraph(b, BUL, bulletText='•'))
    story += [Spacer(1, 6), Paragraph('Inhalt', H2B)]
    TS = st('tsr', fontSize=9.5, leading=12, alignment=2)
    toc = [[L('Übersicht und Erläuterungen', 'overview', TOCS), L(str(pages.get('overview', '')), 'overview', TS)],
           [L('Fondsseiten (je ISIN eine Seite)', ISINS[0], TOCS), L(f"{pages.get(ISINS[0], '')}–{pages.get('lastfund', '')}" if pages else '', ISINS[0], TS)],
           [L('Statistiken: Konzentration, grösste Positionen, Überschneidung, gemeinsame Titel, Fremdwährung', 'stats', TOCS), L(str(pages.get('stats', '')), 'stats', TS)],
           [L('Grafiken: Sektoren, Regionen, Währungen, Verteilung der Gewichte, Konzentration, Überschneidung', 'charts', TOCS), L(str(pages.get('charts', '')), 'charts', TS)]]
    tt = Table(toc, colWidths=[160*mm, 20*mm])
    tt.setStyle(TableStyle([('FONT', (0, 0), (-1, -1), 'Helvetica', 9.5), ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                            ('LINEBELOW', (0, 0), (-1, -1), 0.25, GRID), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                            ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
    story += [tt, Spacer(1, 4), Paragraph('Blaue Texte sind klickbar und springen an die entsprechende Stelle. Auf jeder Seite oben führt eine Navigation zurück.', SM), Spacer(1, 4), Paragraph('Erstellt am ' + META['today'] + ' mit Claude. Regionen-Zuordnung und deutsche Bezeichnungen sind eigene Annahmen (siehe Erläuterungen).', SM),
              NextPageTemplate('p'), PageBreak()]

    # ===== Übersicht =====
    story += [Mark('overview', marks, 'Übersicht und Erläuterungen'), nav(), Paragraph('Übersicht', H1),
              Paragraph(f'Anlageklasse, Währung, Region, Land und GICS-Sektor für {NF} Fonds. Quelle: SIX «Fund Full Holdings», Lieferung vom {DATE_SRC} (Datei {X(META["file"])}, {len(raw)} Positionen).', TX),
              Spacer(1, 6)]
    ov = [['Fonds-ISIN', 'Fonds', 'Whg.', 'Stichtag', 'Pos.', 'Total GICS', 'Diverse', 'Seite']]
    fund_rows = []
    for f in funds.itertuples(index=False):
        g = dim(f.ISIN, 'GICS-Sektor'); tot = g[g.Code != 'OHNE']['Gewicht in %'].sum()
        fund_rows.append((f, tot))
        ov.append([L(f.ISIN, f.ISIN), L(X(f.fundLongName), f.ISIN), f.supplierPortfolioCurrency.split(' : ')[0],
                   pd.to_datetime(f.supplierPortfolioValuationDate).strftime('%d.%m.%Y'),
                   int(dim(f.ISIN, 'Anlageklasse')['Anzahl Positionen'].sum()), pct(tot), pct(100 - tot), L(str(pages.get(f.ISIN, '')), f.ISIN, st('pr', fontSize=7.5, leading=9, alignment=2))])
    stl = [('ALIGN', (4, 0), (7, -1), 'RIGHT')] + [('BACKGROUND', (0, i), (-1, i), ALT) for i in range(2, len(ov), 2)]
    for i, (_, t_) in enumerate(fund_rows, 1):
        if 100 - t_ > LIMIT: stl += [('BACKGROUND', (6, i), (6, i), ORANGE), ('FONT', (6, i), (6, i), 'Helvetica-Bold', 7.5)]
    ovt = Table(ov, colWidths=[25*mm, 68*mm, 10*mm, 17*mm, 10*mm, 18*mm, 18*mm, 14*mm], repeatRows=1)
    ovt.setStyle(style(len(ov), (), (), stl))
    story += [ovt, Spacer(1, 10), Paragraph('Erläuterungen', H2)]
    for n in NOTES: story += [Paragraph(n, TX), Spacer(1, 2)]

    # ===== Fondsseiten =====
    first = True
    for f, tot in fund_rows:
        isin = f.ISIN; cur = f.supplierPortfolioCurrency.split(' : ')[0]
        tna = float(f.portfolioTotalMarketValue.replace(',', '.'))
        if first: story += [PageBreak(), Mark('funds', marks, 'Fondsseiten')]
        else: story += [PageBreak()]
        first = False
        story += [Mark(isin, marks, f'{isin} · {SHORT[isin]}', 1), nav(), Paragraph(f'{isin}', H1), Paragraph(f'<b>{X(f.fundLongName)}</b>', TX)]
        info = [['Stichtag', pd.to_datetime(f.supplierPortfolioValuationDate).strftime('%d.%m.%Y'),
                 'Fondswährung', cur, 'Positionen', str(int(dim(isin, 'Anlageklasse')['Anzahl Positionen'].sum())),
                 'Fondsvermögen', f"{cur} {tna:,.0f}".replace(',', "'")]]
        it = Table(info, colWidths=[16*mm, 20*mm, 22*mm, 12*mm, 17*mm, 12*mm, 23*mm, 58*mm])
        it.setStyle(TableStyle([('FONT', (0, 0), (-1, -1), 'Helvetica', 8), ('TEXTCOLOR', (0, 0), (0, 0), GREY),
                                ('TEXTCOLOR', (2, 0), (2, 0), GREY), ('TEXTCOLOR', (4, 0), (4, 0), GREY), ('TEXTCOLOR', (6, 0), (6, 0), GREY),
                                ('LEFTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 4)]))
        story += [it]
        gt, _, _ = gics_table(isin)
        story += [Paragraph('GICS-Sektoren', H2), gt]
        ak = simple_table(isin, 'Anlageklasse', 'Anlageklasse', [30*mm, 22*mm, 11*mm, 18*mm, 6*mm], with_bar=False)
        rg = simple_table(isin, 'Region', 'Region', [36*mm, 11*mm, 18*mm, 23*mm], with_code=False)
        side = Table([[Paragraph('Anlageklasse', H2), Paragraph('Region', H2)], [ak, rg]], colWidths=[90*mm, 90*mm])
        side.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0)]))
        story += [side]
        for d, lab in (('Währung', 'Währung'), ('Land', 'Land (Sitz Emittent)')):
            story += [CondPageBreak(30*mm), Paragraph(d, H2), twoup_table(isin, d, lab)]
        story.append(Mark('lastfund', marks))

    # ===== Statistiken =====
    story += [PageBreak(), Mark('stats', marks, 'Statistiken'), nav(), Paragraph('Statistiken', H1),
              Paragraph(f'Kennzahlen über alle {NF} Fonds. Grundlage sind dieselben Positionsdaten wie auf den Fondsseiten.', TX)]
    # 1 Konzentration
    story += [Paragraph('1. Konzentration', H2),
              Paragraph('Ohne Cash-Positionen. <b>Top 10</b> = Gewicht der 10 grössten Positionen. <b>HHI</b> = Herfindahl-Index '
                        '(Summe der quadrierten Gewichte, 10\'000 = nur ein Titel). <b>Effektive Anzahl</b> = 1 / HHI: so viele gleich '
                        'gewichtete Titel hätten dieselbe Konzentration.', SM), Spacer(1, 3)]
    vmax = conc.top10.max()
    rows = [['Fonds', 'Positionen', 'Grösste Pos.', 'Top 10', '', 'HHI', 'Eff. Anzahl']]
    for isin in ISINS:
        c = conc.loc[isin]
        rows.append([L(X(SHORT[isin]), isin), f'{int(c.n):,}'.replace(',', "'"), pct(c.top1), pct(c.top10),
                     bar(c.top10, vmax, 29*mm), f'{c.hhi:,.0f}'.replace(',', "'"), fmt(c.effN)])
    t = Table(rows, colWidths=[50*mm, 18*mm, 20*mm, 18*mm, 32*mm, 18*mm, 24*mm], repeatRows=1)
    t.setStyle(style(len(rows), (), (), [('ALIGN', (1, 0), (3, -1), 'RIGHT'), ('ALIGN', (5, 0), (6, -1), 'RIGHT')] +
                     [('BACKGROUND', (0, i), (-1, i), ALT) for i in range(2, len(rows), 2)]))
    story += [t]
    # 2 Überschneidung
    story += [CondPageBreak(95*mm), Paragraph('2. Überschneidung der Fonds', H2),
              Paragraph('Gemeinsames Gewicht zweier Fonds: Summe über alle gemeinsamen Titel (gleiche Positions-ISIN) des jeweils '
                        'kleineren Gewichts. 0 % = keine gemeinsamen Titel, 100 % = identische Portfolios. Dunkler = mehr Überschneidung.', SM), Spacer(1, 3)]
    head = ['Nr.', 'Fonds'] + [str(i) for i in range(1, len(ISINS) + 1)]
    rows = [head]; ext = []
    for i, a in enumerate(ISINS, 1):
        r = [str(i), L(X(SHORT[a]), a)]
        for j, b in enumerate(ISINS, 1):
            if a == b: r.append('–'); continue
            v = ovl.loc[a, b]; txt = f'{v:.0f}' if v >= 0.5 else ('&lt;1' if v > 0 else '0')
            r.append(L(txt, b, st('oc', fontSize=7.5, leading=9, alignment=1), 'white' if v >= 40 else LINKC))
            if v >= 1:
                lvl = min(v / 65, 1)
                col = colors.Color(1 - lvl * (1 - 0.267), 1 - lvl * (1 - 0.447), 1 - lvl * (1 - 0.769))
                ext.append(('BACKGROUND', (j + 1, i), (j + 1, i), col))
                if v >= 40: ext.append(('TEXTCOLOR', (j + 1, i), (j + 1, i), colors.white))
        rows.append(r)
    t = Table(rows, colWidths=[8*mm, 50*mm] + [min(11, 122 / max(len(ISINS), 1))*mm] * len(ISINS), repeatRows=1)
    t.setStyle(style(len(rows), (), (), [('ALIGN', (2, 0), (-1, -1), 'CENTER'), ('GRID', (2, 1), (-1, -1), 0.25, GRID)] + ext))
    story += [t, Spacer(1, 2), Paragraph('Werte in %. Spaltennummern entsprechen den Zeilennummern.', SM)]
    # 3 Gemeinsame Titel
    story += [CondPageBreak(80*mm), Paragraph('3. Titel, die in den meisten Fonds enthalten sind', H2),
              Paragraph('Aktien mit gleicher Positions-ISIN, sortiert nach Anzahl Fonds und durchschnittlichem Gewicht in diesen Fonds.', SM), Spacer(1, 3)]
    num = {isin: str(i) for i, isin in enumerate(ISINS, 1)}
    rows = [['Titel', 'ISIN', 'Anzahl Fonds', 'Ø Gewicht', 'Max. Gewicht', 'In Fonds Nr.']]
    for r in wh.head(12).itertuples():
        rows.append([Paragraph(X(r.name), CELL), r.positionInstrumentISIN, r.nf, pct(r.avg), pct(r.mx),
                     Paragraph(', '.join(f'<link href="#{f}" color="{LINKC}">{num[f]}</link>' for f in r.funds), CELL)])
    t = Table(rows, colWidths=[52*mm, 26*mm, 20*mm, 20*mm, 22*mm, 40*mm], repeatRows=1)
    t.setStyle(style(len(rows), (), (), [('ALIGN', (2, 0), (4, -1), 'RIGHT')] + [('BACKGROUND', (0, i), (-1, i), ALT) for i in range(2, len(rows), 2)]))
    story += [t]
    # 4 Fremdwährung
    story += [CondPageBreak(75*mm), Paragraph('4. Fremdwährungsanteil aus Sicht der Fondswährung', H2),
              Paragraph('Anteil der Positionen, deren Notierungswährung nicht der Fondswährung entspricht (ohne Absicherung betrachtet).', SM), Spacer(1, 3)]
    vmax = max(fxs.foreign.max(), 1)
    rows = [['Fonds', 'Fondswhg.', 'Kategorien', 'Fremdwährung', '', 'Grösste Fremdwährungen']]
    for isin in ISINS:
        f_ = fxs.loc[isin]
        rows.append([L(X(SHORT[isin]), isin), f_.fccy, int(f_.nccy), pct(f_.foreign), bar(f_.foreign, vmax, 28*mm), Paragraph(f_.top, CELL)])
    t = Table(rows, colWidths=[50*mm, 20*mm, 22*mm, 20*mm, 31*mm, 37*mm], repeatRows=1)
    t.setStyle(style(len(rows), (), (), [('ALIGN', (1, 0), (3, -1), 'RIGHT')] + [('BACKGROUND', (0, i), (-1, i), ALT) for i in range(2, len(rows), 2)]))
    story += [t]
    # 5 Top 5
    story += [CondPageBreak(70*mm), Paragraph('5. Die fünf grössten Positionen je Fonds', H2),
              Paragraph('Ohne Cash-Positionen. Name = Emittent gemäss SIX (falls leer: Positionsname).', SM), Spacer(1, 4)]
    cells = []
    for i, isin in enumerate(ISINS, 1):
        rows = [[Paragraph(f'<link href="#{isin}" color="white">{i}  {X(SHORT[isin])}  ›</link>', HDRL), '']]
        for r in top5[isin].itertuples():
            rows.append([Paragraph(X(r.pname), CELL), pct(r.w * 100)])
        rows.append(['Summe Top 5', pct(top5[isin].w.sum() * 100)])
        t = Table(rows, colWidths=[64*mm, 20*mm])
        t.setStyle(style(len(rows), (len(rows) - 1,), (), [('SPAN', (0, 0), (1, 0)), ('ALIGN', (1, 1), (1, -1), 'RIGHT')]))
        cells.append(t)
    if len(cells) % 2: cells.append('')
    grid = Table([[cells[k], cells[k + 1]] for k in range(0, len(cells), 2)], colWidths=[90*mm, 90*mm])
    grid.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                              ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 8)]))
    story += [grid]

    # ===== Grafiken =====
    def chart(title, note, *flow):
        return [KeepTogether([Paragraph(title, H2), Paragraph(note, SM), Spacer(1, 3), *flow, Spacer(1, 6)])]
    story += [PageBreak(), Mark('charts', marks, 'Grafiken'), nav(), Paragraph('Grafiken', H1),
              Paragraph('Grafische Darstellung der Aufteilungen und Kennzahlen. Die Werte in Zahlen stehen auf den Fondsseiten und im Statistik-Teil.', TX)]
    story += chart('A. GICS-Sektoren je Fonds', 'Anteil in % des Fondsvermögens. Je dunkler, desto höher (Farbskala bis 50 %, darüber gleich dunkel). «Diverse» = keinem Sektor zugewiesen.', img('g_gics'))
    story += chart('B. Regionen je Fonds', 'Region nach Sitz des Emittenten (eigene Zuordnung). Werte ab 4 % beschriftet. Negative Cash-Positionen nicht dargestellt.', img('g_region'))
    story += chart('C. Währungen je Fonds', 'Notierungswährung, eingeteilt in die 15 Währungen der Fund-Splitting-Vorlage plus Risk Currency DIV. HKD inkl. CNY. «übrige Listenwährungen» = AUD, BRL, CAD, INR, NOK, ZAR, KRW, SGD, TWD.', img('g_ccy'))
    story += chart('D. Verteilung der Positionsgewichte', 'Jeder Punkt ist eine Position (ohne Cash). Weit rechts = grosses Gewicht. Eng zusammenliegende Punkte = ähnlich gewichtete Titel (z. B. Equal Weight).', img('g_strip'))
    pair = Table([[img('g_top10', 89*mm), img('g_effn', 89*mm)]], colWidths=[90*mm, 90*mm])
    pair.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    story += chart('E. Konzentration', 'Links: Gewicht der 10 grössten Titel. Rechts: effektive Anzahl Titel (1 / HHI) – je höher, desto breiter gestreut.', pair)
    story += chart('F. Konzentrationskurve', 'Kumuliertes Gewicht der grössten Titel für vier Fonds mit sehr unterschiedlicher Streuung. Je steiler die Kurve am Anfang, desto konzentrierter der Fonds.', img('g_cum'))
    story += chart('G. Überschneidung der Fonds', 'Gemeinsames Gewicht zweier Fonds in % (Summe des jeweils kleineren Gewichts gemeinsamer Titel). Je dunkler, desto ähnlicher.', img('g_overlap'))
    story += chart('H. Fremdwährungsanteil', 'Anteil der Positionen, deren Notierungswährung nicht der Fondswährung entspricht (ohne Absicherung betrachtet).', img('g_fx', 105*mm))
    return story

NOTES = [
 '<b>Gewicht</b>: Summe des Feldes marketValueWeight je Kategorie, in % des Fondsvermögens. Jede Aufteilung ergibt 100 %. Cash- und Forderungspositionen können negativ sein.',
 '<b>Anlageklasse</b>: SIX-Feld positionSIXAssetClass; deutsche Bezeichnungen von Claude übersetzt.',
 '<b>Währung</b>: SIX-Feld supplierQuotationCurrency (Notierungswährung der Position). Nur die 15 Währungen der Fund-Splitting-Vorlage (EUR, AUD, BRL, CAD, HKD, INR, JPY, NOK, ZAR, KRW, SGD, CHF, TWD, GBP, USD); CNY wird zu HKD gezählt (Vorlage: «Hong Kong + China»); alle anderen Währungen und Positionen ohne Währung = «Risk Currency DIV».',
 '<b>Land</b>: SIX-Feld positionIssuerDomicile = Sitz des Emittenten, nicht Land der Geschäftstätigkeit (z. B. chinesische Firmen mit Sitz auf den Cayman Islands). Code = SIX-Ländercode.',
 '<b>Region</b>: von Claude aus dem Land abgeleitet (Zuordnung nach Kontinent); Cayman Islands, Bermuda, Jersey, Curacao und Liberia sind als «Offshore-Domizile» separat ausgewiesen. Keine offizielle Klassifikation eines Indexanbieters.',
 '<b>GICS-Sektor</b>: erste zwei Stellen von positionGICSSectorCode, Sektornamen gemäss GICS. «Total GICS-Sektoren» = Summe der 11 Sektoren; «Diverse» = nicht einem Sektor zugewiesen, Differenz zu 100 % (Cash, Futures, Forderungen, Fonds und Titel ohne GICS-Code). <b>Orange markiert</b>: Diverse über 5 %.',
 '<b>Ohne Angabe</b>: Feld in der Lieferung leer (v. a. Cash, Gebühren, Futures sowie China-A-Aktien ohne ISIN).',
 '<b>Feine Markierung</b>: Sind in einer Tabelle die meisten Werte 0, sind die Zeilen mit einem Wert hellblau hinterlegt, die Nullzeilen grau.',
 f'<b>Stichtage</b> der Fonds: {META["stichtage"]}.',
]

# ---------- Dokument (zwei Durchläufe für Seitenzahlen) ----------
DATE_SRC = META['delivery']
def footer(c, doc):
    c.saveState(); c.setFont('Helvetica', 7); c.setFillColor(GREY)
    c.drawString(15*mm, 9*mm, f'Quelle: SIX «Fund Full Holdings», Lieferung {DATE_SRC} · Gewichte in % des Fondsvermögens')
    c.drawRightString(A4[0] - 15*mm, 9*mm, f'Seite {doc.page}')
    c.restoreState()
def make_doc():
    d = BaseDocTemplate(out, pagesize=A4, leftMargin=15*mm, rightMargin=15*mm, topMargin=14*mm, bottomMargin=16*mm,
                        title='Fonds-Aufteilung je ISIN', author='Claude')
    fr = lambda: Frame(15*mm, 16*mm, A4[0] - 30*mm, A4[1] - 30*mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    d.addPageTemplates([PageTemplate('cover', [fr()], onPage=cover_band), PageTemplate('p', [fr()], onPage=footer)])
    return d
m1 = {}; make_doc().build(build_story(m1, {}))
m2 = {}; make_doc().build(build_story(m2, m1))
assert m1 == m2, (m1, m2)
print(m2)
