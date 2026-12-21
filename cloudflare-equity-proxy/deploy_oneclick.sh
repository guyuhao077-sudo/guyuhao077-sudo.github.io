#!/usr/bin/env bash
# deploy_oneclick.sh — 1-Click Safe Deploy & Verification for Cloudflare Read-Only Equity Proxy
# Usage: bash cloudflare-equity-proxy/deploy_oneclick.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

ALLOWED_TEST_ORIGIN="https://guyuhao077-sudo.github.io"
TMP_DEPLOY_LOG="$(mktemp -t cf_proxy_deploy.XXXXXX)"
cleanup() {
  rm -f "$TMP_DEPLOY_LOG"
}
trap cleanup EXIT

info()  { printf '\033[1;36m[INFO]\033[0m %s\n' "$*"; }
ok()    { printf '\033[1;32m[PASS]\033[0m %s\n' "$*"; }
warn()  { printf '\033[1;33m[WARN]\033[0m %s\n' "$*"; }
fail()  { printf '\033[1;31m[FAIL]\033[0m %s\n' "$*" >&2; exit 1; }

printf '\n==================================================================\n'
printf '  Quant Desk v3 · Cloudflare Read-Only Equity Proxy 1-Click Deploy\n'
printf '==================================================================\n\n'

# 0. Dependency & file checks
for bin in node npx curl; do
  command -v "$bin" >/dev/null 2>&1 || fail "Missing required tool: $bin (please install Node.js 18+ and curl)"
done
for req_file in worker.js wrangler.toml test_worker.mjs; do
  [[ -f "$req_file" ]] || fail "Missing required file in $SCRIPT_DIR: $req_file"
done

# 1. Pre-flight zero-network unit test
info "Step 1/4: Running pre-flight unit tests (node test_worker.mjs)..."
node test_worker.mjs
ok "All worker unit tests passed (read-only + CORS + 15s edge cache verified)."
printf '\n'

# 2. Verify Cloudflare Wrangler authentication
is_wrangler_authed() {
  local out
  out="$(npx --yes wrangler whoami 2>&1 || true)"
  if grep -qi "not authenticated" <<< "$out"; then
    return 1
  fi
  if grep -qiE "Account ID|logged in with|associated with the email" <<< "$out"; then
    return 0
  fi
  return 1
}

TEMPORARY_MODE=0
if [[ "${1:-}" == "--temporary" ]]; then
  TEMPORARY_MODE=1
fi

if [[ "$TEMPORARY_MODE" -eq 0 ]]; then
  info "Step 2/4: Checking Cloudflare Wrangler login status..."
  if ! is_wrangler_authed; then
    warn "Wrangler is not authenticated with Cloudflare yet."
    if [[ -t 0 && -t 1 ]]; then
      info "Launching 'npx wrangler login' — complete OAuth sign-in in your browser..."
      npx --yes wrangler login
      is_wrangler_authed || fail "Cloudflare authentication still incomplete. Run 'npx wrangler login' and retry."
    else
      fail "Non-interactive shell and Wrangler is not logged in. Run 'npx wrangler login' in Terminal first, or set CLOUDFLARE_API_TOKEN."
    fi
  fi
  ok "Cloudflare Wrangler authentication confirmed."
else
  info "Step 2/4: Using '--temporary' preview account mode (no Cloudflare login required)..."
fi
printf '\n'

# 3. Deploy worker.js via wrangler (preserve real PTY on macOS so Wrangler stays interactive)
if [[ "$TEMPORARY_MODE" -eq 1 ]]; then
  info "Step 3/4: Deploying worker.js via 'npx wrangler deploy --temporary'..."
else
  info "Step 3/4: Deploying worker.js via 'npx wrangler deploy'..."
fi
if [[ -t 0 && -t 1 ]] && command -v script >/dev/null 2>&1 && [[ "$(uname -s)" == "Darwin" ]]; then
  if [[ "$TEMPORARY_MODE" -eq 1 ]]; then
    script -q "$TMP_DEPLOY_LOG" npx --yes wrangler deploy --temporary || fail "Wrangler deploy failed. Review the output above."
  else
    script -q "$TMP_DEPLOY_LOG" npx --yes wrangler deploy || fail "Wrangler deploy failed. Review the output above."
  fi
else
  if [[ "$TEMPORARY_MODE" -eq 1 ]]; then
    npx --yes wrangler deploy --temporary 2>&1 | tee "$TMP_DEPLOY_LOG" || fail "Wrangler deploy failed. Review the output above."
  else
    npx --yes wrangler deploy 2>&1 | tee "$TMP_DEPLOY_LOG" || fail "Wrangler deploy failed. Review the output above."
  fi
fi

DEPLOYED_URL="$(perl -pe 's/\e\[[0-9;?]*[a-zA-Z]//g' "$TMP_DEPLOY_LOG" 2>/dev/null | grep -Eo 'https://[A-Za-z0-9._-]+\.workers\.dev' | head -n 1 || true)"
if [[ -z "$DEPLOYED_URL" ]]; then
  warn "Could not auto-detect a *.workers.dev URL from wrangler output."
  printf 'Check your Cloudflare Dashboard (Workers & Pages) for the deployed URL and verify /health manually.\n'
  exit 0
fi
ok "Worker deployed at: $DEPLOYED_URL"
printf '\n'

# 4. Verify live /health endpoint with GitHub Pages Origin header
info "Step 4/4: Verifying live endpoint (${DEPLOYED_URL}/health)..."
HEALTH_BODY=""
for attempt in 1 2 3; do
  if HEALTH_BODY="$(curl -fsS --max-time 15 -H "Origin: ${ALLOWED_TEST_ORIGIN}" "${DEPLOYED_URL}/health" 2>/dev/null)"; then
    break
  fi
  warn "Attempt ${attempt}/3 waiting for edge propagation (2s)..."
  sleep 2
done

[[ -n "$HEALTH_BODY" ]] || fail "Live health check failed at ${DEPLOYED_URL}/health"

if grep -q '"ok":true' <<< "$HEALTH_BODY" && grep -q 'readonly_equity_proxy' <<< "$HEALTH_BODY"; then
  ok "Live /health verified: $HEALTH_BODY"
else
  fail "Unexpected /health payload: $HEALTH_BODY"
fi

printf '\n==================================================================\n'
printf '  DEPLOY COMPLETE — PASTE THIS URL INTO QUANT DESK v3 (WS4)\n'
printf '==================================================================\n'
printf '  Proxy URL:  %s\n\n' "$DEPLOYED_URL"
printf '  Next steps in Quant Desk v3:\n'
printf '    1. Open Quant Desk v3 -> WS4 (Multi-Market Watchlist / 多市场行情看盘)\n'
printf '    2. Click the top bar button: "美/港/A 股实时代理"\n'
printf '    3. Paste: %s\n' "$DEPLOYED_URL"
printf '    4. Click "测试 /health" -> "保存并启用" to unlock live US/HK/CN feeds\n'
printf '==================================================================\n\n'
