"""Explainable subnet risk score computed from chain data.

Every component is a 0-100 number **with a written reason**. The point is not a
black box: a subnet owner should be able to read, line by line, why their score
is what it is.

The six components and their weights:

    liquidity   0.26   price impact of a 10 TAO exit
    entry_cost  0.22   cost of registering a UID (the Sybil shield)
    depth       0.16   pool reserve (how easily price can be pushed)
    slippage    0.12   spot price vs EMA (stale or manipulated price)
    activity    0.14   volume / market cap (is the subnet actually used?)
    ownership   0.10   how many subnets the same wallet runs
"""
from __future__ import annotations

import math
from statistics import median


def _clip(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, float(x)))


# ----------------------------------------------------------------- components
def liquidity_risk(slip_pct: float | None, reserve_tao: float | None = None
                   ) -> tuple[float, str]:
    """How much (%) does a 10 TAO sell move the price -> exit liquidity.

    When the chain simulation has no answer we fall back to the constant-product
    estimate (10 TAO / pool reserve) and the reason says it is an **estimate**.
    """
    est = False
    if slip_pct is None:
        if not reserve_tao:
            return 60.0, "no liquidity data (pool reserve unreadable either)"
        slip_pct = 10.0 / max(1e-9, reserve_tao) * 100.0
        est = True
    s = abs(float(slip_pct))
    score = _clip(s / 5.0 * 100)         # 5% impact = full risk
    why = (f"10 TAO in/out moves the price by {s:.2f}%"
           + (" (deep pool)" if s < 0.5 else " (shallow pool — hard to exit)")
           + (" [from pool reserve, constant product]" if est else ""))
    return score, why


def entry_cost_risk(burn_tao: float, price_tao: float) -> tuple[float, str]:
    """How expensive is a UID registration? Cheap registration makes Sybils cheap."""
    if not burn_tao or not price_tao:
        return 50.0, "burn/price data missing"
    # burn expressed in alpha: how many alpha is it worth
    alpha_equiv = burn_tao / price_tao if price_tao else 0
    score = _clip(100 - min(100, alpha_equiv / 200 * 100))   # 200 alpha ~ safe
    why = (f"one UID costs {burn_tao:.4f} TAO (~{alpha_equiv:,.0f} alpha)"
           + (" — cheap for Sybils" if score > 60 else " — reasonable"))
    return score, why


def depth_risk(reserve_tao: float) -> tuple[float, str]:
    """Pool reserve (TAO): a shallow pool means a manipulable price."""
    if not reserve_tao:
        return 55.0, "pool reserve unreadable"
    score = _clip(100 - min(100, reserve_tao / 300 * 100))   # 300 TAO = deep
    why = (f"{reserve_tao:,.0f} TAO in the pool"
           + (" — shallow (price moves easily)" if score > 60 else " — reasonable depth"))
    return score, why


def price_displacement_risk(price: float, moving: float) -> tuple[float, str]:
    """How far has spot drifted from the EMA? (stale or manipulated price)"""
    if not price or not moving:
        return 40.0, "no EMA price yet"
    gap = abs(price - moving) / moving * 100
    score = _clip(gap / 30 * 100)                            # 30% drift = full risk
    why = f"spot {price:.6f} vs EMA {moving:.6f} ({gap:.2f}% drift)"
    return score, why


def activity_risk(volume: float, mcap: float) -> tuple[float, str]:
    """Volume / market cap: is the subnet actually being used? (log scale)"""
    if not mcap:
        return 50.0, "market cap not computable"
    turn = (volume / mcap) if mcap else 0
    score = _clip(100 - min(100, math.log10(1 + max(0.0, turn)) / 2 * 100))
    why = f"volume / market cap ratio {turn:.2f}×"
    return score, why


def owner_concentration_risk(owner: str | None, owner_counts: dict[str, int],
                             total: int) -> tuple[float, str]:
    """How many subnets does the same wallet run? (centralisation)"""
    if not owner:
        return 40.0, "no owner information"
    k = owner_counts.get(owner, 1)
    share = k / max(1, total)
    score = _clip(min(100, (k - 1) * 18 + share * 100))
    why = (f"this owner runs {k} subnets on the network"
           + (" — centralisation risk" if k >= 3 else ""))
    return score, why


