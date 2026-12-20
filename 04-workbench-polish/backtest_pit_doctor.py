#!/usr/bin/env python3
"""backtest_pit_doctor.py — Institutional Backtest PIT & Statistical Audit CLI.

Zero-dependency (Python 3 standard library only) static AST code auditor and
backtest performance/metrics diagnostician distilled from 120+ pre-registered
quantitative research trials (R1–R124, L0/L6 gates, causal-close-v1).

Two diagnostic pipelines:
  1. ``scan-code <path ...>``:
     AST static analysis catching 7 classic backtest pitfalls:
       - PIT-001: ``pd.offsets.BDay`` / ``bdate_range`` ignoring exchange holidays (R121)
       - PIT-002: Lookahead via ``shift(-k)``, ``bfill()``, full-sample normalization/rank/fit
       - PIT-003: Halt/missing-price zeroing + ``pct_change(fill_method=None)`` dropping resume gap (R121 F4)
       - PIT-004: Nominal price-level filter on split-adjusted series (R66)
       - PIT-005: Unconfigured hardcoded magic thresholds in strategy logic
       - PIT-006: Unseeded randomness (``random`` / ``np.random`` / ``.sample()``)
       - PIT-007: Hardcoded date crossing the sealed ``2023+`` holdout boundary
  2. ``scan-metrics <results.json | returns.csv>``:
     Quantitative statistical diagnostics:
       - MET-001: Gross -> Net friction cliff & fee-monotonicity check
       - MET-002: Sample length, Lo (2002) Sharpe SE & Bailey-LdP MinTRL statistical power
       - MET-003: Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014) & trial-breadth inflation
       - MET-004: Single-leg / incumbent high-correlation & Jaccard overlap
       - MET-005: Tail collapse / net-worth wipeout & lookahead-gate sanity check
  3. ``full-check --code <path> --metrics <path>``:
     Combined code + metrics clinic report with overall A/B/C/D/F grade.

All diagnostic thresholds live in ``DoctorConfig`` (versioned, CLI/JSON overridable)
to prevent ad-hoc hardcoded policy rules.
"""
from __future__ import annotations

import argparse
import ast
import csv
import dataclasses
from dataclasses import dataclass, field
import datetime as _dt
import html as _html
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

__version__ = "1.0.0"

EULER_MASCHERONI = 0.5772156649015329

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
SEVERITY_BADGE_MD = {
    "CRITICAL": "🔴 CRITICAL",
    "HIGH": "🟠 HIGH",
    "MEDIUM": "🟡 MEDIUM",
    "LOW": "🔵 LOW",
    "INFO": "⚪ INFO",
}


# ---------------------------------------------------------------------------
# Versioned Configuration (zero hidden magic thresholds)
# ---------------------------------------------------------------------------
@dataclass
class DoctorConfig:
    """Versioned, user-overridable configuration for Backtest PIT Doctor.

    Every numeric default cites its statistical, calendar, or empirical basis
    and may be overridden via ``--config <file.json>`` or CLI flags.
    """

    config_version: str = "pit-doctor-v1.0.0"

    # Holdout boundary (PIT-007): configurable sealed OOS cutoff
    holdout_cutoff: str = "2023-01-01"

    # Nominal price filter detection range (PIT-004): typical equity nominal filters ($0.50–$500)
    nominal_price_min: float = 0.5
    nominal_price_max: float = 500.0

    # Hardcoded threshold audit (PIT-005): minimum distinct magic literals before warning
    magic_threshold_min_count: int = 3

    # Friction cliff (MET-001): fraction of gross Sharpe eroded by costs
    # Configurable; should undergo +/-20% sensitivity check per asset class
    friction_warn_ratio: float = 0.15
    friction_high_ratio: float = 0.30
    friction_critical_ratio: float = 0.50
    friction_high_abs_drop: float = 0.30

    # Sample length & statistical power (MET-002):
    #   160 = 8 CSCV slices * 20 min obs/slice (R121 clock audit minimum)
    #   252 = 1 US equity trading year; 756 = 3y; 1260 = 5y
    #   30  = minimum independent events/rebalances (CLT & risk-gate charter)
    periods_per_year: int = 252
    min_obs_cscv: int = 160
    min_obs_critical: int = 252
    min_obs_high: int = 756
    min_obs_recommended: int = 1260
    min_independent_events: int = 30
    power_alpha: float = 0.05

    # DSR & PBO (MET-003):
    #   0.95 = Bailey & Lopez de Prado (2014) standard DSR confidence gate (matches qwb/deflated.py)
    #   0.50 = Bailey et al. (2017) CSCV Probability of Backtest Overfitting cutoff
    dsr_pass_threshold: float = 0.95
    dsr_critical_threshold: float = 0.50
    max_pbo: float = 0.50
    default_assumed_trials: int = 1

    # Overlap / deduplication (MET-004):
    #   max_jaccard = 0.50, min_partial_t = 1.96 (two-sided 95%), charter 3.0
    corr_warn: float = 0.50
    corr_high: float = 0.70
    corr_critical: float = 0.85
    max_jaccard: float = 0.50
    min_partial_t: float = 1.96

    # Tail sanity (MET-005):
    mdd_warn: float = -0.35
    mdd_critical: float = -0.80

    # Scoring penalties & grade bands (transparent & configurable)
    penalty_critical: int = 30
    penalty_high: int = 15
    penalty_medium: int = 7
    penalty_low: int = 3
    grade_a_min: int = 90
    grade_b_min: int = 80
    grade_c_min: int = 65
    grade_d_min: int = 50

    @classmethod
    def from_json(cls, path: Path) -> "DoctorConfig":
        raw = json.loads(path.read_text(encoding="utf-8"))
        valid = {f.name for f in dataclasses.fields(cls)}
        unknown = set(raw) - valid
        if unknown:
            raise ValueError(f"Unknown DoctorConfig keys: {sorted(unknown)}")
        return cls(**raw)

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)

    @property
    def holdout_date(self) -> _dt.date:
        return _dt.date.fromisoformat(self.holdout_cutoff)


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------
@dataclass
class Finding:
    rule_id: str
    category: str  # "code" or "metrics"
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW, INFO
    title: str
    detail: str
    recommendation: str
    file: Optional[str] = None
    line: Optional[int] = None
    snippet: Optional[str] = None
    evidence: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


@dataclass
class DiagnosticReport:
    mode: str  # "scan-code", "scan-metrics", "full-check"
    targets: List[str]
    generated_utc: str
    config_version: str
    score: int
    grade: str
    grade_label: str
    findings: List[Finding]
    metrics_summary: Dict[str, Any] = field(default_factory=dict)
    files_scanned: int = 0

    def counts_by_severity(self) -> Dict[str, int]:
        counts = {k: 0 for k in SEVERITY_ORDER}
        for f in self.findings:
            counts[f.severity] = counts.get(f.severity, 0) + 1
        return counts

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool": "backtest_pit_doctor",
            "version": __version__,
            "mode": self.mode,
            "targets": self.targets,
            "generated_utc": self.generated_utc,
            "config_version": self.config_version,
            "score": self.score,
            "grade": self.grade,
            "grade_label": self.grade_label,
            "files_scanned": self.files_scanned,
            "severity_counts": self.counts_by_severity(),
            "metrics_summary": self.metrics_summary,
            "findings": [f.to_dict() for f in self.findings],
        }


