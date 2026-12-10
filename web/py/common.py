"""Gemeinsame Hilfsfunktionen: Metadaten der SIX-Lieferung, Kurznamen, Stichtage."""
import re, os, datetime
import pandas as pd

KNOWN_SHORT = {'CH0017142719': 'UBS SMI', 'CH0105994401': 'UBS SXI Real Estate Funds', 'CH0111762537': 'UBS SMIM',
               'IE00B3RBWM25': 'Vanguard FTSE All-World', 'IE00B3XXRP09': 'Vanguard S&P 500',
               'IE00BFMNPS42': 'Xtrackers MSCI USA ESG', 'IE00BHXMHL11': 'UBS S&P 500 Scored & Screened',
               'IE00BLNMYC90': 'Xtrackers S&P 500 Equal Weight', 'LU0147308422': 'UBS Core MSCI EMU',
               'LU0950674761': 'UBS MSCI EMU SRI', 'LU1953188833': 'UBS MSCI China Universal'}

REQUIRED = ['ISIN', 'fundLongName', 'supplierPortfolioValuationDate', 'supplierPortfolioCurrency', 'portfolioTotalMarketValue',
            'swissValorNumber', 'positionInstrumentName', 'positionInstrumentISIN', 'positionSIXAssetClass',
            'supplierQuotationCurrency', 'positionIssuerDomicile', 'positionGICSSectorCode', 'positionIssuerLongName',
            'marketValueWeight', 'marketValueInPortfolioCurrency']

def find_header_row(src):
    """Zeile mit den Spaltenköpfen suchen (SIX-Lieferungen haben davor Metadatenzeilen)."""
    with open(src, encoding='utf-8-sig', errors='replace') as fh:
        for i, line in enumerate(fh):
            if line.startswith('identifierScheme;') or ';fundLongName;' in line: return i
            if i > 50: break
    raise ValueError('Spaltenkopf der SIX-Lieferung nicht gefunden (erwartet z. B. «identifierScheme;identifier;...»).')

def read_six(src):
    return pd.read_csv(src, sep=';', skiprows=find_header_row(src), dtype=str, encoding='utf-8-sig')

def meta(src):
    """Lieferdatum (ProductionEnd), Dateiname, Anzahl Fonds/Positionen, Stichtage."""
    df = read_six(src)
    delivery = None
    try:
        head = pd.read_csv(src, sep=';', nrows=1, dtype=str, encoding='utf-8-sig')
        m = re.match(r'(\d{8})', str(head.iloc[0, 0]))
        if m: delivery = datetime.datetime.strptime(m.group(1), '%Y%m%d').strftime('%d.%m.%Y')
    except Exception:
        pass
    dates = sorted(pd.to_datetime(df.supplierPortfolioValuationDate, format='%Y%m%d', errors='coerce').dropna().unique())
    stich = ', '.join(pd.Timestamp(d).strftime('%d.%m.%Y') for d in dates)
    return {'delivery': delivery or 'unbekannt', 'file': os.path.basename(src), 'n_funds': df.ISIN.nunique(),
            'n_pos': len(df), 'stichtage': stich, 'stichtage_differ': len(dates) > 1,
            'today': datetime.date.today().strftime('%d.%m.%Y')}

def short_names(df):
    """Kurznamen je Fonds: bekannte Namen, sonst aus dem langen Fondsnamen abgeleitet."""
    out = {}
    for isin, name in df.drop_duplicates('ISIN')[['ISIN', 'fundLongName']].itertuples(index=False):
        if isin in KNOWN_SHORT: out[isin] = KNOWN_SHORT[isin]; continue
        s = str(name).split(' - ')[-1]
        s = re.sub(r'\b(UCITS|ETF|\(R\)|Fund|Funds)\b', '', s).replace('(R)', '')
        s = re.sub(r'\s+', ' ', s).strip(' -')
        out[isin] = (s[:38] or isin)
    return out

def check_columns(df):
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing: raise ValueError('In der CSV fehlen Spalten: ' + ', '.join(missing))
