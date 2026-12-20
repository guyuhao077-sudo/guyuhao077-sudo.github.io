# Backtest PIT Doctor — GitHub Action Integration Guide

> **Zero-dependency Python 3 stdlib static AST & Deflated Sharpe Ratio (DSR) CI gate.**
> 零外部依赖（仅用 Python 标准库）的量化策略 AST 前视泄露审计与 DSR 多重检验 CI 门禁。

---

## Quickstart / 30 秒接入

Copy [`pit-doctor-ci.yml`](./pit-doctor-ci.yml) to `.github/workflows/pit-doctor.yml` in your quantitative research repository:

```yaml
- name: Run Backtest PIT Doctor Audit
  uses: ./15-pit-doctor-oss/github-action
  with:
    target-paths: "strategies/ research/"
    metrics-path: "artifacts/backtest_metrics.json"
    n-trials: "25"
    fail-on-severity: "CRITICAL"
    holdout-cutoff: "2023-01-01"
    comment-pr: "true"
```

> **Air-gapped / Self-Hosted Runners**：无需 `pip install`，不访问任何外部包源或 CDN，Python 3.9+ 标准库即可在毫秒级完成静态 AST 与统计检验。

---

## Action Inputs / 参数说明

| Input | Default | Description (EN / 中文) |
|---|---|---|
| `target-paths` | `"strategies/"` | Space-separated Python files or directories to audit for `PIT-001..007`. / 待扫描的策略文件或目录（空格分隔）。 |
| `metrics-path` | `""` | Optional JSON/CSV backtest metrics for `MET-001..005` & DSR check. / 可选回测指标 JSON/CSV 路径，开启 DSR 与摩擦悬崖检查。 |
| `n-trials` | `"1"` | Cumulative independent trials `N` for Bailey & López de Prado DSR. / 累计尝试次数 `N`，用于计算缩水夏普比率 DSR。 |
| `fail-on-severity` | `"CRITICAL"` | Gate cutoff (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `NONE`). / 阻断合并的最低严重级别。 |
| `holdout-cutoff` | `"2023-01-01"` | Sealed OOS holdout date enforced by `PIT-007`. / 封存样本外红线日期。 |
| `comment-pr` | `"true"` | Upsert sticky Markdown Clinic Report comment on PRs. / 是否在 PR 自动更新吸顶诊断报告评论。 |
| `doctor-script` | `"04-workbench-polish/backtest_pit_doctor.py"` | Path to `backtest_pit_doctor.py` CLI script. / CLI 入口脚本相对路径。 |

## Action Outputs / 输出变量

| Output | Description |
|---|---|
| `grade` | Clinic grade (`A`, `B`, `C`, `D`, `F`) with fail-closed severity caps. |
| `score` | Numeric hygiene score (`0`–`100`). |
| `critical-count` | Count of `CRITICAL` findings (`shift(-1)`, `bfill`, R121 F4 halt zeroing, Holdout breach, DSR collapse). |
| `high-count` | Count of `HIGH` findings (`BDay` holiday drift, R66 split-adjusted nominal filter, preprocessor lookahead). |
| `findings-count` | Total count of code + metrics findings. |
| `report-json` | Path to machine-readable JSON Clinic Report. |
| `report-markdown` | Path to Markdown Clinic Report (also written to `$GITHUB_STEP_SUMMARY`). |

---

## Severity Gate Matrix / 门禁级别对照

| `fail-on-severity` | Blocks Merge On | Recommended Stage |
|---|---|---|
| `CRITICAL` | `PIT-002` (direct lookahead), `PIT-003` (R121 F4 compound), `PIT-007` (2023+ Holdout), `MET-001/003/005` collapse | Exploratory research PRs (default) |
| `HIGH` | All `CRITICAL` + `PIT-001` (`BDay` drift), `PIT-004` (`closeadj` nominal filter), `MET-002/004` | Strategy promotion / staging branch |
| `MEDIUM` | All `HIGH` + `PIT-005` (magic thresholds), `PIT-006` (unseeded RNG) | Production release gate |
| `NONE` | Report-only (never fails CI) | Initial legacy codebase onboarding |
