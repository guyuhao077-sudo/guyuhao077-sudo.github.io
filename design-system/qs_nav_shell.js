/* Unified Standalone Shadow-DOM Floating Nav Capsule · Flagship v8 (42 Exhibits) */
(function () {
  'use strict';
  if (window.self !== window.top) return;
  if (document.getElementById('qs-shell-host')) return;

  var EXHIBITS = [{"num": "01", "id": "lob-engine", "title": "L2 Limit Order Book & Avellaneda–Stoikov Engine", "href": "14-lob-market-maker/lob_simulator.html", "hall": "microstructure"}, {"num": "02", "id": "pit-doctor-studio", "title": "Backtest PIT Doctor · AST & 20-Strategy Benchmark", "href": "15-pit-doctor-oss/pit_doctor_studio.html", "hall": "systems"}, {"num": "03", "id": "portfolio-optimizer", "title": "Whole-Share Integer & Multi-Sleeve ERC Optimizer", "href": "16-portfolio-optimizer/portfolio_optimizer.html", "hall": "finance"}, {"num": "04", "id": "quant-desk-demo", "title": "Quant Desk v3 · 4-Workspace Institutional Workbench & Live Crypto 24h (Demo)", "href": "12-public-demos/quant_desk_demo.html", "hall": "finance"}, {"num": "05", "id": "options-lego", "title": "Multi-Leg Options Lego · 2D Payoff Terrain", "href": "09-options-lego-builder/options_lego.html", "hall": "finance"}, {"num": "06", "id": "almgren-chriss", "title": "Almgren–Chriss Optimal Execution & Order Slicing Lab", "href": "17-almgren-chriss-execution/execution_lab.html", "hall": "desk1"}, {"num": "07", "id": "fix-sbe-latency", "title": "FIX 4.2 / SBE Binary Wire Protocol & Lock-Free SPSC Latency Lab", "href": "30-fix-sbe-low-latency/fix_latency_lab.html", "hall": "desk1"}, {"num": "08", "id": "trading-floor-wall", "title": "Cyber Trading Floor Ambient Wall · 6 Global Clocks, L2 & 3D SVI", "href": "36-trading-floor-wall/trading_floor_wall.html", "hall": "desk1"}, {"num": "09", "id": "quant-guide-arena", "title": "Zero-Backend BM25 Quant Knowledge Guide & 10-Stage Challenge Arena", "href": "33-quant-guide-arena/quant_guide_arena.html", "hall": "desk1"}, {"num": "10", "id": "portfolio-cv", "title": "30s Executive Portfolio & Printable PDF CV (v8 · 42 Systems)", "href": "29-portfolio-cv/portfolio_cv.html", "hall": "desk1"}, {"num": "11", "id": "technical-essays", "title": "Distill-Style Interactive Technical Essays (Vol. I–XII)", "href": "20-technical-essays/essays.html", "hall": "desk1"}, {"num": "12", "id": "launch-trailer", "title": "Flagship v5 25s Code-Driven Launch Trailer (HTML + MP4)", "href": "06-launch-trailer/trailer.html", "hall": "desk1"}, {"num": "13", "id": "credit-cds-cdo", "title": "Credit Derivatives · Merton/KMV, CDS Bootstrapping & 2008 Copula CDO", "href": "38-credit-cds-cdo-copula/credit_cdo_lab.html", "hall": "desk2"}, {"num": "14", "id": "exotic-snowball-lsm", "title": "Autocallable Snowball, Heston Stoch-Vol & American Put LSM (Web Workers)", "href": "34-exotic-snowball-heston-lsm/exotic_snowball_lab.html", "hall": "desk2"}, {"num": "15", "id": "delta-hedging", "title": "Dynamic Delta-Hedging, Gamma Scalping & SVI No-Arbitrage Lab", "href": "21-dynamic-delta-hedging/delta_hedging_lab.html", "hall": "desk2"}, {"num": "16", "id": "fixed-income-nss", "title": "Fixed Income · NSS Yield Curve, KRD, Carry/Roll-Down & 60/40 Stress", "href": "25-fixed-income-yield-curve/yield_curve_lab.html", "hall": "desk2"}, {"num": "17", "id": "options-sandbox", "title": "Earnings IV Crush & Put Tail-Hedge Sandbox", "href": "05-options-iv-sandbox/options_sandbox.html", "hall": "desk2"}, {"num": "18", "id": "alpha101-sandbox", "title": "Formulaic Alpha101 Expression Sandbox & Real-Time AST PIT Linter", "href": "37-alpha101-formula-sandbox/alpha_sandbox_lab.html", "hall": "desk3"}, {"num": "19", "id": "bl-hrp-allocator", "title": "Bayesian Black–Litterman & López de Prado HRP Dendrogram Lab", "href": "39-black-litterman-hrp/bl_hrp_lab.html", "hall": "desk3"}, {"num": "20", "id": "triangular-arb", "title": "Crypto/FX Triangular Arbitrage & Bellman–Ford Negative-Cycle Detector", "href": "31-triangular-arb-bellman-ford/triangular_arb_lab.html", "hall": "desk3"}, {"num": "21", "id": "defi-amm-perp", "title": "DeFi Uniswap v3 Concentrated Liquidity (LVR) & Perp Funding Arbitrage", "href": "35-defi-amm-perp-funding/defi_perp_lab.html", "hall": "desk3"}, {"num": "22", "id": "factor-barra", "title": "Alphalens Factor Diagnostics & Barra Constrained QP Optimizer", "href": "22-factor-barra-optimizer/factor_barra_lab.html", "hall": "desk3"}, {"num": "23", "id": "stat-arb-kalman", "title": "StatArb · Cointegration (OU) & Causal t−1 Kalman Pairs", "href": "26-stat-arb-kalman-pairs/stat_arb_lab.html", "hall": "desk3"}, {"num": "24", "id": "commodities-cta", "title": "Commodities Roll Yield & Cross-Asset CTA TSMOM Lab", "href": "27-commodities-cta-trend/commodities_cta_lab.html", "hall": "desk3"}, {"num": "25", "id": "finml-triple-barrier", "title": "FinML · Triple-Barrier, Meta-Labeling & Purged K-Fold Lab", "href": "28-finml-triple-barrier/finml_lab.html", "hall": "desk4"}, {"num": "26", "id": "cpcv-hmm", "title": "CPCV Overfitting Probability (PBO), Causal t−1 HMM & Dirty-Data Traps", "href": "23-cpcv-hmm-validation/cpcv_hmm_lab.html", "hall": "desk4"}, {"num": "27", "id": "pit-doctor-showcase", "title": "Backtest PIT Doctor · Zero-Dependency CLI Docs & Source", "href": "04-workbench-polish/pit_doctor_showcase.html", "hall": "desk4"}, {"num": "28", "id": "news-pit-risk", "title": "News Sentiment Shock & SEC 16:00 ET Cutoff T+1 No-New-Buy Layer-3 Lab", "href": "32-news-pit-risk-layer/news_pit_lab.html", "hall": "desk5"}, {"num": "29", "id": "evt-macro-risk", "title": "EVT-GPD Tail Risk & Causal Macro Risk Overlay Engine", "href": "18-evt-macro-risk-engine/evt_risk_lab.html", "hall": "desk5"}, {"num": "30", "id": "attribution-shortfall", "title": "Brinson–Fachler, 6-Factor HAC & Perold Shortfall Lab", "href": "19-attribution-shortfall-lab/attribution_lab.html", "hall": "desk5"}, {"num": "31", "id": "pretrade-risk", "title": "Pre-Trade 7-Gate Firewall, Reg-T Margin Cliff & T+1 Recon", "href": "24-pretrade-risk-recon/risk_firewall_lab.html", "hall": "desk5"}, {"num": "32", "id": "paper-bs-demo", "title": "Paper Portfolio vs SPY/QQQ K-Line & B/S Replay (Demo)", "href": "12-public-demos/paper_bs_demo.html", "hall": "legacy"}, {"num": "33", "id": "portfolio-xray", "title": "Portfolio Crash X-Ray & Fake-Diversification Detector", "href": "02-portfolio-xray/portfolio_xray.html", "hall": "legacy"}, {"num": "34", "id": "quant-lake", "title": "Quant Research Lake · Global PIT Architecture Showcase", "href": "11-creative-showcase/quant_lake_showcase.html", "hall": "legacy"}, {"num": "35", "id": "strategy-museum-demo", "title": "Strategy Genome Museum & 11-Gate Survival Funnel (Demo)", "href": "12-public-demos/strategy_museum_demo.html", "hall": "legacy"}, {"num": "36", "id": "morning-briefing-demo", "title": "Quant Morning Ops Cockpit & Menu Bar Sentinel (Demo)", "href": "12-public-demos/morning_briefing_demo.html", "hall": "legacy"}, {"num": "37", "id": "ecosystem-apps", "title": "Quant Terminal & Workbench Full-Stack Ecosystem Gallery", "href": "12-public-demos/ecosystem_apps_gallery.html", "hall": "legacy"}, {"num": "38", "id": "project-starmap-demo", "title": "Multi-Project Digital Star Map & Safe Disk Diet (Demo)", "href": "12-public-demos/project_starmap_demo.html", "hall": "legacy"}, {"num": "39", "id": "factory-3d", "title": "OpenClaw Agent Factory · 2.5D / 3D Interactive Prototype", "href": "11-creative-showcase/factory3d_demo.html", "hall": "legacy"}, {"num": "40", "id": "console-exhibition", "title": "Command Console 2D Sticker UI Exhibition", "href": "11-creative-showcase/command_console_exhibition.html", "hall": "legacy"}, {"num": "41", "id": "crash-game", "title": "Historical Market Crash Survival Time-Machine", "href": "07-crash-survival-game/crash_game.html", "hall": "legacy"}, {"num": "42", "id": "minesweeper", "title": "Easter Egg · Classic Minesweeper", "href": "11-creative-showcase/minesweeper.html", "hall": "legacy"}];
  var path = (window.location.pathname || '').replace(/\\/g, '/');
  var curIdx = -1;
  for (var i = 0; i < EXHIBITS.length; i++) {
    if (path.indexOf(EXHIBITS[i].href) !== -1) {
      curIdx = i;
      break;
    }
  }
  var cur = curIdx >= 0 ? EXHIBITS[curIdx] : null;
  var depth = cur ? (cur.href.split('/').length - 1) : 1;
  var rootPrefix = depth > 0 ? '../'.repeat(depth) : './';
  var prevEx = curIdx >= 0 ? EXHIBITS[(curIdx - 1 + EXHIBITS.length) % EXHIBITS.length] : EXHIBITS[EXHIBITS.length - 1];
  var nextEx = curIdx >= 0 ? EXHIBITS[(curIdx + 1) % EXHIBITS.length] : EXHIBITS[0];

  var lang = 'zh';
  var theme = 'dark';
  try {
    var sl = localStorage.getItem('studio-lang');
    if (sl === 'en' || sl === 'zh') lang = sl;
    var st = localStorage.getItem('studio-theme');
    if (st === 'light' || st === 'dark') theme = st;
  } catch (e) {}
  var docTheme = document.documentElement.getAttribute('data-theme');
  if (docTheme === 'light' || docTheme === 'dark') theme = docTheme;

  var startCollapsed = path.indexOf('trading_floor_wall.html') !== -1;

  var host = document.createElement('div');
  host.id = 'qs-shell-host';
  host.setAttribute('data-qs-shell', 'v8');
  host.style.cssText = 'position:fixed;right:14px;bottom:14px;z-index:2147483000;pointer-events:auto;';
  var shadow = host.attachShadow({ mode: 'open' });

  function isLight() {
    var dt = document.documentElement.getAttribute('data-theme');
    return dt === 'light' || (!dt && theme === 'light');
  }

  var style = document.createElement('style');
  style.textContent = [
    '@media print { :host, .pill, .modal { display: none !important; } }',
    ':host { all: initial; font-family: "SF Mono", ui-monospace, SFMono-Regular, Menlo, monospace; }',
    '.pill { display: inline-flex; align-items: center; gap: 2px; padding: 4px; border-radius: 999px; border: 1px solid rgba(226,232,240,.22); background: rgba(7,9,14,.88); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); color: #f1f5f9; box-shadow: 0 10px 28px rgba(0,0,0,.45); font-size: 11px; line-height: 1; }',
    '.pill.light { background: rgba(252,251,247,.94); color: #0e131b; border-color: rgba(14,19,27,.22); box-shadow: 0 10px 24px rgba(15,23,42,.15); }',
    '.btn { display: inline-flex; align-items: center; justify-content: center; gap: 4px; height: 26px; padding: 0 9px; border-radius: 999px; border: 0; background: transparent; color: inherit; text-decoration: none; cursor: pointer; font: 600 11px/1 "SF Mono", ui-monospace, monospace; white-space: nowrap; }',
    '.btn:hover { background: rgba(56,189,248,.18); color: #38bdf8; }',
    '.pill.light .btn:hover { background: rgba(2,132,199,.12); color: #0284c7; }',
    '.btn--icon { width: 26px; padding: 0; }',
    '.sep { width: 1px; height: 14px; background: rgba(148,163,184,.28); margin: 0 2px; }',
    '.idx { padding: 0 6px; opacity: .68; font-size: 10px; letter-spacing: .04em; }',
    '.pill.collapsed .full { display: none; }',
    '.pill:not(.collapsed) .mini { display: none; }',
    '.modal { position: fixed; inset: 0; background: rgba(4,6,10,.72); backdrop-filter: blur(6px); display: none; align-items: flex-start; justify-content: center; padding: 10vh 14px 20px; z-index: 2147483001; }',
    '.modal.open { display: flex; }',
    '.dlg { width: min(620px, 100%); max-height: 74vh; display: flex; flex-direction: column; border: 1px solid rgba(226,232,240,.24); background: #07090e; color: #f1f5f9; box-shadow: 0 24px 70px rgba(0,0,0,.65); }',
    '.dlg.light { background: #fcfbf7; color: #0e131b; border-color: rgba(14,19,27,.24); }',
    '.sbar { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-bottom: 1px solid rgba(148,163,184,.22); }',
    '.sbar input { flex: 1; background: transparent; border: 0; outline: 0; color: inherit; font: 500 13px/1.3 -apple-system, BlinkMacSystemFont, sans-serif; }',
    '.list { list-style: none; margin: 0; padding: 6px; overflow: auto; flex: 1; }',
    '.item a { display: flex; align-items: center; gap: 10px; padding: 8px 10px; text-decoration: none; color: inherit; border-radius: 6px; font-size: 12px; }',
    '.item a:hover { background: rgba(56,189,248,.16); }',
    '.inum { opacity: .65; font-size: 10.5px; min-width: 22px; }',
    '.ititle { flex: 1; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }',
    '@media (max-width: 520px) { .hide-sm { display: none; } }'
  ].join('\n');

  var pill = document.createElement('div');
  pill.className = 'pill' + (isLight() ? ' light' : '') + (startCollapsed ? ' collapsed' : '');
  pill.setAttribute('role', 'navigation');
  pill.setAttribute('aria-label', 'Quant Lab Quick Navigation');

  var homeLabel = lang === 'en' ? '← HOME' : '← 主站';
  var numLabel = cur ? (cur.num + '/' + EXHIBITS.length) : ('00/' + EXHIBITS.length);
  pill.innerHTML =
    '<button type="button" class="btn btn--icon mini" id="qsExpand" title="Quant Lab Nav">⌘</button>' +
    '<a class="btn full" id="qsHome" href="' + rootPrefix + 'index.html" title="Flagship Home">' + homeLabel + '</a>' +
    '<span class="sep full"></span>' +
    '<a class="btn btn--icon full" id="qsPrev" href="' + rootPrefix + prevEx.href + '" title="Prev: ' + prevEx.num + ' ' + prevEx.title.replace(/"/g, '&quot;') + '">‹</a>' +
    '<span class="idx full hide-sm">' + numLabel + '</span>' +
    '<a class="btn btn--icon full" id="qsNext" href="' + rootPrefix + nextEx.href + '" title="Next: ' + nextEx.num + ' ' + nextEx.title.replace(/"/g, '&quot;') + '">›</a>' +
    '<span class="sep full"></span>' +
    '<button type="button" class="btn full" id="qsCmd" title="Jump to any of 42 exhibits (⌘K)">⌘K</button>' +
    '<button type="button" class="btn btn--icon full" id="qsMin" title="Collapse">−</button>';

  var modal = document.createElement('div');
  modal.className = 'modal';
  modal.innerHTML =
    '<div class="dlg' + (isLight() ? ' light' : '') + '" id="qsDlg">' +
      '<div class="sbar"><span>⌘K</span><input id="qsInp" type="search" autocomplete="off" spellcheck="false" placeholder="' +
        (lang === 'en' ? 'Jump to any of 42 Quant Lab exhibits...' : '搜索直达全站 42 套量化实验室（FIX / Snowball / Alpha101 / CDO / HRP...）') +
      '" /><button type="button" class="btn" id="qsClose">ESC</button></div>' +
      '<ul class="list" id="qsList"></ul>' +
    '</div>';

  shadow.appendChild(style);
  shadow.appendChild(pill);
  shadow.appendChild(modal);

  function renderList(q) {
    var list = shadow.getElementById('qsList');
    var query = (q || '').trim().toLowerCase();
    var hits = EXHIBITS.filter(function (ex) {
      if (!query) return true;
      var hay = (ex.num + ' ' + ex.id + ' ' + ex.title + ' ' + ex.href).toLowerCase();
      return hay.indexOf(query) !== -1;
    });
    list.innerHTML = hits.map(function (ex) {
      var mark = cur && ex.id === cur.id ? ' style="font-weight:700;color:#38bdf8;"' : '';
      return '<li class="item"><a href="' + rootPrefix + ex.href + '"' + mark + '><span class="inum">' + ex.num + '</span><span class="ititle">' + ex.title + '</span></a></li>';
    }).join('');
  }

  function openModal() {
    var light = isLight();
    pill.classList.toggle('light', light);
    shadow.getElementById('qsDlg').classList.toggle('light', light);
    modal.classList.add('open');
    var inp = shadow.getElementById('qsInp');
    inp.value = '';
    renderList('');
    setTimeout(function () { inp.focus(); }, 20);
  }
  function closeModal() { modal.classList.remove('open'); }

  shadow.getElementById('qsExpand').addEventListener('click', function () { pill.classList.remove('collapsed'); });
  shadow.getElementById('qsMin').addEventListener('click', function () { pill.classList.add('collapsed'); });
  shadow.getElementById('qsCmd').addEventListener('click', openModal);
  shadow.getElementById('qsClose').addEventListener('click', closeModal);
  modal.addEventListener('click', function (ev) { if (ev.target === modal) closeModal(); });
  shadow.getElementById('qsInp').addEventListener('input', function (ev) { renderList(ev.target.value); });
  shadow.getElementById('qsInp').addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') closeModal();
    if (ev.key === 'Enter') {
      var first = shadow.querySelector('#qsList a');
      if (first) window.location.href = first.getAttribute('href');
    }
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && modal.classList.contains('open')) {
      closeModal();
      return;
    }
    if ((ev.metaKey || ev.ctrlKey) && (ev.key === 'k' || ev.key === 'K')) {
      var hasOwnPalette = !!document.getElementById('palette') || !!document.getElementById('quickJumpModal');
      if (hasOwnPalette) return;
      var tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : '';
      if (tag === 'input' || tag === 'textarea') return;
      ev.preventDefault();
      if (modal.classList.contains('open')) closeModal();
      else openModal();
    }
  });

  function mount() {
    if (document.body && !document.getElementById('qs-shell-host')) {
      document.body.appendChild(host);
    }
  }
  if (document.body) mount();
  else document.addEventListener('DOMContentLoaded', mount);
})();
