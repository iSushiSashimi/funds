"""Führt die von export_neon.py erzeugten SQL-Dateien über Neons HTTP-SQL-Schnittstelle aus.

Aufruf:  DATABASE_URL='postgresql://…' python3 load_neon.py <ordner>
Jede Datei läuft als eigene Transaktion; bei einem Fehler bricht das Skript ab.
"""
import glob, json, os, sys, urllib.parse, urllib.request


def run(url, statements):
    host = urllib.parse.urlparse(url).hostname
    body = json.dumps({'queries': [{'query': q, 'params': []} for q in statements]}).encode()
    req = urllib.request.Request(f'https://{host}/sql', data=body, method='POST', headers={
        'Content-Type': 'application/json', 'Neon-Connection-String': url,
        'Neon-Batch-Isolation-Level': 'ReadCommitted'})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f'Fehler {e.code}: {e.read().decode()[:500]}')


def main(folder):
    url = os.environ.get('DATABASE_URL') or sys.exit('DATABASE_URL fehlt')
    for f in sorted(glob.glob(os.path.join(folder, '*.sql'))):
        stmts = [s.strip() for s in open(f, encoding='utf-8').read().split(';\n') if s.strip()]
        res = run(url, stmts)
        n = sum(r.get('rowCount') or 0 for r in res.get('results', []))
        print(f'{os.path.basename(f)}: {n} Zeilen')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__))
