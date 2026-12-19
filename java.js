(function () {
  'use strict';

  var VERSION = '2.1';

  var LTE_AUTO = '7E28A0E00D5';
  var NR_AUTO = '4000000000000000006';
  var NETBAND_ALL = '0';
  var SDL_BANDS = [29, 32, 67, 69, 75, 76];
  var MAX_LTE = 64;
  var MAX_NR = 128;
  var WATCHDOG_SECONDS = 60;
  var WATCHDOG_MIN_WAIT = 10;
  var MAX_POINTS = 300;
  var HIST_SECONDS = 21600;
  var MAX_CELLS = 200;
  var MAX_PRESETS = 12;
  var ALARM_SECONDS = 60;
  var A5_KEY = 'hb_alert5g';
  var LOSS5G_SECONDS = 20;
  var CELLCHG_MAX = 5;
  var CELLCHG_WINDOW = 300;
  var PRESETS_KEY = 'hb_presets';
  var ALARM_KEY = 'hb_alarm';
  var PW_KEY = 'hb_pw';
  var HIDE_KEY = 'hb_hide';
  var STORE_KEY = 'hb_prev_cfg';
  var MAX_LOG = 20000;

  var core = {};

  core.parseBands = function (text) {
    var res = { lte: [], nr: [], auto: false, errors: [] };
    var t = String(text || '').trim().toUpperCase();
    if (t === '' || t === 'AUTO') { res.auto = true; return res; }
    t.split(/[\s,;]+/).forEach(function (tok) {
      if (!tok) return;
      var m = /^([NB])?(\d{1,3})$/.exec(tok);
      if (!m) { res.errors.push('Invalid band: ' + tok); return; }
      var n = parseInt(m[2], 10);
      var isNr = m[1] === 'N';
      if (n < 1 || n > (isNr ? MAX_NR : MAX_LTE)) { res.errors.push('Band out of range: ' + tok); return; }
      var list = isNr ? res.nr : res.lte;
      if (list.indexOf(n) === -1) list.push(n);
    });
    return res;
  };

  core.bandsToMask = function (list) {
    var m = 0n;
    list.forEach(function (n) { m |= 1n << BigInt(n - 1); });
    return m.toString(16).toUpperCase();
  };

  core.maskToBands = function (hex) {
    if (!/^[0-9A-Fa-f]+$/.test(hex || '')) return null;
    var m = BigInt('0x' + hex);
    var out = [];
    for (var i = 1; m > 0n; i++, m >>= 1n) { if (m & 1n) out.push(i); }
    return out;
  };

  core.isHex = function (s) { return /^[0-9A-Fa-f]+$/.test(s || ''); };

  core.sameMask = function (a, b) {
    if (!core.isHex(a) || !core.isHex(b)) return false;
    return BigInt('0x' + a) === BigInt('0x' + b);
  };

  core.describe = function (lte, nr) {
    function part(label, hex, auto, prefix) {
      if (!hex) return label + ': ?';
      var b = core.maskToBands(hex);
      if (core.sameMask(hex, auto)) return label + ': auto' + (prefix === '' && b && b.length ? ' (' + b.join(',') + ')' : '');
      return label + ': ' + (b && b.length ? b.map(function (n) { return prefix + n; }).join(',') : '?');
    }
    return part('LTE', lte, LTE_AUTO, '') + ' | ' + part('NR', nr, NR_AUTO, 'n');
  };

  core.num = function (v) { return parseFloat(v); };

  core.pct = function (v, min, max) {
    if (isNaN(v)) return 0;
    return Math.max(0, Math.min(100, ((v - min) / (max - min)) * 100));
  };

  core.suggest = function (rsrp, sinr) {
    if (isNaN(rsrp)) rsrp = -140;
    if (isNaN(sinr)) sinr = -20;
    if (sinr > 15 && rsrp > -90) return '1,3,7,20,32,n78';
    if (sinr > 8) return '1,3,7,n78';
    if (sinr > 2) return '1,3,20,n78';
    return '20,1';
  };

  core.normToken = function (tok) {
    var t = String(tok || '').trim().toLowerCase();
    if (t.charAt(0) === 'b') t = t.slice(1);
    return t;
  };

  core.tokens = function (text) {
    var t = String(text || '').trim();
    if (t.toUpperCase() === 'AUTO') return [];
    return t.split(/[\s,;]+/).filter(Boolean).map(core.normToken);
  };

  if (typeof window === 'undefined') { module.exports = core; return; }

  if (window.HB && typeof window.HB.destroy === 'function') window.HB.destroy();

  var S = {
    destroyed: false, open: false, busy: false, loaded: false,
    timer: null, watchTimer: null, watch: false,
    plmn: null, lastCfg: null, log: [], chartWin: null, charts: [], hist: [], win: 600, cells: [], cellKey: null, presets: [], pdel: false, alarm: null, low: {}, alarmMsg: '', bodyPad: document.body.style.paddingTop
  };

  function saveCfg() {
    try { sessionStorage.setItem(STORE_KEY, JSON.stringify(S.lastCfg)); } catch (e) {  }
  }
  function loadCfg() {
    try {
      var c = JSON.parse(sessionStorage.getItem(STORE_KEY) || 'null');
      if (c && typeof c === 'object') S.lastCfg = c;
    } catch (e) {  }
  }
  loadCfg();

  function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); return true; } catch (e) { return false; } }

  (function () {
    try {
      var a = JSON.parse(lsGet(PRESETS_KEY) || '[]');
      if (Array.isArray(a)) {
        S.presets = a.filter(function (p) { return p && typeof p.n === 'string' && typeof p.v === 'string'; }).slice(0, MAX_PRESETS);
      }
    } catch (e) { S.presets = []; }
    var t = lsGet(ALARM_KEY);
    if (t !== null && t !== '' && isFinite(parseFloat(t))) S.alarm = parseFloat(t);
    S.a5 = lsGet(A5_KEY) === '1';
  })();

  function api(path, init) {
    return fetch(path, Object.assign({ credentials: 'same-origin', cache: 'no-store' }, init)).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status + ' ' + path);
      return r.text();
    });
  }

  function leaf(text) {
    var doc = new DOMParser().parseFromString(text, 'text/xml');
    var o = {};
    if (doc.getElementsByTagName('parsererror').length) { o._error = 'bad-response'; return o; }
    var all = doc.getElementsByTagName('*');
    for (var i = 0; i < all.length; i++) {
      if (all[i].children.length === 0) o[all[i].tagName.toLowerCase()] = all[i].textContent.trim();
    }
    o._error = doc.getElementsByTagName('error').length ? (o.code || 'unknown') : null;
    return o;
  }

  function pick(m, keys) {
    for (var i = 0; i < keys.length; i++) {
      var v = m[keys[i]];
      if (v !== undefined && v !== '') return v;
    }
    return undefined;
  }

  function getToken() {
    return api('/html/home.html').then(function (h) {
      var meta = new DOMParser().parseFromString(h, 'text/html').querySelector('meta[name="csrf_token"]');
      if (meta && meta.getAttribute('content')) return meta.getAttribute('content');
      return api('/api/webserver/token').then(function (x) {
        var t = leaf(x).token;
        if (!t) throw new Error('CSRF token not found');
        return t;
      });
    });
  }

  function post(path, xml) {
    return getToken().then(function (tok) {
      return api(path, {
        method: 'POST',
        headers: { '__RequestVerificationToken': tok, 'Content-Type': 'application/xml' },
        body: '<?xml version="1.0" encoding="UTF-8"?>' + xml
      });
    }).then(function (txt) {
      var m = leaf(txt);
      if (m._error) throw new Error('Router error ' + m._error);
      return m;
    });
  }

  function readNetMode() {
    return api('/api/net/net-mode').then(function (t) {
      var m = leaf(t);
      if (m._error) throw new Error('Router error ' + m._error);
      return { mode: m.networkmode, nb: m.networkband, lte: m.lteband, nr: m.nrband };
    });
  }

  function postNetMode(c) {
    var mode = /^\d{1,2}$/.test(c.mode || '') ? c.mode : '00';
    var nb = core.isHex(c.nb) ? c.nb : NETBAND_ALL;
    var lte = core.isHex(c.lte) ? c.lte : LTE_AUTO;

    var nrx = core.isHex(c.nr) ? '<NRBand>' + c.nr + '</NRBand>' : '';
    return post('/api/net/net-mode',
      '<request><NetworkMode>' + mode + '</NetworkMode><NetworkBand>' + nb + '</NetworkBand>' +
      '<LTEBand>' + lte + '</LTEBand>' + nrx + '</request>');
  }

  var METRICS = [
    ['rsrp', 'RSRP', -120, -60, 'dBm', 'g4'], ['rsrq', 'RSRQ', -20, -3, 'dB', 'g4'], ['sinr', 'SINR', -5, 25, 'dB', 'g4'],
    ['nrsrp', 'NR RSRP', -120, -60, 'dBm', 'g5'], ['nrsrq', 'NR RSRQ', -20, -3, 'dB', 'g5'], ['nsinr', 'NR SINR', -5, 25, 'dB', 'g5']
  ];
  var FDD = [1, 3, 5, 7, 8, 18, 19, 20, 26, 28, 32];
  var TDD = [34, 38, 39, 40, 41, 42, 43];
  var NRB = [1, 3, 5, 7, 8, 20, 28, 38, 40, 41, 77, 78, 79];

  var CSS = [
    ':host{all:initial}',
    '*{box-sizing:border-box}',
    '[hidden]{display:none!important}',
    '#bar{position:fixed;top:0;left:0;width:100%;z-index:2147483647;font:13px/1.3 sans-serif;background:#0a0a0a;color:#eee;max-height:100vh;overflow:auto}',
    '#toggle{height:22px;line-height:22px;text-align:center;cursor:pointer;background:#2b2;color:#000;font-size:12px;font-weight:bold}',
    '.grid{display:flex;flex-wrap:wrap;gap:10px;padding:10px}',
    '.box{flex:1 1 220px;min-width:0;padding:10px;border:1px solid #333;background:#050505;border-radius:4px}',
    'h3{margin:0 0 8px;font-size:11px;color:#f33;text-transform:uppercase}',
    'h3.y{color:#ee0}',
    '.m,.r{display:flex;justify-content:space-between;gap:12px;padding:2px 0}',
    '.r span{flex:none}',
    '.r b{min-width:0;text-align:right;overflow-wrap:anywhere}',
    '.m b,.r b{color:#0f0}',
    '.bar{height:8px;background:#222;margin:2px 0 6px;border-radius:2px;overflow:hidden}',
    '.bar i{display:block;height:100%;width:0;transition:width .3s}',
    '.btns{display:grid;grid-template-columns:repeat(auto-fit,minmax(54px,1fr));gap:4px;margin-top:10px}',
    '.btn{padding:8px 4px;cursor:pointer;border-radius:3px;color:#fff;font-size:10px;font-weight:bold;text-align:center;background:#333;user-select:none}',
    '.btn:hover,.chip:hover{filter:brightness(1.3)}',
    '[data-act]:focus-visible{outline:2px solid #fff;outline-offset:1px}',
    '#inp,#pw{width:100%;margin-top:8px;background:#000;color:#0f0;border:1px solid #444;padding:5px;font:12px monospace}',
    '.rem{display:block;margin-top:6px;font-size:11px;color:#aaa;cursor:pointer}.rem input{vertical-align:middle;margin-right:4px}',
    '#status{white-space:pre-line;padding:6px 10px;font-size:12px;min-height:26px;background:#111;border-top:1px solid #222}',
    '#status.ok{color:#0f0}#status.err{color:#f55}#status.warn{color:#fa0}',
    '.legend{padding:8px 10px;font-size:12px;background:#111;border-top:1px solid #222;display:flex;gap:14px;flex-wrap:wrap}',
    '.legend a{margin-left:auto;color:#2b2;text-decoration:none}',
    '.row{display:flex;gap:10px;align-items:center;padding:5px 10px;font-size:11px;color:#aaa;border-top:1px solid #222}',
    '.list{display:flex;gap:4px;flex-wrap:wrap}',
    '.chip{cursor:pointer;background:#1a1a1a;padding:3px 6px;border:1px solid #444;color:#ccc;font-size:10px;border-radius:2px}',
    '.chip.on{background:#2b2;border-color:#2b2;color:#000;font-weight:bold}',
    '.chip.del{background:#a00;border-color:#f55;color:#fff}',
    '#alarm{padding:6px 10px;font-size:12px;font-weight:bold;background:#d22;color:#fff}',
    '#toggle.alarm{background:#d22;color:#fff}',
    '#celllog{padding:4px 10px 8px;font:11px/1.4 monospace;color:#ccc;white-space:pre;overflow-x:auto}',
    '#bar.hide #v-enb,#bar.hide #v-cell,#bar.hide #v-pci,#bar.hide #celllog{filter:blur(6px);user-select:none}',
    'a{color:#0f0}'
  ].join('');

  function metricBox(title, grp) {
    var h = '<section class="box"><h3>' + title + '</h3>';
    METRICS.forEach(function (m) {
      if (m[5] !== grp) return;
      h += '<div class="m"><span>' + m[1] + '</span><b id="v-' + m[0] + '">---</b></div><div class="bar"><i id="b-' + m[0] + '"></i></div>';
    });
    return h + '<div class="m"><span>QUALITY</span><b id="q-' + grp + '">---</b></div></section>';
  }

  function row(label, id) { return '<div class="r"><span>' + label + '</span><b id="' + id + '">---</b></div>'; }

  function chip(band, label) {
    return '<span class="chip" role="button" tabindex="0" data-act="add" data-band="' + band + '">' + label + '</span>';
  }

  function chips(label, list) {
    return '<div class="row">' + label + '<div class="list">' + list.map(function (b) {
      return chip(String(b), 'B' + b);
    }).join('') + '</div></div>';
  }

  function btn(act, label, bg, title, val, fg) {
    return '<div class="btn" role="button" tabindex="0" data-act="' + act + '" style="background:' + bg + (fg ? ';color:' + fg : '') + '" title="' + title + '"' +
      (val !== undefined ? ' data-val="' + val + '"' : '') + '>' + label + '</div>';
  }

  var HTML =
    '<div id="bar"><div id="toggle" role="button" tabindex="0" data-act="toggle"></div><div id="content" hidden>' +
    '<div class="grid">' + metricBox('4G signal', 'g4') + metricBox('5G signal', 'g5') +
    '<section class="box"><h3 class="y">Hardware</h3>' +
    row('MOD', 'v-model') + row('ANT', 'v-ant') + row('SW', 'v-sw') + row('HW', 'v-hw') + row('IMEI', 'v-imei') +
    '<div class="btns">' +
    btn('suggest', 'SUGGEST', '#606', 'Fill the input with bands based on current signal (heuristic)') +
    btn('speed', 'OOKLA', '#048', 'Open speedtest.net') +
    btn('charts', 'CHARTS', '#f60', 'Live signal charts in a new window') +
    btn('csv', 'CSV', '#066', 'Download the signal log as CSV') +
    btn('alarm', 'ALARM', '#a06', 'Warn when the SINR stays below a threshold for a while') +
    btn('alert5g', 'ALERT 5G', '#a60', 'Warn when 5G disappears or the cell/band keeps changing') +
    btn('ai', 'AI', '#639', 'Open a window with a signal report to copy and paste into an AI chat (Gemini, Claude, ChatGPT)') +
    btn('hide', 'HIDE', '#357', 'Hide / show the IMEI and the cell data (ENB, CELL, PCI) for screenshots') +
    btn('session', 'LOGIN', '#0a6', 'Log in / out of the router session') +
    btn('reboot', 'REBOOT', '#b00', 'Restart the router') +
    btn('exit', 'EXIT', '#444', 'Close and clean up') + '</div>' +
    '<input id="pw" type="password" placeholder="router password (used for auto re-login)" autocomplete="off" spellcheck="false">' +
    '<label class="rem"><input id="pwr" type="checkbox"> remember password in this browser (plain text)</label></section>' +
    '<section class="box"><h3>Cell &amp; bands</h3>' +
    row('ENB', 'v-enb') + row('CELL', 'v-cell') + row('PCI', 'v-pci') + row('CFG', 'v-cfg') + row('ACT', 'v-act') +
    '<div class="btns">' +
    btn('set', 'N78', 'red', 'Preset: 4G 1,3,7 + n78', '1,3,7,n78') +
    btn('set', '4G', '#06f', 'Preset: LTE bands only (5G stays on automatic)', '1,3,7,20,32') +
    btn('set', 'AUTO', 'green', 'Reset to automatic band management', 'AUTO') +
    btn('apply', 'SET', '#2b2', 'Apply the selection (auto-rollback if signal is lost)', undefined, '#000') +
    btn('undo', 'UNDO', '#855', 'Restore the configuration before the last SET') +
    '</div>' +
    '<input id="inp" type="text" placeholder="1,3,n78  (empty = AUTO)" autocomplete="off" spellcheck="false"></section></div>' +
    '<div id="alarm" role="alert" hidden></div>' +
    '<div id="status" role="status"></div>' +
    '<div class="legend"><b>SINR:</b><span style="color:#0f0">&gt;20 excellent</span><span style="color:#ee0">13-20 good</span>' +
    '<span style="color:orange">0-13 fair</span><span style="color:#f55">&lt;0 poor</span>' +
    '<a href="https://github.com/Renato-4132/Huawei-CPE-Band-Selection" target="_blank" rel="noopener">GitHub</a></div>' +
    '<div class="row">MY<div class="list" id="presets"></div></div>' +
    chips('4G FDD', FDD) + chips('4G TDD', TDD) +
    '<div class="row">5G NR<div class="list">' + NRB.map(function (b) {
      return chip('n' + b, 'N' + b);
    }).join('') + '<span class="chip" role="button" tabindex="0" data-act="set" data-val="" style="background:#444;color:#fff">CLEAR</span></div></div>' +
    '<div class="row">CELL LOG<div class="list"><span class="chip" role="button" tabindex="0" data-act="cellcsv" title="Download the cell and band changes as CSV">CSV</span></div></div><div id="celllog"></div>' +
    '</div></div>';

  var host = document.createElement('div');
  host.id = 'hb-host';
  var root = host.attachShadow({ mode: 'open' });
  root.innerHTML = '<style>' + CSS + '</style>' + HTML;
  document.body.appendChild(host);

  function $(id) { return root.getElementById(id); }
  function text(id, v) { var e = $(id); if (e) e.textContent = v; }

  function setStatus(msg, kind) {
    var e = $('status');
    e.textContent = msg || '';
    e.className = kind || '';
    setSessionBtn();
  }

  function setSessionBtn() {
    var b = root.querySelector('[data-act="session"]');
    if (!b) return;
    b.textContent = S.out ? 'LOGIN' : 'LOGOUT';
    b.style.background = S.out ? '#0a6' : '#755';
    b.title = S.out ? 'Log in to the router with the password typed below' : 'Log out of the router session (automatic re-login stays off until you press LOGIN)';
  }

  function setToggleLabel() {
    var t = $('toggle');
    t.textContent = (S.alarmMsg ? '⚠ ALERT · ' : '') + (S.open ? '▲ CLOSE' : '▼ OPEN BAND MANAGER v' + VERSION);
    t.classList.toggle('alarm', !!S.alarmMsg);
  }
  setToggleLabel();

  function fixPadding() { document.body.style.paddingTop = $('bar').offsetHeight + 'px'; }
  var ro = null;
  if (typeof ResizeObserver !== 'undefined') { ro = new ResizeObserver(fixPadding); ro.observe($('bar')); }
  fixPadding();

  function syncChips() {
    var set = core.tokens($('inp').value);
    var chipsEls = root.querySelectorAll('.chip[data-band]');
    for (var i = 0; i < chipsEls.length; i++) {
      var on = set.indexOf(core.normToken(chipsEls[i].getAttribute('data-band'))) !== -1;
      chipsEls[i].classList.toggle('on', on);
    }
  }

  function setInput(v) { $('inp').value = v; syncChips(); }

  function mkChip(label, act, cls, title) {
    var c = document.createElement('span');
    c.className = 'chip' + (cls ? ' ' + cls : '');
    c.setAttribute('role', 'button');
    c.tabIndex = 0;
    c.setAttribute('data-act', act);
    if (title) c.title = title;
    c.textContent = label;
    return c;
  }

  function renderPresets() {
    var box = $('presets');
    box.textContent = '';
    S.presets.forEach(function (p, i) {
      var c = mkChip(S.pdel ? '✕ ' + p.n : p.n, S.pdel ? 'pdel' : 'puse', S.pdel ? 'del' : '', S.pdel ? 'Delete ' + p.n : p.v);
      c.setAttribute('data-i', String(i));
      box.appendChild(c);
    });
    box.appendChild(mkChip('SAVE', 'psave', '', 'Save the bands in the input as a preset'));
    if (S.presets.length) box.appendChild(mkChip(S.pdel ? 'DONE' : 'DEL', 'ptoggle', '', 'Delete presets'));
  }

  function storePresets() {
    if (!lsSet(PRESETS_KEY, JSON.stringify(S.presets))) setStatus('Browser storage unavailable: presets last only until this page is reloaded.', 'warn');
  }

  function presetSave() {
    var v = $('inp').value.trim();
    var p = core.parseBands(v);
    if (p.errors.length) return setStatus(p.errors.join('; '), 'err');
    if (p.auto || (!p.lte.length && !p.nr.length)) return setStatus('Type the bands to save first.', 'warn');
    var name = prompt('Name for this preset:', v.slice(0, 12));
    if (name === null) return;
    name = name.trim().slice(0, 16);
    if (!name) return;
    var idx = -1;
    S.presets.forEach(function (x, i) { if (x.n === name) idx = i; });
    if (idx === -1 && S.presets.length >= MAX_PRESETS) return setStatus('Preset limit reached (' + MAX_PRESETS + '): delete one first.', 'err');
    if (idx === -1) S.presets.push({ n: name, v: v }); else S.presets[idx].v = v;
    storePresets();
    renderPresets();
    setStatus('Preset "' + name + '" saved.', 'ok');
  }

  function presetUse(el) {
    var p = S.presets[parseInt(el.getAttribute('data-i'), 10)];
    if (!p) return;
    setInput(p.v);
    setStatus('Preset "' + p.n + '" loaded in the input. Press SET to apply.', 'ok');
  }

  function presetDel(el) {
    var i = parseInt(el.getAttribute('data-i'), 10);
    if (!S.presets[i]) return;
    var n = S.presets[i].n;
    S.presets.splice(i, 1);
    if (!S.presets.length) S.pdel = false;
    storePresets();
    renderPresets();
    setStatus('Preset "' + n + '" deleted.', 'ok');
  }

  function presetToggle() {
    S.pdel = !S.pdel;
    renderPresets();
    setStatus(S.pdel ? 'Delete mode: click a red preset to delete it, then press DONE.' : '', S.pdel ? 'warn' : '');
  }

  function renderCells() {
    var e = $('celllog');
    if (!S.cells.length) { e.textContent = 'No samples yet.'; return; }
    e.textContent = S.cells.slice(-8).reverse().map(function (c) {
      return c.time.slice(11) + '  ENB ' + (c.enb === '' ? '-' : c.enb) + '  PCI ' + (c.pci || '-') + '  ' + (c.act || '-') + '  (' + (c.first ? 'start' : c.chg.join('+')) + ')';
    }).join('\n');
  }

  function trackCell(enb, pci, act) {
    if (enb === '' && !pci && !act) return;
    var key = enb + '|' + pci + '|' + act;
    if (key === S.cellKey) return;
    var prev = S.cells.length ? S.cells[S.cells.length - 1] : null;
    var chg = [];
    if (prev) {
      if (prev.enb !== enb) chg.push('ENB');
      if (prev.pci !== pci) chg.push('PCI');
      if (prev.act !== act) chg.push('BAND');
    }
    S.cellKey = key;
    S.cells.push({ ts: Date.now(), time: localStamp(), enb: enb, pci: pci, act: act, first: !prev, chg: chg });
    if (S.cells.length > MAX_CELLS) S.cells.shift();
    renderCells();
    if (chartsOpen()) redrawCharts();
  }

  function dur(sec) { return sec < 120 ? sec + ' s' : Math.round(sec / 60) + ' min'; }

  function setAlarm(msg) {
    if (msg === S.alarmMsg) return;
    S.alarmMsg = msg;
    var e = $('alarm');
    e.hidden = !msg;
    e.textContent = msg ? '⚠ ' + msg : '';
    setToggleLabel();
  }

  function setAlarmBtn() {
    var b = root.querySelector('[data-act="alarm"]');
    if (b) b.textContent = 'ALARM ' + (S.alarm === null ? 'off' : '<' + S.alarm);
  }

  function setA5Btn() {
    var b = root.querySelector('[data-act="alert5g"]');
    if (b) b.textContent = 'ALERT 5G ' + (S.a5 ? 'on' : 'off');
  }

  function toggleA5() {
    S.a5 = !S.a5; S.no5 = 0; S.seen5 = false;
    lsSet(A5_KEY, S.a5 ? '1' : '0');
    if (!S.a5) setAlarm('');
    setA5Btn();
    setStatus(S.a5 ? '5G alert on: warns if 5G is lost for ' + LOSS5G_SECONDS + ' s or the cell/band changes ' + CELLCHG_MAX + '+ times in ' + dur(CELLCHG_WINDOW) + '. Polling continues even with the panel closed.' : '5G alert off.', 'ok');
  }

  function evalAlarm(nums) {
    if (S.watch || (S.alarm === null && !S.a5)) { S.low = {}; S.no5 = 0; setAlarm(''); return; }
    var now = Date.now(), msgs = [];
    if (S.alarm !== null) {
      [['sinr', '4G'], ['nsinr', '5G']].forEach(function (k) {
        var v = nums[k[0]];
        if (isFinite(v) && v < S.alarm) {
          if (!S.low[k[0]]) S.low[k[0]] = now;
          var el = Math.round((now - S.low[k[0]]) / 1000);
          if (el >= ALARM_SECONDS) msgs.push(k[1] + ' SINR ' + v + ' dB, below ' + S.alarm + ' dB for ' + dur(el));
        } else { S.low[k[0]] = 0; }
      });
    } else { S.low = {}; }
    if (S.a5) {
      if (isFinite(nums.nrsrp) || isFinite(nums.nsinr)) { S.seen5 = true; S.no5 = 0; }
      else if (S.seen5) {
        if (!S.no5) S.no5 = now;
        var e5 = Math.round((now - S.no5) / 1000);
        if (e5 >= LOSS5G_SECONDS) msgs.push('5G lost for ' + dur(e5));
      }
      var n = S.cells.filter(function (c) { return !c.first && c.ts >= now - CELLCHG_WINDOW * 1000; }).length;
      if (n >= CELLCHG_MAX) msgs.push(n + ' cell/band changes in the last ' + dur(CELLCHG_WINDOW));
    }
    setAlarm(msgs.join(' | '));
  }

  function alarmCfg() {
    var r = prompt('Alarm: warn when the SINR stays below this value (dB) for ' + ALARM_SECONDS + ' s.\nType off to disable.', S.alarm === null ? '5' : String(S.alarm));
    if (r === null) return;
    r = r.trim().replace(',', '.');
    if (/^(off|no)?$/i.test(r)) {
      S.alarm = null;
    } else if (/^-?\d+(\.\d+)?$/.test(r)) {
      S.alarm = parseFloat(r);
    } else {
      return setStatus('Invalid threshold: type a number or off.', 'err');
    }
    S.low = {};
    lsSet(ALARM_KEY, S.alarm === null ? '' : String(S.alarm));
    setAlarm('');
    setAlarmBtn();
    setStatus(S.alarm === null ? 'SINR alarm off.' : 'SINR alarm on: below ' + S.alarm + ' dB for ' + ALARM_SECONDS + ' s. Polling continues even with the panel closed.', 'ok');
  }

  function applyImei() {
    text('v-imei', S.imei ? (S.hide ? '••••••••' + S.imei.slice(-4) : S.imei) : '---');
  }

  function applyHide() {
    $('bar').classList.toggle('hide', S.hide);
    applyImei();
    var b = root.querySelector('[data-act="hide"]');
    if (b) b.textContent = S.hide ? 'SHOW' : 'HIDE';
  }

  function toggleHide() {
    S.hide = !S.hide;
    lsSet(HIDE_KEY, S.hide ? '1' : '0');
    applyHide();
  }

  renderPresets();
  renderCells();
  setAlarmBtn();
  setA5Btn();
  setSessionBtn();
  S.hide = lsGet(HIDE_KEY) !== '0';
  applyHide();

  (function () {
    var saved = lsGet(PW_KEY);
    if (saved) { $('pw').value = saved; $('pwr').checked = true; }
  })();

  function fmt(v, unit) { return isNaN(v) ? '---' : v + unit; }

  function setQuality(grp, sinr) {
    var e = $('q-' + grp);
    if (!e) return;
    var q = isNaN(sinr) ? ['---', '#0f0'] : (sinr > 20 ? ['EXCELLENT', '#0f0'] : (sinr >= 13 ? ['GOOD', '#ee0'] : (sinr >= 0 ? ['FAIR', 'orange'] : ['POOR', '#f55'])));
    e.textContent = q[0];
    e.style.color = q[1];
  }

  function refresh() {
    return api('/api/device/signal').then(function (t) {
      var m = leaf(t);
      if (m._error) throw new Error('Router error ' + m._error);
      loadStatic();
      var sig = sigRaw(m);
      var nums = {};
      METRICS.forEach(function (s) {
        var v = core.num(sig[s[0]]);
        nums[s[0]] = v;
        text('v-' + s[0], fmt(v, s[4]));
        var pc = core.pct(v, s[2], s[3]);
        var bar = $('b-' + s[0]);
        bar.style.width = pc + '%';
        bar.style.background = pc < 40 ? '#f00' : (pc < 75 ? '#fa0' : '#0f0');
      });
      setQuality('g4', nums.sinr);
      setQuality('g5', nums.nsinr);
      pushHist(nums);
      evalAlarm(nums);

      var cid = parseInt(m.cell_id, 10);
      if (isFinite(cid)) {
        var enb = Math.floor(cid / 256);
        var el = $('v-enb');
        el.textContent = '';
        if (S.plmn) {
          var a = document.createElement('a');
          a.href = 'https://www.lteitaly.it/it/internal/map.php#bts=' + S.plmn + '.' + enb;
          a.target = '_blank'; a.rel = 'noopener'; a.textContent = enb;
          el.appendChild(a);
        } else { el.textContent = enb; }
        text('v-cell', String(cid));
      }
      text('v-pci', m.pci || '---');
      var band = m.band ? m.band.replace(/@\d+/g, '') : '';
      var nrband = pick(m, ['nrband', 'nr_band']);
      var act = [band, nrband].filter(Boolean).join(' + ');
      text('v-act', act || '---');
      var enbv = isFinite(cid) ? Math.floor(cid / 256) : '';
      trackCell(enbv, m.pci || '', act);
      logRow(nums, enbv, m.pci, act);
    });
  }

  function refreshCfg() {
    return readNetMode().then(function (c) { text('v-cfg', core.describe(c.lte, c.nr)); })
      .catch(function () { text('v-cfg', '?'); });
  }

  function loadStatic() {
    if (S.loaded) return;
    S.loaded = true;
    api('/api/device/information').then(function (t) {
      var m = leaf(t);
      if (m._error) { S.loaded = false; return; }
      refreshCfg();
      text('v-model', m.devicename || '---');
      text('v-sw', m.softwareversion || '---');
      text('v-hw', m.hardwareversion || '---');
      S.imei = m.imei || '';
      applyImei();
    }).catch(function () { S.loaded = false; });
    api('/api/device/antenna_type').then(function (t) {
      var m = leaf(t);
      text('v-ant', (m.antenna1type === '1' ? 'EXT' : 'INT') + '/' + (m.antenna2type === '1' ? 'EXT' : 'INT'));
    }).catch(function () {});
    api('/api/net/current-plmn').then(function (t) {
      var n = leaf(t).numeric;
      if (n && /^\d{5,6}$/.test(n)) S.plmn = n;
    }).catch(function () {});
  }

  function chartsOpen() { return !!(S.chartWin && !S.chartWin.closed); }

  function tick() {
    if (S.destroyed) return;

    var on = S.alarm !== null || S.a5;
    var visible = !document.hidden || chartsOpen() || on;
    if ((!S.open && !chartsOpen() && !on) || S.busy || !visible || loginBusy) return schedule();
    if (S.out) {

      if (!S.autoOff && $('pw').value && (S.autoTries || 0) < 3 && Date.now() - (S.lastAuto || 0) > 30000) {
        S.lastAuto = Date.now(); S.autoTries = (S.autoTries || 0) + 1;
        setStatus('Session expired: logging in again automatically (attempt ' + S.autoTries + '/3)…', 'warn');
        doLogin(true);
        return schedule();
      }

      S.outTick = (S.outTick || 0) + 1;
      if (S.outTick % 5 === 0) {
        S.busy = true;
        api('/api/user/state-login').then(function (t) {
          if (leaf(t).state === '0') { S.out = false; setStatus('Logged in again.', 'ok'); }
        }).catch(function () {}).then(function () { S.busy = false; });
      }
      return schedule();
    }
    S.busy = true;
    refresh().catch(function (e) {
      if (/\b(125002|100003)\b/.test(e.message)) {
        S.out = true; S.outTick = 0;
        setStatus('Logged out (' + e.message + '). Type the password below and press LOGIN.', 'warn');
      } else if (!S.watch) setStatus('Signal read failed: ' + e.message, 'err');
    }).then(function () { S.busy = false; schedule(); });
  }
  function schedule() {
    if (S.destroyed) return;

    if (chartsOpen()) redrawCharts();
    S.timer = setTimeout(tick, 2000);
  }
  schedule();

  S.keep = setInterval(function () { if (!S.destroyed && !S.out && !loginBusy) api('/api/user/heartbeat').catch(function () {}); }, 15000);

  function hasSignal(m) {
    return [m.rsrp, pick(m, ['nr_rsrp', 'nrrsrp', 'z5g_rsrp', 'nrrsrp0'])].some(function (v) { return isFinite(core.num(v)); });
  }

  function leaveGuard(e) {
    if (!S.watch) return;
    e.preventDefault();
    e.returnValue = '';
  }
  window.addEventListener('beforeunload', leaveGuard);

  function restore(prev, tries) {
    postNetMode(prev || { mode: '00' }).then(function () {
      S.watch = false;
      setStatus('Previous configuration restored.', 'warn');
      refreshCfg();
    }).catch(function (e) {
      if (tries > 0 && !S.destroyed) { S.watchTimer = setTimeout(function () { restore(prev, tries - 1); }, 4000); }
      else { S.watch = false; setStatus('Automatic restore failed (' + e.message + '). Use UNDO or reboot the router.', 'err'); }
    });
  }

  function startWatchdog(prev, label) {
    var t0 = Date.now();
    S.watch = true;
    (function poll() {
      if (S.destroyed) return;
      var el = Math.round((Date.now() - t0) / 1000);
      api('/api/device/signal').then(function (t) { return hasSignal(leaf(t)); }).catch(function () { return false; })
        .then(function (ok) {
          if (S.destroyed) return;
          if (ok && el >= WATCHDOG_MIN_WAIT) { S.watch = false; setStatus('Active: ' + label, 'ok'); refreshCfg(); return; }
          if (el >= WATCHDOG_SECONDS) { setStatus('No signal after ' + WATCHDOG_SECONDS + ' s: restoring previous configuration…', 'err'); restore(prev, 5); return; }
          setStatus('Applied "' + label + '". Verifying signal… ' + (WATCHDOG_SECONDS - el) + ' s to automatic rollback (keep this tab open)', 'warn');
          S.watchTimer = setTimeout(poll, 3000);
        });
    })();
  }

  function applyBands() {
    if (S.watch) return setStatus('A change is still being verified, please wait.', 'warn');
    var p = core.parseBands($('inp').value);
    if (p.errors.length) return setStatus(p.errors.join('; '), 'err');
    if (!p.auto && !p.lte.length && !p.nr.length) return setStatus('No band selected. Type AUTO (or leave empty) to reset.', 'err');
    if (!p.auto && p.lte.length && p.lte.every(function (b) { return SDL_BANDS.indexOf(b) !== -1; })) {
      return setStatus('Only downlink-only LTE bands selected (e.g. B32): add at least one FDD/TDD band.', 'err');
    }
    var label = p.auto ? 'AUTO' : (p.lte.length ? 'B' + p.lte.join(',B') : '') + (p.lte.length && p.nr.length ? ' ' : '') + (p.nr.length ? 'n' + p.nr.join(',n') : '');
    readNetMode().catch(function () { return null; }).then(function (prev) {
      var msg = 'Apply ' + label + '?';
      if (!p.auto) {
        msg += '\n\nLTE: ' + (p.lte.length ? 'locked to B' + p.lte.join(',B') : 'automatic') +
          '\nNR (5G): ' + (p.nr.length ? 'locked to n' + p.nr.join(',n') : 'automatic');
      }
      msg += '\n\nIf no signal is detected within ' + WATCHDOG_SECONDS + ' s the previous configuration is restored automatically (keep this tab open).';
      if (!prev) msg += '\n\nWARNING: the current configuration could not be read; rollback will go to AUTO.';
      if (!confirm(msg)) return;
      var cfg = {
        mode: (prev && prev.mode) || '00',
        nb: (prev && prev.nb) || NETBAND_ALL,
        lte: (p.auto || !p.lte.length) ? LTE_AUTO : core.bandsToMask(p.lte),
        nr: !(prev && prev.nr) ? undefined : ((p.auto || !p.nr.length) ? NR_AUTO : core.bandsToMask(p.nr))
      };
      if (p.auto) cfg.mode = '00';
      S.lastCfg = prev;
      saveCfg();
      setStatus('Sending…', 'warn');
      return postNetMode(cfg).then(function () { startWatchdog(prev, label); });
    }).catch(function (e) { setStatus('Apply failed: ' + e.message, 'err'); });
  }

  function undo() {
    if (S.watch) return setStatus('A change is still being verified, please wait.', 'warn');
    if (!S.lastCfg) return setStatus('Nothing to undo.', 'warn');
    postNetMode(S.lastCfg).then(function () { setStatus('Previous configuration restored.', 'ok'); refreshCfg(); })
      .catch(function (e) { setStatus('Undo failed: ' + e.message, 'err'); });
  }

  function reboot() {
    if (!confirm('Reboot the router?')) return;
    post('/api/device/control', '<request><Control>1</Control></request>')
      .then(function () { setStatus('Rebooting…', 'warn'); })
      .catch(function (e) { setStatus('Reboot failed: ' + e.message, 'err'); });
  }

  function sigRaw(m) {
    return {
      rsrp: m.rsrp, rsrq: m.rsrq, sinr: m.sinr,
      nrsrp: pick(m, ['nr_rsrp', 'nrrsrp', 'z5g_rsrp', 'nrrsrp0']),
      nrsrq: pick(m, ['nr_rsrq', 'nrrsrq', 'z5g_rsrq', 'nrrsrq0']),
      nsinr: pick(m, ['nr_sinr', 'nrsinr', 'z5g_sinr', 'nrsinr0'])
    };
  }

  function readSig() {
    return api('/api/device/signal').then(function (t) {
      var m = leaf(t);
      if (m._error) throw new Error('Router error ' + m._error);
      var r = sigRaw(m), o = {};
      Object.keys(r).forEach(function (k) { o[k] = core.num(r[k]); });
      return o;
    });
  }

  function localStamp() {
    return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19).replace('T', ' ');
  }

  function logRow(nums, enb, pci, act) {
    S.log.push([localStamp()].concat(METRICS.map(function (s) { return isNaN(nums[s[0]]) ? '' : nums[s[0]]; }), [enb, pci || '', act]));
    if (S.log.length > MAX_LOG) S.log.shift();
  }

  function csvCell(v) { v = String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }

  function download(name, content, doc) {

    var document = (doc && doc.nodeType === 9) ? doc : window.document;
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([content], { type: 'text/csv' }));
    a.download = name + '-' + localStamp().replace(/[: ]/g, '-') + '.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
  }

  function csv(doc) {
    if (!S.log.length) return setStatus('No samples yet: open the panel and wait a few seconds.', 'warn');
    var head = 'time,' + METRICS.map(function (m) { return m[0]; }).join(',') + ',enb,pci,band';
    download('signal', head + '\n' + S.log.map(function (r) { return r.map(csvCell).join(','); }).join('\n') + '\n', doc);
    setStatus('CSV saved: ' + S.log.length + ' samples.', 'ok');
  }

  function cellCsv(doc) {
    if (!S.cells.length) return setStatus('No cell changes logged yet.', 'warn');
    var body = S.cells.map(function (c) {
      return [c.time, c.enb, c.pci, c.act, c.first ? 'start' : c.chg.join('+')].map(csvCell).join(',');
    });
    download('cells', 'time,enb,pci,band,change\n' + body.join('\n') + '\n', doc);
    setStatus('Cell log saved: ' + S.cells.length + ' entries.', 'ok');
  }

  var CHART_DEFS = [['rsrp', '4G RSRP'], ['sinr', '4G SINR'], ['nrsrp', '5G RSRP'], ['nsinr', '5G SINR']];

  function ago(sec) {
    if (sec < 120) return Math.round(sec) + ' s';
    if (sec < 7200) return Math.round(sec / 60) + ' min';
    return (Math.round(sec / 360) / 10) + ' h';
  }

  function series(id) {
    var from = Date.now() - S.win * 1000, pts = [];
    S.hist.forEach(function (h) {
      var v = h.n[id];
      if (h.ts >= from && isFinite(v)) pts.push({ v: v, ts: h.ts });
    });
    if (pts.length <= MAX_POINTS) return pts;
    var bw = S.win * 1000 / MAX_POINTS, out = [], cur = null;
    function flush() { out.push({ v: Math.round(cur.s / cur.c * 10) / 10, ts: cur.t / cur.c }); }
    pts.forEach(function (p) {
      var b = Math.floor((p.ts - from) / bw);
      if (cur && cur.b !== b) { flush(); cur = null; }
      if (!cur) cur = { b: b, s: 0, t: 0, c: 0 };
      cur.s += p.v; cur.t += p.ts; cur.c++;
    });
    if (cur) flush();
    return out;
  }

  var CELL_LINE = '#4af';

  function chartColor(id, v) {
    if (id === 'sinr' || id === 'nsinr') return v >= 13 ? '#0f0' : (v >= 0 ? '#fa0' : '#f00');
    var m = null;
    METRICS.forEach(function (x) { if (x[0] === id) m = x; });
    if (!m) return '#0f0';
    var pc = core.pct(v, m[2], m[3]);
    return pc < 40 ? '#f00' : (pc < 75 ? '#fa0' : '#0f0');
  }

  function drawChart(c) {
    var cv = c.cv, w = cv.clientWidth, h = cv.clientHeight;
    if (!w || !h) return;
    cv.width = w; cv.height = h;
    var ctx = cv.getContext('2d');
    if (!ctx) return;
    ctx.fillStyle = '#080808'; ctx.fillRect(0, 0, w, h);
    var d = series(c.id), n = d.length;
    var gapMs = Math.max(6000, 3 * S.win * 1000 / MAX_POINTS);
    var stale = n ? Date.now() - d[n - 1].ts : 0;
    c.label.textContent = c.name + '  ' + (!n ? '--' : (stale > gapMs ? 'NO DATA for ' + ago(stale / 1000) + ' (last ' + d[n - 1].v + ')' : d[n - 1].v));
    if (n < 2) return;
    var vals = d.map(function (p) { return p.v; });
    var lo = Math.min.apply(null, vals) - 3, hi = Math.max.apply(null, vals) + 3;
    var px = 44, py = 24, pr = 14;
    var t0 = d[0].ts, t1 = Math.max(d[n - 1].ts, Date.now()), span = (t1 - t0) || 1;
    function X(i) { return px + (d[i].ts - t0) / span * (w - px - pr); }
    function Y(v) { return h - py - (v - lo) / (hi - lo) * (h - 2 * py); }
    ctx.font = '10px monospace'; ctx.fillStyle = '#888'; ctx.strokeStyle = '#222'; ctx.lineWidth = 1;
    for (var g = 0; g <= 3; g++) {
      var gv = lo + (hi - lo) * g / 3, gy = Y(gv);
      ctx.beginPath(); ctx.moveTo(px, gy); ctx.lineTo(w - pr, gy); ctx.stroke();
      ctx.fillText(gv.toFixed(0), 4, gy + 3);
    }
    for (var k = 0; k <= 4; k++) {
      var tx = px + k * (w - px - pr) / 4;
      ctx.textAlign = k === 0 ? 'left' : (k === 4 ? 'right' : 'center');
      ctx.fillText(k === 4 ? '0 s' : '-' + ago(span / 1000 * (4 - k) / 4), tx, h - 4);
    }
    ctx.textAlign = 'left';
    ctx.strokeStyle = CELL_LINE; ctx.lineWidth = 1;
    if (ctx.setLineDash) ctx.setLineDash([3, 3]);
    S.cells.forEach(function (e) {
      if (e.first || e.ts < t0 || e.ts > t1) return;
      var ex = px + (e.ts - t0) / span * (w - px - pr);
      ctx.beginPath(); ctx.moveTo(ex, 0); ctx.lineTo(ex, h - py); ctx.stroke();
    });
    if (ctx.setLineDash) ctx.setLineDash([]);

    ctx.lineWidth = 2; ctx.lineJoin = 'round';
    ctx.fillStyle = 'rgba(255,0,0,0.16)';
    for (var si = 1; si < n; si++) {
      if (d[si].ts - d[si - 1].ts > gapMs) {
        ctx.fillRect(X(si - 1), 0, X(si) - X(si - 1), h - py);
        continue;
      }
      ctx.strokeStyle = chartColor(c.id, (d[si - 1].v + d[si].v) / 2);
      ctx.beginPath(); ctx.moveTo(X(si - 1), Y(d[si - 1].v)); ctx.lineTo(X(si), Y(d[si].v)); ctx.stroke();
    }
    if (stale > gapMs) {
      ctx.fillStyle = 'rgba(255,0,0,0.16)';
      ctx.fillRect(X(n - 1), 0, w - pr - X(n - 1), h - py);
      ctx.fillStyle = '#f55'; ctx.fillText('NO DATA', Math.max(X(n - 1) + 4, px), 12);
    }
    var drawn = [];
    function free(x) { return drawn.every(function (q) { return Math.abs(q - x) >= 34; }); }
    function mark(i, up) {
      var x = X(i), y = Y(vals[i]), s = String(vals[i]);
      drawn.push(x);
      ctx.fillStyle = '#ee0';
      ctx.beginPath(); ctx.arc(x, y, 2.5, 0, 6.2832); ctx.fill();
      var tw = ctx.measureText(s).width;
      var lx = Math.min(Math.max(x - tw / 2, px), w - pr - tw + 8);
      ctx.fillText(s, lx, up ? Math.max(y - 6, 10) : y + 12);
    }
    var imax = vals.indexOf(Math.max.apply(null, vals)), imin = vals.indexOf(Math.min.apply(null, vals));
    mark(imax, true);
    if (imin !== imax) mark(imin, false);
    for (var i = 1; i < n - 1; i++) {
      var v = vals[i];
      if (v > vals[i - 1] && v >= vals[i + 1] && free(X(i))) mark(i, true);
      else if (v < vals[i - 1] && v <= vals[i + 1] && free(X(i))) mark(i, false);
    }
    if (free(X(n - 1))) mark(n - 1, vals[n - 1] >= vals[n - 2]);
  }

  function redrawCharts() { S.charts.forEach(drawChart); }

  function pushHist(nums) {
    var now = Date.now(), cut = now - HIST_SECONDS * 1000;
    S.hist.push({ ts: now, n: nums });
    while (S.hist.length && S.hist[0].ts < cut) S.hist.shift();
    if (chartsOpen()) redrawCharts(); else S.charts = [];
  }

  function openCharts() {
    if (chartsOpen()) { S.chartWin.focus(); return; }
    var w = window.open('', '_blank');
    if (!w) return setStatus('Popup blocked: allow popups for this page.', 'warn');
    var d = w.document;
    d.title = 'Signal charts';
    var st = d.createElement('style');
    st.textContent = 'body{margin:0;background:#050505;color:#0f0;font:12px monospace;display:flex;flex-direction:column;height:100vh}' +
      '.c{flex:1;min-height:0;display:flex;flex-direction:column;border-bottom:1px solid #222}' +
      '.l{background:#000;color:#f55;padding:3px 8px;font-weight:bold}canvas{flex:1;min-height:0;width:100%}' +
      '.t{display:flex;gap:6px;align-items:center;padding:4px 8px;background:#000;border-bottom:1px solid #222;color:#888}' +
      '.t b{cursor:pointer;padding:2px 8px;border:1px solid #444;color:#ccc;font-weight:normal}' +
      '.t b.on{background:#2b2;border-color:#2b2;color:#000}';
    d.head.appendChild(st);
    var bar = d.createElement('div'); bar.className = 't';
    var lab = d.createElement('span'); lab.textContent = 'Window:'; bar.appendChild(lab);
    [[600, '10 min'], [3600, '1 h'], [21600, '6 h']].forEach(function (x) {
      var b = d.createElement('b');
      b.textContent = x[1];
      b.className = S.win === x[0] ? 'on' : '';
      b.addEventListener('click', function () {
        S.win = x[0];
        Array.prototype.forEach.call(bar.querySelectorAll('b'), function (e) { e.className = e === b ? 'on' : ''; });
        redrawCharts();
      });
      bar.appendChild(b);
    });
    [['CSV', 'signal samples', csv], ['CELL CSV', 'cell/band changes', cellCsv]].forEach(function (x) {
      var b = d.createElement('b');
      b.textContent = x[0]; b.title = 'Download ' + x[1] + ' as CSV';
      b.style.marginLeft = x[0] === 'CSV' ? '16px' : '0';
      b.addEventListener('click', function () {
        var n = x[0] === 'CSV' ? S.log.length : S.cells.length;
        x[2](d);
        var old = b.textContent; b.textContent = n ? 'saved' : 'empty';
        setTimeout(function () { b.textContent = old; }, 1200);
      });
      bar.appendChild(b);
    });
    var key = d.createElement('span');
    key.style.marginLeft = 'auto'; key.style.color = CELL_LINE;
    key.textContent = 'dashed = cell/band change';
    var key2 = d.createElement('span');
    key2.style.marginLeft = '16px';
    key2.innerHTML = '<span style="color:#0f0">green good</span> · <span style="color:#fa0">orange fair</span> · <span style="color:#f00">red poor</span>';
    bar.appendChild(key2);
    bar.appendChild(key);
    d.body.appendChild(bar);
    S.charts = CHART_DEFS.map(function (def) {
      var box = d.createElement('div'); box.className = 'c';
      var l = d.createElement('div'); l.className = 'l'; l.textContent = def[1];
      var cv = d.createElement('canvas');
      box.appendChild(l); box.appendChild(cv); d.body.appendChild(box);
      return { id: def[0], name: def[1], label: l, cv: cv };
    });
    S.chartWin = w;
    w.addEventListener('resize', redrawCharts);
    redrawCharts();
  }

  function toggle() {
    S.open = !S.open;
    $('content').hidden = !S.open;
    setToggleLabel();
    if (S.open) { loadStatic(); refreshCfg(); refresh().catch(function () {}); }
    fixPadding();
  }

  function toggleBand(b) {
    var i = $('inp');
    var cur = i.value.trim().toUpperCase() === 'AUTO' ? [] : i.value.split(/[\s,;]+/).filter(Boolean);
    var key = core.normToken(b);
    var idx = -1;
    cur.forEach(function (x, k) { if (core.normToken(x) === key) idx = k; });
    if (idx === -1) cur.push(b); else cur.splice(idx, 1);
    setInput(cur.join(','));
  }

  var SHA_K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ];

  function sha256(data) {
    var h = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    var l = data.length, n = (((l + 9 + 63) >> 6) << 6);
    var m = new Uint8Array(n);
    m.set(data); m[l] = 0x80;
    var bits = l * 8;
    m[n - 4] = (bits >>> 24) & 255; m[n - 3] = (bits >>> 16) & 255; m[n - 2] = (bits >>> 8) & 255; m[n - 1] = bits & 255;
    var w = new Uint32Array(64);
    for (var o = 0; o < n; o += 64) {
      var i;
      for (i = 0; i < 16; i++) w[i] = (m[o + 4 * i] << 24) | (m[o + 4 * i + 1] << 16) | (m[o + 4 * i + 2] << 8) | m[o + 4 * i + 3];
      for (i = 16; i < 64; i++) {
        var a15 = w[i - 15], a2 = w[i - 2];
        var s0 = ((a15 >>> 7) | (a15 << 25)) ^ ((a15 >>> 18) | (a15 << 14)) ^ (a15 >>> 3);
        var s1 = ((a2 >>> 17) | (a2 << 15)) ^ ((a2 >>> 19) | (a2 << 13)) ^ (a2 >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
      }
      var A = h[0], B = h[1], C = h[2], D = h[3], E = h[4], F = h[5], G = h[6], H = h[7];
      for (i = 0; i < 64; i++) {
        var S1 = ((E >>> 6) | (E << 26)) ^ ((E >>> 11) | (E << 21)) ^ ((E >>> 25) | (E << 7));
        var ch = (E & F) ^ (~E & G);
        var t1 = (H + S1 + ch + SHA_K[i] + w[i]) | 0;
        var S0 = ((A >>> 2) | (A << 30)) ^ ((A >>> 13) | (A << 19)) ^ ((A >>> 22) | (A << 10));
        var mj = (A & B) ^ (A & C) ^ (B & C);
        var t2 = (S0 + mj) | 0;
        H = G; G = F; F = E; E = (D + t1) | 0; D = C; C = B; B = A; A = (t1 + t2) | 0;
      }
      h[0] = (h[0] + A) | 0; h[1] = (h[1] + B) | 0; h[2] = (h[2] + C) | 0; h[3] = (h[3] + D) | 0;
      h[4] = (h[4] + E) | 0; h[5] = (h[5] + F) | 0; h[6] = (h[6] + G) | 0; h[7] = (h[7] + H) | 0;
    }
    var out = new Uint8Array(32);
    for (var j = 0; j < 8; j++) { out[4 * j] = h[j] >>> 24; out[4 * j + 1] = (h[j] >>> 16) & 255; out[4 * j + 2] = (h[j] >>> 8) & 255; out[4 * j + 3] = h[j] & 255; }
    return out;
  }

  function cat(a, b) { var r = new Uint8Array(a.length + b.length); r.set(a); r.set(b, a.length); return r; }

  function hmac256(key, msg) {
    if (key.length > 64) key = sha256(key);
    var ip = new Uint8Array(64), op = new Uint8Array(64), i;
    for (i = 0; i < 64; i++) { var k = i < key.length ? key[i] : 0; ip[i] = k ^ 0x36; op[i] = k ^ 0x5c; }
    return sha256(cat(op, sha256(cat(ip, msg))));
  }

  function pbkdf2_256(pw, salt, iter) {
    var u = hmac256(pw, cat(salt, new Uint8Array([0, 0, 0, 1])));
    var t = u.slice();
    for (var i = 1; i < iter; i++) {
      u = hmac256(pw, u);
      for (var j = 0; j < 32; j++) t[j] ^= u[j];
    }
    return t;
  }

  function hexBytes(s) {
    if (!/^([0-9a-fA-F]{2})+$/.test(s)) throw new Error('bad hex');
    var r = new Uint8Array(s.length / 2);
    for (var i = 0; i < r.length; i++) r[i] = parseInt(s.substr(2 * i, 2), 16);
    return r;
  }
  function bytesHex(b) { var s = ''; for (var i = 0; i < b.length; i++) s += (b[i] < 16 ? '0' : '') + b[i].toString(16); return s; }
  function utf8(s) { return new TextEncoder().encode(s); }

  function scramProof(password, saltHex, iterations, firstNonce, serverNonce) {
    var salted = pbkdf2_256(utf8(password), hexBytes(saltHex), iterations);
    var ck = hmac256(utf8('Client Key'), salted);
    var sig = hmac256(utf8(firstNonce + ',' + serverNonce + ',' + serverNonce), sha256(ck));
    var p = new Uint8Array(32);
    for (var i = 0; i < 32; i++) p[i] = ck[i] ^ sig[i];
    return bytesHex(p);
  }

  function rawReq(method, path, xml, token) {
    var headers = {};
    if (xml) headers['Content-Type'] = 'application/xml';
    if (token) headers['__RequestVerificationToken'] = token;
    return fetch(path, {
      method: method, credentials: 'same-origin', cache: 'no-store', headers: headers,
      body: xml ? '<?xml version="1.0" encoding="UTF-8"?>' + xml : undefined
    }).then(function (r) {
      return r.text().then(function (t) { return { text: t, token: r.headers.get('__RequestVerificationToken') }; });
    });
  }

  function savePw(pw) {
    if ($('pwr').checked) lsSet(PW_KEY, pw); else forgetPw();
  }
  function forgetPw(pw) {
    try { if (pw === undefined || localStorage.getItem(PW_KEY) === pw) localStorage.removeItem(PW_KEY); } catch (err) {  }
  }

  var loginBusy = false;
  function doLogin(auto) {
    var isAuto = auto === true;
    if (loginBusy) return;
    var pw = $('pw').value;
    if (!pw) return setStatus('Type the router password in the password field first.', 'warn');
    if (!isAuto) { S.autoOff = false; S.autoTries = 0; }
    loginBusy = true;
    var user = 'admin', firstNonce;
    var rnd = new Uint8Array(32); crypto.getRandomValues(rnd); firstNonce = bytesHex(rnd);
    setStatus('Login: checking the router state…', 'warn');
    rawReq('GET', '/api/user/state-login').then(function (r) {
      var st = leaf(r.text);
      if (st._error) throw new Error('state-login error ' + st._error);
      if (st.username) user = st.username;
      if (st.state === '0') { S.out = false; throw new Error('already logged in'); }
      if (st.lockstatus && st.lockstatus !== '0') throw new Error('login is locked by the router (wait ' + (st.remainwaittime || '?') + ' s)');
      return ['page0', 'page1', 'hdr', 'last32', 'full', 'meta0', 'meta1'];
    }).then(function (strategies) {
      var body = '<request><username>' + user + '</username><firstnonce>' + firstNonce + '</firstnonce><mode>1</mode></request>';

      var seen = [];
      function tryChallenge(i) {
        if (i >= strategies.length) throw new Error('challenge_login rejected (' + seen.join(', ') + ')');
        if (strategies[i].indexOf('page') === 0) {

          return api(location.href).then(function (h) {
            var ms = new DOMParser().parseFromString(h, 'text/html').querySelectorAll('meta[name="csrf_token"]');
            var mt = ms[parseInt(strategies[i].slice(4), 10)];
            if (!mt || !mt.getAttribute('content')) { seen.push(strategies[i] + ': no meta token'); return null; }
            return rawReq('POST', '/api/user/challenge_login', body, mt.getAttribute('content'));
          }).catch(function (err) { seen.push(strategies[i] + ': ' + err.message); return null; }).then(handle);
        }
        if (strategies[i].indexOf('meta') === 0) {

          var mt = document.querySelectorAll('meta[name="csrf_token"]')[parseInt(strategies[i].slice(4), 10)];
          if (!mt || !mt.getAttribute('content')) { seen.push(strategies[i] + ': no meta token'); return tryChallenge(i + 1); }
          return rawReq('POST', '/api/user/challenge_login', body, mt.getAttribute('content')).then(handle);
        }
        return rawReq('GET', '/api/webserver/token').then(function (t) {
          var tl = leaf(t.text);
          if (tl._error) { seen.push(strategies[i] + ': token request ' + tl._error); return null; }
          var tk = tl.token || '';
          var use = strategies[i] === 'hdr' ? (t.token || '') : (strategies[i] === 'last32' && tk.length > 32 ? tk.slice(-32) : tk);
          return rawReq('POST', '/api/user/challenge_login', body, use);
        }).then(handle);
        function handle(r) {
          if (!r) return tryChallenge(i + 1);
          var c = leaf(r.text);
          if (c._error) { seen.push(strategies[i] + ': ' + c._error); return tryChallenge(i + 1); }
          return { c: c, token: r.token };
        }
      }
      return tryChallenge(0);
    }).then(function (res) {
      var c = res.c;
      var iter = parseInt(c.iterations, 10);
      if (!c.salt || !c.servernonce || !(iter > 0 && iter <= 100000)) throw new Error('unexpected challenge response');
      if (c.servernonce.indexOf(firstNonce) !== 0) throw new Error('server nonce does not match');
      if (!res.token) throw new Error('no token received for authentication_login');
      var proof = scramProof(pw, c.salt, iter, firstNonce, c.servernonce);
      setStatus('Login: sending credentials…', 'warn');

      return rawReq('POST', '/api/user/authentication_login',
        '<request><clientproof>' + proof + '</clientproof><finalnonce>' + c.servernonce + '</finalnonce></request>', res.token);
    }).then(function (r) {
      var a = leaf(r.text);
      if (a._error) { var er = new Error('authentication_login error ' + a._error + ' (wrong password? not retried)'); er.authFail = true; throw er; }
      return rawReq('GET', '/api/user/state-login');
    }).then(function (r) {
      var st = leaf(r.text);
      if (st.state !== '0') throw new Error('login not confirmed (State ' + st.state + ')');
      S.out = false; S.autoTries = 0; S.autoOff = false;
      savePw(pw);
      setStatus((isAuto ? 'Session expired: logged in again automatically as ' : 'Logged in as ') + (st.username || 'admin') + '.', 'ok');
    }).catch(function (e) {
      if (isAuto && e.authFail) S.autoOff = true;
      if (e.authFail) forgetPw(pw);
      setStatus('Login failed: ' + e.message + (isAuto && e.authFail ? ' - automatic re-login disabled' : (isAuto ? ' (automatic attempt ' + S.autoTries + '/3)' : '')), e.message === 'already logged in' ? 'warn' : 'err');
    }).then(function () { loginBusy = false; });
  }

  function aiStats(key, ms) {
    var from = Date.now() - ms, v = [];
    S.hist.forEach(function (h) { var x = h.n[key]; if (h.ts >= from && isFinite(x)) v.push(x); });
    if (!v.length) return 'n/a';
    var sum = v.reduce(function (a, b) { return a + b; }, 0);
    return 'min ' + Math.min.apply(null, v) + ', avg ' + (Math.round(sum / v.length * 10) / 10) + ', max ' + Math.max.apply(null, v) + ' (' + v.length + ' samples)';
  }
  function aiReport() {
    var t = function (id) { var e = $(id); return e ? e.textContent : '---'; };
    var r = ['Router: ' + t('v-model') + ', antennas ' + t('v-ant'), 'Band configuration (LTE | NR): ' + t('v-cfg'),
      'Active bands now: ' + t('v-act'), 'eNB ' + t('v-enb') + ', cell ' + t('v-cell') + ', PCI ' + t('v-pci'), '',
      'Current signal:'];
    METRICS.forEach(function (m) { r.push('  ' + m[1] + ': ' + t('v-' + m[0])); });
    r.push('', 'Last 10 minutes:');
    METRICS.forEach(function (m) { r.push('  ' + m[1] + ' (' + m[4] + '): ' + aiStats(m[0], 600000)); });
    r.push('', 'Recent cell/band changes (newest last):');
    S.cells.slice(-10).forEach(function (c) {
      r.push('  ' + c.time + ' ENB ' + (c.enb === '' ? '-' : c.enb) + ' PCI ' + (c.pci || '-') + ' ' + (c.act || '-') + ' (' + (c.first ? 'start' : c.chg.join('+')) + ')');
    });
    return r.join('\n');
  }
  function aiPrompt() {
    var lang = navigator.language || 'en';
    return 'You analyse the 4G/5G signal of a Huawei 5G CPE router for a non-technical person. ' +
      'Reply in the language of this browser locale (' + lang + '), plain text only (no markdown, no asterisks), at most 12 short lines. ' +
      'Say if the signal is good, so-so or bad (SINR above 20 excellent, 13-20 good, 0-13 fair, below 0 poor). ' +
      'Point out what is weak or unstable (frequent cell changes, low SINR). ' +
      'Then suggest at most one or two band combinations to try with the SET button, written like 1,3,7,n78, with one simple reason each. ' +
      'Remember that 5G (n bands) depends on an LTE band, that B32 is downlink only, and that AUTO is a valid choice. ' +
      'If the data is missing or too short, say so instead of guessing.';
  }

  function doAi() {
    var text = aiPrompt() + '\n\nData:\n' + aiReport();
    var w = window.open('', '_blank');
    if (!w) return setStatus('Popup blocked: allow popups for this page.', 'warn');
    var d = w.document;
    d.title = 'Signal report for AI';
    var st = d.createElement('style');
    st.textContent = 'body{margin:0;background:#050505;color:#0f0;font:13px monospace;display:flex;flex-direction:column;height:100vh}' +
      '.t{display:flex;gap:8px;align-items:center;padding:8px;background:#000;border-bottom:1px solid #222}' +
      '.t b,.t a{cursor:pointer;padding:6px 14px;border:1px solid #444;color:#ccc;font-weight:bold;text-decoration:none;background:#1a1a1a;border-radius:3px}' +
      '.t b:hover,.t a:hover{filter:brightness(1.4)}.t b{background:#2b2;border-color:#2b2;color:#000}.t span{color:#888;margin-left:auto}' +
      'textarea{flex:1;min-height:0;width:100%;box-sizing:border-box;border:0;padding:10px;background:#080808;color:#0f0;font:12px/1.4 monospace;resize:none;outline:0}';
    d.head.appendChild(st);
    d.body.innerHTML = '<div class="t"><b id="c">COPY</b><a href="https://gemini.google.com/app" target="_blank" rel="noopener">OPEN GEMINI</a>' +
      '<span id="m">Press COPY, then paste it into an AI chat</span></div><textarea id="x" readonly></textarea>';
    var ta = d.getElementById('x'), msg = d.getElementById('m');
    ta.value = text;
    d.getElementById('c').addEventListener('click', function () {
      ta.focus(); ta.select();
      var ok = false;
      try { ok = d.execCommand('copy'); } catch (err) {  }
      if (!ok && w.navigator.clipboard) {
        w.navigator.clipboard.writeText(text).then(function () { msg.textContent = 'Copied! Now paste it into the AI chat.'; },
          function () { msg.textContent = 'Copy failed: press Ctrl+C on the selected text.'; });
        return;
      }
      msg.textContent = ok ? 'Copied! Now paste it into the AI chat.' : 'Copy failed: press Ctrl+C on the selected text.';
    });
    setStatus('Report window opened: press COPY and paste it into an AI chat.', 'ok');
  }

  function doLogout() {
    if (loginBusy) return;
    post('/api/user/logout', '<request><Logout>1</Logout></request>').then(function () {
      S.out = true; S.autoOff = true;
      setStatus('Logged out. Automatic re-login is off until you press LOGIN.', 'ok');
    }).catch(function (e) { setStatus('Logout failed: ' + e.message, 'err'); });
  }

  var actions = {
    session: function () { if (S.out) doLogin(); else doLogout(); },
    alert5g: toggleA5,
    logout: doLogout,
    ai: doAi,
    hide: toggleHide,
    login: doLogin,
    toggle: toggle,
    add: function (el) { toggleBand(el.getAttribute('data-band')); },
    set: function (el) { setInput(el.getAttribute('data-val') || ''); },
    apply: applyBands,
    undo: undo,
    csv: csv,
    cellcsv: cellCsv,
    alarm: alarmCfg,
    psave: presetSave,
    puse: presetUse,
    pdel: presetDel,
    ptoggle: presetToggle,
    suggest: function () {
      var rsrp = core.num(($('v-rsrp').textContent || ''));
      var sinr = core.num(($('v-sinr').textContent || ''));
      setInput(core.suggest(rsrp, sinr));
      setStatus('Suggestion based on the band you are currently on. Review it, then press SET.', 'warn');
    },
    speed: function () { window.open('https://www.speedtest.net', '_blank', 'noopener'); },
    charts: openCharts,
    reboot: reboot,
    exit: function () {
      if (confirm('Close Band Manager?')) destroy();
    }
  };

  root.addEventListener('click', function (e) {
    var el = e.target.closest ? e.target.closest('[data-act]') : null;
    if (el && actions[el.getAttribute('data-act')]) actions[el.getAttribute('data-act')](el);
  });

  root.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    if (e.target && e.target.id === 'pw') {
      if (e.key === 'Enter') { e.preventDefault(); doLogin(); }
      return;
    }
    if (e.target && e.target.id === 'inp') {
      if (e.key === 'Enter') { e.preventDefault(); applyBands(); }
      return;
    }
    var el = e.target && e.target.closest ? e.target.closest('[data-act]') : null;
    if (el) { e.preventDefault(); el.click(); }
  });

  $('inp').addEventListener('input', syncChips);

  function syncPw() {
    var v = $('pw').value;
    if ($('pwr').checked && v) lsSet(PW_KEY, v); else if (!$('pwr').checked) forgetPw();
  }
  $('pwr').addEventListener('change', syncPw);
  $('pw').addEventListener('input', syncPw);

  function destroy() {
    S.destroyed = true;
    clearTimeout(S.timer);
    clearInterval(S.keep);
    clearTimeout(S.watchTimer);
    if (ro) ro.disconnect();
    window.removeEventListener('beforeunload', leaveGuard);
    host.remove();
    document.body.style.paddingTop = S.bodyPad;
    try { if (chartsOpen()) S.chartWin.close(); } catch (err) {  }
    if (window.HB === api_) delete window.HB;
  }

  var api_ = { version: VERSION, destroy: destroy };
  window.HB = api_;
})();
