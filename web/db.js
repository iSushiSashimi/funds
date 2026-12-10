/* Gespeicherte Ergebnisse aus der Neon-Datenbank: Anmeldung über Neon Auth, Lesen über die Neon Data API. */
(() => {
  const AUTH = 'https://ep-aged-tooth-bd3511vv.neonauth.c-8.us-east-2.aws.neon.tech/neondb/auth';
  const API = 'https://ep-aged-tooth-bd3511vv.apirest.c-8.us-east-2.aws.neon.tech/neondb/rest/v1';
  const DIMS = ['Anlageklasse', 'Währung', 'Region', 'Land', 'GICS-Sektor'];
  const $ = (id) => document.getElementById(id);
  const fmt = (v, d = 2) => v == null ? '–' : Number(v).toLocaleString('de-CH', { minimumFractionDigits: d, maximumFractionDigits: d });
  const dateCH = (s) => s ? s.split('-').reverse().join('.') : '–';
  let jwt = null, jwtExp = 0, fondsRows = [], loggedIn = false, pending = null;

  function el(tag, props = {}, kids = []) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) { if (k === 'text') e.textContent = v; else if (k === 'cls') e.className = v; else e.setAttribute(k, v); }
    for (const c of [].concat(kids)) if (c != null) e.append(c);
    return e;
  }
  function msg(text) { $('db_msg').textContent = text || ''; $('db_msg').hidden = !text; }
  function err(text) { $('db_err').textContent = text || ''; $('db_err').hidden = !text; }
  function show(which) {
    ['db_login', 'db_reset', 'db_view'].forEach(id => $(id).hidden = id !== which);
    loggedIn = which === 'db_view'; renderSave();
    $('db_logout').hidden = !loggedIn;
  }

  async function auth(path, body, method) {
    const r = await fetch(AUTH + path, {
      method: method || (body ? 'POST' : 'GET'), credentials: 'include',
      headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
    let data = null; try { data = await r.json(); } catch (e) { /* leer */ }
    return { ok: r.ok, status: r.status, data };
  }

  async function getJwt(force) {
    if (!force && jwt && Date.now() / 1000 < jwtExp - 60) return jwt;
    const r = await auth('/token');
    if (!r.ok || !r.data || !r.data.token) { jwt = null; return null; }
    jwt = r.data.token;
    try { jwtExp = JSON.parse(atob(jwt.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).exp || 0; } catch (e) { jwtExp = 0; }
    return jwt;
  }

  async function api(path) {
    for (let i = 0; i < 2; i++) {
      const t = await getJwt(i > 0);
      if (!t) throw new Error('Nicht angemeldet.');
      const r = await fetch(API + path, { headers: { Authorization: 'Bearer ' + t } });
      if (r.status === 401 && i === 0) continue;
      if (!r.ok) throw new Error('Datenbank-Fehler ' + r.status + ': ' + (await r.text()).slice(0, 200));
      return r.json();
    }
    throw new Error('Nicht angemeldet.');
  }

  async function apiPost(path, bodyText) {
    for (let i = 0; i < 2; i++) {
      const t = await getJwt(i > 0);
      if (!t) throw new Error('Nicht angemeldet.');
      const r = await fetch(API + path, { method: 'POST', headers: { Authorization: 'Bearer ' + t, 'Content-Type': 'application/json' }, body: bodyText });
      if (r.status === 401 && i === 0) continue;
      const txt = await r.text();
      let data = null; try { data = JSON.parse(txt); } catch (e) { /* kein JSON */ }
      if (!r.ok) throw new Error(r.status === 403 ? 'Keine Berechtigung (nur für freigegebene Konten).' : ((data && data.message) || ('Datenbank-Fehler ' + r.status)));
      return data;
    }
    throw new Error('Nicht angemeldet.');
  }

  function renderSave() {
    const box = $('dbsave'); if (!box) return;
    box.hidden = !pending;
    if (!pending) return;
    const btn = $('dbsave_btn'), info = $('dbsave_info');
    if (pending.err) { info.textContent = 'Die Daten für die Datenbank konnten nicht aufbereitet werden: ' + pending.err; btn.disabled = true; return; }
    const l = pending.obj.lieferung;
    info.textContent = 'Lieferung vom ' + dateCH(l.lieferdatum) + ' (' + l.datei + '), ' + l.anzahl_fonds + ' Fonds, ' +
      Number(l.anzahl_positionen).toLocaleString('de-CH') + ' Positionen. Eine gespeicherte Lieferung mit gleichem Datum und Dateinamen wird ersetzt.';
    btn.disabled = !loggedIn || pending.saved;
    if (!loggedIn && !pending.saved) $('dbsave_msg').textContent = 'Zum Speichern oben im Bereich «Gespeicherte Ergebnisse» anmelden.';
    else if ($('dbsave_msg').textContent.startsWith('Zum Speichern')) $('dbsave_msg').textContent = '';
  }

  window.fundDb = {
    offerSave(json, e) {
      $('dbsave_msg').textContent = '';
      if (!json && !e) { pending = null; renderSave(); return; }
      try { pending = { json, err: e, obj: json ? JSON.parse(json) : null, saved: false }; }
      catch (x) { pending = { err: 'Daten unlesbar.', obj: null }; }
      renderSave();
    }
  };

  $('dbsave_btn').addEventListener('click', async () => {
    if (!pending || !pending.obj) return;
    const l = pending.obj.lieferung, btn = $('dbsave_btn'), m = $('dbsave_msg');
    try {
      const ex = await api('/lieferung?select=id&lieferdatum=eq.' + l.lieferdatum + '&datei=eq.' + encodeURIComponent(l.datei));
      if (ex.length && !confirm('Die Lieferung vom ' + dateCH(l.lieferdatum) + ' (' + l.datei + ') ist bereits gespeichert und wird ersetzt. Fortfahren?')) return;
      btn.disabled = true; m.textContent = 'Wird gespeichert …';
      const r = await apiPost('/rpc/lieferung_laden', '{"daten":' + pending.json + '}');
      pending.saved = true;
      m.textContent = (r.ersetzt ? 'Ersetzt' : 'Gespeichert') + ': ' + r.fonds + ' Fonds, ' + Number(r.position).toLocaleString('de-CH') + ' Positionen, ' +
        r.aufteilung + ' Aufteilungs- und ' + r.fund_splitting + ' Fund-Splitting-Zeilen.';
      await openView(r.id);
    } catch (x) { m.textContent = 'Fehler: ' + x.message; btn.disabled = false; }
  });

  async function who() {
    const r = await auth('/get-session');
    const u = r.ok && r.data && r.data.user;
    $('db_user').textContent = u ? 'Angemeldet: ' + u.email : '';
  }

  async function openView(selectId) {
    err(''); show('db_view'); await who();
    const lief = await api('/lieferung?select=id,lieferdatum,datei,anzahl_fonds,anzahl_positionen&order=lieferdatum.desc,id.desc');
    const sel = $('db_lief'); sel.innerHTML = '';
    lief.forEach(l => sel.append(new Option(dateCH(l.lieferdatum) + ' · ' + l.datei + ' · ' + l.anzahl_fonds + ' Fonds', l.id)));
    $('db_delete').disabled = !lief.length;
    if (!lief.length) { $('db_fonds').innerHTML = ''; ['dbt_auf', 'dbt_fs', 'dbt_pos'].forEach(id => $(id).innerHTML = ''); $('db_kpis').textContent = 'Noch keine Lieferung gespeichert.'; return; }
    if (selectId) sel.value = String(selectId);
    await loadLieferung();
  }

  async function loadLieferung() {
    const id = $('db_lief').value;
    fondsRows = await api('/fonds?lieferung_id=eq.' + id + '&order=isin');
    const sel = $('db_fonds'); sel.innerHTML = '';
    fondsRows.forEach(f => sel.append(new Option(f.isin + ' · ' + (f.kurzname || f.name), f.isin)));
    await loadFonds();
  }

  function kpi(label, value) { return el('div', { cls: 'kpi' }, [el('small', { text: label }), el('b', { text: value })]); }

  async function loadFonds() {
    err('');
    const id = $('db_lief').value, isin = $('db_fonds').value;
    const f = fondsRows.find(x => x.isin === isin) || {};
    const k = $('db_kpis'); k.innerHTML = '';
    k.append(kpi('Stichtag', dateCH(f.stichtag)), kpi('Währung', f.waehrung || '–'), kpi('Positionen', String(f.anzahl_positionen ?? '–')),
      kpi('Fondsvermögen (Mio.)', f.fondsvermoegen != null ? fmt(f.fondsvermoegen / 1e6, 1) : '–'),
      kpi('Diverse (ohne GICS)', fmt(f.diverse) + ' %'));
    if (f.diverse > 5) k.lastChild.style.background = 'var(--orange)';
    const q = '?lieferung_id=eq.' + id + '&isin=eq.' + encodeURIComponent(isin);
    const [auf, fs, pos] = await Promise.all([
      api('/aufteilung' + q + '&order=dimension,sort'),
      api('/fund_splitting' + q + '&order=zeile'),
      api('/position' + q + '&select=nr,instrument,instrument_isin,anlageklasse,waehrung,land,gics_bezeichnung,gewicht&order=gewicht.desc.nullslast')]);
    renderAuf(auf); renderFs(fs); renderPos(pos);
  }

  function renderAuf(rows) {
    const box = $('dbt_auf'); box.innerHTML = '';
    for (const dim of DIMS) {
      const r = rows.filter(x => x.dimension === dim).sort((a, b) => a.sort - b.sort);
      if (!r.length) continue;
      const zeros = r.filter(x => Math.abs(x.gewicht) < 0.00005).length, markNZ = zeros > r.length / 2;
      const max = Math.max(...r.map(x => Math.abs(x.gewicht)), 1);
      const tb = el('tbody');
      r.forEach(x => {
        const z = Math.abs(x.gewicht) < 0.00005;
        const diverse = dim === 'GICS-Sektor' && x.code === 'OHNE';
        const tr = el('tr', { cls: diverse && x.gewicht > 5 ? 'hi' : (z ? 'zero' : (markNZ ? 'mark' : '')) }, [
          el('td', { text: x.bezeichnung || '' }), el('td', { text: x.code || '' }), el('td', { cls: 'num', text: String(x.anzahl ?? '') }),
          el('td', { cls: 'num', text: fmt(x.gewicht) }),
          el('td', {}, el('span', { cls: 'bar', style: 'width:' + Math.round(Math.max(0, x.gewicht) / max * 90) + 'px' }))]);
        tb.append(tr);
      });
      const tot = r.reduce((s, x) => s + Number(x.gewicht), 0);
      const t = el('table', {}, [el('thead', {}, el('tr', {}, ['Bezeichnung', 'Code', 'Anzahl', 'Gewicht %', ''].map((h, i) => el('th', { cls: i > 1 && i < 4 ? 'num' : '', text: h })))),
        tb, el('tfoot', {}, el('tr', {}, [el('td', { text: 'Total' }), el('td'), el('td'), el('td', { cls: 'num', text: fmt(tot) }), el('td')]))]);
      box.append(el('div', { cls: 'dt' }, [el('h4', { text: dim }), el('div', { cls: 'scroll' }, t)]));
    }
  }

  function renderFs(rows) {
    const box = $('dbt_fs'); box.innerHTML = '';
    const t = el('table', {}, el('thead', {}, el('tr', {}, ['Zeile', 'Feld', 'Bezeichnung', 'Gewicht (D)', 'Gerundet (G)'].map((h, i) => el('th', { cls: i > 2 ? 'num' : '', text: h })))));
    const tb = el('tbody'); let block = null;
    rows.forEach(x => {
      if (x.block !== block) { block = x.block; tb.append(el('tr', {}, el('th', { colspan: '5', text: block }))); }
      tb.append(el('tr', { cls: x.gewicht ? '' : 'zero' }, [el('td', { text: String(x.zeile) }), el('td', { text: x.feld || '' }), el('td', { text: x.bezeichnung || '' }),
        el('td', { cls: 'num', text: x.gewicht == null ? '' : fmt(x.gewicht, 4) }), el('td', { cls: 'num', text: x.gewicht_gerundet == null ? '' : fmt(x.gewicht_gerundet, 1) })]));
    });
    t.append(tb); box.append(t, el('p', { cls: 'note', text: 'Werte im Layout der Fund-Splitting-Vorlage; Zeile = Excel-Zeile.' }));
  }

  function renderPos(rows) {
    const box = $('dbt_pos'); box.innerHTML = '';
    const inp = el('input', { type: 'search', placeholder: 'Suchen (Name, ISIN, Land …)', 'aria-label': 'Positionen durchsuchen', style: 'font:inherit;padding:7px 10px;border:1px solid #b9c3d3;border-radius:6px;min-width:min(100%,320px)' });
    const info = el('span', { cls: 'note' });
    const tb = el('tbody');
    const t = el('table', {}, [el('thead', {}, el('tr', {}, ['Instrument', 'ISIN', 'Anlageklasse', 'Währung', 'Land', 'GICS', 'Gewicht %'].map((h, i) => el('th', { cls: i === 6 ? 'num' : '', text: h })))), tb]);
    const draw = () => {
      const q = inp.value.trim().toLowerCase();
      const f = q ? rows.filter(r => [r.instrument, r.instrument_isin, r.land, r.gics_bezeichnung, r.waehrung].some(v => v && v.toLowerCase().includes(q))) : rows;
      tb.innerHTML = '';
      f.slice(0, 300).forEach(r => tb.append(el('tr', {}, [r.instrument, r.instrument_isin, r.anlageklasse, r.waehrung, r.land, r.gics_bezeichnung].map(v => el('td', { text: v || '' })).concat(el('td', { cls: 'num', text: fmt(r.gewicht, 3) })))));
      info.textContent = f.length + ' Positionen' + (f.length > 300 ? ', die 300 grössten angezeigt' : '');
    };
    inp.addEventListener('input', draw); draw();
    box.append(el('div', { cls: 'dbsel' }, [inp, info]), el('div', { cls: 'scroll', style: 'max-height:520px;overflow:auto' }, t));
  }

  $('db_tabs').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    document.querySelectorAll('#db_tabs button').forEach(x => x.setAttribute('aria-selected', x === b));
    document.querySelectorAll('.dbtab').forEach(x => x.hidden = x.id !== b.dataset.t);
  });
  $('db_lief').addEventListener('change', () => loadLieferung().catch(e => err(e.message)));
  $('db_fonds').addEventListener('change', () => loadFonds().catch(e => err(e.message)));

  $('db_login').addEventListener('submit', async e => {
    e.preventDefault(); err(''); msg(''); $('db_go').disabled = true;
    try {
      const r = await auth('/sign-in/email', { email: $('db_email').value.trim(), password: $('db_pw').value });
      if (!r.ok) throw new Error(r.data && r.data.code === 'INVALID_EMAIL_OR_PASSWORD' ? 'E-Mail oder Passwort falsch.' : 'Anmeldung fehlgeschlagen (' + r.status + ').');
      $('db_pw').value = '';
      if (!(await getJwt(true))) throw new Error('Angemeldet, aber kein Zugangs-Token erhalten. Erlaubt Ihr Browser Cookies dieser Seite?');
      await openView();
    } catch (x) { err(x.message); } finally { $('db_go').disabled = false; }
  });

  $('db_forgot').addEventListener('click', async () => {
    err(''); msg('');
    const email = $('db_email').value.trim();
    if (!email) { err('Bitte zuerst die E-Mail-Adresse eingeben.'); $('db_email').focus(); return; }
    const r = await auth('/request-password-reset', { email, redirectTo: location.origin + location.pathname });
    if (r.ok) msg('Falls die Adresse registriert ist, wurde ein Link zum Festlegen des Passworts gesendet (Absender «Neon Auth»). Bitte auch den Spam-Ordner prüfen.');
    else err('Anfrage fehlgeschlagen (' + r.status + ').');
  });

  $('db_reset').addEventListener('submit', async e => {
    e.preventDefault(); err('');
    const a = $('db_new1').value, b = $('db_new2').value;
    if (a !== b) { err('Die Passwörter stimmen nicht überein.'); return; }
    const token = new URLSearchParams(location.search).get('token');
    const r = await auth('/reset-password', { newPassword: a, token });
    if (!r.ok) { err('Passwort konnte nicht gespeichert werden' + (r.data && r.data.message ? ': ' + r.data.message : '') + '. Der Link ist evtl. abgelaufen – bitte neu anfordern.'); return; }
    history.replaceState(null, '', location.pathname);
    $('db_new1').value = $('db_new2').value = '';
    show('db_login'); msg('Passwort gespeichert. Sie können sich jetzt anmelden.');
  });

  $('db_delete').addEventListener('click', async () => {
    const sel = $('db_lief'), id = sel.value; if (!id) return;
    const label = sel.options[sel.selectedIndex].text;
    if (!confirm('Lieferung «' + label + '» mit allen Ergebnissen endgültig aus der Datenbank löschen?')) return;
    err(''); msg('');
    try { await apiPost('/rpc/lieferung_loeschen', JSON.stringify({ lieferung_id: Number(id) })); await openView(); msg('Lieferung «' + label + '» gelöscht.'); }
    catch (x) { err(x.message); }
  });

  $('db_logout').addEventListener('click', async () => {
    try { await auth('/sign-out', {}); } catch (x) { /* lokal trotzdem abmelden */ }
    jwt = null; $('db_user').textContent = ''; $('db_pw').value = ''; err(''); show('db_login'); msg('Sie sind abgemeldet.');
  });

  (async () => {
    const p = new URLSearchParams(location.search);
    if (p.get('token')) { show('db_reset'); return; }
    if (p.get('error')) { show('db_login'); err('Der Link ist ungültig oder abgelaufen. Bitte unter «Passwort festlegen / vergessen» neu anfordern.'); history.replaceState(null, '', location.pathname); return; }
    try { if (await getJwt(true)) { await openView(); return; } } catch (x) { err(x.message); }
    show('db_login');
  })();
})();
