"""Führt alle Auswertungen für eine SIX-CSV aus und legt die Ergebnisse in einen Ordner."""
import subprocess, sys, os, time

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [
    ('Fund Splitting (Vorlage)', 'fund_splitting.py', lambda c, t, o: [c, t, f'{o}/Fund_Splitting_alle_Fonds.xlsx']),
    ('Fonds-Aufteilung (Excel + CSV)', 'fonds_aufteilung.py', lambda c, t, o: [c, f'{o}/Fonds_Aufteilung.xlsx', f'{o}/Fonds_Aufteilung_Erfassung.csv']),
    ('GICS-Statistik', 'gics_statistik.py', lambda c, t, o: [c, f'{o}/GICS_Statistik_je_Fonds.xlsx']),
    ('PDF mit Statistiken und Grafiken', 'pdf_je_isin.py', lambda c, t, o: [c, f'{o}/Fonds_Aufteilung_Erfassung.csv', f'{o}/Fonds_Aufteilung_je_ISIN.pdf']),
]

def run(csv_path, template_path, out_dir, on_step=None):
    os.makedirs(out_dir, exist_ok=True)
    log = []
    for k, (label, script, args) in enumerate(STEPS):
        if on_step: on_step(k, label)
        t0 = time.time()
        p = subprocess.run([sys.executable, os.path.join(HERE, script), *args(csv_path, template_path, out_dir)],
                           capture_output=True, text=True, cwd=out_dir)
        log.append({'step': label, 'ok': p.returncode == 0, 'sec': round(time.time() - t0, 1),
                    'out': (p.stdout or '').strip()[-2000:], 'err': (p.stderr or '').strip()[-4000:]})
        if p.returncode != 0: break
    return log

if __name__ == '__main__':
    for r in run(*sys.argv[1:4]): print(r['step'], 'OK' if r['ok'] else 'FEHLER', r['sec'], 's', r['err'][-500:])
