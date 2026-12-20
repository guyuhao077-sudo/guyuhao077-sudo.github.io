/**
 * Quant Desk v3 · Zero-Key Read-Only Equity Proxy (Cloudflare Worker ES Module)
 *
 * Strictly read-only (GET / OPTIONS only). Fetches public Yahoo Finance v8
 * chart quotes & intraday bars with 15-second Cloudflare Edge Cache and strict
 * CORS allowlisting. Zero API keys, zero trade execution endpoints.
 */

const CACHE_TTL_SEC = 15;
const SYMBOL_RE = /^[A-Za-z0-9._^=-]{1,20}$/;
const ALLOWED_INTERVALS = new Set(["1m", "5m", "15m", "60m", "1d"]);
const ALLOWED_RANGES = new Set(["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"]);
const DEFAULT_RANGE_BY_INTERVAL = {
  "1m": "1d",
  "5m": "5d",
  "15m": "5d",
  "60m": "1mo",
  "1d": "3mo",
};
const DEFAULT_ALLOWED_ORIGIN = "https://guyuhao077-sudo.github.io";
const LOCAL_DEV_ORIGIN_RE = /^http:\/\/(?:127\.0\.0\.1|localhost)(?::\d{1,5})?$/;

function resolveCorsOrigin(request, env) {
  const origin = request.headers.get("Origin");
  if (!origin) {
    return { allowed: true, headerValue: DEFAULT_ALLOWED_ORIGIN };
  }
  const allowSet = new Set([DEFAULT_ALLOWED_ORIGIN]);
  if (env && typeof env.ALLOWED_ORIGIN === "string") {
    for (const part of env.ALLOWED_ORIGIN.split(",")) {
      const clean = part.trim().replace(/\/+$/, "");
      if (clean) allowSet.add(clean);
    }
  }
  const normalized = origin.trim().replace(/\/+$/, "");
  if (allowSet.has(normalized) || LOCAL_DEV_ORIGIN_RE.test(normalized)) {
    return { allowed: true, headerValue: normalized };
  }
  return { allowed: false, headerValue: null };
}

function makeHeaders(corsOrigin, extra) {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Accept, Content-Type",
    "Access-Control-Max-Age": "600",
    "Vary": "Origin",
    "X-Content-Type-Options": "nosniff",
  });
  if (corsOrigin) {
    headers.set("Access-Control-Allow-Origin", corsOrigin);
  }
  if (extra) {
    for (const [k, v] of Object.entries(extra)) {
      headers.set(k, v);
    }
  }
  return headers;
}

function jsonResp(body, status, corsOrigin, extra) {
  return new Response(JSON.stringify(body), {
    status,
    headers: makeHeaders(corsOrigin, extra),
  });
}

function parseYahooChart(raw, reqSymbol, range, interval) {
  const result = raw && raw.chart && Array.isArray(raw.chart.result) ? raw.chart.result[0] : null;
  if (!result || !result.meta) return null;
  const meta = result.meta;
  const timestamps = Array.isArray(result.timestamp) ? result.timestamp : [];
  const quote = result.indicators && Array.isArray(result.indicators.quote) ? result.indicators.quote[0] : {};
  const opens = Array.isArray(quote && quote.open) ? quote.open : [];
  const highs = Array.isArray(quote && quote.high) ? quote.high : [];
  const lows = Array.isArray(quote && quote.low) ? quote.low : [];
  const closes = Array.isArray(quote && quote.close) ? quote.close : [];
  const volumes = Array.isArray(quote && quote.volume) ? quote.volume : [];

  const bars = [];
  for (let i = 0; i < timestamps.length; i++) {
    const t = Number(timestamps[i]);
    const c = Number(closes[i]);
    if (!Number.isFinite(t) || !Number.isFinite(c) || c <= 0) continue;
    const o = Number.isFinite(Number(opens[i])) && Number(opens[i]) > 0 ? Number(opens[i]) : c;
    const h = Number.isFinite(Number(highs[i])) && Number(highs[i]) > 0 ? Number(highs[i]) : Math.max(o, c);
    const l = Number.isFinite(Number(lows[i])) && Number(lows[i]) > 0 ? Number(lows[i]) : Math.min(o, c);
    const v = Number.isFinite(Number(volumes[i])) && Number(volumes[i]) >= 0 ? Math.round(Number(volumes[i])) : 0;
    bars.push({ t, open: +o.toFixed(4), high: +h.toFixed(4), low: +l.toFixed(4), close: +c.toFixed(4), volume: v });
  }

  const lastBar = bars.length ? bars[bars.length - 1] : null;
  const price = Number.isFinite(Number(meta.regularMarketPrice))
    ? Number(meta.regularMarketPrice)
    : (lastBar ? lastBar.close : null);
  if (!Number.isFinite(price)) return null;

  const prevClose = Number.isFinite(Number(meta.chartPreviousClose))
    ? Number(meta.chartPreviousClose)
    : (Number.isFinite(Number(meta.previousClose)) ? Number(meta.previousClose) : (bars.length ? bars[0].open : price));
  const change = price - prevClose;
  const changePct = prevClose > 0 ? (change / prevClose) * 100 : 0;
  const dayHigh = Number.isFinite(Number(meta.regularMarketDayHigh))
    ? Number(meta.regularMarketDayHigh)
    : (lastBar ? lastBar.high : price);
  const dayLow = Number.isFinite(Number(meta.regularMarketDayLow))
    ? Number(meta.regularMarketDayLow)
    : (lastBar ? lastBar.low : price);
  const volume = Number.isFinite(Number(meta.regularMarketVolume))
    ? Math.round(Number(meta.regularMarketVolume))
    : (lastBar ? lastBar.volume : 0);

  return {
    ok: true,
    symbol: String(meta.symbol || reqSymbol).toUpperCase(),
    name: meta.shortName || meta.longName || reqSymbol,
    currency: meta.currency || "USD",
    exchange: meta.exchangeName || "",
    price: +price.toFixed(4),
    prev_close: +prevClose.toFixed(4),
    change: +change.toFixed(4),
    change_pct: +changePct.toFixed(2),
    day_high: +dayHigh.toFixed(4),
    day_low: +dayLow.toFixed(4),
    volume,
    market_state: meta.marketState || "CLOSED",
    range,
    interval,
    fetched_at_utc: new Date().toISOString(),
    bars,
  };
}

