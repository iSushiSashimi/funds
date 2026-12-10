"""Erzeugt web/dist/ für das Hosting auf Wix: Wix liefert keine .py-Dateien aus,
deshalb werden die Skripte als py/<name>.py.txt abgelegt (worker.js lädt diese Namen)."""
import pathlib, shutil

src = pathlib.Path(__file__).resolve().parent
dist = src / "dist"
shutil.rmtree(dist, ignore_errors=True)
(dist / "py").mkdir(parents=True)
for f in ("index.html", "worker.js", "db.js"):
    shutil.copy(src / f, dist / f)
for p in sorted((src / "py").glob("*.py")):
    shutil.copy(p, dist / "py" / (p.name + ".txt"))
print(f"{dist} bereit ({len(list((dist / 'py').iterdir()))} Skripte)")
