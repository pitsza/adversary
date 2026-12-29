"""Zero-dependency web server (stdlib) — serves the dashboard and the JSON API.

    GET /                        -> web/index.html (live data embedded)
    GET /api/snapshot            -> fresh chain scan (60 s cache)
    GET /api/attack?netuid=1&k=8&m=8&stake=0.15 -> attack simulation
"""
from __future__ import annotations

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import attacks, chain, metrics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE: dict[str, tuple[float, dict]] = {}
_LOCK = threading.Lock()

# --- security constants -------------------------------------------------
SEC_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
        "img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
}
# crude but effective rate limit: 40 requests per 10 s per IP
_RATE: dict[str, list[float]] = {}
RATE_N, RATE_WIN = 40, 10.0


def _rate_ok(ip: str) -> bool:
    now = time.time()
    with _LOCK:
        q = [t for t in _RATE.get(ip, []) if now - t < RATE_WIN]
        if len(q) >= RATE_N:
            _RATE[ip] = q
            return False
        q.append(now)
        _RATE[ip] = q
        if len(_RATE) > 2048:                    # keep memory bounded
            for k in [k for k, v in _RATE.items() if not v][:512]:
                _RATE.pop(k, None)
        return True


def _int(q: dict, name: str, default: int, lo: int, hi: int) -> int:
    """Clamp a query parameter to a safe range (junk value -> default)."""
    try:
        v = int(float(str(q.get(name, [default])[0])[:24]))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def _float(q: dict, name: str, default: float, lo: float, hi: float) -> float:
    try:
        v = float(str(q.get(name, [default])[0])[:24])
    except (TypeError, ValueError):
        return default
    if v != v or v in (float("inf"), float("-inf")):   # NaN / inf
        return default
    return max(lo, min(hi, v))


def snapshot(ttl: float = 60.0) -> dict:
    with _LOCK:
        hit = _CACHE.get("snap")
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
    snap = chain.subnet_snapshot(chain.Chain(), with_slippage=True, slip_top=12)
    res = metrics.score_snapshot(snap)
    with _LOCK:
        _CACHE["snap"] = (time.time(), res)
    return res


def _attack(netuid: int, k: int, m: int, stake: float) -> dict:
    key = f"atk:{netuid}:{k}:{m}:{stake}"
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and time.time() - hit[0] < 30.0:
            return hit[1]
    ch = chain.Chain()
    prices = chain.alpha_prices(ch)
    burn = (ch.u64("Burn", netuid) or 0) / chain.RAO
    p = attacks.Params(n_miners=64, n_validators=16, burn_tao=burn,
                       alpha_price_tao=prices.get(netuid, 0.005),
                       emission_tao_day=20.0)
    res = attacks.run_all(p, k=k, m=m, validator_stake=stake)
    res["recommendations"] = attacks.recommendations(p, res)
    with _LOCK:
        _CACHE[key] = (time.time(), res)
        if len(_CACHE) > 256:                     # memory bound
            for k2 in list(_CACHE)[:128]:
                _CACHE.pop(k2, None)
    return res


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    _head = False

    def _send(self, code: int, body: bytes, ctype: str = "application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in SEC_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        if not self._head:
            self.wfile.write(body)

    def do_HEAD(self):  # noqa: N802
        self._head = True
        self.do_GET()

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        ip = (self.client_address or ("?",))[0]
        if not _rate_ok(ip):
            return self._send(429, b'{"error":"cok fazla istek, biraz bekle"}')
        try:
            if u.path in ("/", "/index.html"):
                with open(os.path.join(ROOT, "web", "index.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if u.path == "/api/snapshot":
                return self._send(200, json.dumps(snapshot()).encode())
            if u.path == "/api/attack":
                q = parse_qs(u.query, max_num_fields=8)
                res = _attack(_int(q, "netuid", 1, 0, 1024), _int(q, "k", 8, 1, 64),
                              _int(q, "m", 8, 1, 64), _float(q, "stake", 0.15, 0.0, 0.95))
                return self._send(200, json.dumps(res).encode())
            return self._send(404, b'{"error":"not found"}')
        except Exception as e:                       # the dashboard must never break
            # never leak internals: only a short type hint
            return self._send(500, json.dumps({"error": type(e).__name__}).encode())

    def log_message(self, *a):                       # silent
        pass


def serve(host: str = "127.0.0.1", port: int = 8080):
    """Binds to the local machine only by default (pass --host for 0.0.0.0)."""
    print(f"ADVERSARY dashboard → http://localhost:{port}  (local only)")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
