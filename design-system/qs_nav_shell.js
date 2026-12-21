/* Unified Shadow-DOM Floating Command Dock + window.QSBook v1 · Flagship v9 (42 Exhibits)
 * Spec: design-system/FLAGSHIP_V9_VISUAL_SPEC.md §0 (tokens), §1 (dock), §2 (QSBook contract + in-lab strip).
 * Boot order (spec §1.1): (1) install window.QSBook  (2) iframe guard  (3) render dock.
 * Zero dependencies, zero network. Never writes localStorage['studio-lang'] / ['studio-theme'].
 * Every tunable constant lives in CFG below (versioned config, not a hard rule) with its provenance.
 */
(function () {
  'use strict';

  /* ------------------------------------------------------------------ CFG */
  var CFG = Object.freeze({
    VERSION: 'v9',
    WEIGHT_SCALE: 1e6,          // §2.3 canonical integer weights; |w|*1e6 << 2^53 ⇒ integer-exact
    HOVER_INTENT_MS: 120,       // §1.3 popover hover-intent (CFG)
    TOAST_MS: 1200,             // §1.3 "Copied ✓" toast (CFG)
    NARROW_PX: 520,             // v8 shell breakpoint (build_github_pages.py v8 @media max-width:520px)
    LS_BOOK: 'qs-book-v1',
    LS_BOOK_SHA: 'qs-book-sha-v1',
    LS_ASOF: 'qs-asof-v1',
    LS_DOCK: 'qs-dock-state',
    BC_NAME: 'qs-book',
    // §1.4 crisis anchors = event day T (bar_date < asof ⇒ desk sees the T−1 close)
    CRISIS_ANCHORS: [
      { label: "'08 Lehman", asof: '2008-09-15', src: 'Lehman Ch.11 filing (pre-open Mon)' },
      { label: "'10 Flash", asof: '2010-05-06', src: 'Flash Crash (SEC/CFTC 2010 joint report)' },
      { label: "'11 US Cut", asof: '2011-08-08', src: 'First session after S&P US downgrade (Fri 08-05 after close)' },
      { label: "'15 ETF", asof: '2015-08-24', src: 'Aug-24 ETF dislocation / LULD halts' },
      { label: "'18 Volmag", asof: '2018-02-05', src: 'VIX spike, XIV termination' },
      { label: 'LIVE', asof: null, src: 'Reset to max available data' }
    ]
  });

  /* ------------------------------------------------- Exhibit registry (42) */
  // Kept in lock-step with build_github_pages.py EXHIBITS (test_github_pages.py asserts equality).
  var EXHIBITS = /*@EXHIBITS*/[{"num": "01", "id": "lob-engine", "title": "L2 Limit Order Book & Avellaneda–Stoikov Engine", "href": "14-lob-market-maker/lob_simulator.html", "hall": "microstructure", "tier": "crown-jewel"}, {"num": "02", "id": "pit-doctor-studio", "title": "Backtest PIT Doctor · AST & 20-Strategy Benchmark", "href": "15-pit-doctor-oss/pit_doctor_studio.html", "hall": "systems", "tier": "crown-jewel"}, {"num": "03", "id": "portfolio-optimizer", "title": "Whole-Share Integer & Multi-Sleeve ERC Optimizer", "href": "16-portfolio-optimizer/portfolio_optimizer.html", "hall": "finance", "tier": "crown-jewel"}, {"num": "04", "id": "quant-desk-demo", "title": "Quant Desk v3 · 4-Workspace Institutional Workbench & Live Crypto 24h (Demo)", "href": "12-public-demos/quant_desk_demo.html", "hall": "finance", "tier": "crown-jewel"}, {"num": "05", "id": "options-lego", "title": "Multi-Leg Options Lego · 2D Payoff Terrain", "href": "09-options-lego-builder/options_lego.html", "hall": "finance", "tier": "crown-jewel"}, {"num": "06", "id": "almgren-chriss", "title": "Almgren–Chriss Optimal Execution & Order Slicing Lab", "href": "17-almgren-chriss-execution/execution_lab.html", "hall": "desk1", "tier": "core-desk"}, {"num": "07", "id": "fix-sbe-latency", "title": "FIX 4.2 / SBE Binary Wire Protocol & Lock-Free SPSC Latency Lab", "href": "30-fix-sbe-low-latency/fix_latency_lab.html", "hall": "desk1", "tier": "core-desk"}, {"num": "08", "id": "trading-floor-wall", "title": "Cyber Trading Floor Ambient Wall · 6 Global Clocks, L2 & 3D SVI", "href": "36-trading-floor-wall/trading_floor_wall.html", "hall": "desk1", "tier": "core-desk"}, {"num": "09", "id": "quant-guide-arena", "title": "Zero-Backend BM25 Quant Knowledge Guide & 10-Stage Challenge Arena", "href": "33-quant-guide-arena/quant_guide_arena.html", "hall": "desk1", "tier": "core-desk"}, {"num": "10", "id": "portfolio-cv", "title": "30s Executive Portfolio & Printable PDF CV (v8 · 42 Systems)", "href": "29-portfolio-cv/portfolio_cv.html", "hall": "desk1", "tier": "core-desk"}, {"num": "11", "id": "technical-essays", "title": "Distill-Style Interactive Technical Essays (Vol. I–XII)", "href": "20-technical-essays/essays.html", "hall": "desk1", "tier": "core-desk"}, {"num": "12", "id": "launch-trailer", "title": "Flagship v5 25s Code-Driven Launch Trailer (HTML + MP4)", "href": "06-launch-trailer/trailer.html", "hall": "desk1", "tier": "core-desk"}, {"num": "13", "id": "credit-cds-cdo", "title": "Credit Derivatives · Merton/KMV, CDS Bootstrapping & 2008 Copula CDO", "href": "38-credit-cds-cdo-copula/credit_cdo_lab.html", "hall": "desk2", "tier": "core-desk"}, {"num": "14", "id": "exotic-snowball-lsm", "title": "Autocallable Snowball, Heston Stoch-Vol & American Put LSM (Web Workers)", "href": "34-exotic-snowball-heston-lsm/exotic_snowball_lab.html", "hall": "desk2", "tier": "core-desk"}, {"num": "15", "id": "delta-hedging", "title": "Dynamic Delta-Hedging, Gamma Scalping & SVI No-Arbitrage Lab", "href": "21-dynamic-delta-hedging/delta_hedging_lab.html", "hall": "desk2", "tier": "core-desk"}, {"num": "16", "id": "fixed-income-nss", "title": "Fixed Income · NSS Yield Curve, KRD, Carry/Roll-Down & 60/40 Stress", "href": "25-fixed-income-yield-curve/yield_curve_lab.html", "hall": "desk2", "tier": "core-desk"}, {"num": "17", "id": "alpha101-sandbox", "title": "Formulaic Alpha101 Expression Sandbox & Real-Time AST PIT Linter", "href": "37-alpha101-formula-sandbox/alpha_sandbox_lab.html", "hall": "desk3", "tier": "core-desk"}, {"num": "18", "id": "bl-hrp-allocator", "title": "Bayesian Black–Litterman & López de Prado HRP Dendrogram Lab", "href": "39-black-litterman-hrp/bl_hrp_lab.html", "hall": "desk3", "tier": "core-desk"}, {"num": "19", "id": "triangular-arb", "title": "Crypto/FX Triangular Arbitrage & Bellman–Ford Negative-Cycle Detector", "href": "31-triangular-arb-bellman-ford/triangular_arb_lab.html", "hall": "desk3", "tier": "core-desk"}, {"num": "20", "id": "defi-amm-perp", "title": "DeFi Uniswap v3 Concentrated Liquidity (LVR) & Perp Funding Arbitrage", "href": "35-defi-amm-perp-funding/defi_perp_lab.html", "hall": "desk3", "tier": "core-desk"}, {"num": "21", "id": "factor-barra", "title": "Alphalens Factor Diagnostics & Barra Constrained QP Optimizer", "href": "22-factor-barra-optimizer/factor_barra_lab.html", "hall": "desk3", "tier": "core-desk"}, {"num": "22", "id": "stat-arb-kalman", "title": "StatArb · Cointegration (OU) & Causal t−1 Kalman Pairs", "href": "26-stat-arb-kalman-pairs/stat_arb_lab.html", "hall": "desk3", "tier": "core-desk"}, {"num": "23", "id": "commodities-cta", "title": "Commodities Roll Yield & Cross-Asset CTA TSMOM Lab", "href": "27-commodities-cta-trend/commodities_cta_lab.html", "hall": "desk3", "tier": "core-desk"}, {"num": "24", "id": "finml-triple-barrier", "title": "FinML · Triple-Barrier, Meta-Labeling & Purged K-Fold Lab", "href": "28-finml-triple-barrier/finml_lab.html", "hall": "desk4", "tier": "core-desk"}, {"num": "25", "id": "cpcv-hmm", "title": "CPCV Overfitting Probability (PBO), Causal t−1 HMM & Dirty-Data Traps", "href": "23-cpcv-hmm-validation/cpcv_hmm_lab.html", "hall": "desk4", "tier": "core-desk"}, {"num": "26", "id": "news-pit-risk", "title": "News Sentiment Shock & SEC 16:00 ET Cutoff T+1 No-New-Buy Layer-3 Lab", "href": "32-news-pit-risk-layer/news_pit_lab.html", "hall": "desk5", "tier": "core-desk"}, {"num": "27", "id": "evt-macro-risk", "title": "EVT-GPD Tail Risk & Causal Macro Risk Overlay Engine", "href": "18-evt-macro-risk-engine/evt_risk_lab.html", "hall": "desk5", "tier": "core-desk"}, {"num": "28", "id": "attribution-shortfall", "title": "Brinson–Fachler, 6-Factor HAC & Perold Shortfall Lab", "href": "19-attribution-shortfall-lab/attribution_lab.html", "hall": "desk5", "tier": "core-desk"}, {"num": "29", "id": "pretrade-risk", "title": "Pre-Trade 7-Gate Firewall, Reg-T Margin Cliff & T+1 Recon", "href": "24-pretrade-risk-recon/risk_firewall_lab.html", "hall": "desk5", "tier": "core-desk"}, {"num": "30", "id": "options-sandbox", "title": "Earnings IV Crush & Put Tail-Hedge Sandbox", "href": "05-options-iv-sandbox/options_sandbox.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "31", "id": "pit-doctor-showcase", "title": "Backtest PIT Doctor · Zero-Dependency CLI Docs & Source", "href": "04-workbench-polish/pit_doctor_showcase.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "32", "id": "paper-bs-demo", "title": "Paper Portfolio vs SPY/QQQ K-Line & B/S Replay (Demo)", "href": "12-public-demos/paper_bs_demo.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "33", "id": "portfolio-xray", "title": "Portfolio Crash X-Ray & Fake-Diversification Detector", "href": "02-portfolio-xray/portfolio_xray.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "34", "id": "quant-lake", "title": "Quant Research Lake · Global PIT Architecture Showcase", "href": "11-creative-showcase/quant_lake_showcase.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "35", "id": "strategy-museum-demo", "title": "Strategy Genome Museum & 11-Gate Survival Funnel (Demo)", "href": "12-public-demos/strategy_museum_demo.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "36", "id": "morning-briefing-demo", "title": "Quant Morning Ops Cockpit & Menu Bar Sentinel (Demo)", "href": "12-public-demos/morning_briefing_demo.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "37", "id": "ecosystem-apps", "title": "Quant Terminal & Workbench Full-Stack Ecosystem Gallery", "href": "12-public-demos/ecosystem_apps_gallery.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "38", "id": "project-starmap-demo", "title": "Multi-Project Digital Star Map & Safe Disk Diet (Demo)", "href": "12-public-demos/project_starmap_demo.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "39", "id": "factory-3d", "title": "OpenClaw Agent Factory · 2.5D / 3D Interactive Prototype", "href": "11-creative-showcase/factory3d_demo.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "40", "id": "console-exhibition", "title": "Command Console 2D Sticker UI Exhibition", "href": "11-creative-showcase/command_console_exhibition.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "41", "id": "crash-game", "title": "Historical Market Crash Survival Time-Machine", "href": "07-crash-survival-game/crash_game.html", "hall": "legacy", "tier": "legacy-vault"}, {"num": "42", "id": "minesweeper", "title": "Easter Egg · Classic Minesweeper", "href": "11-creative-showcase/minesweeper.html", "hall": "legacy", "tier": "legacy-vault"}]/*@END_EXHIBITS*/;

  var STATIONS = Object.freeze([
    Object.freeze({ id: '37', short: 'Alpha', verb: 'Generate signals', href: '37-alpha101-formula-sandbox/alpha_sandbox_lab.html' }),
    Object.freeze({ id: '22', short: 'Barra', verb: 'Neutralise factor risk', href: '22-factor-barra-optimizer/factor_barra_lab.html' }),
    Object.freeze({ id: '24', short: '7-Gate', verb: 'Pass the 7 gates', href: '24-pretrade-risk-recon/risk_firewall_lab.html' }),
    Object.freeze({ id: '17', short: 'A\u2013C', verb: 'Schedule execution', href: '17-almgren-chriss-execution/execution_lab.html' }),
    Object.freeze({ id: '19', short: 'Attr/IS', verb: 'Attribute & impl. shortfall', href: '19-attribution-shortfall-lab/attribution_lab.html' }),
    Object.freeze({ id: '18', short: 'EVT', verb: 'Stress the tails', href: '18-evt-macro-risk-engine/evt_risk_lab.html' })
  ]);
  var SEED_STATION = Object.freeze({ id: '02', short: 'X-Ray', verb: 'Seed an existing portfolio', href: '02-portfolio-xray/portfolio_xray.html', entersAt: '22' });

  /* ------------------------------------------------------------- helpers */
  var scriptEl = document.currentScript;
  var scriptRootUrl = '';
  try { if (scriptEl && scriptEl.src) scriptRootUrl = new URL('../', scriptEl.src).href; } catch (e) { scriptRootUrl = ''; }

  function lsGet(k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { if (v === null) window.localStorage.removeItem(k); else window.localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }
  function ssGet(k) { try { return window.sessionStorage.getItem(k); } catch (e) { return null; } }
  function ssSet(k, v) { try { window.sessionStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function emit(name, detail) {
    try { window.dispatchEvent(new CustomEvent(name, { detail: detail })); } catch (e) { /* old engines */ }
  }
  // Spec event (qsbook:*) + short alias (qs:*) so labs may subscribe to either.
  var ALIAS = { 'qsbook:ready': 'qs:ready', 'qsbook:change': 'qs:book', 'qsbook:asof': 'qs:asof', 'qsbook:pit': 'qs:pit', 'qsbook:verify': 'qs:verify' };
  function emitBoth(name, detail) { emit(name, detail); if (ALIAS[name]) emit(ALIAS[name], detail); }

  function deepFreeze(o) {
    if (o && typeof o === 'object' && !Object.isFrozen(o)) {
      Object.freeze(o);
      Object.keys(o).forEach(function (k) { deepFreeze(o[k]); });
    }
    return o;
  }
  function clone(o) { return o == null ? o : JSON.parse(JSON.stringify(o)); }
  function isIsoDate(s) {
    if (typeof s !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
    var y = +s.slice(0, 4), m = +s.slice(5, 7), d = +s.slice(8, 10);
    var dt = new Date(Date.UTC(y, m - 1, d));
    return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
  }
  function posKey(p) { return String(p && (p.ticker != null ? p.ticker : p.sym) || ''); }

  /* -------------------------------------------------- canonical encoding */
  function sortKeysDeep(v) {
    if (Array.isArray(v)) return v.map(sortKeysDeep);
    if (v && typeof v === 'object') {
      var out = {};
      Object.keys(v).sort().forEach(function (k) { if (v[k] !== undefined) out[k] = sortKeysDeep(v[k]); });
      return out;
    }
    return v;
  }
  function canonicalObject(book) {
    var b = clone(book) || {};
    delete b.updatedAt;
    if (Array.isArray(b.positions)) {
      b.positions = b.positions.map(function (p) {
        var q = clone(p) || {};
        if (typeof q.w === 'number') q.w = Math.round(q.w * CFG.WEIGHT_SCALE);
        return q;
      }).sort(function (a, c) { var x = posKey(a), y = posKey(c); return x < y ? -1 : x > y ? 1 : 0; });
    }
    return sortKeysDeep(b);
  }
  function canonicalJSON(book) { return JSON.stringify(canonicalObject(book)); }

  function utf8Bytes(str) {
    if (typeof TextEncoder !== 'undefined') return new TextEncoder().encode(str);
    var bin = unescape(encodeURIComponent(str)), out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function utf8Decode(bytes) {
    if (typeof TextDecoder !== 'undefined') return new TextDecoder().decode(bytes);
    var s = ''; for (var i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
    return decodeURIComponent(escape(s));
  }
  function b64urlEncode(str) {
    var bytes = utf8Bytes(str), bin = '';
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function b64urlDecode(s) {
    var b = String(s).replace(/-/g, '+').replace(/_/g, '/');
    while (b.length % 4) b += '=';
    var bin = atob(b), out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return utf8Decode(out);
  }

  function hasCrypto() { return !!(window.crypto && window.crypto.subtle && typeof window.crypto.subtle.digest === 'function'); }
  function sha256(input) {
    if (!hasCrypto()) return Promise.reject('NO_CRYPTO');
    var bytes = typeof input === 'string' ? utf8Bytes(input) : (input instanceof ArrayBuffer ? new Uint8Array(input) : input);
    return window.crypto.subtle.digest('SHA-256', bytes).then(function (buf) {
      var u = new Uint8Array(buf), hex = '';
      for (var i = 0; i < u.length; i++) hex += (u[i] < 16 ? '0' : '') + u[i].toString(16);
      return hex;
    });
  }

  /* ---------------------------------------------------------- lifecycle */
  function stationRank(id) {
    id = String(id);
    if (id === SEED_STATION.id) return stationRank(SEED_STATION.entersAt) - 0.5; // ◇02 enters at 22
    for (var i = 0; i < STATIONS.length; i++) if (STATIONS[i].id === id) return i;
    return -1;
  }
  function isUpstream(bookStation, myStation) {
    if (bookStation == null || myStation == null) return false;
    if (String(myStation) === SEED_STATION.id) return String(bookStation) !== SEED_STATION.id; // X-Ray is also the stress sink
    var a = stationRank(bookStation), b = stationRank(myStation);
    return a >= 0 && b >= 0 && a < b;
  }
  function nextStationOf(id) {
    id = String(id);
    if (id === SEED_STATION.id) return stationById(SEED_STATION.entersAt);
    for (var i = 0; i < STATIONS.length - 1; i++) if (STATIONS[i].id === id) return STATIONS[i + 1];
    return null;
  }
  function stationById(id) {
    id = String(id);
    if (id === SEED_STATION.id) return SEED_STATION;
    for (var i = 0; i < STATIONS.length; i++) if (STATIONS[i].id === id) return STATIONS[i];
    return null;
  }

  /* ------------------------------------------------------- QSBook state */
  var listeners = { verifier: null };
  var pitState = null;        // last reportPit payload (normalised)
  var verifyState = { state: 'IDLE', result: null };
  var bc = null;
  try { if (typeof BroadcastChannel !== 'undefined') bc = new BroadcastChannel(CFG.BC_NAME); } catch (e) { bc = null; }

  function readBookRaw() {
    var raw = lsGet(CFG.LS_BOOK);
    if (!raw) return null;
    try { var b = JSON.parse(raw); return b && typeof b === 'object' ? b : null; } catch (e) { return null; }
  }
  function getBook() { var b = readBookRaw(); return b ? deepFreeze(b) : null; }
  function getHash() { return lsGet(CFG.LS_BOOK_SHA); }
  function getAsOf() { var a = lsGet(CFG.LS_ASOF); return isIsoDate(a) ? a : null; }

  function validateBook(book) {
    var bad = [];
    if (!book || typeof book !== 'object') throw new TypeError('QSBook.set: book must be an object');
    if (book.v != null && book.v !== 1) bad.push('v (must be 1)');
    if (book.station == null || typeof book.station !== 'string' || stationRank(book.station) < 0) bad.push('station (one of ' + STATIONS.map(function (s) { return s.id; }).join('/') + '/02)');
    if (book.trail != null && (!Array.isArray(book.trail) || book.trail.some(function (t) { return typeof t !== 'string'; }))) bad.push('trail (string[])');
    if (book.asof != null && !isIsoDate(book.asof)) bad.push('asof (YYYY-MM-DD|null)');
    if (book.seed != null && !(typeof book.seed === 'number' && Number.isInteger(book.seed))) bad.push('seed (integer|null)');
    if (!Array.isArray(book.positions)) bad.push('positions (array)');
    else book.positions.forEach(function (p, i) {
      if (!p || typeof p !== 'object' || !posKey(p)) bad.push('positions[' + i + '].ticker');
      else if (typeof p.w !== 'number' || !isFinite(p.w)) bad.push('positions[' + i + '].w');
      else if (p.qty != null && !Number.isInteger(p.qty)) bad.push('positions[' + i + '].qty');
    });
    if (book.meta != null && (typeof book.meta !== 'object' || Array.isArray(book.meta))) bad.push('meta (object)');
    ['inHash', 'outHash'].forEach(function (k) { if (book[k] != null && !/^[0-9a-f]{64}$/.test(book[k])) bad.push(k + ' (64-hex|null)'); });
    if (bad.length) throw new TypeError('QSBook.set: invalid fields: ' + bad.join(', '));
  }

  function setBook(input, source) {
    var b;
    try {
      b = clone(input);
      validateBook(b);
    } catch (err) { return Promise.reject(err); }
    var cur = readBookRaw();
    b.v = 1;
    if (!Array.isArray(b.trail)) b.trail = (cur && Array.isArray(cur.trail) && isUpstream(cur.station, b.station)) ? cur.trail.slice() : [];
    if (b.trail.indexOf(b.station) === -1) b.trail.push(b.station);
    if (b.asof === undefined) b.asof = getAsOf();
    if (b.seed === undefined) b.seed = null;
    if (b.meta == null) b.meta = {};
    if (b.inHash === undefined) b.inHash = null;
    if (b.outHash === undefined) b.outHash = null;
    b.updatedAt = new Date().toISOString();
    var canon = canonicalJSON(b);
    var finish = function (hex) {
      lsSet(CFG.LS_BOOK, JSON.stringify(b));
      lsSet(CFG.LS_BOOK_SHA, hex);
      var detail = { book: deepFreeze(clone(b)), sha256: hex, source: source || 'local' };
      if (bc) { try { bc.postMessage({ type: 'book', sha256: hex }); } catch (e) { /* closed */ } }
      onBookChanged(detail);
      return { sha256: hex };
    };
    return sha256(canon).then(finish, function () { return finish(null); });
  }

  function setAsOf(iso) {
    if (iso === '' || iso === undefined) iso = null;
    if (iso !== null && !isIsoDate(iso)) throw new RangeError('QSBook.setAsOf: expected YYYY-MM-DD calendar date or null, got ' + iso);
    if (iso === getAsOf()) return;
    lsSet(CFG.LS_ASOF, iso);
    if (bc) { try { bc.postMessage({ type: 'asof', asof: iso }); } catch (e) { /* closed */ } }
    onAsOfChanged({ asof: iso, source: 'local' });
  }

  function copyText(text) {
    var fallback = function () {
      try {
        var ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', '');
        ta.style.cssText = 'position:fixed;top:-1000px;left:-1000px;opacity:0;';
        (document.body || document.documentElement).appendChild(ta);
        ta.select();
        var ok = document.execCommand && document.execCommand('copy');
        ta.parentNode.removeChild(ta);
        return !!ok;
      } catch (e) { return false; }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallback(); });
    }
    return Promise.resolve(fallback());
  }

  function shareUrl() {
    var book = readBookRaw();
    var base = String(location.href).split('#')[0];
    var asof = getAsOf();
    var payload = book ? b64urlEncode(JSON.stringify({ wScale: CFG.WEIGHT_SCALE, book: canonicalObject(book) })) : '';
    return base + '#qsbook=' + payload + '&asof=' + (asof || 'LIVE');
  }
  function copyShareUrl() {
    var url = shareUrl();
    return copyText(url).then(function () { return url; });
  }

  function registerVerifier(fn) {
    if (typeof fn !== 'function') throw new TypeError('QSBook.registerVerifier: fn must be a function returning a Promise');
    if (listeners.verifier) { try { console.warn('[QSBook] registerVerifier: replacing previously registered verifier (last wins)'); } catch (e) { /* no console */ } }
    listeners.verifier = fn;
    verifyState = { state: hasCrypto() ? 'IDLE' : 'UNAVAILABLE', result: null };
    refreshAll();
    return function unregister() {
      if (listeners.verifier === fn) { listeners.verifier = null; verifyState = { state: 'NO-VERIFIER', result: null }; refreshAll(); }
    };
  }

  function verify() {
    if (!listeners.verifier) {
      verifyState = { state: 'NO-VERIFIER', result: null };
      emitBoth('qsbook:verify', verifyState); refreshAll();
      return Promise.resolve({ ok: false, state: 'NO-VERIFIER' });
    }
    if (!hasCrypto()) {
      verifyState = { state: 'UNAVAILABLE', result: null };
      emitBoth('qsbook:verify', verifyState); refreshAll();
      return Promise.resolve({ ok: false, state: 'UNAVAILABLE' });
    }
    verifyState = { state: 'VERIFYING', result: null };
    emitBoth('qsbook:verify', verifyState); refreshAll();
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var p;
    try { p = Promise.resolve(listeners.verifier()); } catch (err) { p = Promise.reject(err); }
    return p.then(function (res) {
      res = res || {};
      if (typeof res.ms !== 'number') res.ms = Math.round(((window.performance && performance.now) ? performance.now() : Date.now()) - t0);
      verifyState = { state: res.ok ? 'VERIFIED' : 'MISMATCH', result: res };
      emitBoth('qsbook:verify', verifyState); refreshAll();
      return res;
    }, function (err) {
      var res = { ok: false, detail: String(err && err.message || err) };
      verifyState = { state: 'MISMATCH', result: res };
      emitBoth('qsbook:verify', verifyState); refreshAll();
      return res;
    });
  }

  var PIT_STATUSES = { 'PIT-LIVE': 1, 'PRE-COVERAGE': 1, 'PIT-SNAPSHOT': 1 };
  function reportPit(s) {
    s = s || {};
    var asof = getAsOf();
    var status = PIT_STATUSES[s.status] ? s.status : 'PIT-N/A';
    var coverageStart = s.coverageStart || s.minDate || null;
    var coverageEnd = s.coverageEnd || s.maxDate || null;
    // Honesty guard (§1.4): PIT-LIVE requires asof > coverageStart; otherwise it IS pre-coverage.
    if (status === 'PIT-LIVE' && asof && coverageStart && asof <= coverageStart) status = 'PRE-COVERAGE';
    var d1 = s.lastBarBeforeAsOf || s.d1 || s.dMinus1 || null;
    pitState = { status: status, coverageStart: coverageStart, coverageEnd: coverageEnd, lastBarBeforeAsOf: d1, asof: asof, station: s.station || null, note: s.note || null };
    emitBoth('qsbook:pit', clone(pitState));
    refreshAll();
    return clone(pitState);
  }
  function getPit() { return pitState ? clone(pitState) : null; }

  /* --------------------------------------------------------- change bus */
  var refreshers = [];
  function refreshAll() { for (var i = 0; i < refreshers.length; i++) { try { refreshers[i](); } catch (e) { /* isolate */ } } }
  function resetVerifyIfDone() {
    if (verifyState.state === 'VERIFIED' || verifyState.state === 'MISMATCH') verifyState = { state: 'IDLE', result: null };
  }
  function onBookChanged(detail) { resetVerifyIfDone(); emitBoth('qsbook:change', detail); refreshAll(); }
  function onAsOfChanged(detail) { resetVerifyIfDone(); emitBoth('qsbook:asof', detail); refreshAll(); }

  if (bc) {
    bc.onmessage = function (ev) {
      var d = ev && ev.data || {};
      if (d.type === 'book') onBookChanged({ book: getBook(), sha256: getHash(), source: 'storage' });
      else if (d.type === 'asof') onAsOfChanged({ asof: getAsOf(), source: 'storage' });
    };
  }
  window.addEventListener('storage', function (ev) {
    if (bc) return; // BroadcastChannel already relays cross-tab; avoid duplicate events
    if (ev.key === CFG.LS_BOOK) onBookChanged({ book: getBook(), sha256: getHash(), source: 'storage' });
    else if (ev.key === CFG.LS_ASOF) onAsOfChanged({ asof: getAsOf(), source: 'storage' });
  });

  /* ------------------------------------------------- theme (§0 + MO sync) */
  var themedHosts = [];
  function currentTheme() {
    var dt = document.documentElement.getAttribute('data-theme');
    if (dt === 'light' || dt === 'paper') return 'paper';
    if (dt === 'dark') return 'dark';
    var st = lsGet('studio-theme'); // read-only fallback
    return (st === 'light' || st === 'paper') ? 'paper' : 'dark';
  }
  function applyTheme() {
    var t = currentTheme();
    for (var i = 0; i < themedHosts.length; i++) themedHosts[i].setAttribute('data-qd-theme', t);
  }
  function themeHost(h) { themedHosts.push(h); h.setAttribute('data-qd-theme', currentTheme()); }
  try {
    new MutationObserver(applyTheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  } catch (e) { /* no MO */ }
  window.addEventListener('storage', function (ev) { if (ev.key === 'studio-theme') applyTheme(); });

  /* §0 tokens shared by dock + strip shadow roots */
  var TOKENS_CSS = [
    ':host{all:initial;',
    '--qd-bg:rgba(7,9,14,.92);--qd-panel:#07090e;--qd-ink-1:#f1f5f9;--qd-ink-2:#94a3b8;--qd-ink-3:#64748b;',
    '--qd-line:rgba(226,232,240,.14);--qd-line-strong:rgba(226,232,240,.24);--qd-accent:#38bdf8;--qd-bull:#10b981;--qd-bear:#f43f5e;--qd-warn:#e5a93c;',
    '--qd-tint-pct:14%;--qd-shadow:0 18px 48px rgba(0,0,0,.45);',
    '--qd-mono:"SF Mono",ui-monospace,SFMono-Regular,Menlo,monospace;--qd-sans:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;',
    '--qd-ease:160ms cubic-bezier(.2,0,0,1);font-family:var(--qd-mono);font-variant-numeric:tabular-nums;color:var(--qd-ink-1);}',
    ':host([data-qd-theme="paper"]){--qd-bg:rgba(246,245,240,.95);--qd-panel:#f6f5f0;--qd-ink-1:#0e131b;--qd-ink-2:#475569;--qd-ink-3:#64748b;',
    '--qd-line:rgba(14,19,27,.14);--qd-line-strong:rgba(14,19,27,.24);--qd-accent:#0284c7;--qd-bull:#047857;--qd-bear:#e11d48;--qd-warn:#b45309;',
    '--qd-tint-pct:10%;--qd-shadow:0 18px 40px rgba(15,23,42,.14);}',
    '@media (prefers-reduced-motion: reduce){:host{--qd-ease:0ms linear;}}',
    '*,*::before,*::after{box-sizing:border-box;}',
    '.badge{display:inline-flex;align-items:center;height:18px;padding:0 7px;border-radius:999px;border:1px solid currentColor;background:transparent;font:600 9.5px/1 var(--qd-mono);letter-spacing:.06em;text-transform:uppercase;white-space:nowrap;}',
    '.b-live{color:var(--qd-accent);} .b-warn{color:var(--qd-warn);} .b-na{color:var(--qd-ink-3);}'
  ].join('\n');

  function pitBadgeClass(status) {
    return status === 'PIT-LIVE' ? 'b-live' : (status === 'PRE-COVERAGE' || status === 'PIT-SNAPSHOT') ? 'b-warn' : 'b-na';
  }

  /* --------------------------------------------- §2 in-lab strip (mount) */
  function mountStrip(el, opts) {
    if (!el || !el.nodeType) throw new TypeError('QSBook.mountStrip: container element required');
    opts = opts || {};
    var station = String(opts.station || '');
    if (stationRank(station) < 0) throw new TypeError('QSBook.mountStrip: opts.station must be one of the lifecycle stations or 02');
    var root = el.shadowRoot || el.attachShadow({ mode: 'open' });
    themeHost(el);
    var next = opts.next ? stationById(opts.next) : nextStationOf(station);
    var isTerminal = !next;
    var sent = false, imported = false;

    root.innerHTML =
      '<style>' + TOKENS_CSS +
      ':host{display:block;}' +
      '.strip{height:40px;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 12px;border-top:1px solid var(--qd-line);border-bottom:1px solid var(--qd-line);background:transparent;font:11px/1 var(--qd-mono);color:var(--qd-ink-2);max-width:100%;overflow:hidden;}' +
      '.cl{display:flex;align-items:center;gap:8px;min-width:0;}' +
      '.pill{display:inline-flex;align-items:center;height:24px;padding:0 9px;border-radius:999px;border:1px solid var(--qd-ink-3);color:var(--qd-ink-3);white-space:nowrap;font:600 10.5px/1 var(--qd-mono);letter-spacing:.04em;}' +
      '.pill.on{border-color:var(--qd-accent);color:var(--qd-accent);} .pill.stale{border-color:var(--qd-warn);color:var(--qd-warn);}' +
      '.pill.imp{border-color:var(--qd-accent);color:var(--qd-accent);background:color-mix(in srgb,var(--qd-accent) var(--qd-tint-pct),transparent);}' +
      'button,a.btn{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 10px;border-radius:0;font:600 11px/1 var(--qd-mono);cursor:pointer;white-space:nowrap;text-decoration:none;transition:background var(--qd-ease),color var(--qd-ease),border-color var(--qd-ease);}' +
      '.ghost{background:transparent;color:var(--qd-ink-2);border:1px solid var(--qd-line-strong);}' +
      '.ghost[disabled]{opacity:.4;cursor:not-allowed;}' +
      '.ghost.lit{border-color:var(--qd-accent);color:var(--qd-accent);}' +
      '.ghost .dot{display:none;width:5px;height:5px;border-radius:999px;background:var(--qd-accent);} .ghost.lit .dot{display:inline-block;}' +
      '.primary{background:var(--qd-accent);color:var(--qd-panel);border:0;}' +
      '.primary[aria-disabled="true"]{opacity:.4;cursor:not-allowed;}' +
      '.clock{display:flex;align-items:center;gap:8px;white-space:nowrap;color:var(--qd-ink-2);}' +
      '.clock b{color:var(--qd-ink-1);font-weight:600;}' +
      '.seal{display:none;}' +
      '@media (max-width:' + CFG.NARROW_PX + 'px){.strip{height:auto;flex-wrap:wrap;padding:0 8px;gap:0 8px;}.cl{min-height:36px;flex-wrap:wrap;max-width:100%;}.cl.r{width:100%;justify-content:flex-start;}}' +
      '@media print{.strip{display:none !important;}.seal{display:block;font:8pt/1.4 var(--qd-mono);color:#000;word-break:break-all;}}' +
      '</style>' +
      '<div class="strip" part="strip" role="group" aria-label="The Book and PIT clock">' +
        '<div class="cl l">' +
          '<span class="pill" id="sPill">EMPTY</span>' +
          '<button type="button" class="ghost" id="sImport"><span class="dot"></span>\u21e3 Import from Book</button>' +
          '<span id="sSendWrap"></span>' +
        '</div>' +
        '<div class="cl r"><span class="clock" id="sClock"></span></div>' +
      '</div>' +
      '<div class="seal qs-print-seal" id="sSeal"></div>';

    var pillEl = root.getElementById('sPill');
    var impEl = root.getElementById('sImport');
    var sendWrap = root.getElementById('sSendWrap');
    var clockEl = root.getElementById('sClock');
    var sealEl = root.getElementById('sSeal');
    var stampKey = 'qs-imported-' + station;

    function sendLabel() {
      if (isTerminal) return 'Seal Book \u2713';
      return 'Send to Book \u2192 ' + next.id + ' ' + next.short + ' \u25b8';
    }
    function renderSend(ready) {
      if (sent && !isTerminal) {
        sendWrap.innerHTML = '<a class="btn primary" id="sOpen" href="' + esc(rootPrefix() + next.href) + '">Sent \u2713 \u00b7 Open ' + esc(next.id + ' ' + next.short) + ' \u25b8</a>';
        return;
      }
      var label = sent ? 'Sealed \u2713' : sendLabel();
      sendWrap.innerHTML = '<button type="button" class="primary" id="sSend" aria-disabled="' + (ready ? 'false' : 'true') + '">' + esc(label) + '</button>';
      root.getElementById('sSend').addEventListener('click', onSend);
    }
    function safeResult() { try { return typeof opts.getResult === 'function' ? opts.getResult() : null; } catch (e) { return null; } }
    function onSend() {
      var res = safeResult();
      if (!res) return;
      var b = clone(res);
      if (!b.station) b.station = station;
      setBook(b, 'local').then(function () { sent = true; imported = false; refresh(); }, function (err) {
        try { console.error('[QSBook] Send to Book failed:', err && err.message || err); } catch (e) { /* no console */ }
      });
    }
    impEl.addEventListener('click', function () {
      var book = getBook();
      if (!book || !acceptable(book)) return;
      Promise.resolve(typeof opts.onImport === 'function' ? opts.onImport(book) : null).then(function () {
        ssSet(stampKey, book.updatedAt || '');
        imported = true; refresh();
      });
    });
    function acceptable(book) {
      if (!book) return false;
      if (Array.isArray(opts.acceptsFrom)) return opts.acceptsFrom.map(String).indexOf(String(book.station)) !== -1;
      return true;
    }
    var lastSha = getHash();
    function refresh() {
      var book = getBook();
      var asof = getAsOf();
      var sha = getHash();
      if (sha !== lastSha) { lastSha = sha; if (!book || book.station !== station) { sent = false; } imported = imported && !!book && ssGet(stampKey) === book.updatedAt; }
      var stale = !!book && (book.asof || null) !== asof;
      if (!book) { pillEl.className = 'pill'; pillEl.textContent = 'EMPTY'; }
      else if (imported) { pillEl.className = 'pill imp'; pillEl.textContent = 'IMPORTED \u2713'; }
      else if (stale) { pillEl.className = 'pill stale'; pillEl.textContent = 'STALE AS-OF'; }
      else { pillEl.className = 'pill on'; pillEl.textContent = 'BOOK \u00b7 ' + (book.positions || []).length + ' pos \u00b7 from ' + book.station; }
      pillEl.title = book ? ('SHA-256 ' + (sha || '\u2014') + '\nAS-OF ' + (book.asof || 'LIVE') + '\ntrail ' + (book.trail || []).join(' \u2192 ')) : 'No Book yet';
      var ok = acceptable(book);
      impEl.disabled = !ok;
      var stamp = ssGet(stampKey) || '';
      var lit = ok && isUpstream(book.station, station) && String(book.updatedAt || '') > stamp;
      impEl.classList.toggle('lit', !!lit);
      renderSend(!!safeResult());
      var p = pitState;
      var status = p ? p.status : 'PIT-N/A';
      var d1 = p && p.lastBarBeforeAsOf ? String(p.lastBarBeforeAsOf).slice(5) : '\u2014';
      clockEl.innerHTML = 'PIT \u25f7 AS-OF <b>' + esc(asof || 'LIVE') + '</b> \u00b7 d-1 ' + esc(d1) + ' <span class="badge ' + pitBadgeClass(status) + '">' + esc(status) + '</span>';
      sealEl.textContent = 'Book SHA-256 ' + (sha || '\u2014') + ' \u00b7 as-of ' + (asof || 'LIVE') + ' \u00b7 seed ' + (book && book.seed != null ? book.seed : '\u2014');
    }
    refreshers.push(refresh);
    refresh();
    return { refresh: refresh };
  }

  /* ------------------------------------------------- navigation context */
  var path = String(window.location.pathname || '').replace(/\\/g, '/');
  var curIdx = -1;
  for (var ci = 0; ci < EXHIBITS.length; ci++) {
    if (path.indexOf(EXHIBITS[ci].href) !== -1) { curIdx = ci; break; }
  }
  var cur = curIdx >= 0 ? EXHIBITS[curIdx] : null;
  function rootPrefix() {
    if (cur) { var depth = cur.href.split('/').length - 1; return depth > 0 ? new Array(depth + 1).join('../') : './'; }
    return scriptRootUrl || './';
  }
  var curStation = null;
  if (cur) {
    for (var si = 0; si < STATIONS.length; si++) if (cur.href === STATIONS[si].href) curStation = STATIONS[si].id;
    if (cur.href === SEED_STATION.href) curStation = SEED_STATION.id;
  }

  /* ------------------------------------------------------ install QSBook */
  if (!window.QSBook) {
    window.QSBook = Object.freeze({
      version: 1,
      CFG: CFG,
      WEIGHT_SCALE: CFG.WEIGHT_SCALE,
      STATIONS: STATIONS,
      SEED_STATION: SEED_STATION,
      CRISIS_ANCHORS: deepFreeze(clone(CFG.CRISIS_ANCHORS)),
      EXHIBITS: deepFreeze(clone(EXHIBITS)),
      get: getBook,
      getHash: getHash,
      set: function (book) { return setBook(book, 'local'); },
      getAsOf: getAsOf,
      setAsOf: setAsOf,
      copyShareUrl: copyShareUrl,
      shareUrl: shareUrl,
      registerVerifier: registerVerifier,
      reportPit: reportPit,
      getPit: getPit,
      mountStrip: mountStrip,
      verify: verify,
      getVerifyState: function () { return clone(verifyState); },
      sha256: sha256,
      canonicalJSON: canonicalJSON,
      isUpstream: isUpstream,
      nextStation: nextStationOf,
      currentStation: function () { return curStation; }
    });
    if (!hasCrypto()) verifyState = { state: 'UNAVAILABLE', result: null };
    else verifyState = { state: 'NO-VERIFIER', result: null };
    // Fire ready asynchronously so same-tick listeners attached right after load still catch it.
    var fireReady = function () { emitBoth('qsbook:ready', { version: 1 }); };
    if (typeof queueMicrotask === 'function') queueMicrotask(fireReady); else setTimeout(fireReady, 0);
  } else {
    return; // another copy already installed both API and dock
  }

  /* ======================== iframe guard (API above, UI below) ========= */
  if (window.self !== window.top) return;

  /* URL import (#qsbook=… or legacy #qs=…), once, then strip from the hash */
  (function importFromUrl() {
    var h = String(location.hash || '');
    var m = /(?:^#|&)(qsbook|qs)=([A-Za-z0-9_-]*)/.exec(h);
    if (!m) return;
    var am = /(?:^#|&)asof=([0-9A-Za-z-]+)/.exec(h);
    try {
      if (m[2]) {
        var payload = JSON.parse(b64urlDecode(m[2]));
        var book = payload && payload.book ? payload.book : payload;
        var scale = payload && payload.wScale ? payload.wScale : null;
        if (scale && Array.isArray(book.positions)) book.positions.forEach(function (p) { if (typeof p.w === 'number') p.w = p.w / scale; });
        if (am && am[1] !== 'LIVE' && isIsoDate(am[1])) lsSet(CFG.LS_ASOF, am[1]);
        else if (am && am[1] === 'LIVE') lsSet(CFG.LS_ASOF, null);
        delete book.trail; // re-derive below from the payload trail
        var trail = payload.book && Array.isArray(payload.book.trail) ? payload.book.trail : [];
        book.trail = trail;
        setBook(book, 'url');
      }
    } catch (e) { try { console.warn('[QSBook] ignored malformed share URL payload'); } catch (e2) { /* no console */ } }
    var cleaned = h.replace(/(^#|&)(qsbook|qs)=[A-Za-z0-9_-]*/, '$1').replace(/(^#|&)asof=[0-9A-Za-z-]+/, '$1').replace(/^#&+/, '#').replace(/&&+/g, '&').replace(/&$/, '');
    try { history.replaceState(history.state, '', String(location.href).split('#')[0] + (cleaned === '#' ? '' : cleaned)); } catch (e) { /* file:// */ }
  })();

  if (document.getElementById('qs-shell-host')) return;

  /* ---------------------------------------------------------- lang */
  function lang() {
    var dl = document.documentElement.getAttribute('data-lang');
    if (dl === 'en' || dl === 'zh') return dl;
    var sl = lsGet('studio-lang'); // read-only
    return sl === 'en' ? 'en' : (sl === 'zh' ? 'zh' : 'en');
  }

  /* ------------------------------------------------------- dock state */
  var narrow = function () { return window.matchMedia ? window.matchMedia('(max-width:' + CFG.NARROW_PX + 'px)').matches : window.innerWidth <= CFG.NARROW_PX; };
  var isFloorWall = path.indexOf('trading_floor_wall.html') !== -1;
  var stored = lsGet(CFG.LS_DOCK);
  var dockState;
  if (isFloorWall) dockState = 'collapsed';                        // §1.1 forced on every load
  else if (stored === 'collapsed' || stored === 'bar') dockState = stored;
  else if (stored === 'drawer') dockState = 'bar';                  // drawer never restored on load
  else dockState = narrow() ? 'collapsed' : 'bar';

  var host = document.createElement('div');
  host.id = 'qs-shell-host';
  host.setAttribute('data-qs-shell', CFG.VERSION);
  function placeHost() {
    var off = parseInt(document.documentElement.getAttribute('data-qs-dock-offset') || '0', 10) || 0;
    var gap = narrow() ? 8 : 14; // §1.1 (14px desktop, v8) / §1.6 (8px mobile)
    host.style.cssText = 'position:fixed;right:' + gap + 'px;bottom:calc(' + (gap + off) + 'px + env(safe-area-inset-bottom));z-index:2147483000;pointer-events:auto;max-width:calc(100vw - 16px);';
  }
  placeHost();
  themeHost(host);
  var shadow = host.attachShadow({ mode: 'open' });

  var CSS = TOKENS_CSS + '\n' + [
    '@media print { :host, .pill, .drawer, .pop, .modal { display:none !important; } }',
    '.wrap{position:relative;display:flex;justify-content:flex-end;max-width:calc(100vw - 16px);}',
    '.pill{position:relative;display:inline-flex;align-items:center;gap:2px;height:36px;padding:4px;border-radius:999px;border:1px solid var(--qd-line-strong);background:var(--qd-bg);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);color:var(--qd-ink-1);box-shadow:var(--qd-shadow);font-size:11px;line-height:1;max-width:calc(100vw - 16px);}',
    '.btn{display:inline-flex;align-items:center;justify-content:center;gap:4px;height:26px;padding:0 9px;border-radius:999px;border:0;background:transparent;color:inherit;text-decoration:none;cursor:pointer;font:600 11px/1 var(--qd-mono);white-space:nowrap;transition:background var(--qd-ease),color var(--qd-ease);}',
    '.btn:hover,.btn:focus-visible{background:color-mix(in srgb,var(--qd-accent) var(--qd-tint-pct),transparent);color:var(--qd-accent);outline:0;}',
    '.btn--icon{width:26px;padding:0;}',
    '.sep{width:1px;height:14px;background:var(--qd-line-strong);margin:0 2px;flex:none;}',
    '.idx{padding:0 6px;color:var(--qd-ink-2);font-size:10px;letter-spacing:.04em;white-space:nowrap;}',
    '.mrail{display:inline-flex;align-items:center;gap:3px;padding:0 6px;}',
    '.md{width:4px;height:4px;border-radius:999px;border:1px solid var(--qd-line-strong);box-sizing:border-box;}',
    '.md.on{background:var(--qd-accent);border-color:var(--qd-accent);}',
    '.md.cur{width:6px;height:6px;border:1px solid var(--qd-accent);}',
    '.mrail.stale .md.on{background:var(--qd-warn);border-color:var(--qd-warn);} .mrail.stale .md.cur{border-color:var(--qd-warn);}',
    '.asof{padding:0 6px;font-size:10px;color:var(--qd-ink-2);white-space:nowrap;letter-spacing:.03em;}',
    '.asof.warn{color:var(--qd-warn);}',
    /* collapsed 32×32 */
    '.wrap[data-state="collapsed"] .pill{width:32px;height:32px;padding:0;justify-content:center;}',
    '.wrap[data-state="collapsed"] .full{display:none !important;}',
    '.wrap:not([data-state="collapsed"]) .mini{display:none !important;}',
    '.mini{width:30px;height:30px;font-size:12px;}',
    '.cdot{position:absolute;top:3px;right:3px;width:5px;height:5px;border-radius:999px;display:none;pointer-events:none;}',
    '.cdot.live{display:block;background:var(--qd-accent);} .cdot.stale{display:block;background:var(--qd-warn);}',
    '.wrap:not([data-state="collapsed"]) .cdot{display:none !important;}',
    /* drawer */
    '.drawer{position:absolute;right:0;bottom:calc(100% + 6px);width:min(372px, calc(100vw - 28px));max-height:min(70vh, 420px);overflow:auto;background:var(--qd-panel);border:1px solid var(--qd-line-strong);border-radius:0;box-shadow:var(--qd-shadow);color:var(--qd-ink-1);display:none;}',
    '.wrap[data-state="drawer"] .drawer{display:block;}',
    '.row{position:relative;padding:10px 12px;border-bottom:1px solid var(--qd-line);}',
    '.row:last-child{border-bottom:0;}',
    '.rh{display:flex;align-items:center;justify-content:space-between;gap:8px;font:600 9px/1.2 var(--qd-mono);letter-spacing:.08em;text-transform:uppercase;color:var(--qd-ink-3);margin-bottom:8px;}',
    '.rh .sum{font:500 10px/1.2 var(--qd-mono);letter-spacing:.02em;text-transform:none;color:var(--qd-ink-2);cursor:default;white-space:nowrap;}',
    '.rh .sum.none{color:var(--qd-ink-3);}',
    '.stalep{color:var(--qd-warn);border:1px solid var(--qd-warn);border-radius:999px;padding:1px 6px;margin-right:6px;font-size:9px;letter-spacing:.06em;}',
    /* Row A rail */
    '.railwrap{position:relative;padding-left:22px;}',
    '.seed{position:absolute;left:0;top:-2px;display:flex;align-items:center;gap:3px;font:500 9px/1 var(--qd-mono);color:var(--qd-ink-3);text-decoration:none;}',
    '.seed i{display:inline-block;width:7px;height:7px;border:1px solid var(--qd-ink-3);transform:rotate(45deg);}',
    '.seed.on i{border-color:var(--qd-accent);} .seed.on{color:var(--qd-accent);} .seed.cur{color:var(--qd-ink-1);font-weight:700;}',
    '.seed::after{content:"";position:absolute;left:4px;top:9px;width:calc(16.66% + 18px);height:10px;border-left:1px dashed var(--qd-line-strong);border-bottom:1px dashed var(--qd-line-strong);border-bottom-left-radius:8px;}',
    '.rail{display:grid;grid-template-columns:repeat(6,1fr);padding-top:14px;}',
    '.st{position:relative;display:flex;flex-direction:column;align-items:center;gap:3px;text-decoration:none;color:var(--qd-ink-3);font:10px/1.2 var(--qd-mono);outline:0;}',
    '.st::before{content:"";position:absolute;top:5px;left:50%;width:100%;height:0;border-top:1px solid var(--qd-line);z-index:0;}',
    '.st:last-child::before{display:none;}',
    '.st.on.next-on::before{border-top-color:var(--qd-accent);}',
    '.rail.stale .st.on.next-on::before{border-top:1px dashed var(--qd-warn);}',
    '.dot{position:relative;z-index:1;width:11px;height:11px;display:flex;align-items:center;justify-content:center;}',
    '.dot b{display:block;width:7px;height:7px;border-radius:999px;border:1px solid var(--qd-line-strong);background:var(--qd-panel);}',
    '.st.on .dot b{background:var(--qd-accent);border-color:var(--qd-accent);}',
    '.rail.stale .st.on .dot b{background:var(--qd-warn);border-color:var(--qd-warn);}',
    '.st.cur .dot{border:1px solid var(--qd-accent);border-radius:999px;background:var(--qd-panel);}',
    '.st.cur .dot b{width:3px;height:3px;border:0;background:var(--qd-accent);}',
    '.rail.stale .st.cur .dot{border-color:var(--qd-warn);} .rail.stale .st.cur .dot b{background:var(--qd-warn);}',
    '.st .n{color:var(--qd-ink-2);} .st .nm{color:var(--qd-ink-3);white-space:nowrap;}',
    '.st.on .n,.st.on .nm{color:var(--qd-ink-2);}',
    '.st.cur .n,.st.cur .nm{color:var(--qd-ink-1);font-weight:700;text-decoration:underline;text-underline-offset:2px;text-decoration-thickness:1px;}',
    '.st:focus-visible .n{outline:1px solid var(--qd-accent);outline-offset:2px;}',
    /* popover */
    '.pop{position:absolute;right:12px;bottom:calc(100% + 4px);min-width:220px;max-width:calc(100vw - 32px);border:1px solid var(--qd-line-strong);background:var(--qd-panel);padding:8px 10px;font:11px/1.5 var(--qd-mono);color:var(--qd-ink-1);display:none;z-index:3;box-shadow:var(--qd-shadow);}',
    '.pop.open{display:block;}',
    '.pop .k{color:var(--qd-ink-3);display:inline-block;min-width:52px;}',
    '.pop .hx{cursor:copy;}',
    '.pop .cp{margin-top:6px;height:22px;padding:0 8px;border:1px solid var(--qd-line-strong);background:transparent;color:var(--qd-ink-1);font:600 10.5px/1 var(--qd-mono);cursor:pointer;border-radius:0;}',
    '.toast{margin-left:8px;color:var(--qd-accent);opacity:0;transition:opacity var(--qd-ease);}',
    '.toast.show{opacity:1;}',
    /* Row B */
    '.rb1{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;}',
    '.asofbtn{position:relative;height:22px;padding:0;border:0;background:transparent;color:var(--qd-ink-1);font:600 13px/1 var(--qd-mono);cursor:pointer;}',
    '.asofbtn:hover,.asofbtn:focus-visible{color:var(--qd-accent);outline:0;}',
    '.dateinp{position:absolute;width:1px;height:1px;opacity:0;pointer-events:none;border:0;padding:0;margin:0;left:0;bottom:0;}',
    '.d1{font:500 10px/1 var(--qd-mono);color:var(--qd-ink-2);border:1px solid var(--qd-line);padding:3px 5px;white-space:nowrap;}',
    '.rb1 .badge{margin-left:auto;}',
    '.chips{display:flex;flex-wrap:wrap;gap:4px;}',
    '.chip{height:20px;padding:0 7px;border:1px solid var(--qd-line-strong);border-radius:999px;background:transparent;color:var(--qd-ink-2);font:500 10px/1 var(--qd-mono);cursor:pointer;white-space:nowrap;transition:background var(--qd-ease),color var(--qd-ease);}',
    '.chip:hover,.chip:focus-visible{background:color-mix(in srgb,var(--qd-accent) var(--qd-tint-pct),transparent);outline:0;}',
    '.chip.sel{border-color:var(--qd-accent);color:var(--qd-accent);}',
    /* Row C */
    '.rc{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:24px;}',
    '.sealtxt{font:11px/1.3 var(--qd-mono);color:var(--qd-ink-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;}',
    '.sealtxt .hx{cursor:copy;}',
    '.vbtn{flex:none;height:24px;min-width:104px;padding:0 10px;border:1px solid var(--qd-line-strong);border-radius:0;background:transparent;color:var(--qd-ink-1);font:600 10.5px/1 var(--qd-mono);letter-spacing:.04em;cursor:pointer;}',
    '.vbtn[disabled]{cursor:not-allowed;color:var(--qd-ink-3);}',
    '.vbtn.s-UNAVAILABLE{color:var(--qd-warn);border-color:var(--qd-warn);}',
    '.vbtn.s-VERIFYING{color:var(--qd-accent);}',
    '.vbtn.s-VERIFIED{color:var(--qd-bull);border-color:var(--qd-bull);}',
    '.vbtn.s-MISMATCH{color:var(--qd-bear);border-color:var(--qd-bear);}',
    '.vsub{font:10px/1.3 var(--qd-mono);color:var(--qd-ink-3);margin-top:4px;min-height:13px;}',
    '.vsub.bad{color:var(--qd-bear);}',
    '.hair{position:absolute;left:0;right:0;bottom:0;height:1px;overflow:hidden;display:none;}',
    '.hair.on{display:block;}',
    '.hair::after{content:"";position:absolute;top:0;left:-30%;width:30%;height:1px;background:var(--qd-accent);animation:qdslide 1s linear infinite;}',
    '@keyframes qdslide{to{left:100%;}}',
    '@media (prefers-reduced-motion: reduce){.hair::after{animation:none;left:0;width:100%;}}',
    /* ⌘K modal */
    '.modal{position:fixed;inset:0;background:rgba(4,6,10,.72);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);display:none;align-items:flex-start;justify-content:center;padding:10vh 14px 20px;z-index:2147483001;}',
    '.modal.open{display:flex;}',
    '.dlg{width:min(620px,100%);max-height:74vh;display:flex;flex-direction:column;border:1px solid var(--qd-line-strong);background:var(--qd-panel);color:var(--qd-ink-1);box-shadow:var(--qd-shadow);}',
    '.sbar{display:flex;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--qd-line);}',
    '.sbar input{flex:1;min-width:0;background:transparent;border:0;outline:0;color:inherit;font:500 13px/1.3 var(--qd-sans);}',
    '.list{list-style:none;margin:0;padding:6px;overflow:auto;flex:1;}',
    '.item a{display:flex;align-items:center;gap:10px;padding:8px 10px;text-decoration:none;color:inherit;font-size:12px;}',
    '.item a:hover,.item a:focus-visible{background:color-mix(in srgb,var(--qd-accent) var(--qd-tint-pct),transparent);outline:0;}',
    '.item a.cur{color:var(--qd-accent);font-weight:700;}',
    '.inum{color:var(--qd-ink-3);font-size:10.5px;min-width:22px;}',
    '.ititle{flex:1;font-family:var(--qd-sans);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
    '.itier{font-size:9px;letter-spacing:.06em;color:var(--qd-ink-3);border:1px solid var(--qd-line);padding:2px 5px;white-space:nowrap;}',
    /* §1.6 mobile */
    '@media (max-width:' + CFG.NARROW_PX + 'px){',
    '  .hide-sm{display:none !important;}',
    '  .drawer{position:fixed;left:8px;right:8px;bottom:calc(52px + env(safe-area-inset-bottom));width:auto;max-height:70vh;}',
    '  .st .nm{display:none;}',
    '  .rc{flex-wrap:wrap;} .vbtn{width:100%;}',
    '  .sealtxt{white-space:normal;}',
    '}'
  ].join('\n');

  var pillHtml =
    '<button type="button" class="btn btn--icon mini" id="qsExpand" title="Quant Lab Dock" aria-label="Expand Quant Lab dock">\u2318</button>' +
    '<span class="cdot" id="qsCDot"></span>' +
    '<a class="btn full" id="qsHome" href="' + esc(rootPrefix() + 'index.html') + '" title="Flagship Home"></a>' +
    '<span class="sep full"></span>' +
    '<a class="btn btn--icon full" id="qsPrev" title="Prev">\u2039</a>' +
    '<span class="idx full hide-sm" id="qsIdx"></span>' +
    '<a class="btn btn--icon full" id="qsNext" title="Next">\u203a</a>' +
    '<span class="sep full hide-sm"></span>' +
    '<span class="mrail full hide-sm" id="qsMiniRail" aria-hidden="true"></span>' +
    '<span class="asof full hide-sm" id="qsAsofChip"></span>' +
    '<span class="sep full"></span>' +
    '<button type="button" class="btn full" id="qsCmd" title="Jump to any of ' + EXHIBITS.length + ' exhibits (\u2318K)">\u2318K</button>' +
    '<button type="button" class="btn btn--icon full" id="qsDrawerBtn" aria-expanded="false" aria-controls="qsDrawer" title="Desk Drawer">\u25b4</button>' +
    '<button type="button" class="btn btn--icon full" id="qsMin" title="Collapse" aria-label="Collapse dock">\u2212</button>';

  var railHtml = STATIONS.map(function (s) {
    return '<a class="st" data-st="' + s.id + '" href="' + esc(rootPrefix() + s.href) + '" title="' + esc(s.id + ' ' + s.short + ' \u00b7 ' + s.verb) + '" tabindex="0">' +
      '<span class="dot"><b></b></span><span class="n">' + s.id + '</span><span class="nm">' + esc(s.short) + '</span></a>';
  }).join('');

  var chipsHtml = CFG.CRISIS_ANCHORS.map(function (a) {
    return '<button type="button" class="chip" data-asof="' + (a.asof || '') + '" title="' + esc((a.asof || 'LIVE \u00b7 MAX') + ' \u00b7 ' + a.src) + '">' + esc(a.label) + '</button>';
  }).join('');

  var drawerHtml =
    '<div class="drawer" id="qsDrawer" role="region" aria-label="Desk Drawer">' +
      '<div class="row" id="qsRowA">' +
        '<div class="rh"><span>The Book \u00b7 6-Station Lifecycle</span><span><span class="stalep" id="qsStale" hidden>STALE AS-OF</span><span class="sum" id="qsBookSum" tabindex="0"></span></span></div>' +
        '<div class="railwrap"><a class="seed" id="qsSeed" href="' + esc(rootPrefix() + SEED_STATION.href) + '" title="02 X-Ray \u00b7 fallback seed \u2014 enters the lifecycle at 22 Barra"><i></i>02</a>' +
        '<div class="rail" id="qsRail">' + railHtml + '</div></div>' +
        '<div class="pop" id="qsPop" role="dialog" aria-label="Book details"></div>' +
      '</div>' +
      '<div class="row" id="qsRowB">' +
        '<div class="rh"><span>PIT Time Machine</span></div>' +
        '<div class="rb1"><button type="button" class="asofbtn" id="qsAsofBtn" title="Pick a desk-wide as-of date"></button>' +
          '<input class="dateinp" type="date" id="qsAsofInput" tabindex="-1" aria-hidden="true" />' +
          '<span class="d1" id="qsD1"></span><span class="badge b-na" id="qsPitBadge">PIT-N/A</span></div>' +
        '<div class="chips" id="qsAnchors">' + chipsHtml + '</div>' +
      '</div>' +
      '<div class="row" id="qsRowC">' +
        '<div class="rh"><span>Reproducibility Seal</span></div>' +
        '<div class="rc"><span class="sealtxt" id="qsSeal"></span><button type="button" class="vbtn" id="qsVerify"></button></div>' +
        '<div class="vsub" id="qsVerifySub"></div><div class="hair" id="qsHair"></div>' +
      '</div>' +
    '</div>';

  shadow.innerHTML =
    '<style>' + CSS + '</style>' +
    '<div class="wrap" id="qsWrap" data-state="' + dockState + '">' + drawerHtml +
      '<div class="pill" role="navigation" aria-label="Quant Lab Command Dock">' + pillHtml + '</div>' +
    '</div>' +
    '<div class="modal" id="qsModal"><div class="dlg" id="qsDlg" role="dialog" aria-modal="true" aria-label="Quick jump">' +
      '<div class="sbar"><span>\u2318K</span><input id="qsInp" type="search" autocomplete="off" spellcheck="false" />' +
      '<button type="button" class="btn" id="qsClose">ESC</button></div><ul class="list" id="qsList"></ul></div></div>';

  var $ = function (id) { return shadow.getElementById(id); };
  var wrap = $('qsWrap');

  function setDockState(s, persist) {
    dockState = s;
    wrap.setAttribute('data-state', s);
    $('qsDrawerBtn').setAttribute('aria-expanded', s === 'drawer' ? 'true' : 'false');
    $('qsDrawerBtn').textContent = s === 'drawer' ? '\u25be' : '\u25b4';
    if (persist !== false) lsSet(CFG.LS_DOCK, s);
    if (s !== 'drawer') closePop();
  }

  /* static nav labels */
  function renderNav() {
    var L = lang();
    $('qsHome').textContent = L === 'zh' ? '\u2190 \u4e3b\u7ad9' : '\u2190 HOME';
    var prevEx = curIdx >= 0 ? EXHIBITS[(curIdx - 1 + EXHIBITS.length) % EXHIBITS.length] : EXHIBITS[EXHIBITS.length - 1];
    var nextEx = curIdx >= 0 ? EXHIBITS[(curIdx + 1) % EXHIBITS.length] : EXHIBITS[0];
    if (prevEx) { $('qsPrev').setAttribute('href', rootPrefix() + prevEx.href); $('qsPrev').title = 'Prev: ' + prevEx.num + ' ' + prevEx.title; }
    if (nextEx) { $('qsNext').setAttribute('href', rootPrefix() + nextEx.href); $('qsNext').title = 'Next: ' + nextEx.num + ' ' + nextEx.title; }
    $('qsIdx').textContent = (cur ? cur.num : '00') + '/' + EXHIBITS.length;
    $('qsInp').placeholder = L === 'zh' ? ('\u641c\u7d22\u76f4\u8fbe\u5168\u7ad9 ' + EXHIBITS.length + ' \u5957\u91cf\u5316\u5b9e\u9a8c\u5ba4') : ('Jump to any of ' + EXHIBITS.length + ' Quant Lab exhibits...');
  }

  function short8(h) { return h ? String(h).slice(0, 8) : '\u2014'; }

  function renderDock() {
    var book = getBook();
    var sha = getHash();
    var asof = getAsOf();
    var stale = !!book && (book.asof || null) !== asof;
    var trail = book && Array.isArray(book.trail) ? book.trail : [];

    /* collapsed dot */
    var cd = $('qsCDot');
    cd.className = 'cdot' + (book ? (stale ? ' stale' : ' live') : '');

    /* mini rail */
    $('qsMiniRail').className = 'mrail full hide-sm' + (stale ? ' stale' : '');
    $('qsMiniRail').innerHTML = STATIONS.map(function (s) {
      return '<span class="md' + (trail.indexOf(s.id) !== -1 ? ' on' : '') + (curStation === s.id ? ' cur' : '') + '"></span>';
    }).join('');

    /* as-of chip */
    var pit = pitState;
    var warn = pit && (pit.status === 'PRE-COVERAGE' || pit.status === 'PIT-SNAPSHOT');
    var chip = $('qsAsofChip');
    chip.textContent = asof ? ('AS-OF ' + asof.slice(2)) : 'LIVE';
    chip.className = 'asof full hide-sm' + (warn ? ' warn' : '');

    /* Row A */
    var rail = $('qsRail');
    rail.className = 'rail' + (stale ? ' stale' : '');
    var sts = rail.querySelectorAll('.st');
    for (var i = 0; i < sts.length; i++) {
      var id = sts[i].getAttribute('data-st');
      var on = trail.indexOf(id) !== -1;
      var nextOn = i < STATIONS.length - 1 && trail.indexOf(STATIONS[i + 1].id) !== -1;
      sts[i].className = 'st' + (on ? ' on' : '') + (on && nextOn ? ' next-on' : '') + (curStation === id ? ' cur' : '');
      if (curStation === id) sts[i].setAttribute('aria-current', 'page'); else sts[i].removeAttribute('aria-current');
    }
    var seed = $('qsSeed');
    seed.className = 'seed' + (trail.indexOf(SEED_STATION.id) !== -1 ? ' on' : '') + (curStation === SEED_STATION.id ? ' cur' : '');
    $('qsStale').hidden = !stale;
    var sum = $('qsBookSum');
    if (book) { sum.className = 'sum'; sum.textContent = (book.positions || []).length + ' pos \u00b7 ' + short8(sha); sum.title = sha || ''; }
    else { sum.className = 'sum none'; sum.textContent = 'NO BOOK'; sum.title = ''; }

    /* Row B */
    $('qsAsofBtn').textContent = asof ? ('AS-OF ' + asof + ' \u25be') : 'LIVE \u00b7 MAX \u25be';
    $('qsAsofInput').value = asof || '';
    $('qsD1').textContent = '[d-1 ' + (pit && pit.lastBarBeforeAsOf ? pit.lastBarBeforeAsOf : '\u2014') + ']';
    var status = pit ? pit.status : 'PIT-N/A';
    var badge = $('qsPitBadge');
    badge.textContent = status;
    badge.className = 'badge ' + pitBadgeClass(status);
    badge.title = pit && pit.coverageStart ? ('coverage ' + pit.coverageStart + ' \u2192 ' + (pit.coverageEnd || '\u2026')) : (status === 'PIT-N/A' ? 'This page does not consume the desk as-of' : '');
    var chips = $('qsAnchors').querySelectorAll('.chip');
    for (var c = 0; c < chips.length; c++) {
      var ca = chips[c].getAttribute('data-asof') || null;
      chips[c].classList.toggle('sel', ca === asof);
      chips[c].setAttribute('aria-pressed', ca === asof ? 'true' : 'false');
    }

    /* Row C */
    var vs = verifyState.state;
    if (!listeners.verifier && vs !== 'UNAVAILABLE') vs = 'NO-VERIFIER';
    if (!hasCrypto()) vs = 'UNAVAILABLE';
    var res = verifyState.result || {};
    var sealSeed = res.seed != null ? res.seed : (book && book.seed != null ? book.seed : null);
    var inH = res.inHash || (book && book.inHash) || null;
    var outH = res.outHash || (book && book.outHash) || null;
    $('qsSeal').innerHTML = 'SEED ' + esc(sealSeed != null ? sealSeed : '\u2014') +
      ' \u00b7 IN <span class="hx" data-hx="' + esc(inH || '') + '" title="' + esc(inH || '') + '">#' + esc(short8(inH)) + '</span>' +
      ' \u00b7 OUT <span class="hx" data-hx="' + esc(outH || '') + '" title="' + esc(outH || '') + '">#' + esc(short8(outH)) + '</span>';
    var vb = $('qsVerify');
    var LABEL = { 'NO-VERIFIER': 'NO VERIFIER', IDLE: 'VERIFY', VERIFYING: 'VERIFYING\u2026', VERIFIED: '\u2713 VERIFIED', MISMATCH: '\u2717 MISMATCH', UNAVAILABLE: 'NO CRYPTO' };
    vb.textContent = LABEL[vs] || 'VERIFY';
    vb.className = 'vbtn s-' + vs;
    vb.disabled = vs === 'NO-VERIFIER' || vs === 'UNAVAILABLE' || vs === 'VERIFYING';
    vb.setAttribute('data-state', vs);
    var sub = $('qsVerifySub');
    sub.className = 'vsub' + (vs === 'MISMATCH' ? ' bad' : '');
    if (vs === 'VERIFIED') sub.textContent = 're-ran in ' + Math.round(res.ms || 0) + ' ms';
    else if (vs === 'MISMATCH') sub.textContent = res.detail ? String(res.detail) : ('expected #' + short8(res.expected || outH) + ' got #' + short8(res.got || res.outHash));
    else if (vs === 'UNAVAILABLE') sub.textContent = 'crypto.subtle unavailable (non-secure context)';
    else sub.textContent = '';
    $('qsHair').classList.toggle('on', vs === 'VERIFYING');
    if ($('qsPop').classList.contains('open')) renderPop();
  }

  /* popover */
  var popTimer = null;
  function renderPop() {
    var book = getBook(), sha = getHash(), pop = $('qsPop');
    if (!book) { pop.innerHTML = '<div><span class="k">BOOK</span>empty \u2014 start at 37 Alpha or seed from \u25c7 02</div>'; return; }
    pop.innerHTML =
      '<div><span class="k">BOOK</span>' + (book.positions || []).length + ' positions \u00b7 origin ' + esc((book.trail || []).join(' \u2192 ')) + '</div>' +
      '<div><span class="k">AS-OF</span>' + esc(book.asof || 'LIVE') + ' &nbsp; <span class="k">SEED</span>' + esc(book.seed != null ? book.seed : '\u2014') + '</div>' +
      '<div><span class="k">SHA-256</span><span class="hx" data-hx="' + esc(sha || '') + '" title="' + esc(sha || '') + '">' + esc(short8(sha)) + '\u2026</span></div>' +
      '<div><button type="button" class="cp" id="qsCopyUrl">[ Copy Share URL ]</button><span class="toast" id="qsToast">Copied \u2713</span></div>';
  }
  function openPop() { renderPop(); $('qsPop').classList.add('open'); }
  function closePop() { clearTimeout(popTimer); var p = $('qsPop'); if (p) p.classList.remove('open'); }
  function toast() {
    var t = $('qsToast'); if (!t) return;
    t.classList.add('show');
    setTimeout(function () { t.classList.remove('show'); }, CFG.TOAST_MS);
  }
  function hoverTargets(ev) {
    var t = ev.target;
    return t && t.closest && (t.closest('#qsBookSum') || t.closest('.st.on') || t.closest('.seed.on'));
  }
  $('qsRowA').addEventListener('mouseover', function (ev) {
    if (!hoverTargets(ev)) return;
    clearTimeout(popTimer);
    popTimer = setTimeout(openPop, CFG.HOVER_INTENT_MS);
  });
  $('qsRowA').addEventListener('mouseleave', function () { closePop(); });
  $('qsRowA').addEventListener('focusin', function (ev) { if (hoverTargets(ev)) openPop(); });

  /* copy-on-click for any hex span */
  shadow.addEventListener('click', function (ev) {
    var t = ev.target;
    if (t && t.closest && t.closest('.hx')) {
      var hx = t.closest('.hx').getAttribute('data-hx');
      if (hx) copyText(hx);
    }
    if (t && t.id === 'qsCopyUrl') { copyShareUrl().then(toast); }
  });

  /* Row B */
  $('qsAsofBtn').addEventListener('click', function () {
    var inp = $('qsAsofInput');
    try { if (typeof inp.showPicker === 'function') { inp.showPicker(); return; } } catch (e) { /* not user-activated */ }
    inp.focus(); inp.click();
  });
  $('qsAsofInput').addEventListener('change', function (ev) {
    try { setAsOf(ev.target.value || null); } catch (e) { /* invalid date ignored */ }
  });
  $('qsAnchors').addEventListener('click', function (ev) {
    var b = ev.target && ev.target.closest && ev.target.closest('.chip');
    if (!b) return;
    setAsOf(b.getAttribute('data-asof') || null);
  });

  /* Row C */
  $('qsVerify').addEventListener('click', function () { verify(); });

  /* pill buttons */
  $('qsExpand').addEventListener('click', function () { setDockState('bar'); });
  $('qsMin').addEventListener('click', function () { setDockState('collapsed'); });
  $('qsDrawerBtn').addEventListener('click', function () { setDockState(dockState === 'drawer' ? 'bar' : 'drawer'); });

  /* outside click + Esc close the drawer */
  document.addEventListener('click', function (ev) {
    if (dockState !== 'drawer') return;
    var p = ev.composedPath ? ev.composedPath() : [];
    if (p.indexOf(host) === -1) setDockState('bar');
  }, true);

  /* ⌘K modal */
  function renderList(q) {
    var query = (q || '').trim().toLowerCase();
    var hits = EXHIBITS.filter(function (ex) {
      if (!query) return true;
      return (ex.num + ' ' + ex.id + ' ' + ex.title + ' ' + ex.href + ' ' + ex.tier).toLowerCase().indexOf(query) !== -1;
    });
    var TIER = { 'crown-jewel': 'CROWN', 'core-desk': 'DESK', 'legacy-vault': 'VAULT' };
    $('qsList').innerHTML = hits.map(function (ex) {
      return '<li class="item"><a href="' + esc(rootPrefix() + ex.href) + '"' + (cur && ex.id === cur.id ? ' class="cur" aria-current="page"' : '') + '>' +
        '<span class="inum">' + esc(ex.num) + '</span><span class="ititle">' + esc(ex.title) + '</span><span class="itier">' + (TIER[ex.tier] || '') + '</span></a></li>';
    }).join('');
  }
  function openModal() {
    $('qsModal').classList.add('open');
    var inp = $('qsInp');
    inp.value = '';
    renderList('');
    setTimeout(function () { inp.focus(); }, 20);
  }
  function closeModal() { $('qsModal').classList.remove('open'); }
  $('qsCmd').addEventListener('click', openModal);
  $('qsClose').addEventListener('click', closeModal);
  $('qsModal').addEventListener('click', function (ev) { if (ev.target === $('qsModal')) closeModal(); });
  $('qsInp').addEventListener('input', function (ev) { renderList(ev.target.value); });
  $('qsInp').addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') closeModal();
    if (ev.key === 'Enter') { var first = shadow.querySelector('#qsList a'); if (first) window.location.href = first.getAttribute('href'); }
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') {
      if ($('qsModal').classList.contains('open')) { closeModal(); return; }
      if ($('qsPop').classList.contains('open')) { closePop(); return; }
      if (dockState === 'drawer') { setDockState('bar'); return; }
    }
    if ((ev.metaKey || ev.ctrlKey) && (ev.key === 'k' || ev.key === 'K')) {
      if (document.getElementById('palette') || document.getElementById('quickJumpModal')) return; // page owns ⌘K
      var tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : '';
      if (tag === 'input' || tag === 'textarea') return;
      ev.preventDefault();
      if ($('qsModal').classList.contains('open')) closeModal(); else openModal();
    }
  });

  /* lang / offset observers */
  try {
    new MutationObserver(function () { renderNav(); placeHost(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-lang', 'lang', 'data-qs-dock-offset'] });
  } catch (e) { /* no MO */ }
  window.addEventListener('resize', placeHost);

  setDockState(dockState, false);
  renderNav();
  renderDock();
  refreshers.push(renderDock);

  function mount() {
    if (document.body && !document.getElementById('qs-shell-host')) document.body.appendChild(host);
  }
  if (document.body) mount(); else document.addEventListener('DOMContentLoaded', mount);
})();
