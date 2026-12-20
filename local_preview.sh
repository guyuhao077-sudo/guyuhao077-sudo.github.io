#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${1:-8810}"
echo "Starting local preview for guyuhao077-sudo.github.io strictly on http://127.0.0.1:${PORT}/"
python3 - "$ROOT" "$PORT" <<'PY'
import functools, http.server, socketserver, sys, webbrowser
root, port = sys.argv[1], int(sys.argv[2])
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
class ReuseTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
with ReuseTCPServer(("127.0.0.1", port), handler) as httpd:
    url = f"http://127.0.0.1:{port}/"
    print(f"Serving {root} at {url} (Ctrl-C to stop)")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    httpd.serve_forever()
PY