export default {
  async fetch(request, env, ctx) {
    const cors = resolveCorsOrigin(request, env);
    if (!cors.allowed) {
      return jsonResp({ ok: false, error: "origin_not_allowed" }, 403, null);
    }
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: makeHeaders(cors.headerValue) });
    }
    if (request.method !== "GET") {
      return jsonResp(
        { ok: false, error: "method_not_allowed", allowed: ["GET", "OPTIONS"] },
        405,
        cors.headerValue,
        { Allow: "GET, OPTIONS" }
      );
    }

    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";

    if (path === "/health" || path === "/") {
      return jsonResp(
        {
          ok: true,
          mode: "readonly_equity_proxy",
          cache_ttl_sec: CACHE_TTL_SEC,
          intervals: Array.from(ALLOWED_INTERVALS),
        },
        200,
        cors.headerValue,
        { "Cache-Control": "no-store" }
      );
    }

    if (path === "/chart") {
      const symbol = String(url.searchParams.get("symbol") || "").trim().toUpperCase();
      if (!SYMBOL_RE.test(symbol)) {
        return jsonResp({ ok: false, error: "invalid_symbol" }, 400, cors.headerValue, { "Cache-Control": "no-store" });
      }
      const interval = String(url.searchParams.get("interval") || "5m").trim().toLowerCase();
      if (!ALLOWED_INTERVALS.has(interval)) {
        return jsonResp({ ok: false, error: "invalid_interval" }, 400, cors.headerValue, { "Cache-Control": "no-store" });
      }
      const range = String(url.searchParams.get("range") || DEFAULT_RANGE_BY_INTERVAL[interval] || "5d").trim().toLowerCase();
      if (!ALLOWED_RANGES.has(range)) {
        return jsonResp({ ok: false, error: "invalid_range" }, 400, cors.headerValue, { "Cache-Control": "no-store" });
      }

      const cache = typeof caches !== "undefined" && caches.default ? caches.default : null;
      const cacheKeyUrl = new URL("/__cache/chart", url.origin);
      cacheKeyUrl.searchParams.set("symbol", symbol);
      cacheKeyUrl.searchParams.set("range", range);
      cacheKeyUrl.searchParams.set("interval", interval);
      const cacheKey = new Request(cacheKeyUrl.toString(), { method: "GET" });

      if (cache) {
        const cached = await cache.match(cacheKey);
        if (cached) {
          const hitHeaders = makeHeaders(cors.headerValue, {
            "Cache-Control": `public, max-age=${CACHE_TTL_SEC}`,
            "X-Proxy-Cache": "HIT",
          });
          return new Response(cached.body, { status: cached.status, headers: hitHeaders });
        }
      }

      const upstreamUrl =
        `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(symbol)}` +
        `?range=${encodeURIComponent(range)}&interval=${encodeURIComponent(interval)}&includePrePost=false`;

      let upstreamResp;
      try {
        upstreamResp = await fetch(upstreamUrl, {
          method: "GET",
          headers: {
            "Accept": "application/json",
            "User-Agent": "QuantDeskReadOnlyProxy/1.0",
          },
        });
      } catch (_) {
        return jsonResp({ ok: false, error: "upstream_unreachable" }, 502, cors.headerValue, { "Cache-Control": "no-store" });
      }

      if (!upstreamResp || !upstreamResp.ok) {
        return jsonResp(
          { ok: false, error: "upstream_error", upstream_status: upstreamResp ? upstreamResp.status : 0 },
          502,
          cors.headerValue,
          { "Cache-Control": "no-store" }
        );
      }

      let rawJson;
      try {
        rawJson = await upstreamResp.json();
      } catch (_) {
        return jsonResp({ ok: false, error: "upstream_invalid_json" }, 502, cors.headerValue, { "Cache-Control": "no-store" });
      }

      const parsed = parseYahooChart(rawJson, symbol, range, interval);
      if (!parsed) {
        return jsonResp({ ok: false, error: "symbol_not_found" }, 404, cors.headerValue, { "Cache-Control": "no-store" });
      }

      const bodyStr = JSON.stringify(parsed);
      if (cache) {
        const cacheResp = new Response(bodyStr, {
          status: 200,
          headers: {
            "Content-Type": "application/json; charset=utf-8",
            "Cache-Control": `public, max-age=${CACHE_TTL_SEC}`,
          },
        });
        const putPromise = cache.put(cacheKey, cacheResp);
        if (ctx && typeof ctx.waitUntil === "function") {
          ctx.waitUntil(putPromise);
        } else {
          await putPromise;
        }
      }

      return new Response(bodyStr, {
        status: 200,
        headers: makeHeaders(cors.headerValue, {
          "Cache-Control": `public, max-age=${CACHE_TTL_SEC}`,
          "X-Proxy-Cache": "MISS",
        }),
      });
    }

    return jsonResp({ ok: false, error: "not_found" }, 404, cors.headerValue, { "Cache-Control": "no-store" });
  },
};