WEIGHTS = {
    "liquidity": 0.26,         # price impact of a 10 TAO trade
    "entry_cost": 0.22,        # how expensive a UID is (the Sybil shield)
    "depth": 0.16,             # pool reserve (price manipulation)
    "activity": 0.14,          # volume / market cap
    "slippage": 0.12,          # spot vs EMA
    "ownership": 0.10,         # how many subnets the same owner runs
}


def score_subnet(row: dict, owner_counts: dict[str, int], total: int) -> dict:
    parts = {
        "liquidity": liquidity_risk(row.get("slip10"), row.get("reserve_tao")),
        "entry_cost": entry_cost_risk(row.get("burn_tao") or 0, row.get("price_tao") or 0),
        "depth": depth_risk(row.get("reserve_tao") or 0),
        "slippage": price_displacement_risk(
            row.get("price_tao") or 0,
            row.get("moving_price_norm") or row.get("moving_price_tao") or 0),
        "activity": activity_risk(row.get("volume_tao") or 0, row.get("market_cap_tao") or 0),
        "ownership": owner_concentration_risk(row.get("owner"), owner_counts, total),
    }
    total_score = sum(WEIGHTS[k] * v[0] for k, v in parts.items())
    label = ("🔴 high risk" if total_score >= 60 else
             "🟠 attention" if total_score >= 40 else "🟢 solid")
    findings = [f"{k}: {v[1]}" for k, v in sorted(parts.items(),
                                                 key=lambda kv: -kv[1][0])]
    return {
        "netuid": row["netuid"],
        "risk": round(total_score, 1),
        "label": label,
        "components": {k: round(v[0], 1) for k, v in parts.items()},
        "findings": findings,
    }


def score_snapshot(snap: dict) -> dict:
    """All subnets plus a network-wide summary."""
    rows = snap.get("rows") or []
    owner_counts: dict[str, int] = {}
    for r in rows:
        o = r.get("owner")
        if o:
            owner_counts[o] = owner_counts.get(o, 0) + 1
    scored = []
    for r in rows:
        s = score_subnet(r, owner_counts, len(rows))
        s["price_tao"] = r.get("price_tao")
        s["market_cap_tao"] = r.get("market_cap_tao")
        s["burn_tao"] = r.get("burn_tao")
        s["slip10"] = r.get("slip10")
        s["volume_tao"] = r.get("volume_tao")
        # extra fields used by the simulator and the detail panel
        s["reserve_tao"] = r.get("reserve_tao")
        s["alpha_out"] = r.get("alpha_out")
        s["reserve_alpha"] = r.get("reserve_alpha")
        s["owner"] = r.get("owner")
        s["mechanisms"] = r.get("mechanisms")
        s["moving_price_norm"] = r.get("moving_price_norm")
        s["slip10_est"] = r.get("slip10") is None
        scored.append(s)
    scored.sort(key=lambda x: -x["risk"])
    caps = [r.get("market_cap_tao") or 0 for r in rows]
    net = {
        "subnet_count": len(rows),
        "total_market_cap_tao": round(sum(caps), 2),
        "median_market_cap_tao": round(median(caps), 2) if caps else 0,
        "riskiest": scored[0]["netuid"] if scored else None,
        "solid_count": sum(1 for s in scored if s["risk"] < 40),
        "attention_count": sum(1 for s in scored if 40 <= s["risk"] < 60),
        "high_risk_count": sum(1 for s in scored if s["risk"] >= 60),
        "largest_owner_subnets": max(owner_counts.values()) if owner_counts else 0,
        "unique_owners": len(owner_counts),
        "median_burn_tao": round(median([r.get("burn_tao") or 0 for r in rows]), 6) if rows else 0,
        "cheap_registration_count": sum(1 for r in rows if (r.get("burn_tao") or 0) < 0.001),
        "median_reserve_tao": round(median([r.get("reserve_tao") or 0 for r in rows]), 2) if rows else 0,
    }
    return {"block": snap.get("block"), "ts": snap.get("ts"),
            "network": net, "subnets": scored}
