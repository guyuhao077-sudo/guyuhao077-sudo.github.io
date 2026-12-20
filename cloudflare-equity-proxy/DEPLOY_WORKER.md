# 3 步免费部署美 / 港 / A 股只读行情代理（Cloudflare Workers）

在纯静态托管环境（如 GitHub Pages）下，浏览器直连 Yahoo Finance 会触发 CORS 跨域拦截；通过部署一份 **零 API Key、仅放行 `GET / OPTIONS`、内置 15 秒边缘缓存** 的个人 Cloudflare Worker，即可在公开版 **Quant Desk v3 → WS4 多市场行情看盘** 中解锁美股（US）、港股（HK）、A 股（CN）的盘中实时报价与 `1m / 5m / 15m / 1H / 1D` K 线，并永久享受 Cloudflare Free Plan **100,000 次请求 / 天** 免费额度。

---

## 安全与架构边界

- **严格只读**：仅允许 `GET` 与 `OPTIONS`，任何 `POST / PUT / DELETE` 均直接返回 `405 Method Not Allowed`。
- **零密钥、零写权限**：不持有任何券商令牌、API Key 或下单通道；代理地址仅保存在您当前浏览器的 `localStorage["qd.public.v3.equityProxyUrl"]`。
- **严格白名单**：默认仅放行 `https://guyuhao077-sudo.github.io`、环境变量 `ALLOWED_ORIGIN` 以及本机调试 `http://127.0.0.1`；代码正则锁定 `^[A-Za-z0-9._^=-]{1,20}$`，周期锁定 `1m / 5m / 15m / 60m / 1d`。
- **15 秒边缘缓存**：通过 Cloudflare `caches.default` 缓存 `15s`（`Cache-Control: public, max-age=15`），多人同时查看同一标的不会击穿上游限流。

---

## 3 步快速上线（约 2 分钟）

### 第 1 步：免费注册 Cloudflare 并创建 Worker

1. 访问 [dash.cloudflare.com](https://dash.cloudflare.com/) 注册免费账号（无需绑卡）。
2. 左侧菜单进入 **Workers & Pages** → 点击 **Create** → 选择 **Create Worker**（如命名为 `quant-desk-equity-proxy`）。

### 第 2 步：部署 `worker.js`（网页粘贴或 Wrangler CLI 二选一）

- **方式 A（网页粘贴，零本地依赖）**：
  1. 点击 **Edit code**，将本目录 [`worker.js`](./worker.js) 全文粘贴覆盖默认模板。
  2. 点击右上角 **Deploy**，记录生成的地址，例如：
     `https://quant-desk-equity-proxy.<your-subdomain>.workers.dev`
  3. （可选）如需额外放行自定义域名，在 Worker 的 **Settings → Variables** 添加 `ALLOWED_ORIGIN`（逗号分隔）。

- **方式 B（命令行一键部署）**：
  ```bash
  cd cloudflare-equity-proxy
  npx wrangler login
  npx wrangler deploy
  ```

部署完成后可在浏览器或终端快速验证健康检查：
```bash
curl "https://quant-desk-equity-proxy.<your-subdomain>.workers.dev/health"
# 预期返回：{"ok":true,"mode":"readonly_equity_proxy","cache_ttl_sec":15,"intervals":["1m","5m","15m","60m","1d"]}
```

### 第 3 步：填入 `Quant Desk v3` WS4「美/港/A 股实时代理」

1. 打开公开版 `Quant Desk v3` → 点击左侧边栏 **WS4 · 多市场行情看盘**。
2. 点击顶部工具栏 **`⚙ 美/港/A 股实时代理`** 按钮。
3. 粘贴第 2 步得到的 `https://xxx.workers.dev` 地址 → 点击 **测试 `/health`** 确认连通 → 点击 **保存并启用**。
4. 切换至 **美股 US / 港股 HK / A 股 CN**，顶部状态胶囊即切换为 `● 代理实时 · Cloudflare Worker · 开盘中 / 已休市`；若代理暂不可达会自动静默回退至确定性脱敏快照。

---

## 接口说明与本地单测

| 路由 | 示例 | 说明 |
|---|---|---|
| `GET /health` | `/health` | 返回只读模式标识与缓存 TTL（`15s`） |
| `GET /chart` | `/chart?symbol=NVDA&range=5d&interval=5m` | 返回解析后的报价、市场状态与 OHLCV `bars[]` |

本地运行零网络 Mock 单元测试：
```bash
node cloudflare-equity-proxy/test_worker.mjs
```
