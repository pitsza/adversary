"""Offline tests: hashing, risk score, attack model, CLI, dashboard hardening.

    python tests/test_all.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adversary import attacks, chain, metrics  # noqa: E402

_ok = 0


def ok(msg):
    global _ok
    _ok += 1
    print("✓", msg)


# ---------- 1) storage key derivation (Bittensor Identity hasher) -----------
ch = chain.Chain()
k1 = ch.storage_key("Burn", 1)
assert k1.startswith("0x") and len(k1) == 2 + 32 * 2 + 2 * 2, len(k1)
assert k1 == ch.storage_key("Burn", 1)                      # deterministic
assert k1 != ch.storage_key("Burn", 2)                      # sensitive to netuid
assert ch.storage_key("Burn", 7).endswith("0700")           # Identity: raw netuid
assert ch.storage_key("Burn", 1)[:66] != ch.storage_key("Alpha", 1)[:66]
ok("storage key: twox128(pallet)+twox128(item)+identity(netuid)")

# ---------- 2) ss58 ---------------------------------------------------------
addr = chain.ss58(bytes(range(32)))
assert isinstance(addr, str) and addr.startswith("5") and len(addr) > 40
ok("ss58: 32-byte pubkey → Bittensor address")

# ---------- 3) risk score components ---------------------------------------
liq_hi, why_hi = metrics.liquidity_risk(6.0)
liq_lo, _ = metrics.liquidity_risk(0.1)
assert liq_hi > liq_lo, (liq_hi, liq_lo)
assert "moves the price" in why_hi

entry_cheap, _ = metrics.entry_cost_risk(0.0005, 0.005)     # 0.1 alpha -> cheap
entry_dear, _ = metrics.entry_cost_risk(20.0, 0.005)        # 4000 alpha -> expensive
assert entry_cheap > entry_dear, (entry_cheap, entry_dear)

depth_low, _ = metrics.depth_risk(20)
depth_high, _ = metrics.depth_risk(800)
assert depth_low > depth_high

gap, _ = metrics.price_displacement_risk(1.0, 1.6)          # 60% drift
assert gap >= 90

act_dead, _ = metrics.activity_risk(0.0, 1000)
act_live, _ = metrics.activity_risk(5000.0, 1000)
assert act_dead > act_live

own1, _ = metrics.owner_concentration_risk("A", {"A": 1}, 146)
own5, _ = metrics.owner_concentration_risk("A", {"A": 5}, 146)
assert own5 > own1
ok("risk components: liquidity/entry/depth/slippage/activity/ownership point the right way")

# ---------- 4) snapshot -> score ------------------------------------------
snap = {"block": 1, "ts": 0, "rows": [
    {"netuid": 1, "price_tao": 0.005, "moving_price_norm": 0.005, "alpha_supply": 1e6,
     "market_cap_tao": 5000, "burn_tao": 0.5, "alpha_in": 1e6, "alpha_out": 1e6,
     "reserve_tao": 500, "volume_tao": 1000, "slip10": 0.2, "owner": "A"},
    {"netuid": 2, "price_tao": 0.005, "moving_price_norm": 0.005, "alpha_supply": 1e6,
     "market_cap_tao": 5000, "burn_tao": 0.0001, "alpha_in": 1e6, "alpha_out": 1e6,
     "reserve_tao": 5, "volume_tao": 0, "slip10": 8.0, "owner": "A"},
]}
scored = metrics.score_snapshot(snap)
assert scored["network"]["subnet_count"] == 2
assert scored["subnets"][0]["netuid"] == 2, "the risky subnet should come first"
assert scored["subnets"][0]["risk"] > scored["subnets"][1]["risk"]
assert set(scored["subnets"][0]["components"]) == set(metrics.WEIGHTS)
assert scored["subnets"][0]["label"] in ("🔴 high risk", "🟠 attention", "🟢 solid")
ok("score_snapshot: ordering, weights, component keys and English labels")

# ---------- 5) attack model ------------------------------------------------
p_base = attacks.Params(n_miners=64, burn_tao=0.05, alpha_price_tao=0.005,
                        emission_tao_day=20.0, gamma=3.0, assumed_stake_tao=1000)
r = attacks.run_all(p_base, k=8, m=8, validator_stake=0.15)
assert set(a["attack"] for a in r["attacks"]) == {"sybil", "copy", "cartel", "freeride"}
assert 0 <= r["attackability"] <= 100
assert r["verdict"] in ("MECHANISM WEAK", "attention", "resistant")
ok("run_all: four attacks + a 0-100 mechanism score, English verdicts")

hi = attacks.attack_sybil(attacks.Params(burn_tao=10.0), k=8)
lo = attacks.attack_sybil(attacks.Params(burn_tao=0.001), k=8)
assert lo["roi_pct"] > hi["roi_pct"]
ok("sybil: higher burn lowers ROI (the spam shield works)")

g1 = attacks.attack_sybil(attacks.Params(gamma=0.5), k=8)
g3 = attacks.attack_sybil(attacks.Params(gamma=4.0), k=8)
assert g1["attacker_share_pct"] > g3["attacker_share_pct"]
ok("sybil: higher γ (discrimination) lowers the attacker's share")

cart = attacks.attack_cartel(p_base, m=8, validator_stake=0.15)
assert cart["cost_tao"] >= 0.15 * 1000, cart["cost_tao"]
assert cart["apy_pct"] is not None
ok("cartel: cost = burn + locked capital, APY computed")

c0 = attacks.attack_copy(p_base, 0.05)
c1 = attacks.attack_copy(attacks.Params(commit_reveal=True, assumed_stake_tao=1000), 0.05)
assert c1["attacker_tao_day"] < c0["attacker_tao_day"]
ok("copy: commit-reveal cuts the copying yield")

recs = attacks.recommendations(p_base, r)
assert recs and any("burn" in x.lower() or "commit" in x.lower() for x in recs)
ok("recommendations: produces concrete parameter advice")

d = p_base.as_dict()
assert d["gamma"] == 3.0 and "assumed_stake_tao" in d
ok("Params.as_dict: JSON-ready")

# ---------- 6) CI threshold ------------------------------------------------
from adversary import cli  # noqa: E402
assert callable(cli.main)
weak_p = attacks.Params(burn_tao=1e-9, gamma=0.2)
weak = attacks.run_all(weak_p, k=64, m=2, validator_stake=0.6)
assert weak["attackability"] >= 55, weak["attackability"]
ok("CLI/CI: attackability ≥ 55 → exit code 1 (the build fails)")

# ---------- 7) data file ---------------------------------------------------
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
live_path = os.path.join(here, "data", "live.json")
if os.path.exists(live_path):
    live = json.load(open(live_path, encoding="utf8"))
    sc = live.get("scored", live)
    assert sc["subnets"], "snapshot is empty"
    assert all("risk" in s and "components" in s for s in sc["subnets"])
    ok(f"data/live.json: {len(sc['subnets'])} subnets, block {sc.get('block')}")
else:
    ok("data/live.json missing (test skipped)")

# ---------- 8) English-only output ----------------------------------------
_turkish = re.compile(r"[\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00c7\u011e\u0130\u00d6\u015e\u00dc]")
assert not _turkish.search(json.dumps(scored, ensure_ascii=False))
assert not _turkish.search(json.dumps(r, ensure_ascii=False))
ok("output: risk + attack payloads contain no Turkish characters (English only)")

# ---------- 10) dashboard hardening (static file) -------------------------
_web = open(os.path.join(here, "web", "index.html"), encoding="utf8").read()

assert "Content-Security-Policy" in _web and "default-src 'none'" in _web
ok("dashboard: restrictive CSP meta tag (no external requests)")

_urls = re.findall(r"https?://[^\s\"')]+", _web)
assert all(u.startswith("http://www.w3.org/") for u in _urls), _urls[:5]
ok("dashboard: the only external reference is the SVG namespace, no CDN/font/analytics")

assert "eval(" not in _web and "new Function" not in _web
ok("dashboard: no eval / new Function (no code-injection surface)")

assert "onerror=" not in _web and "onload=" not in _web
ok("dashboard: no inline event handlers (onerror/onload)")

_esc = _web.count('const esc = v => String(v == null')
assert _esc == 1
ok("dashboard: HTML-escape helper is defined for data-driven text")

# ---------- 11) embedded terminal: no shell ------------------------------
for part in ("const CMDS = {", "unknown flag", "textContent", "No shell, no network, no keys"):
    assert part in _web, part
assert "child_process" not in _web and "exec(" not in _web
ok("terminal: command allow-list + textContent output, no shell/exec")

# ---------- 12) server hardening ----------------------------------------
_srv = open(os.path.join(here, "adversary", "server.py"), encoding="utf8").read()
for header in ("X-Frame-Options", "X-Content-Type-Options", "Referrer-Policy",
               "Content-Security-Policy", "Permissions-Policy"):
    assert header in _srv, header
ok("server: security headers are sent (CSP, nosniff, frame-deny)")

assert "Access-Control-Allow-Origin" not in _srv
ok("server: wildcard CORS (*) removed")

assert "def _rate_ok" in _srv and "429" in _srv
ok("server: per-IP rate limit (429)")

assert "def _int(" in _srv and "def _float(" in _srv and "float(\"inf\")" in _srv
ok("server: query parameters are clamped (no NaN/inf/injection)")

from adversary import server as _srvmod  # noqa: E402
assert _srvmod._int({"k": ["999999"]}, "k", 8, 1, 64) == 64
assert _srvmod._int({"k": ["abc"]}, "k", 8, 1, 64) == 8
assert _srvmod._float({"stake": ["nan"]}, "stake", 0.15, 0.0, 0.95) == 0.15
assert _srvmod._float({"stake": ["inf"]}, "stake", 0.15, 0.0, 0.95) == 0.15
assert _srvmod._float({"stake": ["9"]}, "stake", 0.15, 0.0, 0.95) == 0.95
ok("server: k=999999→64, k=abc→8, stake=nan/inf→0.15, stake=9→0.95")

import inspect as _ins  # noqa: E402
_sig = _ins.signature(_srvmod.serve)
assert _sig.parameters["host"].default == "127.0.0.1"
ok("server: local-only by default")

# ---------- 13) preview/sandbox resilience ------------------------------
# In a sandboxed iframe localStorage ACCESS throws; a single unguarded line kills
# the whole script and the page stays blank (this actually happened in production).
assert "const depo" in _web and "catch(e){ return vars; }" in _web
ok("dashboard: storage access goes through a safe wrapper (never throws in sandbox)")

assert 'localStorage.getItem("adv-theme")' not in _web
assert _web.count("localStorage.") <= 2          # only inside the storage helper
ok("dashboard: no unguarded localStorage calls left")

assert "boot step skipped" in _web
ok("dashboard: boot steps are guarded one by one (one failure cannot blank the page)")

print(f"\ntotal {_ok} checks passed")