# ---------------------------------------------------------------------------
# Statistical Math Primitives (Zero External Dependencies)
# ---------------------------------------------------------------------------
def norm_cdf(x: float) -> float:
    """Standard normal CDF via ``math.erf``."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p: float) -> float:
    """Inverse standard normal CDF (Peter Acklam rational approximation, |err| < 1.15e-9)."""
    if not (0.0 < p < 1.0):
        raise ValueError(f"p must be in (0, 1), got {p}")
    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    q = p - 0.5
    r = q * q
    return (
        (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5])
        * q
        / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
    )


def expected_max_z(n_trials: int) -> float:
    """Expected maximum of N i.i.d. N(0, 1) draws (Extreme Value Theory / Bailey-LdP 2014)."""
    if n_trials < 2:
        return 0.0
    n = float(n_trials)
    return (1.0 - EULER_MASCHERONI) * norm_ppf(1.0 - 1.0 / n) + EULER_MASCHERONI * norm_ppf(
        1.0 - 1.0 / (n * math.e)
    )


def compute_dsr(
    annual_sharpe: float,
    n_trials: int,
    n_obs: int,
    skew: float = 0.0,
    kurt: float = 3.0,
    periods_per_year: int = 252,
) -> Dict[str, float]:
    """Compute Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014).

    Consistent with ``qwb/deflated.py``: converts annualized Sharpe to per-period
    Sharpe, scales expected max zero-skill z by ``1 / sqrt(n_obs - 1)``, and
    adjusts Sharpe sampling variance for skewness and raw kurtosis.
    """
    if n_obs < 2:
        raise ValueError("n_obs must be >= 2")
    if n_trials < 1:
        raise ValueError("n_trials must be >= 1")
    sr_p = annual_sharpe / math.sqrt(periods_per_year)
    scale = math.sqrt(max(n_obs - 1, 1))
    sr0_p = expected_max_z(n_trials) / scale
    sr0_ann = sr0_p * math.sqrt(periods_per_year)
    var_factor = 1.0 - skew * sr_p + ((kurt - 1.0) / 4.0) * sr_p * sr_p
    if var_factor <= 1e-12:
        # Fallback to Gaussian variance if extreme higher-moment input degenerates
        var_factor = max(1.0 + 0.5 * sr_p * sr_p, 1e-12)
    z = (sr_p - sr0_p) * scale / math.sqrt(var_factor)
    se_ann = math.sqrt(periods_per_year * var_factor / max(n_obs - 1, 1))
    return {
        "dsr": norm_cdf(z),
        "z_score": z,
        "sr_period": sr_p,
        "sr0_expected_max_annual": sr0_ann,
        "sharpe_se_annual": se_ann,
        "n_trials": float(n_trials),
        "n_obs": float(n_obs),
    }


def compute_min_trl(
    annual_sharpe: float,
    skew: float = 0.0,
    kurt: float = 3.0,
    alpha: float = 0.05,
    periods_per_year: int = 252,
    benchmark_sr_annual: float = 0.0,
) -> Optional[float]:
    """Minimum Track Record Length (in periods) to beat benchmark_sr at confidence 1-alpha."""
    sr_p = annual_sharpe / math.sqrt(periods_per_year)
    sr_star = benchmark_sr_annual / math.sqrt(periods_per_year)
    diff = sr_p - sr_star
    if diff <= 1e-9:
        return None  # Infinite / undefined when observed Sharpe <= benchmark
    var_factor = 1.0 - skew * sr_p + ((kurt - 1.0) / 4.0) * sr_p * sr_p
    if var_factor <= 1e-12:
        var_factor = max(1.0 + 0.5 * sr_p * sr_p, 1e-12)
    z_crit = norm_ppf(1.0 - alpha)
    return 1.0 + var_factor * ((z_crit / diff) ** 2)


def pearson_corr(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    """Sample Pearson correlation over finite paired observations."""
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    n = len(pairs)
    if n < 3:
        return None
    mx = sum(x for x, _ in pairs) / n
    my = sum(y for _, y in pairs) / n
    vx = sum((x - mx) ** 2 for x, _ in pairs)
    vy = sum((y - my) ** 2 for _, y in pairs)
    if vx <= 1e-24 or vy <= 1e-24:
        return None
    cov = sum((x - mx) * (y - my) for x, y in pairs)
    return max(-1.0, min(1.0, cov / math.sqrt(vx * vy)))


def series_stats(returns: Sequence[float], periods_per_year: int = 252) -> Dict[str, Any]:
    """Compute core return statistics (zero external dependencies)."""
    vals = [float(r) for r in returns if math.isfinite(float(r))]
    n = len(vals)
    if n < 2:
        return {"n_obs": n}
    mean_r = sum(vals) / n
    diffs = [v - mean_r for v in vals]
    var_s = sum(d * d for d in diffs) / (n - 1)
    std_s = math.sqrt(var_s)
    ann_vol = std_s * math.sqrt(periods_per_year)
    ann_sharpe = (mean_r / std_s) * math.sqrt(periods_per_year) if std_s > 1e-15 else 0.0

    # Moments (skewness & raw kurtosis)
    if std_s > 1e-15 and n >= 4:
        m2 = sum(d * d for d in diffs) / n
        m3 = sum(d ** 3 for d in diffs) / n
        m4 = sum(d ** 4 for d in diffs) / n
        skew = m3 / (m2 ** 1.5) if m2 > 0 else 0.0
        kurt = m4 / (m2 * m2) if m2 > 0 else 3.0
    else:
        skew, kurt = 0.0, 3.0

    # Equity curve, CAGR, Max Drawdown
    nav = 1.0
    peak = 1.0
    max_dd = 0.0
    wiped_out = False
    for r in vals:
        nav *= max(0.0, 1.0 + r)
        if nav <= 0.0:
            wiped_out = True
            max_dd = -1.0
            break
        if nav > peak:
            peak = nav
        dd = nav / peak - 1.0
        if dd < max_dd:
            max_dd = dd
    years = n / float(periods_per_year)
    cagr = -1.0 if wiped_out else (nav ** (1.0 / years) - 1.0 if years > 0 and nav > 0 else 0.0)
    return {
        "n_obs": n,
        "years": years,
        "mean_period": mean_r,
        "std_period": std_s,
        "ann_vol": ann_vol,
        "ann_sharpe": ann_sharpe,
        "cagr": cagr,
        "max_drawdown": max_dd,
        "skew": skew,
        "kurt": kurt,
    }


# ---------------------------------------------------------------------------
# Scoring & Grading
# ---------------------------------------------------------------------------
def compute_grade(findings: Sequence[Finding], cfg: DoctorConfig) -> Tuple[int, str, str]:
    """Compute transparent 0–100 clinic score and A/B/C/D/F grade."""
    penalties = {
        "CRITICAL": cfg.penalty_critical,
        "HIGH": cfg.penalty_high,
        "MEDIUM": cfg.penalty_medium,
        "LOW": cfg.penalty_low,
        "INFO": 0,
    }
    score = 100
    n_crit = 0
    n_high = 0
    for f in findings:
        score -= penalties.get(f.severity, 0)
        if f.severity == "CRITICAL":
            n_crit += 1
        elif f.severity == "HIGH":
            n_high += 1
    score = max(0, min(100, score))

    if score >= cfg.grade_a_min:
        grade = "A"
    elif score >= cfg.grade_b_min:
        grade = "B"
    elif score >= cfg.grade_c_min:
        grade = "C"
    elif score >= cfg.grade_d_min:
        grade = "D"
    else:
        grade = "F"

    # Hard fail-closed caps: severe issues cannot hide behind a high numeric score
    if n_crit >= 2:
        grade = "F"
    elif n_crit == 1 and grade in ("A", "B", "C"):
        grade = "D"
    elif n_high >= 1 and grade in ("A", "B"):
        grade = "C"

    labels = {
        "A": "Institutional PIT-Ready (Clean Audit)",
        "B": "Healthy — Minor Hygiene Recommended",
        "C": "Caution — Material Backtest Risk Detected",
        "D": "High Risk — Do Not Promote Without Remediation",
        "F": "Fail-Closed — Severe Leakage / Statistical Collapse",
    }
    return score, grade, labels[grade]


# ---------------------------------------------------------------------------
# Path 1: AST Static Code Auditor (`scan-code`)
# ---------------------------------------------------------------------------
ISO_DATE_RE = re.compile(r"\b((?:19|20)\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])\b")
COMPACT_DATE_RE = re.compile(r"\b((?:19|20)\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\b")

PRICE_LEVEL_IDENT_RE = re.compile(
    r"(?:^|[._\[])(?:adj_?close|close_?adj|adjusted_?close|px_?adj|close|price|px|open|high|low)(?:$|[._\]])",
    re.IGNORECASE,
)
ADJUSTED_PRICE_IDENT_RE = re.compile(
    r"(?:adj_?close|close_?adj|adjusted_?close|px_?adj)", re.IGNORECASE
)
UNADJUSTED_HINT_RE = re.compile(
    r"(?:close_?unadj|unadj_?close|raw_?close|raw_?price|unadjusted|nominal_?close|split_?factor)",
    re.IGNORECASE,
)
SPLIT_ADJ_SOURCE_RE = re.compile(
    r"(?:us_equities_liquid|closeadj|adjusted_close|adj_close)", re.IGNORECASE
)

CAUSAL_CHAIN_METHODS = {"rolling", "expanding", "ewm", "groupby"}
FULL_SAMPLE_AGG_METHODS = {"mean", "std", "var", "median", "quantile", "min", "max"}
SCALER_CLASSES = {
    "StandardScaler",
    "MinMaxScaler",
    "RobustScaler",
    "MaxAbsScaler",
    "QuantileTransformer",
    "PowerTransformer",
    "PCA",
}
DIAGNOSTIC_FUNC_HINTS = ("diag", "report", "summary", "plot", "metric", "stat", "print", "format", "mt")
TEST_FUNC_HINTS = ("test_", "_synth", "synth_", "fixture", "mock_")

# Benign numbers excluded from PIT-005 magic-threshold audit
BENIGN_NUMBERS = {
    -2, -1, 0, 1, 2, 3, 4, 5, 10, 12, 24, 60, 100, 252, 360, 365, 1000, 10000,
    -1.0, 0.0, 0.5, 1.0, 2.0, 10.0, 100.0, 252.0, 1e4, 1e6, 1e9, 1e-6, 1e-8, 1e-9, 1e-12, 1e-15,
}
CONFIG_LOADER_HINTS = {
    "argparse", "ArgumentParser", "tomllib", "tomli", "yaml", "configparser",
    "dataclass", "environ", "getenv", "Config", "FactoryGateConfig",
}


def _node_dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _node_dotted_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Subscript):
        base = _node_dotted_name(node.value)
        if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
            return f"{base}[{node.slice.value}]"
        return base
    if isinstance(node, ast.Call):
        return _node_dotted_name(node.func)
    return ""


def _const_number(node: ast.AST) -> Optional[float]:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = _const_number(node.operand)
        return -v if v is not None else None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return _const_number(node.operand)
    return None


def _has_causal_chain(node: ast.AST) -> bool:
    """Return True if an attribute/call expression chains rolling/expanding/ewm/groupby."""
    cur: Optional[ast.AST] = node
    while cur is not None:
        if isinstance(cur, ast.Call):
            if isinstance(cur.func, ast.Attribute) and cur.func.attr in CAUSAL_CHAIN_METHODS:
                return True
            cur = cur.func.value if isinstance(cur.func, ast.Attribute) else None
        elif isinstance(cur, ast.Attribute):
            if cur.attr in CAUSAL_CHAIN_METHODS:
                return True
            cur = cur.value
        elif isinstance(cur, ast.Subscript):
            cur = cur.value
        else:
            break
    return False


def _has_cross_sectional_axis(call: ast.Call) -> bool:
    """Return True if call specifies axis=1 or axis='columns'."""
    for kw in call.keywords:
        if kw.arg == "axis" and isinstance(kw.value, ast.Constant):
            if kw.value.value in (1, "columns"):
                return True
    return False


def _collect_docstring_nodes(tree: ast.AST) -> Set[int]:
    """Return object ids of AST Constant nodes that serve as module/class/function docstrings."""
    doc_ids: Set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                val = node.body[0].value
                if isinstance(val, ast.Constant) and isinstance(val.value, str):
                    doc_ids.add(id(val))
    return doc_ids


class StaticCodeAuditor(ast.NodeVisitor):
    """AST visitor scanning a single Python source file for PIT-001..PIT-007."""

    def __init__(self, filepath: Path, source: str, cfg: DoctorConfig):
        self.filepath = filepath
        self.source = source
        self.lines = source.splitlines()
        self.cfg = cfg
        self.findings: List[Finding] = []
        self.func_stack: List[str] = []
        self.docstring_ids: Set[int] = set()

        # Cross-statement tracking for compound rules (PIT-003, PIT-004, PIT-005, PIT-006)
        self.pct_change_none_hits: List[Tuple[int, str, str]] = []  # (line, var/expr, snippet)
        self.fillna_zero_lines: List[Tuple[int, str]] = []
        self.ret_fillna_zero_lines: List[Tuple[int, str]] = []
        self.halt_zero_mask_hits: List[Tuple[int, str]] = []
        self.has_unadjusted_hint = bool(UNADJUSTED_HINT_RE.search(source))
        self.has_split_adj_source = bool(SPLIT_ADJ_SOURCE_RE.search(source))
        self.has_config_loader = False

        # Randomness tracking (PIT-006)
        self.std_random_calls: List[Tuple[int, str]] = []
        self.std_random_seeded = False
        self.np_legacy_random_calls: List[Tuple[int, str]] = []
        self.np_legacy_seeded = False
        self.unseeded_rng_calls: List[Tuple[int, str]] = []
        self.unseeded_sample_calls: List[Tuple[int, str]] = []

        # Magic threshold tracking (PIT-005)
        self.magic_constants: List[Tuple[int, str, float]] = []

        # Deduplicate exact (rule_id, line, signature)
        self._seen: Set[Tuple[str, int, str]] = set()

    def _snippet(self, lineno: Optional[int]) -> str:
        if lineno is None or lineno < 1 or lineno > len(self.lines):
            return ""
        return self.lines[lineno - 1].strip()

    def _in_test_context(self) -> bool:
        return any(fn.lower().startswith(TEST_FUNC_HINTS) for fn in self.func_stack)

    def _in_diagnostic_context(self) -> bool:
        return any(any(h in fn.lower() for h in DIAGNOSTIC_FUNC_HINTS) for fn in self.func_stack)

    def _add(
        self,
        rule_id: str,
        severity: str,
        title: str,
        detail: str,
        recommendation: str,
        lineno: Optional[int],
        evidence: Optional[Dict[str, Any]] = None,
    ) -> None:
        sig = str((evidence or {}).get("pattern") or (evidence or {}).get("identifier") or title)
        key = (rule_id, lineno or 0, sig)
        if key in self._seen:
            return
        self._seen.add(key)
        self.findings.append(
            Finding(
                rule_id=rule_id,
                category="code",
                severity=severity,
                title=title,
                detail=detail,
                recommendation=recommendation,
                file=str(self.filepath),
                line=lineno,
                snippet=self._snippet(lineno),
                evidence=evidence or {},
            )
        )

    def run(self) -> List[Finding]:
        try:
            tree = ast.parse(self.source, filename=str(self.filepath))
        except SyntaxError as exc:
            self._add(
                "PIT-000",
                "HIGH",
                "Python syntax error prevents full AST audit",
                f"Failed to parse {self.filepath.name}: {exc.msg} at line {exc.lineno}.",
                "Fix syntax errors before running PIT Doctor.",
                exc.lineno,
            )
            return self.findings

        self.docstring_ids = _collect_docstring_nodes(tree)
        self.visit(tree)
        self._finalize_compound_checks()
        return self.findings

    # --- Context tracking ---
    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            top = alias.name.split(".")[0]
            if top in CONFIG_LOADER_HINTS:
                self.has_config_loader = True
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = (node.module or "").split(".")[0]
        if mod in CONFIG_LOADER_HINTS:
            self.has_config_loader = True
        for alias in node.names:
            if alias.name in CONFIG_LOADER_HINTS:
                self.has_config_loader = True
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.func_stack.append(node.name)
        self.generic_visit(node)
        self.func_stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.func_stack.append(node.name)
        self.generic_visit(node)
        self.func_stack.pop()

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for dec in node.decorator_list:
            if "dataclass" in _node_dotted_name(dec):
                self.has_config_loader = True
        if "config" in node.name.lower():
            self.has_config_loader = True
        self.generic_visit(node)

    # --- Assignment checks (PIT-003 halt mask, PIT-005 magic constants, PIT-002 full-sample norm) ---
    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        # Detect R121 F4 pattern: A &= self.has[cols]... or active &= px.notna()
        if isinstance(node.op, ast.BitAnd):
            rhs_src = ast.unparse(node.value) if hasattr(ast, "unparse") else _node_dotted_name(node.value)
            if re.search(r"\b(has|notna|notnull|valid|avail|px_ok|has_px)\b", rhs_src, re.IGNORECASE):
                self.halt_zero_mask_hits.append((node.lineno, self._snippet(node.lineno)))
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        # Check config loader usage
        val_name = _node_dotted_name(node.value)
        if any(h in val_name for h in ("Config", "load_config", "from_json", "environ", "getenv")):
            self.has_config_loader = True

        # Check halt-zeroing assignments: W[px.isna()] = 0 or w = w.where(px.notna(), 0)
        for target in node.targets:
            if isinstance(target, ast.Subscript):
                slc = ast.unparse(target.slice) if hasattr(ast, "unparse") else ""
                num = _const_number(node.value)
                if num == 0.0 and re.search(r"\b(isna|isnull|isnan)\b", slc, re.IGNORECASE):
                    self.halt_zero_mask_hits.append((node.lineno, self._snippet(node.lineno)))

        # PIT-005: Track top-level strategy threshold/parameter constants (incl. tuple unpacking)
        if not self.func_stack and not self._in_test_context():
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper() and len(target.id) >= 3:
                    self._maybe_record_magic_assign(target.id, node.value, node.lineno)
                elif isinstance(target, (ast.Tuple, ast.List)) and isinstance(node.value, (ast.Tuple, ast.List)):
                    for elt, val_elt in zip(target.elts, node.value.elts):
                        if isinstance(elt, ast.Name) and elt.id.isupper() and len(elt.id) >= 3:
                            self._maybe_record_magic_assign(elt.id, val_elt, node.lineno)

        self.generic_visit(node)

    def _maybe_record_magic_assign(self, name: str, val_node: ast.AST, lineno: int) -> None:
        # Skip obvious non-strategy metadata/dates/versions
        if any(k in name for k in ("DATE", "MAX", "MIN_VER", "VERSION", "PATH", "FILE", "URL", "PORT", "SEED")):
            return
        num = _const_number(val_node)
        if num is None and isinstance(val_node, ast.BinOp) and isinstance(val_node.op, ast.Div):
            # e.g. FEE_STK = 10.0 / 1e4
            left = _const_number(val_node.left)
            right = _const_number(val_node.right)
            if left is not None and right is not None and right != 0:
                num = left / right
        if num is not None and num not in BENIGN_NUMBERS:
            self.magic_constants.append((lineno, name, num))
        elif isinstance(val_node, ast.Dict):
            # Strategy parameter grid hardcoded in module dict (e.g. FAMILY = {...})
            if any(k in name for k in ("FAMILY", "PARAM", "GRID", "THRESH", "CUTOFF", "WINDOW", "HORIZON")):
                self.magic_constants.append((lineno, name, float(len(val_node.keys))))

    # --- Binary ops (PIT-002 full-sample normalization: (x - x.mean()) / x.std() or np.mean(x)) ---
    def _extract_full_sample_agg(self, node: ast.AST) -> Optional[Tuple[str, str]]:
        """Return (method_name, base_series_name) if node is a full-sample aggregation call."""
        if not isinstance(node, ast.Call):
            return None
        if _has_cross_sectional_axis(node):
            return None
        dotted = _node_dotted_name(node.func)
        if isinstance(node.func, ast.Attribute):
            m = node.func.attr
            # np.mean(x), np.std(x), np.nanmean(x), np.percentile(x, ...), np.quantile(x, ...)
            if dotted.startswith(("np.", "numpy.")) and m in {
                "mean", "std", "var", "median", "quantile", "percentile", "min", "max",
                "nanmean", "nanstd", "nanmedian", "nanquantile", "nanpercentile", "nanmin", "nanmax",
            }:
                if node.args:
                    return m, _node_dotted_name(node.args[0])
            # Series/DataFrame method: x.mean(), x.std(), ...
            if m in FULL_SAMPLE_AGG_METHODS and not _has_causal_chain(node.func.value):
                return m, _node_dotted_name(node.func.value)
        return None

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if not self._in_test_context() and not self._in_diagnostic_context():
            if isinstance(node.op, (ast.Sub, ast.Div)):
                for side in (node.left, node.right):
                    agg = self._extract_full_sample_agg(side)
                    if agg is not None:
                        m, base_name = agg
                        other = node.right if side is node.left else node.left
                        other_name = _node_dotted_name(other)
                        if base_name and (
                            base_name == other_name
                            or base_name.split(".")[0] == other_name.split(".")[0]
                            or (
                                isinstance(node.op, ast.Div)
                                and m in {"std", "nanstd", "max", "nanmax", "min", "nanmin"}
                                and not re.search(r"sqrt|252|len|n_", other_name, re.I)
                            )
                        ):
                            self._add(
                                "PIT-002",
                                "CRITICAL",
                                f"Full-sample .{m}() lookahead normalization",
                                f"Expression combines '{other_name or 'series'}' with full-sample '{base_name}' {m}() without rolling/expanding/groupby or axis=1.",
                                f"Replace with causal .rolling(W).{m.replace('nan', '')}() / .expanding().{m.replace('nan', '')}() or cross-sectional .groupby('date') / axis=1.",
                                node.lineno,
                                {"pattern": f"full_sample_{m}", "base": base_name},
                            )
        self.generic_visit(node)

    # --- Comparisons (PIT-002 full-sample threshold, PIT-004 nominal price filter, PIT-005 inline magic thresholds) ---
    def visit_Compare(self, node: ast.Compare) -> None:
        if len(node.ops) == 1 and len(node.comparators) == 1:
            op = node.ops[0]
            left, right = node.left, node.comparators[0]

            # PIT-002: df > df.quantile(0.9) / s > s.median() / s > np.quantile(s, 0.9)
            if not self._in_test_context() and not self._in_diagnostic_context():
                for a, b in ((left, right), (right, left)):
                    agg = self._extract_full_sample_agg(b)
                    if agg is not None:
                        m, b_base_full = agg
                        a_base = _node_dotted_name(a).split(".")[0]
                        b_base = b_base_full.split(".")[0]
                        if a_base and a_base == b_base:
                            self._add(
                                "PIT-002",
                                "CRITICAL",
                                f"Full-sample {m}() lookahead threshold comparison",
                                f"Comparing '{_node_dotted_name(a)}' against its own full-sample '{m}()' leaks future distribution cutoffs.",
                                f"Use .rolling(W).{m.replace('nan', '')}() / .expanding().{m.replace('nan', '')}() (shifted by 1 if same-bar) or cross-sectional rank/quantile per date.",
                                node.lineno,
                                {"pattern": f"full_sample_compare_{m}", "base": b_base},
                            )

            # PIT-004: Nominal price-level filter on split-adjusted series (R66)
            if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) and not self._in_test_context():
                self._check_nominal_price_filter(left, right, node.lineno)

            # PIT-005: Inline non-benign numeric threshold inside strategy decision logic
            if (
                isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE))
                and self.func_stack
                and not self._in_test_context()
                and not self._in_diagnostic_context()
            ):
                for expr, other in ((left, right), (right, left)):
                    num = _const_number(expr)
                    other_name = _node_dotted_name(other)
                    if (
                        num is not None
                        and num not in BENIGN_NUMBERS
                        and other_name
                        and not any(k in other_name.lower() for k in ("len", "shape", "idx", "row", "col", "date", "year", "version"))
                    ):
                        self.magic_constants.append((node.lineno, f"inline:{other_name}", num))

        self.generic_visit(node)

    def _check_nominal_price_filter(self, left: ast.AST, right: ast.AST, lineno: int) -> None:
        for expr, val_node in ((left, right), (right, left)):
            num = _const_number(val_node)
            if num is None or not (self.cfg.nominal_price_min <= num <= self.cfg.nominal_price_max):
                continue
            ident = _node_dotted_name(expr)
            if not ident:
                continue
            # Ignore returns/ratios/counts/dates/volumes
            if re.search(r"(?:ret|pct|vol|turn|sharpe|ratio|cnt|count|days|age|len|beta|corr|fee|bp)", ident, re.I):
                continue
            if ADJUSTED_PRICE_IDENT_RE.search(ident):
                self._add(
                    "PIT-004",
                    "HIGH",
                    "Nominal price-level filter on split-adjusted price series (R66 pitfall)",
                    f"Comparing adjusted price '{ident}' against fixed nominal level {num:g}. Backward split adjustments embed future post-sample splits (e.g. AAPL 2020 4:1, TSLA 15:1) into historical levels.",
                    "Filter nominal price levels using unadjusted raw prices (closeunadj / raw_close), or replace price-level cutoffs with split-invariant dollar-volume (close * volume) / market-cap filters.",
                    lineno,
                    {"identifier": ident, "threshold": num, "adjusted_explicit": True},
                )
            elif PRICE_LEVEL_IDENT_RE.search(ident) and not UNADJUSTED_HINT_RE.search(ident):
                if self.has_split_adj_source or not self.has_unadjusted_hint:
                    self._add(
                        "PIT-004",
                        "HIGH" if self.has_split_adj_source else "MEDIUM",
                        "Potential nominal price-level filter on split-adjusted price (R66 pitfall)",
                        f"Comparing price identifier '{ident}' against nominal cutoff {num:g} without referencing unadjusted prices (closeunadj/raw_close). Vendor 'close' panels are frequently retroactively split-adjusted.",
                        "Confirm '{ident}' is strictly unadjusted historical nominal price (closeunadj), or use split-invariant dollar volume / market cap.",
                        lineno,
                        {"identifier": ident, "threshold": num, "adjusted_explicit": False},
                    )

    # --- Call checks (PIT-001, PIT-002, PIT-003, PIT-006, PIT-007) ---
    def visit_Call(self, node: ast.Call) -> None:
        dotted = _node_dotted_name(node.func)
        attr = node.func.attr if isinstance(node.func, ast.Attribute) else (node.func.id if isinstance(node.func, ast.Name) else "")
        kw_names = {kw.arg for kw in node.keywords if kw.arg}

        # --- PIT-001: pd.offsets.BDay / BusinessDay / bdate_range ignoring exchange holidays ---
        if attr in {"BDay", "BusinessDay"} or dotted.endswith((".BDay", ".BusinessDay")):
            sev = "MEDIUM" if self._in_test_context() else "HIGH"
            ctx = " (in test/synthetic helper)" if self._in_test_context() else ""
            self._add(
                "PIT-001",
                sev,
                f"Calendar pitfall: {dotted}() ignores exchange holidays{ctx} (R121 pitfall)",
                f"'{dotted}' only skips Sat/Sun and ignores NYSE/exchange holidays (Good Friday, MLK Day, Thanksgiving, unscheduled closures). Around holiday weeks, PIT filing lags land 1–2 sessions too early.",
                "Advance lags along a verified exchange session calendar (e.g. exchange_calendars or integer index shift on the trading-day calendar).",
                node.lineno,
                {"call": dotted, "in_test": self._in_test_context()},
            )
        elif attr == "CustomBusinessDay" and not (kw_names & {"holidays", "calendar"}):
            self._add(
                "PIT-001",
                "HIGH",
                "CustomBusinessDay() called without exchange holiday calendar",
                "CustomBusinessDay() without 'holidays=' or 'calendar=' behaves identically to BDay and ignores exchange closures.",
                "Pass an explicit exchange holiday calendar (holidays=... or calendar=...).",
                node.lineno,
                {"call": dotted},
            )
        elif attr == "bdate_range" and not (kw_names & {"holidays", "calendar"}):
            sev = "LOW" if self._in_test_context() else "HIGH"
            ctx = " (in test/synthetic helper)" if self._in_test_context() else ""
            self._add(
                "PIT-001",
                sev,
                f"Calendar pitfall: {dotted}() ignores exchange holidays{ctx}",
                "pandas.bdate_range() generates weekday dates including market holidays unless holidays=/calendar= with freq='C' is provided.",
                "Use verified exchange session dates (exchange_calendars) rather than generic Mon–Fri bdate_range.",
                node.lineno,
                {"call": dotted, "in_test": self._in_test_context()},
            )

        # --- PIT-002: shift(-k), bfill/backfill, fillna(method='bfill'), non-causal interpolate, full-sample rank/zscore/scaler ---
        if attr == "shift":
            shift_val: Optional[float] = None
            if node.args:
                shift_val = _const_number(node.args[0])
            for kw in node.keywords:
                if kw.arg == "periods":
                    shift_val = _const_number(kw.value)
            if shift_val is not None and shift_val < 0:
                self._add(
                    "PIT-002",
                    "CRITICAL",
                    f"Direct lookahead leakage: .shift({int(shift_val) if shift_val.is_integer() else shift_val})",
                    f"Negative shift ({shift_val:g}) pulls future bars into the current timestamp row.",
                    "Remove negative shifts from features/signals/weights. Only shift signals forward with positive .shift(+k) when aligning execution.",
                    node.lineno,
                    {"pattern": "negative_shift", "periods": shift_val},
                )

        if attr in {"bfill", "backfill"}:
            self._add(
                "PIT-002",
                "CRITICAL",
                f"Direct lookahead leakage: .{attr}() back-fills future values",
                f"Calling .{attr}() copies future non-null prices/fundamentals backwards onto earlier timestamps.",
                "Replace with causal forward-fill (.ffill(limit=...)) or explicit missing-value quarantine.",
                node.lineno,
                {"pattern": attr},
            )

        if attr == "fillna":
            for kw in node.keywords:
                if kw.arg == "method" and isinstance(kw.value, ast.Constant) and kw.value.value in {"bfill", "backfill"}:
                    self._add(
                        "PIT-002",
                        "CRITICAL",
                        f"Direct lookahead leakage: .fillna(method='{kw.value.value}')",
                        "Backward-fill leaks future observations into historical rows.",
                        "Use causal .ffill() or preserve NaN and freeze weights on missing-price bars.",
                        node.lineno,
                        {"pattern": "fillna_bfill"},
                    )
            # Track fillna(0) / fillna(0.0) for compound PIT-003 check
            is_zero_fill = (node.args and _const_number(node.args[0]) == 0.0) or any(
                kw.arg == "value" and _const_number(kw.value) == 0.0 for kw in node.keywords
            )
            if is_zero_fill:
                snip = self._snippet(node.lineno)
                self.fillna_zero_lines.append((node.lineno, snip))
                base_str = _node_dotted_name(node.func.value) if isinstance(node.func, ast.Attribute) else snip
                if re.search(r"(?:^|[._\[])(?:ret|returns?|R|pnl|pct_change)(?:$|[._\]])", base_str):
                    self.ret_fillna_zero_lines.append((node.lineno, snip))

        if attr == "interpolate":
            self._add(
                "PIT-002",
                "HIGH",
                "Non-causal interpolation: .interpolate() uses future endpoints",
                "Linear/time interpolation connects past and future known values, leaking future price/fundamental trajectories into gaps.",
                "Use strictly causal forward-fill or leave gaps as NaN and freeze trading on missing dates.",
                node.lineno,
                {"pattern": "interpolate"},
            )

        if attr == "rank" and isinstance(node.func, ast.Attribute) and not self._in_test_context():
            if not _has_causal_chain(node.func.value) and not _has_cross_sectional_axis(node):
                self._add(
                    "PIT-002",
                    "CRITICAL",
                    "Full-sample .rank() lookahead across time axis",
                    "Calling .rank() without axis=1 (cross-sectional) or .rolling()/.expanding()/.groupby('date') ranks each bar against future observations.",
                    "Pass axis=1 for wide date-by-ticker panels, or .groupby('date').rank() for long panels, or .rolling(W).rank() for time-series ranks.",
                    node.lineno,
                    {"pattern": "full_sample_rank"},
                )

        if attr == "zscore" and not _has_cross_sectional_axis(node) and not self._in_test_context():
            self._add(
                "PIT-002",
                "CRITICAL",
                "Full-sample zscore() lookahead normalization",
                "Computing zscore() over the entire sample embeds future mean and standard deviation into early dates.",
                "Use causal rolling/expanding z-score or cross-sectional z-score per date (axis=1).",
                node.lineno,
                {"pattern": "full_sample_zscore"},
            )

        if attr in {"fit", "fit_transform"} and isinstance(node.func, ast.Attribute) and not self._in_test_context():
            base = _node_dotted_name(node.func.value)
            if any(sc.lower() in base.lower() for sc in ("scaler", "pca", "imputer", "transformer", "normalizer")) or any(
                sc in self._snippet(node.lineno) for sc in SCALER_CLASSES
            ):
                self._add(
                    "PIT-002",
                    "HIGH",
                    f"Potential full-sample preprocessor .{attr}() lookahead",
                    f"Calling .{attr}() on '{base or 'preprocessor'}' outside a strictly prefix-isolated walk-forward fold leaks future moments/parameters.",
                    "Fit scalers/transformers exclusively inside each training fold (date <= train_end) and apply .transform() out-of-sample.",
                    node.lineno,
                    {"pattern": f"preprocessor_{attr}", "base": base},
                )

        # --- PIT-003: pct_change(fill_method=None) + halt zeroing (R121 F4) ---
        if attr == "pct_change":
            for kw in node.keywords:
                if kw.arg == "fill_method" and isinstance(kw.value, ast.Constant) and kw.value.value is None:
                    self.pct_change_none_hits.append((node.lineno, _node_dotted_name(node.func), self._snippet(node.lineno)))
        if attr == "where" and isinstance(node.func, ast.Attribute):
            snip = self._snippet(node.lineno)
            if re.search(r"notna|notnull", snip, re.I) and re.search(r",\s*0(?:\.0)?\b", snip):
                self.halt_zero_mask_hits.append((node.lineno, snip))

        # --- PIT-004: pandas comparison methods on price series: px.gt(5), closeadj.ge(5.0) ---
        if attr in {"gt", "ge", "lt", "le"} and isinstance(node.func, ast.Attribute) and node.args and not self._in_test_context():
            self._check_nominal_price_filter(node.func.value, node.args[0], node.lineno)

        # --- PIT-006: Randomness & seeds ---
        if dotted == "random.seed":
            self.std_random_seeded = True
        elif dotted.startswith("random.") and attr in {
            "random", "randint", "randrange", "uniform", "gauss", "normalvariate", "choice", "choices", "sample", "shuffle"
        }:
            self.std_random_calls.append((node.lineno, dotted))
        elif dotted == "random.Random" and not node.args and "x" not in kw_names:
            self.unseeded_rng_calls.append((node.lineno, dotted))

        if dotted in {"np.random.seed", "numpy.random.seed"}:
            self.np_legacy_seeded = True
        elif dotted.startswith(("np.random.", "numpy.random.")):
            if attr == "default_rng":
                if not node.args and "seed" not in kw_names:
                    self.unseeded_rng_calls.append((node.lineno, dotted))
            elif attr == "RandomState":
                if not node.args and "seed" not in kw_names:
                    self.unseeded_rng_calls.append((node.lineno, dotted))
            elif attr not in {"seed", "Generator", "PCG64", "MT19937", "SeedSequence"}:
                self.np_legacy_random_calls.append((node.lineno, dotted))

        if attr == "sample" and isinstance(node.func, ast.Attribute) and not dotted.startswith("random."):
            if "random_state" not in kw_names:
                self.unseeded_sample_calls.append((node.lineno, dotted))
        if attr in {"train_test_split", "KFold", "StratifiedKFold", "ShuffleSplit"}:
            shuffle_false = any(
                kw.arg == "shuffle" and isinstance(kw.value, ast.Constant) and kw.value.value is False
                for kw in node.keywords
            )
            if not shuffle_false and "random_state" not in kw_names:
                self.unseeded_sample_calls.append((node.lineno, dotted))

        # --- PIT-007: Constructor date(2023, ...) / datetime(2024, ...) / Timestamp(2023, ...) ---
        if attr in {"date", "datetime", "Timestamp"} and len(node.args) >= 3:
            y = _const_number(node.args[0])
            m = _const_number(node.args[1])
            d = _const_number(node.args[2])
            if y is not None and m is not None and d is not None:
                try:
                    dt_val = _dt.date(int(y), int(m), int(d))
                    if dt_val >= self.cfg.holdout_date:
                        self._add(
                            "PIT-007",
                            "CRITICAL",
                            f"Holdout boundary violation: hardcoded date {dt_val.isoformat()} >= {self.cfg.holdout_cutoff}",
                            f"Constructor call '{dotted}({int(y)}, {int(m)}, {int(d)})' crosses the sealed holdout cutoff ({self.cfg.holdout_cutoff}).",
                            f"Restrict discovery/development scripts strictly to date < {self.cfg.holdout_cutoff} via a centralized firewall constant.",
                            node.lineno,
                            {"date": dt_val.isoformat(), "holdout_cutoff": self.cfg.holdout_cutoff},
                        )
                except ValueError:
                    pass

        self.generic_visit(node)

    # --- String literal checks (PIT-007 hardcoded 2023+ dates) ---
    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and id(node) not in self.docstring_ids:
            text = node.value
            if len(text) <= 64:
                for m in ISO_DATE_RE.finditer(text):
                    try:
                        dt_val = _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                    except ValueError:
                        continue
                    if dt_val >= self.cfg.holdout_date:
                        self._add(
                            "PIT-007",
                            "CRITICAL",
                            f"Holdout boundary violation: hardcoded date '{m.group(0)}' >= {self.cfg.holdout_cutoff}",
                            f"Hardcoded date literal '{m.group(0)}' in executable code crosses the sealed holdout boundary ({self.cfg.holdout_cutoff}).",
                            f"Keep all development/backtest scripts strictly bounded below {self.cfg.holdout_cutoff}; never tune or inspect sealed holdout dates.",
                            node.lineno,
                            {"date": dt_val.isoformat(), "holdout_cutoff": self.cfg.holdout_cutoff},
                        )
                # Also check 8-digit YYYYMMDD if exact token
                if len(text) == 8 and COMPACT_DATE_RE.fullmatch(text):
                    try:
                        dt_val = _dt.date(int(text[:4]), int(text[4:6]), int(text[6:8]))
                        if dt_val >= self.cfg.holdout_date:
                            self._add(
                                "PIT-007",
                                "CRITICAL",
                                f"Holdout boundary violation: compact date '{text}' >= {self.cfg.holdout_cutoff}",
                                f"Hardcoded compact date '{text}' crosses the sealed holdout boundary ({self.cfg.holdout_cutoff}).",
                                f"Enforce date < {self.cfg.holdout_cutoff} across all discovery scripts.",
                                node.lineno,
                                {"date": dt_val.isoformat(), "holdout_cutoff": self.cfg.holdout_cutoff},
                            )
                    except ValueError:
                        pass
        self.generic_visit(node)

    # --- Post-walk compound findings ---
    def _finalize_compound_checks(self) -> None:
        # PIT-003: pct_change(fill_method=None) + fillna(0) + halt zeroing (R121 F4)
        zero_ref = self.ret_fillna_zero_lines or self.fillna_zero_lines
        if self.pct_change_none_hits:
            has_halt_zero = bool(self.halt_zero_mask_hits)
            has_fillna_zero = bool(zero_ref)
            for idx, (lineno, expr, snip) in enumerate(self.pct_change_none_hits):
                if has_halt_zero and idx == 0:
                    mask_lines = [ln for ln, _ in self.halt_zero_mask_hits]
                    zero_lines = [ln for ln, _ in zero_ref]
                    self._add(
                        "PIT-003",
                        "CRITICAL",
                        "Halt-day position zeroing + pct_change(fill_method=None) drops resume-day gap return (R121 F4 pitfall)",
                        (
                            f"'{expr}(fill_method=None)' at line {lineno} produces NaN on both halted/missing-price days AND "
                            f"the subsequent resume day. Combined with missing-price position masking (lines {mask_lines}) "
                            f"and return fillna(0.0) (lines {zero_lines}), the entire halt-to-resume price gap is silently erased as 0% return."
                        ),
                        "Freeze weights across missing-price/halted bars (frozen_weight invariant), compute multi-day return across resume gaps, and disclose zero_recovery vs last_close_recovery sensitivity.",
                        lineno,
                        {
                            "pct_change_line": lineno,
                            "halt_mask_lines": mask_lines,
                            "fillna_zero_lines": zero_lines,
                            "compound_r121_f4": True,
                        },
                    )
                else:
                    sev = "HIGH" if has_fillna_zero else "MEDIUM"
                    self._add(
                        "PIT-003",
                        sev,
                        "pct_change(fill_method=None) drops multi-day return across missing-price/halt gaps",
                        (
                            f"'{expr}(fill_method=None)' at line {lineno} leaves resume-day returns as NaN after any missing bar; "
                            + (
                                f"with return .fillna(0.0) also present in this file (lines {[ln for ln, _ in zero_ref]}), resume gaps silently become 0%."
                                if has_fillna_zero
                                else "downstream .fillna(0) or sum() will silently drop post-halt gap returns."
                            )
                        ),
                        "Explicitly track last tradable price across halts so resume-day PnL captures the full gap, and forbid zeroing positions on halted days.",
                        lineno,
                        {
                            "pct_change_line": lineno,
                            "fillna_zero_lines": [ln for ln, _ in zero_ref],
                            "compound_r121_f4": False,
                        },
                    )
        elif self.halt_zero_mask_hits:
            ln, snip = self.halt_zero_mask_hits[0]
            self._add(
                "PIT-003",
                "HIGH",
                "Missing-price / halted-day position zeroing violates frozen_weight invariant (R121 F4 pitfall)",
                f"Position matrix is masked to zero when price is missing (lines {[x for x, _ in self.halt_zero_mask_hits]}), implying impossible fills on halted/delisted bars.",
                "Freeze held weights during halts/missing-price bars (causal-close-v1 frozen_weight policy) and settle prolonged halts with explicit recovery sensitivity.",
                ln,
                {"halt_mask_lines": [x for x, _ in self.halt_zero_mask_hits], "compound_r121_f4": False},
            )

        # PIT-005: Hardcoded magic thresholds without config
        if len(self.magic_constants) >= self.cfg.magic_threshold_min_count:
            # De-duplicate by (name, value)
            uniq: List[Tuple[int, str, float]] = []
            seen_kv: Set[Tuple[str, float]] = set()
            for ln, nm, val in self.magic_constants:
                if (nm, val) not in seen_kv:
                    seen_kv.add((nm, val))
                    uniq.append((ln, nm, val))
            if len(uniq) >= self.cfg.magic_threshold_min_count:
                preview = ", ".join(f"{nm}={val:g} (L{ln})" for ln, nm, val in uniq[:8])
                extra = f" (+{len(uniq) - 8} more)" if len(uniq) > 8 else ""
                sev = "MEDIUM" if not self.has_config_loader else "LOW"
                note = (
                    "No external config/schema loader detected."
                    if not self.has_config_loader
                    else "File imports a config object, yet several strategy parameters/thresholds remain hardcoded."
                )
                self._add(
                    "PIT-005",
                    sev,
                    f"Hardcoded magic thresholds/parameters ({len(uniq)} literals) without config externalization",
                    f"{note} Found: {preview}{extra}. Unparameterized constants invite undocumented curve-fitting and hinder +/-20% sensitivity plateau testing.",
                    "Move all strategy thresholds, lookbacks, and fee assumptions into a versioned config file/dataclass (included in config_hash) and verify a +/-20% sensitivity plateau.",
                    uniq[0][0],
                    {"count": len(uniq), "samples": [{"line": ln, "name": nm, "value": val} for ln, nm, val in uniq[:10]]},
                )

        # PIT-006: Unseeded randomness
        if self.std_random_calls and not self.std_random_seeded:
            ln, call_name = self.std_random_calls[0]
            self._add(
                "PIT-006",
                "MEDIUM",
                f"Unseeded stdlib randomness: {call_name}() without random.seed()",
                f"Found {len(self.std_random_calls)} stdlib random call(s) (first: {call_name} at L{ln}) with no random.seed() call, breaking backtest/bootstrap reproducibility.",
                "Instantiate a local seeded generator ``rng = random.Random(seed)`` or call ``random.seed(seed)`` with a fixed recorded seed.",
                ln,
                {"calls": len(self.std_random_calls), "first_call": call_name},
            )
        if self.np_legacy_random_calls and not self.np_legacy_seeded:
            ln, call_name = self.np_legacy_random_calls[0]
            self._add(
                "PIT-006",
                "MEDIUM",
                f"Unseeded NumPy legacy randomness: {call_name}() without np.random.seed()",
                f"Found {len(self.np_legacy_random_calls)} np.random call(s) (first: {call_name} at L{ln}) with no seed.",
                "Prefer ``rng = np.random.default_rng(seed)`` with an explicit integer seed persisted in the run manifest.",
                ln,
                {"calls": len(self.np_legacy_random_calls), "first_call": call_name},
            )
        for ln, call_name in self.unseeded_rng_calls:
            self._add(
                "PIT-006",
                "MEDIUM",
                f"Unseeded RNG constructor: {call_name}() called with no seed",
                f"'{call_name}()' at line {ln} draws OS entropy on every run, making Monte Carlo / permutation gates non-reproducible.",
                f"Pass an explicit seed: ``{call_name}(seed)`` and record the seed in the output artifact.",
                ln,
                {"call": call_name},
            )
        for ln, call_name in self.unseeded_sample_calls:
            self._add(
                "PIT-006",
                "MEDIUM",
                f"Unseeded sampling/splitting: {call_name}() missing random_state",
                f"'{call_name}()' at line {ln} has no explicit ``random_state=...`` argument.",
                "Always pass ``random_state=<fixed_seed>`` for deterministic sampling and cross-validation.",
                ln,
                {"call": call_name},
            )


def discover_python_files(paths: Sequence[Path]) -> List[Path]:
    files: List[Path] = []
    for p in paths:
        if p.is_file() and p.suffix == ".py":
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.rglob("*.py")))
        else:
            raise FileNotFoundError(f"Path not found or not a Python file/dir: {p}")
    return files


def scan_code(paths: Sequence[Path], cfg: Optional[DoctorConfig] = None) -> DiagnosticReport:
    cfg = cfg or DoctorConfig()
    py_files = discover_python_files(paths)
    all_findings: List[Finding] = []
    for fpath in py_files:
        src = fpath.read_text(encoding="utf-8", errors="replace")
        auditor = StaticCodeAuditor(fpath, src, cfg)
        all_findings.extend(auditor.run())

    all_findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.file or "", f.line or 0))
    score, grade, label = compute_grade(all_findings, cfg)
    return DiagnosticReport(
        mode="scan-code",
        targets=[str(p) for p in paths],
        generated_utc=_dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        config_version=cfg.config_version,
        score=score,
        grade=grade,
        grade_label=label,
        findings=all_findings,
        files_scanned=len(py_files),
    )


# ---------------------------------------------------------------------------
# Path 2: Backtest Metrics & Return-Series Diagnostician (`scan-metrics`)
# ---------------------------------------------------------------------------
def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        x = float(val)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _parse_csv_returns(path: Path, cfg: DoctorConfig) -> Dict[str, Any]:
    """Parse a CSV return table (single or multi-leg, optional gross/net columns)."""
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"CSV file has no header: {path}")
        cols = [c.strip() for c in reader.fieldnames if c is not None]
        rows = list(reader)

    date_col = next((c for c in cols if c.lower() in {"date", "dt", "timestamp", "time", "session"}), None)
    numeric_cols: Dict[str, List[float]] = {}
    for c in cols:
        if c == date_col:
            continue
        vals: List[float] = []
        valid_count = 0
        for row in rows:
            v = _safe_float(row.get(c))
            if v is not None:
                vals.append(v)
                valid_count += 1
            else:
                vals.append(float("nan"))
        if valid_count >= 2:
            numeric_cols[c] = vals

    if not numeric_cols:
        raise ValueError(f"No numeric return columns found in CSV: {path}")

    lower_map = {c.lower(): c for c in numeric_cols}
    net_col = next(
        (lower_map[k] for k in ("net_return", "net_ret", "net", "strategy_net", "return", "ret", "pnl_ret") if k in lower_map),
        None,
    )
    gross_col = next(
        (lower_map[k] for k in ("gross_return", "gross_ret", "gross", "strategy_gross") if k in lower_map),
        None,
    )

    # Identify leg columns (for multi-sleeve correlation matrix)
    reserved = {c for c in (net_col, gross_col) if c}
    leg_cols = {c: v for c, v in numeric_cols.items() if c not in reserved}
    if net_col is None:
        # Take first numeric column as primary strategy if no explicit net column
        first_key = next(iter(numeric_cols))
        net_col = first_key
        leg_cols = dict(numeric_cols)

    net_stats = series_stats(numeric_cols[net_col], cfg.periods_per_year)
    payload: Dict[str, Any] = {
        "source_type": "csv",
        "primary_column": net_col,
        "net_sharpe": net_stats.get("ann_sharpe"),
        "n_obs": net_stats.get("n_obs"),
        "skew": net_stats.get("skew", 0.0),
        "kurt": net_stats.get("kurt", 3.0),
        "net_cagr": net_stats.get("cagr"),
        "ann_vol": net_stats.get("ann_vol"),
        "max_drawdown": net_stats.get("max_drawdown"),
    }
    if gross_col is not None:
        g_stats = series_stats(numeric_cols[gross_col], cfg.periods_per_year)
        payload["gross_sharpe"] = g_stats.get("ann_sharpe")
        payload["gross_cagr"] = g_stats.get("cagr")
    if date_col and rows:
        dates = [r.get(date_col, "").strip() for r in rows if r.get(date_col)]
        if dates:
            payload["sample_start"] = dates[0]
            payload["sample_end"] = dates[-1]
    if len(leg_cols) >= 2:
        payload["legs"] = leg_cols
    elif len(numeric_cols) >= 2 and net_col and gross_col is None:
        payload["legs"] = numeric_cols
    return payload


def _extract_metrics_payload(raw: Dict[str, Any], cfg: DoctorConfig) -> Dict[str, Any]:
    """Normalize diverse JSON backtest result schemas (claude_lab, qwb, generic) into canonical fields."""
    diag = raw.get("diagnostics") if isinstance(raw.get("diagnostics"), dict) else {}
    base = raw.get("base_metrics") if isinstance(raw.get("base_metrics"), dict) else {}
    comps = raw.get("comparisons") if isinstance(raw.get("comparisons"), dict) else {}
    gates = raw.get("gates") if isinstance(raw.get("gates"), dict) else {}

    out: Dict[str, Any] = {"source_type": raw.get("source_type", "json")}

    # If raw return arrays are embedded in JSON, derive series stats
    net_arr = raw.get("net_returns") or raw.get("returns")
    gross_arr = raw.get("gross_returns")
    if isinstance(net_arr, list) and len(net_arr) >= 2:
        ns = series_stats(net_arr, int(raw.get("periods_per_year", cfg.periods_per_year)))
        out.update(
            {
                "net_sharpe": ns["ann_sharpe"],
                "n_obs": ns["n_obs"],
                "skew": ns["skew"],
                "kurt": ns["kurt"],
                "net_cagr": ns["cagr"],
                "ann_vol": ns["ann_vol"],
                "max_drawdown": ns["max_drawdown"],
            }
        )
    if isinstance(gross_arr, list) and len(gross_arr) >= 2:
        gs = series_stats(gross_arr, int(raw.get("periods_per_year", cfg.periods_per_year)))
        out["gross_sharpe"] = gs["ann_sharpe"]
        out["gross_cagr"] = gs["cagr"]

    # Direct scalar overrides (take precedence if explicitly present)
    def pick(*candidates: Any) -> Optional[float]:
        for c in candidates:
            v = _safe_float(c)
            if v is not None:
                return v
        return None

    out["net_sharpe"] = pick(raw.get("net_sharpe"), raw.get("sharpe"), base.get("net_sharpe"), out.get("net_sharpe"))
    out["gross_sharpe"] = pick(raw.get("gross_sharpe"), base.get("gross_sharpe"), out.get("gross_sharpe"))
    out["net_cagr"] = pick(raw.get("net_cagr"), raw.get("cagr"), diag.get("net_cagr"), base.get("cagr"), out.get("net_cagr"))
    out["gross_cagr"] = pick(raw.get("gross_cagr"), diag.get("gross_cagr"), out.get("gross_cagr"))
    out["max_drawdown"] = pick(
        raw.get("max_drawdown"), raw.get("net_maxdd"), diag.get("max_drawdown"), base.get("max_drawdown"), out.get("max_drawdown")
    )
    out["ann_vol"] = pick(raw.get("ann_vol"), diag.get("ann_vol"), out.get("ann_vol"))
    out["turnover"] = pick(
        raw.get("oneway_turnover_per_year"),
        raw.get("annual_one_way_turnover"),
        raw.get("turnover"),
        diag.get("one_way_turnover_per_year"),
    )

    n_obs = pick(raw.get("n_obs"), raw.get("days"), raw.get("n_days"), raw.get("sessions"), raw.get("periods"), out.get("n_obs"))
    out["n_obs"] = int(n_obs) if n_obs is not None else None
    n_reb = pick(raw.get("n_rebalances"), raw.get("n_trades"), raw.get("n_events"), diag.get("n_entries_primary"))
    out["n_rebalances"] = int(n_reb) if n_reb is not None else None

    out["periods_per_year"] = int(pick(raw.get("periods_per_year"), cfg.periods_per_year) or cfg.periods_per_year)
    out["skew"] = pick(raw.get("skew"), raw.get("skewness"), diag.get("skew"), out.get("skew"), 0.0)
    excess_k = pick(raw.get("excess_kurtosis"))
    if excess_k is not None:
        out["kurt"] = excess_k + 3.0
    else:
        out["kurt"] = pick(raw.get("kurt"), raw.get("kurtosis"), diag.get("kurt"), out.get("kurt"), 3.0)

    # Infer trial count (n_trials) from explicit field or family size
    n_trials = pick(raw.get("n_trials"), raw.get("trials"), raw.get("n_variants"), raw.get("family_size"))
    if n_trials is None:
        for fam_key in ("family_net_sharpe", "family_sharpes", "family", "variants"):
            fam = raw.get(fam_key)
            if isinstance(fam, (dict, list)) and len(fam) >= 1:
                n_trials = float(len(fam))
                break
    out["n_trials"] = int(n_trials) if n_trials is not None else None

    # PBO
    pbo_raw = raw.get("pbo")
    if isinstance(pbo_raw, dict):
        out["pbo"] = _safe_float(pbo_raw.get("pbo"))
    else:
        out["pbo"] = _safe_float(pbo_raw)
    if out["pbo"] is None and isinstance(gates.get("cscv_pbo"), dict):
        out["pbo"] = _safe_float(gates["cscv_pbo"].get("pbo"))

    # Cost curve
    cc = raw.get("cost_curve") or diag.get("cost_curve_sharpe_stock_fee")
    if isinstance(cc, dict):
        out["cost_curve"] = {k: _safe_float(v) for k, v in cc.items() if _safe_float(v) is not None}

    # Correlation / overlap signals
    corr_pairs: List[Tuple[str, float]] = []
    if isinstance(raw.get("legs"), dict):
        leg_names = list(raw["legs"].keys())
        for i in range(len(leg_names)):
            for j in range(i + 1, len(leg_names)):
                a, b = leg_names[i], leg_names[j]
                if isinstance(raw["legs"][a], list) and isinstance(raw["legs"][b], list):
                    c = pearson_corr(raw["legs"][a], raw["legs"][b])
                    if c is not None:
                        corr_pairs.append((f"{a} vs {b}", c))

    cm = raw.get("corr_matrix") or raw.get("leg_correlations") or raw.get("weekly_corr") or raw.get("correlation")
    if isinstance(cm, dict):
        seen_pair: Set[Tuple[str, str]] = set()
        for k1, v1 in cm.items():
            if isinstance(v1, dict):
                for k2, v2 in v1.items():
                    if k1 == k2:
                        continue
                    pair = tuple(sorted((str(k1), str(k2))))
                    cv = _safe_float(v2)
                    if pair not in seen_pair and cv is not None:
                        seen_pair.add(pair)
                        corr_pairs.append((f"{pair[0]} vs {pair[1]}", cv))
            else:
                cv = _safe_float(v1)
                if cv is not None:
                    corr_pairs.append((str(k1), cv))

    for k, label in (
        ("corr_with_spy", "strategy vs SPY"),
        ("incumbent_corr", "strategy vs incumbent"),
        ("max_corr", "strategy vs incumbent (max)"),
        ("signed_corr_multi8", "strategy vs multi8"),
    ):
        v = pick(raw.get(k), diag.get(k))
        if v is not None:
            corr_pairs.append((label, v))

    # Deduplication blocks from claude_lab schema
    max_jaccard = pick(raw.get("max_jaccard"))
    partial_t = pick(raw.get("partial_t"))
    for mode_k in ("daily", "weekly"):
        blk = comps.get(mode_k)
        if isinstance(blk, dict) and isinstance(blk.get("dedup"), dict):
            dd = blk["dedup"]
            c_val = _safe_float(dd.get("max_corr"))
            if c_val is not None:
                corr_pairs.append((f"incumbent dedup ({mode_k})", c_val))
            j_val = _safe_float(dd.get("max_jaccard"))
            if j_val is not None:
                max_jaccard = max(max_jaccard, j_val) if max_jaccard is not None else j_val
            pt_val = _safe_float(dd.get("partial_t"))
            if pt_val is not None:
                partial_t = min(partial_t, pt_val) if partial_t is not None else pt_val
    if isinstance(gates.get("dedup_vs_L0_PASS"), dict):
        dd = gates["dedup_vs_L0_PASS"]
        c_val = _safe_float(dd.get("max_corr"))
        if c_val is not None:
            corr_pairs.append(("vs L0_PASS incumbent", c_val))
        j_val = _safe_float(dd.get("max_jaccard"))
        if j_val is not None:
            max_jaccard = max(max_jaccard, j_val) if max_jaccard is not None else j_val
        pt_val = _safe_float(dd.get("partial_t"))
        if pt_val is not None:
            partial_t = min(partial_t, pt_val) if partial_t is not None else pt_val

    out["corr_pairs"] = corr_pairs
    out["max_jaccard"] = max_jaccard
    out["partial_t"] = partial_t
    out["sample_start"] = raw.get("sample_start") or raw.get("start")
    out["sample_end"] = raw.get("sample_end") or raw.get("end")
    out["gates"] = gates
    out["verdict"] = raw.get("verdict")
    return out


def diagnose_metrics_payload(
    payload: Dict[str, Any],
    target_label: str,
    cfg: Optional[DoctorConfig] = None,
    override_n_trials: Optional[int] = None,
) -> DiagnosticReport:
    """Run MET-001..MET-005 diagnostics on a normalized metrics payload."""
    cfg = cfg or DoctorConfig()
    findings: List[Finding] = []
    summary: Dict[str, Any] = {}

    gross_sr = _safe_float(payload.get("gross_sharpe"))
    net_sr = _safe_float(payload.get("net_sharpe"))
    n_obs = payload.get("n_obs")
    n_reb = payload.get("n_rebalances")
    ppy = int(payload.get("periods_per_year") or cfg.periods_per_year)
    skew = float(payload.get("skew") if payload.get("skew") is not None else 0.0)
    kurt = float(payload.get("kurt") if payload.get("kurt") is not None else 3.0)
    n_trials = override_n_trials if override_n_trials is not None else (payload.get("n_trials") or cfg.default_assumed_trials)
    n_trials_inferred = override_n_trials is None and payload.get("n_trials") is None

    summary.update(
        {
            "gross_sharpe": gross_sr,
            "net_sharpe": net_sr,
            "net_cagr": payload.get("net_cagr"),
            "max_drawdown": payload.get("max_drawdown"),
            "ann_vol": payload.get("ann_vol"),
            "n_obs": n_obs,
            "n_rebalances": n_reb,
            "periods_per_year": ppy,
            "n_trials": n_trials,
            "skew": round(skew, 4),
            "kurt": round(kurt, 4),
            "sample_start": payload.get("sample_start"),
            "sample_end": payload.get("sample_end"),
        }
    )

    # --- Holdout date check on metrics window if sample_end present ---
    sample_end = payload.get("sample_end")
    if isinstance(sample_end, str):
        m_dt = ISO_DATE_RE.search(sample_end)
        if m_dt:
            try:
                end_dt = _dt.date(int(m_dt.group(1)), int(m_dt.group(2)), int(m_dt.group(3)))
                if end_dt >= cfg.holdout_date:
                    findings.append(
                        Finding(
                            rule_id="PIT-007",
                            category="metrics",
                            severity="CRITICAL",
                            title=f"Metrics sample_end ({end_dt.isoformat()}) crosses sealed holdout cutoff ({cfg.holdout_cutoff})",
                            detail=f"Backtest metrics window ends on {end_dt.isoformat()}, which intrudes into the sealed {cfg.holdout_cutoff}+ holdout period.",
                            recommendation=f"Re-run discovery evaluation strictly on date < {cfg.holdout_cutoff} before any promotion decision.",
                            file=target_label,
                            evidence={"sample_end": end_dt.isoformat(), "holdout_cutoff": cfg.holdout_cutoff},
                        )
                    )
            except ValueError:
                pass

    # --- MET-001: Gross -> Net Friction Cliff ---
    if gross_sr is not None and net_sr is not None:
        drop = gross_sr - net_sr
        erosion = (drop / gross_sr) if gross_sr > 1e-9 else None
        summary["friction_sharpe_drop"] = round(drop, 4)
        summary["friction_erosion_ratio"] = round(erosion, 4) if erosion is not None else None

        if net_sr > gross_sr + 1e-6:
            findings.append(
                Finding(
                    rule_id="MET-001",
                    category="metrics",
                    severity="CRITICAL",
                    title="Impossible fee sign: Net Sharpe exceeds Gross Sharpe",
                    detail=f"net_sharpe ({net_sr:.4f}) > gross_sharpe ({gross_sr:.4f}). Transaction costs or borrow fees appear to have been added instead of subtracted.",
                    recommendation="Audit fee sign convention and add an explicit unit test asserting net_return <= gross_return on every bar.",
                    file=target_label,
                    evidence={"gross_sharpe": gross_sr, "net_sharpe": net_sr},
                )
            )
        elif gross_sr > 0.0 and net_sr <= 0.0:
            findings.append(
                Finding(
                    rule_id="MET-001",
                    category="metrics",
                    severity="CRITICAL",
                    title=f"Gross-to-Net friction cliff: complete alpha wipeout ({gross_sr:+.3f} -> {net_sr:+.3f})",
                    detail=f"Gross Sharpe {gross_sr:+.3f} flips to {net_sr:+.3f} after fees/borrow (drop = {drop:.3f}). Signal edge is completely consumed by turnover friction.",
                    recommendation="Reduce rebalance frequency / add a no-trade band, verify borrow & spread assumptions, or reject the strategy.",
                    file=target_label,
                    evidence={"gross_sharpe": gross_sr, "net_sharpe": net_sr, "drop": drop, "erosion_ratio": erosion},
                )
            )
        elif erosion is not None and erosion >= cfg.friction_critical_ratio:
            findings.append(
                Finding(
                    rule_id="MET-001",
                    category="metrics",
                    severity="CRITICAL",
                    title=f"Severe friction cliff: {erosion * 100:.1f}% of Gross Sharpe eroded",
                    detail=f"Gross Sharpe {gross_sr:.3f} drops to Net {net_sr:.3f} (loss {drop:.3f}, {erosion * 100:.1f}% >= {cfg.friction_critical_ratio * 100:.0f}% critical cutoff).",
                    recommendation="Strategy is fragile to realistic slippage/borrow shocks. Stress-test at 2x fees and add turnover throttling.",
                    file=target_label,
                    evidence={"gross_sharpe": gross_sr, "net_sharpe": net_sr, "erosion_ratio": erosion},
                )
            )
        elif (erosion is not None and erosion >= cfg.friction_high_ratio) or drop >= cfg.friction_high_abs_drop:
            findings.append(
                Finding(
                    rule_id="MET-001",
                    category="metrics",
                    severity="HIGH",
                    title=f"High friction erosion: Gross {gross_sr:.3f} -> Net {net_sr:.3f} (drop {drop:.3f})",
                    detail=f"Trading costs remove {drop:.3f} Sharpe units" + (f" ({erosion * 100:.1f}% of gross edge)." if erosion is not None else "."),
                    recommendation="Run a full cost-curve stress test (0/5/10/20/40 bp) and verify capacity/ADV impact before promotion.",
                    file=target_label,
                    evidence={"gross_sharpe": gross_sr, "net_sharpe": net_sr, "drop": drop, "erosion_ratio": erosion},
                )
            )
        elif erosion is not None and erosion >= cfg.friction_warn_ratio:
            findings.append(
                Finding(
                    rule_id="MET-001",
                    category="metrics",
                    severity="MEDIUM",
                    title=f"Moderate friction drag: {erosion * 100:.1f}% of Gross Sharpe lost to costs",
                    detail=f"Gross Sharpe {gross_sr:.3f} -> Net {net_sr:.3f} (drop {drop:.3f}).",
                    recommendation="Verify fee curve at 2x baseline bps and monitor live slippage vs simulated fees.",
                    file=target_label,
                    evidence={"gross_sharpe": gross_sr, "net_sharpe": net_sr, "erosion_ratio": erosion},
                )
            )

    # Check cost curve fragility if present
    cost_curve = payload.get("cost_curve")
    if isinstance(cost_curve, dict) and cost_curve:
        parsed_bp: List[Tuple[float, float]] = []
        for k, v in cost_curve.items():
            m = re.search(r"(\d+(?:\.\d+)?)", str(k))
            if m and v is not None:
                parsed_bp.append((float(m.group(1)), float(v)))
        parsed_bp.sort()
        if len(parsed_bp) >= 2:
            # Non-monotonic cost curve indicates bug
            for (bp1, sr1), (bp2, sr2) in zip(parsed_bp, parsed_bp[1:]):
                if sr2 > sr1 + 1e-6:
                    findings.append(
                        Finding(
                            rule_id="MET-001",
                            category="metrics",
                            severity="HIGH",
                            title=f"Non-monotone cost curve: Sharpe rose from {bp1:g}bp ({sr1:.3f}) to {bp2:g}bp ({sr2:.3f})",
                            detail="Higher transaction fees produced a higher net Sharpe, signaling an accounting or scaling bug.",
                            recommendation="Inspect fee deduction logic and verify identical position paths across fee levels.",
                            file=target_label,
                            evidence={"cost_curve": parsed_bp},
                        )
                    )
                    break

    # --- MET-002: Sample Length & Statistical Power (Lo 2002 / MinTRL) ---
    if n_obs is not None:
        years = n_obs / float(ppy)
        summary["sample_years"] = round(years, 2)
        if n_obs < cfg.min_obs_cscv:
            findings.append(
                Finding(
                    rule_id="MET-002",
                    category="metrics",
                    severity="CRITICAL",
                    title=f"Severely underpowered sample: {n_obs} obs (< {cfg.min_obs_cscv} CSCV minimum)",
                    detail=f"Only {n_obs} observations ({years:.2f} yrs). Insufficient for 8-slice CSCV (requires >= 160 distinct sessions; R121 clock audit boundary).",
                    recommendation="Extend historical coverage across multiple market regimes before running statistical gates.",
                    file=target_label,
                    evidence={"n_obs": n_obs, "years": round(years, 2)},
                )
            )
        elif n_obs < cfg.min_obs_critical:
            findings.append(
                Finding(
                    rule_id="MET-002",
                    category="metrics",
                    severity="CRITICAL",
                    title=f"Sub-1-year sample length: {n_obs} obs ({years:.2f} yrs < 1.0 yr)",
                    detail=f"Sample covers less than one full market year ({n_obs} < {cfg.min_obs_critical} periods). Sharpe estimates carry massive sampling error.",
                    recommendation="Require multi-year history spanning at least one risk-off drawdown regime.",
                    file=target_label,
                    evidence={"n_obs": n_obs, "years": round(years, 2)},
                )
            )
        elif n_obs < cfg.min_obs_high:
            findings.append(
                Finding(
                    rule_id="MET-002",
                    category="metrics",
                    severity="HIGH",
                    title=f"Short backtest horizon: {n_obs} obs ({years:.2f} yrs < {cfg.min_obs_high / ppy:.1f} yrs)",
                    detail=f"A {years:.2f}-year track record has wide Lo (2002) Sharpe confidence intervals and low regime diversity.",
                    recommendation="Expand sample to >= 5 years (or >= 10 years for low-frequency macro/equity premia) and verify subperiod stability.",
                    file=target_label,
                    evidence={"n_obs": n_obs, "years": round(years, 2)},
                )
            )
        elif n_obs < cfg.min_obs_recommended:
            findings.append(
                Finding(
                    rule_id="MET-002",
                    category="metrics",
                    severity="MEDIUM",
                    title=f"Moderate sample length: {n_obs} obs ({years:.2f} yrs < {cfg.min_obs_recommended / ppy:.1f} yrs recommended)",
                    detail=f"Sample is {years:.2f} years; moderate power for separating modest Sharpe (0.4–0.8) from zero.",
                    recommendation="Check subperiod splits and MinTRL before sizing capital.",
                    file=target_label,
                    evidence={"n_obs": n_obs, "years": round(years, 2)},
                )
            )

        if net_sr is not None and n_obs >= 2:
            dsr_1 = compute_dsr(net_sr, 1, n_obs, skew=skew, kurt=kurt, periods_per_year=ppy)
            se_ann = dsr_1["sharpe_se_annual"]
            t_stat = net_sr / se_ann if se_ann > 1e-12 else 0.0
            z_two = norm_ppf(1.0 - cfg.power_alpha / 2.0)
            est_power = norm_cdf(abs(t_stat) - z_two)
            min_trl = compute_min_trl(net_sr, skew=skew, kurt=kurt, alpha=cfg.power_alpha, periods_per_year=ppy)
            summary["sharpe_se_annual"] = round(se_ann, 4)
            summary["sharpe_t_stat"] = round(t_stat, 3)
            summary["statistical_power_approx"] = round(est_power, 4)
            summary["min_trl_obs"] = round(min_trl, 1) if min_trl is not None else None
            summary["min_trl_years"] = round(min_trl / ppy, 2) if min_trl is not None else None

            if net_sr > 0 and min_trl is not None and n_obs < min_trl:
                findings.append(
                    Finding(
                        rule_id="MET-002",
                        category="metrics",
                        severity="HIGH",
                        title=f"Insufficient track record for observed Sharpe: n={n_obs} < MinTRL={min_trl:.0f} obs",
                        detail=(
                            f"Net Sharpe {net_sr:.3f} has Lo/Mertens SE={se_ann:.3f} (t={t_stat:.2f}). "
                            f"At alpha={cfg.power_alpha:g}, distinguishing SR > 0 requires MinTRL >= {min_trl:.0f} obs ({min_trl / ppy:.2f} yrs), "
                            f"exceeding the available {n_obs} obs ({years:.2f} yrs)."
                        ),
                        recommendation="Do not promote on underpowered point estimates; gather longer history or stronger orthogonal signal.",
                        file=target_label,
                        evidence={"n_obs": n_obs, "min_trl_obs": round(min_trl, 1), "t_stat": round(t_stat, 3), "se_ann": round(se_ann, 4)},
                    )
                )

    if n_reb is not None and n_reb < cfg.min_independent_events:
        findings.append(
            Finding(
                rule_id="MET-002",
                category="metrics",
                severity="MEDIUM",
                title=f"Low independent event/rebalance count: {n_reb} < {cfg.min_independent_events}",
                detail=f"Only {n_reb} rebalances/events recorded; small-N outcomes can be dominated by 1–2 lucky episodes.",
                recommendation=f"Require >= {cfg.min_independent_events} clustered independent events (or mark strategy as probation).",
                file=target_label,
                evidence={"n_rebalances": n_reb, "min_independent_events": cfg.min_independent_events},
            )
        )

    # --- MET-003: DSR & Multiple-Testing Inflation ---
    if net_sr is not None and n_obs is not None and n_obs >= 2:
        dsr_res = compute_dsr(net_sr, n_trials, n_obs, skew=skew, kurt=kurt, periods_per_year=ppy)
        dsr_val = dsr_res["dsr"]
        sr0_ann = dsr_res["sr0_expected_max_annual"]

        # Trial-breadth sensitivity curve
        sensitivity_ns = sorted({1, 5, 10, 25, 50, 100, n_trials})
        dsr_curve = {}
        for k in sensitivity_ns:
            r = compute_dsr(net_sr, k, n_obs, skew=skew, kurt=kurt, periods_per_year=ppy)
            dsr_curve[f"N={k}"] = {
                "dsr": round(r["dsr"], 4),
                "sr0_ann": round(r["sr0_expected_max_annual"], 4),
            }
        summary["dsr"] = round(dsr_val, 4)
        summary["dsr_z"] = round(dsr_res["z_score"], 4)
        summary["sr0_expected_max_annual"] = round(sr0_ann, 4)
        summary["dsr_trial_sensitivity"] = dsr_curve

        if dsr_val < cfg.dsr_critical_threshold:
            findings.append(
                Finding(
                    rule_id="MET-003",
                    category="metrics",
                    severity="CRITICAL" if n_trials >= 2 or net_sr <= 0 else "HIGH",
                    title=f"Deflated Sharpe Ratio collapse: DSR={dsr_val:.3f} (< {cfg.dsr_critical_threshold:.2f}) at N={n_trials} trials",
                    detail=(
                        f"Observed Net Sharpe {net_sr:+.3f} vs expected max zero-skill hurdle SR0={sr0_ann:.3f} "
                        f"(N={n_trials}, T={n_obs}, skew={skew:.2f}, kurt={kurt:.2f}) yields DSR={dsr_val:.3f} (z={dsr_res['z_score']:+.2f}). "
                        f"Performance is statistically indistinguishable from data-mining noise."
                    ),
                    recommendation="Reject candidate or log every explored variant in a tamper-evident trial ledger before re-testing.",
                    file=target_label,
                    evidence={"dsr": round(dsr_val, 4), "n_trials": n_trials, "sr0_ann": round(sr0_ann, 4), "net_sharpe": net_sr},
                )
            )
        elif dsr_val < cfg.dsr_pass_threshold:
            findings.append(
                Finding(
                    rule_id="MET-003",
                    category="metrics",
                    severity="HIGH",
                    title=f"Deflated Sharpe Ratio below gate: DSR={dsr_val:.3f} < {cfg.dsr_pass_threshold:.2f} (N={n_trials})",
                    detail=(
                        f"Net Sharpe {net_sr:.3f} clears SR0={sr0_ann:.3f} weakly (DSR={dsr_val:.3f}, z={dsr_res['z_score']:.2f}), "
                        f"failing the Bailey & Lopez de Prado {cfg.dsr_pass_threshold:.2f} multiple-testing gate."
                    ),
                    recommendation="Require stronger net edge, longer history, or lower search degrees of freedom; do not relax DSR gate.",
                    file=target_label,
                    evidence={"dsr": round(dsr_val, 4), "n_trials": n_trials, "sr0_ann": round(sr0_ann, 4)},
                )
            )
        elif n_trials_inferred:
            # Passed at N=1, check fragility at N=25
            dsr_25 = dsr_curve["N=25"]["dsr"]
            if dsr_25 < cfg.dsr_pass_threshold:
                findings.append(
                    Finding(
                        rule_id="MET-003",
                        category="metrics",
                        severity="MEDIUM",
                        title=f"Undisclosed trial count: DSR passes at N=1 ({dsr_val:.3f}) but fails at N=25 ({dsr_25:.3f})",
                        detail="Input omitted ``n_trials``; assuming N=1 hides selection bias. If even 25 variants were tried, DSR drops below 0.95.",
                        recommendation="Record exact cumulative trial count (n_trials / family size) in an append-only trial ledger and pass ``--n-trials``.",
                        file=target_label,
                        evidence={"dsr_n1": round(dsr_val, 4), "dsr_n25": dsr_25},
                    )
                )

    pbo_val = _safe_float(payload.get("pbo"))
    if pbo_val is not None:
        summary["pbo"] = round(pbo_val, 4)
        if pbo_val > cfg.max_pbo:
            findings.append(
                Finding(
                    rule_id="MET-003",
                    category="metrics",
                    severity="CRITICAL",
                    title=f"CSCV Overfitting alert: PBO={pbo_val:.3f} > {cfg.max_pbo:.2f}",
                    detail=f"Probability of Backtest Overfitting ({pbo_val:.1%}) exceeds the {cfg.max_pbo:.0%} coin-flip threshold — IS winners underperform OOS.",
                    recommendation="Freeze parameter space, reduce variant family complexity, and reject overfit selection.",
                    file=target_label,
                    evidence={"pbo": pbo_val, "max_pbo": cfg.max_pbo},
                )
            )

    # --- MET-004: Single-Leg / Incumbent High-Correlation & Overlap ---
    corr_pairs: List[Tuple[str, float]] = payload.get("corr_pairs") or []
    if corr_pairs:
        corr_pairs_sorted = sorted(corr_pairs, key=lambda kv: abs(kv[1]), reverse=True)
        summary["top_correlations"] = [{"pair": k, "corr": round(v, 4)} for k, v in corr_pairs_sorted[:10]]
        for pair_label, c_val in corr_pairs_sorted:
            ac = abs(c_val)
            if ac >= cfg.corr_critical:
                findings.append(
                    Finding(
                        rule_id="MET-004",
                        category="metrics",
                        severity="CRITICAL",
                        title=f"Extreme sleeve/benchmark overlap: {pair_label} (r={c_val:+.3f})",
                        detail=f"|corr|={ac:.3f} >= {cfg.corr_critical:.2f}. Candidate is effectively a disguised duplicate of an existing sleeve or market beta.",
                        recommendation="Run partial-regression alpha t-test (require partial t > 1.96, charter > 3.0) or hedge out the common beta factor.",
                        file=target_label,
                        evidence={"pair": pair_label, "corr": round(c_val, 4)},
                    )
                )
            elif ac >= cfg.corr_high:
                findings.append(
                    Finding(
                        rule_id="MET-004",
                        category="metrics",
                        severity="HIGH",
                        title=f"High correlation overlap: {pair_label} (r={c_val:+.3f})",
                        detail=f"|corr|={ac:.3f} >= {cfg.corr_high:.2f}. Diversification benefit is heavily diluted.",
                        recommendation="Verify residual alpha t-stat after regressing on incumbents and inspect holdings Jaccard overlap.",
                        file=target_label,
                        evidence={"pair": pair_label, "corr": round(c_val, 4)},
                    )
                )
            elif ac >= cfg.corr_warn:
                findings.append(
                    Finding(
                        rule_id="MET-004",
                        category="metrics",
                        severity="MEDIUM",
                        title=f"Moderate correlation overlap: {pair_label} (r={c_val:+.3f})",
                        detail=f"|corr|={ac:.3f} >= {cfg.corr_warn:.2f}. Confirm incremental Sharpe improvement via Ledoit-Wolf / bootstrap Track A gate.",
                        recommendation="Check orthogonal alpha t-stat and portfolio-level drawdown contribution.",
                        file=target_label,
                        evidence={"pair": pair_label, "corr": round(c_val, 4)},
                    )
                )

    max_j = _safe_float(payload.get("max_jaccard"))
    pt = _safe_float(payload.get("partial_t"))
    if max_j is not None:
        summary["max_jaccard"] = round(max_j, 4)
        if max_j >= cfg.max_jaccard:
            findings.append(
                Finding(
                    rule_id="MET-004",
                    category="metrics",
                    severity="HIGH",
                    title=f"Holdings overlap exceeds dedup gate: Jaccard={max_j:.3f} >= {cfg.max_jaccard:.2f}",
                    detail=f"Position Jaccard similarity ({max_j:.3f}) breaches the {cfg.max_jaccard:.2f} independence limit.",
                    recommendation="Reject as duplicate of active sleeve unless replacing the incumbent outright (Track B).",
                    file=target_label,
                    evidence={"max_jaccard": max_j, "limit": cfg.max_jaccard},
                )
            )
    if pt is not None:
        summary["partial_t"] = round(pt, 4)
        if pt < cfg.min_partial_t:
            findings.append(
                Finding(
                    rule_id="MET-004",
                    category="metrics",
                    severity="HIGH",
                    title=f"No orthogonal alpha over incumbents: partial t={pt:.2f} < {cfg.min_partial_t:.2f}",
                    detail=f"Spanning/dedup partial regression t-stat ({pt:.2f}) fails the {cfg.min_partial_t:.2f} significance gate (note: Jaccard=0 does not imply orthogonal returns).",
                    recommendation="Do not add as a new sleeve; alpha is spanned by existing incumbents.",
                    file=target_label,
                    evidence={"partial_t": pt, "min_partial_t": cfg.min_partial_t},
                )
            )

    # --- MET-005: Tail Risk & Gate Sanity ---
    mdd = _safe_float(payload.get("max_drawdown"))
    if mdd is not None:
        mdd_neg = -abs(mdd) if mdd > 0 else mdd
        summary["max_drawdown"] = round(mdd_neg, 4)
        if mdd_neg <= cfg.mdd_critical:
            findings.append(
                Finding(
                    rule_id="MET-005",
                    category="metrics",
                    severity="CRITICAL",
                    title=f"Catastrophic net-worth collapse: MaxDD={mdd_neg * 100:.1f}%",
                    detail=f"Maximum drawdown of {mdd_neg * 100:.1f}% indicates near-total capital wipeout; arithmetic Sharpe ratios become meaningless near NAV=0.",
                    recommendation="Inspect leverage, short-squeeze tails, or delisting-writeoff asymmetry immediately.",
                    file=target_label,
                    evidence={"max_drawdown": mdd_neg},
                )
            )
        elif mdd_neg <= cfg.mdd_warn:
            findings.append(
                Finding(
                    rule_id="MET-005",
                    category="metrics",
                    severity="MEDIUM",
                    title=f"Severe drawdown exposure: MaxDD={mdd_neg * 100:.1f}%",
                    detail=f"Drawdown exceeds {cfg.mdd_warn * 100:.0f}% threshold; unhedged tail risk or high beta loading likely.",
                    recommendation="Inspect crisis-period beta and consider a macro volatility-target overlay.",
                    file=target_label,
                    evidence={"max_drawdown": mdd_neg},
                )
            )

    gates = payload.get("gates") or {}
    if isinstance(gates, dict):
        perturb_gate = gates.get("perturb")
        if perturb_gate is False or (isinstance(perturb_gate, dict) and perturb_gate.get("passed") is False):
            findings.append(
                Finding(
                    rule_id="MET-005",
                    category="metrics",
                    severity="CRITICAL",
                    title="Future-perturbation zero-lookahead gate FAILED",
                    detail="Recorded backtest gates show ``perturb=False``, confirming decision weights depend on future bars.",
                    recommendation="Halt promotion immediately and run ``scan-code`` + future-row perturbation diagnostics.",
                    file=target_label,
                    evidence={"perturb": perturb_gate},
                )
            )

    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.rule_id))
    score, grade, label = compute_grade(findings, cfg)
    return DiagnosticReport(
        mode="scan-metrics",
        targets=[target_label],
        generated_utc=_dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        config_version=cfg.config_version,
        score=score,
        grade=grade,
        grade_label=label,
        findings=findings,
        metrics_summary=summary,
        files_scanned=1,
    )


def scan_metrics(
    path: Path,
    cfg: Optional[DoctorConfig] = None,
    override_n_trials: Optional[int] = None,
) -> DiagnosticReport:
    cfg = cfg or DoctorConfig()
    if not path.exists():
        raise FileNotFoundError(f"Metrics file not found: {path}")
    suf = path.suffix.lower()
    if suf == ".csv":
        raw = _parse_csv_returns(path, cfg)
        payload = _extract_metrics_payload(raw, cfg)
    elif suf == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON metrics input must be a JSON object.")
        payload = _extract_metrics_payload(data, cfg)
    else:
        raise ValueError(f"Unsupported metrics file extension '{suf}' (expected .json or .csv).")
    return diagnose_metrics_payload(payload, str(path), cfg=cfg, override_n_trials=override_n_trials)


def full_check(
    code_paths: Sequence[Path],
    metrics_path: Path,
    cfg: Optional[DoctorConfig] = None,
    override_n_trials: Optional[int] = None,
) -> DiagnosticReport:
    cfg = cfg or DoctorConfig()
    r_code = scan_code(code_paths, cfg=cfg)
    r_met = scan_metrics(metrics_path, cfg=cfg, override_n_trials=override_n_trials)
    combined = sorted(
        r_code.findings + r_met.findings,
        key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.category, f.rule_id, f.line or 0),
    )
    score, grade, label = compute_grade(combined, cfg)
    return DiagnosticReport(
        mode="full-check",
        targets=r_code.targets + r_met.targets,
        generated_utc=_dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        config_version=cfg.config_version,
        score=score,
        grade=grade,
        grade_label=label,
        findings=combined,
        metrics_summary=r_met.metrics_summary,
        files_scanned=r_code.files_scanned + r_met.files_scanned,
    )


# ---------------------------------------------------------------------------
# Report Renderers (Markdown, Standalone HTML, JSON, Plain Text)
# ---------------------------------------------------------------------------
def render_markdown(report: DiagnosticReport) -> str:
    counts = report.counts_by_severity()
    lines = [
        f"# Backtest PIT Doctor — Clinic Report (`{report.grade}` · {report.score}/100)",
        "",
        f"> **Verdict:** **{report.grade} — {report.grade_label}**  ",
        f"> **Mode:** `{report.mode}` | **Files Scanned:** `{report.files_scanned}` | **Config:** `{report.config_version}` | **UTC:** `{report.generated_utc}`",
        "",
        "## 1. Severity Summary",
        "",
        "| 🔴 CRITICAL | 🟠 HIGH | 🟡 MEDIUM | 🔵 LOW | ⚪ INFO | Score | Grade |",
        "|---:|---:|---:|---:|---:|---:|:---:|",
        f"| {counts['CRITICAL']} | {counts['HIGH']} | {counts['MEDIUM']} | {counts['LOW']} | {counts['INFO']} | **{report.score}/100** | **{report.grade}** |",
        "",
    ]

    if report.metrics_summary:
        ms = report.metrics_summary
        lines.extend(["## 2. Quantitative Metrics & Statistical Power", ""])
        lines.extend(["| Metric | Value | Metric | Value |", "|---|---:|---|---:|"])
        def fmt(v: Any, pct: bool = False) -> str:
            if v is None:
                return "—"
            if isinstance(v, float):
                return f"{v * 100:.2f}%" if pct else f"{v:.4f}"
            return str(v)

        lines.append(f"| Gross Sharpe | `{fmt(ms.get('gross_sharpe'))}` | Net Sharpe | `{fmt(ms.get('net_sharpe'))}` |")
        lines.append(f"| Friction Drop | `{fmt(ms.get('friction_sharpe_drop'))}` | Erosion Ratio | `{fmt(ms.get('friction_erosion_ratio'), pct=True)}` |")
        lines.append(f"| Sample Obs (`T`) | `{fmt(ms.get('n_obs'))}` ({fmt(ms.get('sample_years'))} yrs) | Rebalances / Events | `{fmt(ms.get('n_rebalances'))}` |")
        lines.append(f"| Lo/Mertens SE | `{fmt(ms.get('sharpe_se_annual'))}` | MinTRL (`alpha=5%`) | `{fmt(ms.get('min_trl_obs'))}` obs ({fmt(ms.get('min_trl_years'))} yrs) |")
        lines.append(f"| Trials (`N`) | `{fmt(ms.get('n_trials'))}` | Expected Max `SR0` | `{fmt(ms.get('sr0_expected_max_annual'))}` |")
        lines.append(f"| **Deflated Sharpe (DSR)** | **`{fmt(ms.get('dsr'))}`** | PBO / MaxDD | `{fmt(ms.get('pbo'))}` / `{fmt(ms.get('max_drawdown'), pct=True)}` |")
        lines.append("")

        dsr_curve = ms.get("dsr_trial_sensitivity")
        if isinstance(dsr_curve, dict) and dsr_curve:
            lines.extend([
                "### DSR Multiple-Testing Sensitivity",
                "",
                "| Assumed Trials | Expected Max Zero-Skill `SR0` | Deflated Sharpe (`DSR`) | Gate (`>= 0.95`) |",
                "|---|---:|---:|:---:|",
            ])
            for k, v in dsr_curve.items():
                gate_icon = "✅ PASS" if v["dsr"] >= 0.95 else "❌ FAIL"
                lines.append(f"| `{k}` | `{v['sr0_ann']:.4f}` | `{v['dsr']:.4f}` | {gate_icon} |")
            lines.append("")

        top_corr = ms.get("top_correlations")
        if isinstance(top_corr, list) and top_corr:
            lines.extend([
                "### Pairwise / Incumbent Correlation Overlap",
                "",
                "| Pair | Pearson `r` |",
                "|---|---:|",
            ])
            for item in top_corr:
                lines.append(f"| {item['pair']} | `{item['corr']:+.4f}` |")
            lines.append("")

    sec_num = 3 if report.metrics_summary else 2
    lines.extend([f"## {sec_num}. Detailed Findings ({len(report.findings)})", ""])
    if not report.findings:
        lines.append("✅ **No PIT or statistical pitfalls detected.** All active checks passed cleanly.")
        lines.append("")
    else:
        for idx, f in enumerate(report.findings, 1):
            loc = ""
            if f.file:
                fname = Path(f.file).name
                loc = f" (`{fname}:{f.line}`)" if f.line else f" (`{fname}`)"
            lines.append(f"### {idx}. [{f.rule_id}] {SEVERITY_BADGE_MD[f.severity]} — {f.title}{loc}")
            lines.append("")
            if f.snippet:
                lines.append("```python")
                lines.append(f.snippet)
                lines.append("```")
            lines.append(f"- **Diagnosis:** {f.detail}")
            lines.append(f"- **Remediation:** {f.recommendation}")
            lines.append("")

    return "\n".join(lines)


def render_html(report: DiagnosticReport) -> str:
    """Render a self-contained, zero-CDN institutional HTML clinic report."""
    counts = report.counts_by_severity()
    grade_colors = {
        "A": ("#10b981", "#064e3b"),
        "B": ("#34d399", "#065f46"),
        "C": ("#f59e0b", "#78350f"),
        "D": ("#f97316", "#7c2d12"),
        "F": ("#ef4444", "#7f1d1d"),
    }
    fg, bg = grade_colors.get(report.grade, ("#94a3b8", "#1e293b"))
    sev_colors = {
        "CRITICAL": "#ef4444",
        "HIGH": "#f97316",
        "MEDIUM": "#eab308",
        "LOW": "#38bdf8",
        "INFO": "#94a3b8",
    }

    def esc(x: Any) -> str:
        return _html.escape(str(x))

    # Build metrics cards & SVG DSR sensitivity bar chart if present
    metrics_html = ""
    if report.metrics_summary:
        ms = report.metrics_summary
        def fval(k: str, pct: bool = False) -> str:
            v = ms.get(k)
            if v is None:
                return "—"
            if isinstance(v, float):
                return f"{v * 100:.2f}%" if pct else f"{v:.3f}"
            return str(v)

        cards = [
            ("Gross → Net Sharpe", f"{fval('gross_sharpe')} → {fval('net_sharpe')}"),
            ("Deflated Sharpe (DSR)", fval("dsr")),
            ("Sample Length", f"{fval('n_obs')} obs ({fval('sample_years')}y)"),
            ("MinTRL (95%)", f"{fval('min_trl_obs')} obs"),
            ("Max Drawdown", fval("max_drawdown", pct=True)),
            ("Trials / PBO", f"N={fval('n_trials')} / {fval('pbo')}"),
        ]
        card_divs = "".join(
            f'<div class="kpi"><div class="kpi-label">{esc(lbl)}</div><div class="kpi-val">{esc(val)}</div></div>'
            for lbl, val in cards
        )

        svg_block = ""
        dsr_curve = ms.get("dsr_trial_sensitivity")
        if isinstance(dsr_curve, dict) and dsr_curve:
            items = list(dsr_curve.items())
            bar_w = 56
            gap = 22
            chart_w = max(420, len(items) * (bar_w + gap) + 60)
            chart_h = 170
            bars = []
            for idx, (lbl, info) in enumerate(items):
                x = 40 + idx * (bar_w + gap)
                h = max(2, int(info["dsr"] * 115))
                y = 135 - h
                col = "#10b981" if info["dsr"] >= 0.95 else ("#f59e0b" if info["dsr"] >= 0.5 else "#ef4444")
                bars.append(
                    f'<rect x="{x}" y="{y}" width="{bar_w}" height="{h}" rx="4" fill="{col}"/>'
                    f'<text x="{x + bar_w // 2}" y="{y - 6}" text-anchor="middle" fill="#e2e8f0" font-size="11">{info["dsr"]:.2f}</text>'
                    f'<text x="{x + bar_w // 2}" y="155" text-anchor="middle" fill="#94a3b8" font-size="11">{esc(lbl)}</text>'
                )
            gate_y = 135 - int(0.95 * 115)
            svg_block = (
                f'<h3>DSR Trial-Breadth Inflation Curve</h3>'
                f'<svg width="100%" viewBox="0 0 {chart_w} {chart_h}" class="svg-chart">'
                f'<line x1="30" y1="{gate_y}" x2="{chart_w - 15}" y2="{gate_y}" stroke="#10b981" stroke-dasharray="4 4" stroke-width="1.2"/>'
                f'<text x="{chart_w - 18}" y="{gate_y - 4}" text-anchor="end" fill="#10b981" font-size="10">DSR 0.95 Gate</text>'
                f'<line x1="30" y1="135" x2="{chart_w - 15}" y2="135" stroke="#334155" stroke-width="1"/>'
                + "".join(bars)
                + "</svg>"
            )

        corr_block = ""
        top_corr = ms.get("top_correlations")
        if isinstance(top_corr, list) and top_corr:
            rows = "".join(
                f"<tr><td>{esc(it['pair'])}</td><td class='num'>{it['corr']:+.4f}</td></tr>"
                for it in top_corr
            )
            corr_block = f"<h3>Pairwise / Incumbent Correlations</h3><table><thead><tr><th>Pair</th><th>Pearson r</th></tr></thead><tbody>{rows}</tbody></table>"

        metrics_html = f'<section class="card"><h2>Quantitative Metrics Summary</h2><div class="kpi-grid">{card_divs}</div>{svg_block}{corr_block}</section>'

    # Findings HTML
    if not report.findings:
        findings_html = '<div class="clean">✅ No PIT or statistical pitfalls detected. All active checks passed cleanly.</div>'
    else:
        blocks = []
        for idx, f in enumerate(report.findings, 1):
            sc = sev_colors.get(f.severity, "#94a3b8")
            loc = ""
            if f.file:
                fname = Path(f.file).name
                loc = f"{fname}:{f.line}" if f.line else fname
            snip_html = f'<pre class="code">{esc(f.snippet)}</pre>' if f.snippet else ""
            blocks.append(
                f'<div class="finding" style="border-left: 4px solid {sc};">'
                f'<div class="f-head"><span class="badge" style="background:{sc};">{esc(f.severity)}</span>'
                f'<span class="rule">{esc(f.rule_id)}</span>'
                f'<span class="f-title">{idx}. {esc(f.title)}</span>'
                f'<span class="loc">{esc(loc)}</span></div>'
                f"{snip_html}"
                f'<p class="f-detail"><strong>Diagnosis:</strong> {esc(f.detail)}</p>'
                f'<p class="f-rec"><strong>Remediation:</strong> {esc(f.recommendation)}</p>'
                f"</div>"
            )
        findings_html = "\n".join(blocks)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Backtest PIT Doctor — Grade {esc(report.grade)} ({report.score}/100)</title>
<style>
  :root {{ --bg:#0b1120; --panel:#111827; --border:#1f2937; --text:#e5e7eb; --muted:#9ca3af; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:28px 18px; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.55; }}
  .wrap {{ max-width:980px; margin:0 auto; }}
  .hero {{ display:flex; justify-content:space-between; align-items:center; gap:20px; background:var(--panel); border:1px solid var(--border); border-radius:14px; padding:22px 26px; margin-bottom:18px; }}
  .hero h1 {{ margin:0 0 6px; font-size:22px; }}
  .meta {{ font-size:12.5px; color:var(--muted); }}
  .grade-box {{ min-width:118px; text-align:center; padding:12px 16px; border-radius:12px; background:{bg}; border:2px solid {fg}; }}
  .grade-letter {{ font-size:42px; font-weight:800; color:{fg}; line-height:1; }}
  .grade-score {{ font-size:13px; color:#f8fafc; margin-top:4px; font-weight:600; }}
  .bar-bg {{ height:8px; background:#1f2937; border-radius:99px; overflow:hidden; margin:10px 0 6px; }}
  .bar-fill {{ height:100%; width:{report.score}%; background:{fg}; }}
  .sev-row {{ display:grid; grid-template-columns:repeat(5,1fr); gap:10px; margin-bottom:18px; }}
  .sev-pill {{ background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:10px 12px; text-align:center; }}
  .sev-pill .n {{ font-size:22px; font-weight:700; }}
  .sev-pill .l {{ font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:0.06em; }}
  .card {{ background:var(--panel); border:1px solid var(--border); border-radius:14px; padding:20px 24px; margin-bottom:18px; }}
  .card h2 {{ margin:0 0 14px; font-size:17px; border-bottom:1px solid var(--border); padding-bottom:8px; }}
  .card h3 {{ margin:18px 0 8px; font-size:14px; color:#cbd5e1; }}
  .kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(145px,1fr)); gap:10px; }}
  .kpi {{ background:#0f172a; border:1px solid var(--border); border-radius:10px; padding:10px 12px; }}
  .kpi-label {{ font-size:11px; color:var(--muted); }}
  .kpi-val {{ font-size:16px; font-weight:700; margin-top:4px; color:#f8fafc; }}
  .svg-chart {{ background:#0f172a; border:1px solid var(--border); border-radius:10px; padding:8px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th,td {{ padding:8px 10px; border-bottom:1px solid var(--border); text-align:left; }}
  td.num {{ text-align:right; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }}
  .finding {{ background:#0f172a; border:1px solid var(--border); border-radius:10px; padding:14px 16px; margin-bottom:12px; }}
  .f-head {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin-bottom:8px; }}
  .badge {{ color:#0b1120; font-size:11px; font-weight:800; padding:2px 8px; border-radius:99px; }}
  .rule {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; color:#93c5fd; background:#1e293b; padding:2px 7px; border-radius:6px; }}
  .f-title {{ font-weight:600; font-size:14.5px; color:#f8fafc; }}
  .loc {{ margin-left:auto; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; color:#94a3b8; }}
  .code {{ background:#020617; border:1px solid #1e293b; border-radius:8px; padding:10px 12px; overflow-x:auto; font-size:12.5px; color:#fca5a5; margin:8px 0; }}
  .f-detail,.f-rec {{ margin:5px 0; font-size:13.5px; color:#cbd5e1; }}
  .clean {{ padding:16px; background:#052e16; border:1px solid #10b981; border-radius:10px; color:#a7f3d0; font-weight:600; }}
  footer {{ text-align:center; font-size:12px; color:var(--muted); margin-top:16px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div style="flex:1;">
      <h1>Backtest PIT Doctor · Clinic Report</h1>
      <div class="meta"><strong>{esc(report.grade_label)}</strong></div>
      <div class="bar-bg"><div class="bar-fill"></div></div>
      <div class="meta">Mode: <code>{esc(report.mode)}</code> · Files: {report.files_scanned} · Config: <code>{esc(report.config_version)}</code> · {esc(report.generated_utc)}</div>
    </div>
    <div class="grade-box">
      <div class="grade-letter">{esc(report.grade)}</div>
      <div class="grade-score">{report.score} / 100</div>
    </div>
  </div>
  <div class="sev-row">
    <div class="sev-pill"><div class="n" style="color:#ef4444">{counts['CRITICAL']}</div><div class="l">Critical</div></div>
    <div class="sev-pill"><div class="n" style="color:#f97316">{counts['HIGH']}</div><div class="l">High</div></div>
    <div class="sev-pill"><div class="n" style="color:#eab308">{counts['MEDIUM']}</div><div class="l">Medium</div></div>
    <div class="sev-pill"><div class="n" style="color:#38bdf8">{counts['LOW']}</div><div class="l">Low</div></div>
    <div class="sev-pill"><div class="n" style="color:#94a3b8">{counts['INFO']}</div><div class="l">Info</div></div>
  </div>
  {metrics_html}
  <section class="card">
    <h2>Detailed Findings ({len(report.findings)})</h2>
    {findings_html}
  </section>
  <footer>Generated by backtest_pit_doctor.py v{__version__} · Zero-Dependency Python 3 Stdlib PIT Auditor</footer>
</div>
</body>
</html>
"""


