/* Web Worker: lädt Pyodide (Python im Browser) und führt die Auswertung aus, ohne die Seite zu blockieren. */
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
importScripts(PYODIDE + 'pyodide.js');
const PY_FILES = ['common.py', 'charts.py', 'fonds_aufteilung.py', 'fund_splitting.py', 'gics_statistik.py', 'pdf_je_isin.py', 'web_runner.py', 'vorlage_build.py', 'neon_daten.py'];
let py = null;

async function init() {
  post('status', 'Python-Umgebung wird geladen …');
  py = await loadPyodide({ indexURL: PYODIDE });
  post('status', 'Pakete werden geladen (pandas, matplotlib …) …');
  await py.loadPackage(['pandas', 'numpy', 'matplotlib', 'pillow', 'micropip']);
  post('status', 'Pakete werden geladen (openpyxl, reportlab) …');
  const micropip = py.pyimport('micropip');
  await micropip.install(['openpyxl==3.1.5', 'reportlab==4.4.4']);
  post('status', 'Analyse-Skripte werden geladen …');
  py.FS.mkdirTree('/app');
  const base = new URL('py/', self.location.href);
  for (const f of PY_FILES) {
    const r = await fetch(new URL(f + '.txt', base)); if (!r.ok) throw new Error('Datei fehlt: py/' + f + '.txt');
    py.FS.writeFile('/app/' + f, await r.text());
  }
  await py.runPythonAsync('import sys; sys.path.insert(0, "/app"); import matplotlib; matplotlib.use("Agg"); import web_runner, vorlage_build, neon_daten; vorlage_build.build("/app/vorlage.xlsx")');
  post('ready');
}

function post(type, data) { self.postMessage({ type, data }); }

self.onmessage = async ({ data: msg }) => {
  try {
    if (msg.type === 'init') return await init();
    if (msg.type === 'inspect') {
      py.FS.writeFile('/work_input.csv', new Uint8Array(msg.csv));
      const res = py.runPython('web_runner.inspect("/work_input.csv")');
      return post('inspected', JSON.parse(res));
    }
    if (msg.type === 'run') {
      const tpl = msg.tpl ? '/work_vorlage.xlsx' : '/app/vorlage.xlsx';
      if (msg.tpl) py.FS.writeFile(tpl, new Uint8Array(msg.tpl));
      try { py.runPython('import shutil; shutil.rmtree("/out", ignore_errors=True)'); } catch (e) { }
      const notes = [];
      for (let k = 0; k < 4; k++) {
        post('progress', k);
        await new Promise(r => setTimeout(r, 0));
        const out = py.runPython(`web_runner.run("/work_input.csv", "${tpl}", "/out", ${k})`);
        if (out && out.includes('Hinweis')) notes.push(out.trim());
      }
      post('progress', 4);
      const s = JSON.parse(py.runPython('web_runner.summary("/work_input.csv", "/out")'));
      s.notes = notes;
      try {
        py.globals.set('ORIG_NAME', msg.name || 'upload.csv');
        s.db = py.runPython('neon_daten.build_json("/work_input.csv", "/out/Fonds_Aufteilung_Erfassung.csv", "/out/Fund_Splitting_alle_Fonds.xlsx", ORIG_NAME)');
      } catch (e) { s.dbError = String(e && e.message || e).split('\n').slice(-3).join(' '); }
      s.blobs = {};
      for (const f of s.files) s.blobs[f] = py.FS.readFile('/out/' + f).buffer;
      return self.postMessage({ type: 'done', data: s }, Object.values(s.blobs));
    }
  } catch (e) {
    post('error', String(e && e.message || e).split('\n').slice(-6).join('\n'));
  }
};
