# Quant Workbench × Backtest PIT Doctor

**Zero-Dependency Institutional Point-in-Time (PIT) Backtesting Workbench & Automated Backtest Pitfall Auditor**  
**零依赖机构级防前视（PIT）量化研究工作台 × 一键回测防坑体检医生**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab.svg)](#quick-start)
[![Zero Core Dependencies](https://img.shields.io/badge/core%20deps-stdlib%20only-10b981.svg)](#why-zero-dependencies)
[![PIT Audit Rules](https://img.shields.io/badge/PIT%20rules-7%20AST%20%2B%205%20Stat-f59e0b.svg)](#backtest-pit-doctor)
[![Tests](https://img.shields.io/badge/doctor%20tests-20%2F20%20passed-10b981.svg)](#verification--ci-integration)

> **Distilled from 120+ pre-registered quantitative strategy trials** (`R1–R124`, strict L0/L6 statistical gates): most retail and academic backtests do not fail because of weak ideas—they fail silently from **calendar holiday shifts, halt-day gap erasure, retroactive split-factor leakage, friction cliffs, and multiple-testing inflation**.  
> **提炼自 120+ 次预注册量化研究实战（`R1–R124` 严格统计门禁）**：绝大多数回测的致命伤不是想法不够炫，而是悄悄潜伏在代码里的**假日日历偏差、停牌复牌跳空归零、未来拆股因子倒灌、毛→净摩擦断崖与多试验夏普通胀**。

---

## Architecture Overview · 系统架构图

```mermaid
flowchart LR
    subgraph WB["Quant Workbench Core (Python 3 Stdlib · Zero Deps)"]
        DATA["Raw Unadjusted Bars + Splits/Divs<br/>(EODHD / Sharadar / CSV)"]
        TR["Total-Return Engine<br/>(Real-Time Split & Cash Div Accounting)"]
        HALT["causal-close-v1 Policy<br/>(Frozen Halt Weights + Dual Recovery)"]
        WF["Prefix-Isolated Walk-Forward<br/>(Train / Gap / Val / Gap / Test)"]
        LEDGER["Append-Only Trial Ledger<br/>(SQLite + Bailey-LdP DSR Gate)"]
        DATA --> TR --> HALT --> WF --> LEDGER
    end

    subgraph EXT["Optional Isolated Engines (Subprocess / Docker)"]
        QLIB["Qlib Alpha158 / GRU"]
        RDA["RD-Agent Factor Loop"]
        ALPHA["Alphalens / Zipline / ArcticDB"]
    end

    subgraph DOC["Backtest PIT Doctor (Standalone Zero-Dep CLI)"]
        AST["scan-code: Python AST Auditor<br/>(PIT-001 .. PIT-007)"]
        STAT["scan-metrics: JSON / CSV Diagnostician<br/>(MET-001 .. MET-005)"]
        CFG["Versioned DoctorConfig<br/>(No Hardcoded Magic Cutoffs)"]
        RPT["Clinic Report Generator<br/>(Grade A-F · Markdown / HTML / JSON)"]
        CFG --> AST --> RPT
        CFG --> STAT --> RPT
    end

    WB -.->|"Subprocess Sandbox"| EXT
    WB -->|"Strategy .py & Results .json/.csv"| DOC
```

---

## Why This Matters · 为什么它比普通回测框架更硬核？

| Institutional Pitfall · 真实踩过的机构级大坑 | What Typically Goes Wrong · 常见隐蔽死法 | How Workbench & PIT Doctor Defend Against It · 本套件的硬核防线 |
|---|---|---|
| **Exchange Holiday Calendar Drift (`R121`)** | `pd.offsets.BDay(4)` only skips Sat/Sun, ignoring NYSE holidays (Good Friday, Thanksgiving, unscheduled closures) so 8-K PIT lags enter 1–2 sessions too early. | **`PIT-001`** flags `BDay`, `BusinessDay`, and uncalibrated `bdate_range` / `CustomBusinessDay` and enforces exchange-session calendar shifts. |
| **Silent Lookahead Leakage** | `.shift(-k)`, `.bfill()`, `.interpolate()`, or full-sample `(x - x.mean()) / x.std()`, `.rank()`, `StandardScaler().fit_transform()` leak future distributions. | **`PIT-002`** catches negative shifts, backward fills, non-causal interpolation, full-sample moments/ranks, and global scalers while allowing causal `.rolling()` / `axis=1`. |
| **Halt Zeroing + `pct_change(fill_method=None)` (`R121 F4`)** | Zeroing positions when `px.isna()` plus `pct_change(fill_method=None)` + `.fillna(0.0)` erases the entire multi-day halt-to-resume crash gap as `0%` return. | **`PIT-003`** catches the compound halt-zeroing + `fill_method=None` pattern at `CRITICAL` severity; Workbench enforces `causal-close-v1` `frozen_weight` & dual recovery sensitivity. |
| **Split-Adjusted Nominal Price Filter (`R66`)** | Filtering `close >= 5` or `closeadj > 5` on retroactively split-adjusted panels embeds future splits (e.g., AAPL 2020 4:1, TSLA 15:1) into pre-2020 history. | **`PIT-004`** flags nominal price-level comparisons on adjusted/vendor `close` series; Workbench defaults to unadjusted `total_return` execution accounting. |
| **Ad-Hoc Magic Thresholds** | Hardcoding undocumented lookbacks, cutoffs, and fee numbers directly in code invites curve-fitting and breaks `±20%` plateau audits. | **`PIT-005`** flags unconfigured strategy literals and enforces versioned config externalization (`DoctorConfig` itself is 100% externalizable via JSON/CLI). |
| **Non-Reproducible Stochastic Gates** | Unseeded `random.*`, `np.random.*`, `default_rng()`, or `.sample()` produces irreproducible bootstrap / permutation p-values. | **`PIT-006`** flags every unseeded RNG call and missing `random_state=` argument. |
| **Holdout Contamination (`2023+`)** | Accidentally slicing discovery scripts into the sealed post-2023 holdout period permanently invalidates out-of-sample evaluation. | **`PIT-007`** detects hardcoded `2023+` dates in strings and `Timestamp`/`date` constructors (while cleanly ignoring docstring metadata). |
| **Friction Cliffs, Short Track Records & DSR Inflation** | High turnover flips gross Sharpe `+1.22` into net `-17.53` (`R107`), or 123 searched trials deflate a `0.87` net Sharpe to `DSR = 0.655 < 0.95` (`R110`). | **`MET-001`–`MET-005`** compute friction erosion, Lo (2002) Sharpe SE, Bailey–LdP MinTRL, exact DSR (bit-for-bit parity with `qwb/deflated.py`), pairwise leg correlations, and tail collapse. |

---

## Quick Start · 30 秒开箱上手

### 1. Run `Backtest PIT Doctor` (Zero Dependencies — Just Python 3!)

```bash
# Audit a Python backtest script (or an entire research directory)
python3 backtest_pit_doctor.py scan-code path/to/strategy.py --format markdown

# Audit backtest JSON results or a multi-leg returns CSV (outputs standalone HTML with SVG DSR chart)
python3 backtest_pit_doctor.py scan-metrics path/to/results.json --n-trials 50 --format html --out clinic_report.html
python3 backtest_pit_doctor.py scan-metrics path/to/returns.csv --format html --out csv_clinic.html

# Combined full-clinic check + CI fail-closed gate (exits with code 2 if grade < B)
python3 backtest_pit_doctor.py full-check \
  --code path/to/strategy.py \
  --metrics path/to/results.json \
  --fail-under B \
  --format html --out full_clinic.html

# Inspect or customize every threshold (zero hidden magic numbers)
python3 backtest_pit_doctor.py dump-config > my_doctor_config.json
python3 backtest_pit_doctor.py scan-code strategy.py --config my_doctor_config.json
```

### 2. Launch `Quant Workbench` (Zero-Dependency Web UI)

```bash
git clone https://github.com/guyuhao077-sudo/quant-workbench.git
cd quant-workbench
python3 -m qwb
# Open http://127.0.0.1:8765 — zero pip/npm install required for the core engine
```

---

## Real-World Demo Output · 真实量化研究脚本实跑体检单

### Demo A: Static AST Scan on Real Research Script `r121_experiment.py`

Running `python3 backtest_pit_doctor.py scan-code r121_experiment.py --format text` immediately catches the **two real structural bugs** discovered during institutional post-mortem review (`R121 F4` halt-gap erasure + `BDay` holiday drift) with **zero false positives** on lookahead, seeds, or holdout dates:

```text
=== Backtest PIT Doctor (scan-code) ===
Grade: F (34/100) — Fail-Closed — Severe Leakage / Statistical Collapse
Severity: CRITICAL=1 HIGH=2 MEDIUM=0 LOW=2 INFO=0
--------------------------------------------------------------------
[CRITICAL] PIT-003 [r121_experiment.py:114]: Halt-day position zeroing + pct_change(fill_method=None) drops resume-day gap return (R121 F4 pitfall)
    code: self.ret = px.pct_change(fill_method=None)
    why : 'px.pct_change(fill_method=None)' at line 114 produces NaN on both halted/missing-price days AND the subsequent resume day. Combined with missing-price position masking (lines [136]) and return fillna(0.0) (lines [149, 319]), the entire halt-to-resume price gap is silently erased as 0% return.
    fix : Freeze weights across missing-price/halted bars (frozen_weight invariant), compute multi-day return across resume gaps, and disclose zero_recovery vs last_close_recovery sensitivity.
[HIGH    ] PIT-001 [r121_experiment.py:75]: Calendar pitfall: pd.offsets.BDay() ignores exchange holidays (R121 pitfall)
    code: e = e.assign(date=e.date + pd.offsets.BDay(LAG_BD))
    why : 'pd.offsets.BDay' only skips Sat/Sun and ignores NYSE/exchange holidays (Good Friday, MLK Day, Thanksgiving, unscheduled closures). Around holiday weeks, PIT filing lags land 1–2 sessions too early.
    fix : Advance lags along a verified exchange session calendar (e.g. exchange_calendars or integer index shift on the trading-day calendar).
[HIGH    ] PIT-003 [r121_experiment.py:254]: pct_change(fill_method=None) drops multi-day return across missing-price/halt gaps
    code: cash = epx.BIL.pct_change(fill_method=None)
    why : 'epx.BIL.pct_change(fill_method=None)' at line 254 leaves resume-day returns as NaN after any missing bar; with return .fillna(0.0) also present in this file (lines [149, 319]), resume gaps silently become 0%.
    fix : Explicitly track last tradable price across halts so resume-day PnL captures the full gap, and forbid zeroing positions on halted days.
[LOW     ] PIT-005 [r121_experiment.py:54]: Hardcoded magic thresholds/parameters (7 literals) without config externalization
    code: FEE_STK, FEE_SPY, BORROW = 10.0 / 1e4, 2.0 / 1e4, 0.01
    ...
[LOW     ] PIT-001 [r121_experiment.py:350]: Calendar pitfall: pd.bdate_range() ignores exchange holidays (in test/synthetic helper)
    code: idx = pd.bdate_range("2007-06-01", "2012-12-31")
    ...
```

### Demo B: Statistical Metrics Audit on Real Lab Trials (`R107` Friction Cliff & `R110` Multiple-Testing Inflation)

```text
--- r107_results.json (Turnover Friction Wipeout) ---
Grade: F (40/100) — Fail-Closed — Severe Leakage / Statistical Collapse
Metrics: gross_sr=1.2215 net_sr=-17.5281 T=3021 N=123 DSR=0.0000 MinTRL=None
[CRITICAL] MET-001: Gross-to-Net friction cliff: complete alpha wipeout (+1.221 -> -17.528)
[CRITICAL] MET-003: Deflated Sharpe Ratio collapse: DSR=0.000 (< 0.50) at N=123 trials

--- r110_results.json (Looks Great Naively, Fails Multiple-Testing DSR Gate) ---
Grade: C (85/100) — Caution — Material Backtest Risk Detected
Metrics: gross_sr=0.9650 net_sr=0.8673 T=3021 N=123 DSR=0.6552 MinTRL=908.8
[HIGH    ] MET-003: Deflated Sharpe Ratio below gate: DSR=0.655 < 0.95 (N=123)
    why : Net Sharpe 0.867 clears SR0=0.752 weakly (DSR=0.655, z=0.40), failing the Bailey & Lopez de Prado 0.95 gate.
```

---

## Grading Rubric & Statistical Formulas · 评分标准与数理基础

- **Deflated Sharpe Ratio (Bailey & López de Prado, 2014)**:
  $$E\left[\max_{1 \le n \le N} SR_0\right] = \frac{(1 - \gamma)\Phi^{-1}(1 - 1/N) + \gamma\Phi^{-1}(1 - 1/(Ne))}{\sqrt{T - 1}}, \quad \text{DSR} = \Phi\!\left(\frac{(\widehat{SR}_p - SR_0)\sqrt{T-1}}{\sqrt{1 - \gamma_3 \widehat{SR}_p + \frac{\gamma_4 - 1}{4}\widehat{SR}_p^2}}\right)$$
  Verified to **`0.00e+00` numerical difference** against `quant-workbench/qwb/deflated.py` using pure-Python `math.erf` and Acklam's inverse normal CDF (`|err| < 1.15e-9`).
- **Minimum Track Record Length (Bailey & López de Prado, 2012; Lo, 2002)**:
  $$\text{MinTRL} = 1 + \left(1 - \gamma_3 \widehat{SR}_p + \frac{\gamma_4 - 1}{4}\widehat{SR}_p^2\right)\left(\frac{z_{1-\alpha}}{\widehat{SR}_p - SR^*}\right)^2$$
- **Fail-Closed Clinic Grades (`A / B / C / D / F`)**:
  - **A (`90–100`)**: 0 Critical, 0 High — Institutional PIT-Ready.
  - **B (`80–89`)**: 0 Critical, 0 High — Healthy, minor hygiene notes.
  - **C (`65–79` or capped by ≥1 High)**: Caution — material backtest risk.
  - **D (`50–64` or capped by 1 Critical)**: High Risk — do not promote without remediation.
  - **F (`0–49` or ≥2 Critical)**: Fail-Closed — severe leakage or statistical collapse.

---

## Verification & CI Integration · 验证与 CI 门禁集成

```bash
# Run full unit + real-world R121/R119 integration test suite (20/20 passed)
pytest -v test_backtest_pit_doctor.py
```

Drop into GitHub Actions to block leaky backtest PRs automatically:

```yaml
- name: Backtest PIT Doctor Gate
  run: |
    python3 backtest_pit_doctor.py scan-code strategies/ \
      --fail-under B \
      --format markdown --out pit_report.md
```

---

## Ecosystem Map · 生态矩阵

- **`quant-workbench`** — Zero-dependency Python stdlib local quant research workbench (`python3 -m qwb`) + `causal-close-v1` engine + isolated Qlib/RD-Agent/Alphalens/Zipline/ArcticDB adapters.
- **`backtest_pit_doctor.py`** *(this plugin)* — Standalone zero-dependency AST + DSR/MinTRL/friction/correlation clinic CLI.
- **`quant-terminal`** *(sister repo)* — Institutional dual-plane FastAPI + React/Vite trading & risk terminal with Research/Ops physical isolation, split Stock/Risk trial ledgers, 3-layer decoupled risk overlays, and sub-second WS→SSE quotes.