def render_text(report: DiagnosticReport) -> str:
    counts = report.counts_by_severity()
    out = [
        f"=== Backtest PIT Doctor ({report.mode}) ===",
        f"Grade: {report.grade} ({report.score}/100) — {report.grade_label}",
        f"Severity: CRITICAL={counts['CRITICAL']} HIGH={counts['HIGH']} MEDIUM={counts['MEDIUM']} LOW={counts['LOW']} INFO={counts['INFO']}",
    ]
    if report.metrics_summary:
        ms = report.metrics_summary
        out.append(
            f"Metrics: gross_sr={ms.get('gross_sharpe')} net_sr={ms.get('net_sharpe')} "
            f"T={ms.get('n_obs')} N={ms.get('n_trials')} DSR={ms.get('dsr')} MinTRL={ms.get('min_trl_obs')}"
        )
    out.append("-" * 68)
    if not report.findings:
        out.append("PASS: No PIT or statistical pitfalls detected.")
    for f in report.findings:
        loc = f" [{Path(f.file).name}:{f.line}]" if f.file and f.line else (f" [{Path(f.file).name}]" if f.file else "")
        out.append(f"[{f.severity:8s}] {f.rule_id}{loc}: {f.title}")
        if f.snippet:
            out.append(f"    code: {f.snippet}")
        out.append(f"    why : {f.detail}")
        out.append(f"    fix : {f.recommendation}")
    return "\n".join(out)


