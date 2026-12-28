"""Sıfır bağımlılıklı web sunucusu (stdlib) — paneli ve JSON API'yi servis eder.

    GET /                 → web/index.html (canlı veri gömülü)
    GET /api/snapshot     → zincirden taze tarama (60 sn önbellek)
    GET /api/attack?netuid=1&k=8&m=8&stake=0.15 → saldırı simülasyonu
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
    ch = chain.Chain()
    prices = chain.alpha_prices(ch)
    burn = (ch.u64("Burn", netuid) or 0) / chain.RAO
    p = attacks.Params(n_miners=64, n_validators=16, burn_tao=burn,
                       alpha_price_tao=prices.get(netuid, 0.005),
                       emission_tao_day=20.0)
    res = attacks.run_all(p, k=k, m=m, validator_stake=stake)
    res["recommendations"] = attacks.recommendations(p, res)
    return res


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code: int, body: bytes, ctype: str = "application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        try:
            if u.path in ("/", "/index.html"):
                with open(os.path.join(ROOT, "web", "index.html"), "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if u.path == "/api/snapshot":
                return self._send(200, json.dumps(snapshot()).encode())
            if u.path == "/api/attack":
                q = parse_qs(u.query)
                res = _attack(int(q.get("netuid", ["1"])[0]), int(q.get("k", ["8"])[0]),
                              int(q.get("m", ["8"])[0]), float(q.get("stake", ["0.15"])[0]))
                return self._send(200, json.dumps(res).encode())
            return self._send(404, b'{"error":"yok"}')
        except Exception as e:                       # panel asla çökmesin
            return self._send(500, json.dumps({"error": str(e)[:200]}).encode())

    def log_message(self, *a):                       # sessiz
        pass


def serve(host: str = "0.0.0.0", port: int = 8080):
    print(f"Adversary paneli → http://localhost:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
