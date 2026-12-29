"""Reader that talks to the Finney (Bittensor) chain DIRECTLY, no API key.

Why it matters: most Bittensor tooling depends on third-party indexers with API
keys. Here storage is read over substrate JSON-RPC instead:

    storage_key = twox128("SubtensorModule") + twox128(<item>) + <Identity(key)>

Bittensor's per-subnet maps use the **Identity** hasher (not blake2/twox), so the
key is appended directly. Every value is decoded with SCALE.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any

import requests
import xxhash

RPC_URL = "https://entrypoint-finney.opentensor.ai:443"
PALLET = "SubtensorModule"
RAO = 1e9                      # 1 TAO = 1e9 rao


# --------------------------------------------------------------------- RPC
class Chain:
    def __init__(self, url: str = RPC_URL, timeout: float = 25.0, cache_s: float = 20.0):
        self.url = url
        self.timeout = timeout
        self.cache_s = cache_s
        self._cache: dict[str, tuple[float, Any]] = {}
        self.s = requests.Session()

    def rpc(self, method: str, params: list | None = None, retries: int = 4) -> Any:
        key = method + json.dumps(params or [], sort_keys=True)
        hit = self._cache.get(key)
        now = time.time()
        if hit and now - hit[0] < self.cache_s:
            return hit[1]
        delay = 1.0
        for attempt in range(retries):
            r = self.s.post(self.url, json={"jsonrpc": "2.0", "id": 1,
                                            "method": method, "params": params or []},
                            timeout=self.timeout)
            if r.status_code == 429:            # node rate limit: back off and retry
                time.sleep(delay)
                delay *= 2
                continue
            r.raise_for_status()
            break
        else:
            raise RuntimeError(f"{method}: node busy (429), try again")
        j = r.json()
        if "error" in j:
            raise RuntimeError(f"{method}: {j['error']}")
        self._cache[key] = (now, j["result"])
        return j["result"]

    def block(self) -> int:
        h = self.rpc("chain_getHeader", [])
        return int(h["number"], 16) if h else 0

    # ------------------------------------------------------------- storage
    @staticmethod
    def _twox128(name: str) -> bytes:
        b = name.encode()
        return (xxhash.xxh64(b, 0).intdigest().to_bytes(8, "little")
                + xxhash.xxh64(b, 1).intdigest().to_bytes(8, "little"))

    def storage_key(self, item: str, netuid: int | None = None) -> str:
        key = self._twox128(PALLET) + self._twox128(item)
        if netuid is not None:
            key += netuid.to_bytes(2, "little")        # Identity hasher: ham anahtar
        return "0x" + key.hex()

    def storage(self, item: str, netuid: int | None = None) -> str | None:
        v = self.rpc("state_getStorage", [self.storage_key(item, netuid)])
        if not v:
            return None
        if isinstance(v, list):
            v = v[0]
        return v

    def storage_many(self, item: str, netuids: list[int],
                     chunk: int = 250) -> dict[int, bytes]:
        """Many keys in ONE request via state_queryStorageAt (to avoid 429s)."""
        out: dict[int, bytes] = {}
        for i in range(0, len(netuids), chunk):
            part = netuids[i:i + chunk]
            keys = [self.storage_key(item, n) for n in part]
            res = self.rpc("state_queryStorageAt", [keys])
            if isinstance(res, list):
                for entry in res:
                    for k, v in (entry.get("changes") or []):
                        if not v:
                            continue
                        n = int.from_bytes(bytes.fromhex(k[2:])[-2:], "little")
                        out[n] = bytes.fromhex(v[2:] if v.startswith("0x") else v)
        return out

    # ------------------------------------------------------------- decoders
    def u64(self, item: str, netuid: int) -> int | None:
        v = self.storage(item, netuid)
        return None if not v else int.from_bytes(bytes.fromhex(v[2:])[:8], "little")

    def u128(self, item: str, netuid: int) -> int | None:
        v = self.storage(item, netuid)
        return None if not v else int.from_bytes(bytes.fromhex(v[2:])[:16], "little")

    def u16(self, item: str, netuid: int) -> int | None:
        v = self.storage(item, netuid)
        return None if not v else int.from_bytes(bytes.fromhex(v[2:])[:2], "little")

    def account(self, item: str, netuid: int) -> str | None:
        v = self.storage(item, netuid)
        if not v:
            return None
        raw = bytes.fromhex(v[2:])[:32]
        return ss58(raw) if len(raw) == 32 else None


# ------------------------------------------------------------------ ss58
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def ss58(pub: bytes, prefix: int = 42) -> str:
    """32-byte public key -> ss58 address (Bittensor default prefix 42)."""
    body = bytes([prefix]) + pub
    chk = hashlib.blake2b(b"SS58PRE" + body, digest_size=64).digest()[:2]
    n = int.from_bytes(body + chk, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    return out


# --------------------------------------------------------------- public API
def total_networks(ch: Chain | None = None) -> int:
    ch = ch or Chain()
    v = ch.storage("TotalNetworks")
    return int.from_bytes(bytes.fromhex(v[2:])[:2], "little") if v else 0


def alpha_prices(ch: Chain | None = None) -> dict[int, float]:
    """swap_currentAlphaPriceAll -> {netuid: alpha price in TAO}."""
    ch = ch or Chain()
    rows = ch.rpc("swap_currentAlphaPriceAll", []) or []
    return {int(r["netuid"]): float(r["price"]) / RAO for r in rows if r.get("price")}


def slippage(ch: Chain, netuid: int, tao: float, spot: float | None = None) -> dict:
    """Price impact of buying alpha with `tao` TAO (the chain's own simulation).

    Finney returns `swap_simSwapTaoForAlpha` as a **SCALE tuple** (a byte list in JSON):
        [0:8]   = giren TAO (rao)
        [8:16]  = alpha received (rao)        <- 1e9 = 1 alpha
        [16:24] = realised price (rao/alpha)
        [40:48] = fee (rao)
    `spot` can be passed in so the price map is not fetched twice.
    """
    try:
        out = ch.rpc("swap_simSwapTaoForAlpha", [netuid, int(tao * RAO)])
    except Exception:
        return {"tao": tao, "alpha": None, "impact_pct": None}
    raw = None
    if isinstance(out, list) and out and isinstance(out[0], int):
        raw = bytes(out)
    elif isinstance(out, dict):
        alpha_rao = out.get("alpha_amount") or out.get("alphaAmount")
        price_rao = out.get("price") or out.get("executed_price")
        spot = spot if spot is not None else (alpha_prices(ch).get(netuid) or 0)
        got = (price_rao / RAO) if price_rao else None
        imp = ((got - spot) / spot * 100) if spot and got else None
        return {"tao": tao, "alpha": (alpha_rao / RAO) if alpha_rao else None,
                "implied_price": got, "impact_pct": round(imp, 3) if imp is not None else None}
    elif isinstance(out, (int, float)):
        raw = None
    if raw and len(raw) >= 24:
        alpha_rao = int.from_bytes(raw[8:16], "little")
        price_rao = int.from_bytes(raw[16:24], "little")
        got = price_rao / RAO if price_rao else None
        spot = spot if spot is not None else (alpha_prices(ch).get(netuid) or 0)
        imp = ((got - spot) / spot * 100) if spot and got else None
        return {"tao": tao, "alpha": round(alpha_rao / RAO, 6),
                "implied_price": got, "impact_pct": round(imp, 3) if imp is not None else None}
    return {"tao": tao, "alpha": None, "impact_pct": None}


def impact_from_reserve(reserve_tao: float, tao: float = 10.0) -> float | None:
    """Price impact (%) of a `tao` sized trade in a constant-product pool.

    With x·y = k the impact of a sell is ≈ tao / (reserve + tao). The chain's own
    `swap_simSwapTaoForAlpha` gives no depth curve (10x size returns 10x alpha at a
    flat price, measured), so the depth signal is derived from the reserve and the
    RPC value is kept only as a cross-check field.
    """
    if not reserve_tao or reserve_tao <= 0:
        return None
    return round(tao / (reserve_tao + tao) * 100, 3)


def subnet_snapshot(ch: Chain | None = None, max_netuids: int = 200,
                    with_slippage: bool = True, slip_top: int | None = None,
                    pace: float = 0.05) -> dict:
    """One-pass economic picture of every subnet (JSON)."""
    ch = ch or Chain()
    n = total_networks(ch)
    prices = alpha_prices(ch)
    ids = [i for i in range(min(max_netuids, n + 1)) if prices.get(i)]
    bulk = {item: ch.storage_many(item, ids) for item in
            ("SubnetAlphaIn", "SubnetAlphaOut", "Burn", "SubnetMovingPrice",
             "SubnetVolume", "SubnetMechanism", "SubnetOwner")}
    rows = []
    for netuid in ids:
        price = prices.get(netuid)
        alpha_in = int.from_bytes(bulk["SubnetAlphaIn"].get(netuid, b"")[:8], "little") or None
        alpha_out = int.from_bytes(bulk["SubnetAlphaOut"].get(netuid, b"")[:8], "little") or None
        burn = int.from_bytes(bulk["Burn"].get(netuid, b"")[:8], "little") or None
        moving = int.from_bytes(bulk["SubnetMovingPrice"].get(netuid, b"")[:16], "little") or None
        volume = int.from_bytes(bulk["SubnetVolume"].get(netuid, b"")[:16], "little") or None
        _mech = bulk["SubnetMechanism"].get(netuid, b"")
        _own = bulk["SubnetOwner"].get(netuid, b"")
        # AMM semantics: alpha_in = pool reserve (alpha), alpha_out = circulating supply
        supply = (alpha_out or 0) / RAO
        reserve_tao = price * ((alpha_in or 0) / RAO)
        rows.append({
            "netuid": netuid,
            "price_tao": round(price, 8),
            "moving_price_tao": round((moving or 0) / RAO, 8),
            "alpha_supply": round(supply, 4),
            "reserve_tao": round(reserve_tao, 4),
            "reserve_alpha": round((alpha_in or 0) / RAO, 4),
            "market_cap_tao": round(supply * price, 4),
            "burn_tao": round((burn or 0) / RAO, 6),
            "alpha_in": round((alpha_in or 0) / RAO, 4),
            "alpha_out": round((alpha_out or 0) / RAO, 4),
            "volume_tao": round((volume or 0) / RAO, 4),
            "mechanisms": int.from_bytes(_mech[:2], "little") if _mech else None,
            "owner": ss58(_own[:32]) if len(_own) >= 32 else None,
            "slip10": None,
        })
    # SubnetMovingPrice is stored on a different scale (~4.3x) -> normalise by the network median
    _ratios = sorted(r["price_tao"] / r["moving_price_tao"]
                     for r in rows if r.get("moving_price_tao"))
    if _ratios:
        _med = _ratios[len(_ratios) // 2]
        for r in rows:
            mp = r.get("moving_price_tao") or 0
            r["moving_price_norm"] = round(mp * _med, 8) if mp else None
    rows.sort(key=lambda r: r["market_cap_tao"], reverse=True)
    # depth impact: from the reserve for every subnet (constant product), no RPC, fast
    for r in rows:
        r["slip10"] = impact_from_reserve(r["reserve_tao"], 10.0)
        r["slip_source"] = "amm"
    # the chain's own simulation is only used as a cross-check (largest N subnets)
    if with_slippage and slip_top:
        for i, r in enumerate(rows[:slip_top]):
            if not r["netuid"]:
                continue
            sim = slippage(ch, r["netuid"], 10, spot=r["price_tao"])
            r["sim_markup_pct"] = sim["impact_pct"]
            r["sim_price_tao"] = round(sim["implied_price"], 8) if sim.get("implied_price") else None
            if pace and i + 1 < slip_top:
                time.sleep(pace)
    return {"block": ch.block(), "ts": int(time.time()), "count": len(rows), "rows": rows}