def render_report(report: DiagnosticReport, fmt: str) -> str:
    if fmt == "markdown":
        return render_markdown(report)
    if fmt == "html":
        return render_html(report)
    if fmt == "json":
        return json.dumps(report.to_dict(), indent=2, ensure_ascii=False)
    if fmt == "text":
        return render_text(report)
    raise ValueError(f"Unsupported format: {fmt}")


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="backtest_pit_doctor.py",
        description="Institutional Zero-Dependency Backtest PIT & Statistical Audit CLI.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--config", type=Path, default=None, help="Optional JSON DoctorConfig override file.")
        p.add_argument("--holdout-cutoff", type=str, default=None, help="Override sealed holdout date (YYYY-MM-DD).")
        p.add_argument(
            "--format",
            choices=("markdown", "html", "json", "text"),
            default="markdown",
            help="Report output format (default: markdown).",
        )
        p.add_argument("--out", type=Path, default=None, help="Write report to file instead of stdout.")
        p.add_argument(
            "--fail-under",
            choices=("A", "B", "C", "D"),
            default=None,
            help="CI gate: exit with code 2 if grade is strictly worse than this threshold.",
        )

    p_code = sub.add_parser("scan-code", help="Static AST PIT audit of Python backtest file(s) or directory.")
    p_code.add_argument("paths", nargs="+", type=Path, help="Python file(s) or directory to scan.")
    add_common(p_code)

    p_met = sub.add_parser("scan-metrics", help="Statistical audit of backtest results JSON or returns CSV.")
    p_met.add_argument("metrics_file", type=Path, help="Path to results.json or returns.csv.")
    p_met.add_argument("--n-trials", type=int, default=None, help="Override cumulative trial count for DSR.")
    p_met.add_argument("--periods-per-year", type=int, default=None, help="Annualization periods (default 252).")
    add_common(p_met)

    p_full = sub.add_parser("full-check", help="Combined AST code + metrics clinic report.")
    p_full.add_argument("--code", nargs="+", required=True, type=Path, help="Python file(s) or directory.")
    p_full.add_argument("--metrics", required=True, type=Path, help="Path to results.json or returns.csv.")
    p_full.add_argument("--n-trials", type=int, default=None, help="Override cumulative trial count for DSR.")
    p_full.add_argument("--periods-per-year", type=int, default=None, help="Annualization periods (default 252).")
    add_common(p_full)

    sub.add_parser("dump-config", help="Print default DoctorConfig JSON for customization.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "dump-config":
        print(json.dumps(DoctorConfig().to_dict(), indent=2))
        return 0

    cfg = DoctorConfig.from_json(args.config) if args.config else DoctorConfig()
    if args.holdout_cutoff:
        cfg.holdout_cutoff = args.holdout_cutoff
    if getattr(args, "periods_per_year", None):
        cfg.periods_per_year = int(args.periods_per_year)

    if args.command == "scan-code":
        report = scan_code(args.paths, cfg=cfg)
    elif args.command == "scan-metrics":
        report = scan_metrics(args.metrics_file, cfg=cfg, override_n_trials=args.n_trials)
    elif args.command == "full-check":
        report = full_check(args.code, args.metrics, cfg=cfg, override_n_trials=args.n_trials)
    else:
        parser.error(f"Unknown command: {args.command}")

    rendered = render_report(report, args.format)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        print(rendered)

    if args.fail_under:
        rank = {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}
        if rank[report.grade] < rank[args.fail_under]:
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
