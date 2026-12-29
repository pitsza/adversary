"""Yuma-lite: an open simulator that attacks a subnet's incentive mechanism.

The point is to answer a subnet owner's question, *how gameable is my mechanism?*,
**in money**. For every attack it reports:

    captured emission share  ·  cost of the attack  ·  ROI  ·  how much honest
    miners get diluted (%)

Model (a simplified Bittensor Yuma consensus, assumptions are listed in README):
1. Validator weight: `w[v][m] ∝ quality_m ^ gamma` (gamma = discrimination sharpness).
2. Miner incentive: stake-weighted consensus -> miner share `share_i`.
3. Emission split: 41% miners · 41% validators · 18% subnet owner.
4. Cost: `burn_tao` per fake UID plus, for validators, the opportunity cost of stake.

Attacks:
  sybil        register k low-quality UIDs and farm the miner emission
  copy         a validator copies the top validator's weights (paid work, no work done)
  cartel       m miners + 1 validator form a ring and only vote for each other
  freeride     a miner doing zero work collects a share under default weights
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

# Bittensor emission split (protocol constant)
MINER_SHARE = 0.41
VALIDATOR_SHARE = 0.41
OWNER_SHARE = 0.18


@dataclass
class Params:
    """Subnet hyperparameters plus the market data the simulator needs."""
    n_miners: int = 64
    n_validators: int = 16
    burn_tao: float = 0.05             # UID registration / burn cost
    alpha_price_tao: float = 0.005     # 1 alpha = ? TAO
    emission_tao_day: float = 20.0     # subnet emission per day, in TAO terms
    miner_quality_avg: float = 0.6     # mean quality of honest miners
    quality_dispersion: float = 0.25   # quality spread (std)
    gamma: float = 3.0                 # validator discrimination sharpness
    validator_stake_gini: float = 0.5  # stake inequality (0 = even, 1 = one hand)
    self_weight_allowed: bool = False  # can a miner hold its own stake weight
    copy_penalty: float = 0.0          # copy penalty (0-1): copier keeps share × (1-p)
    commit_reveal: bool = False        # commit-reveal enabled? (makes copying harder)
    immunity_blocks: int = 0           # new-UID immunity (blocks) -> 0 = none
    tempo_blocks: int = 360            # tempo (oy turu)
    assumed_stake_tao: float = 1000.0  # assumed size of a subnet validator stake (TAO)
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def _stake_vector(n: int, gini: float) -> list[float]:
    """Simple stake distribution with the requested Gini (sums to 1)."""
    if n <= 0:
        return []
    g = max(0.0, min(0.95, float(gini)))
    # geometric decay: the ratio rises with the gini coefficient
    r = 1.0 + 6.0 * g
    w = [r ** (-i) for i in range(n)]
    s = sum(w)
    return [x / s for x in w]


def _weights(qualities: list[float], gamma: float) -> list[float]:
    """Validator weight: quality^gamma, normalised (zero quality -> zero weight)."""
    g = max(0.1, float(gamma))
    raw = [(max(0.0, q) ** g) for q in qualities]
    s = sum(raw)
    if s <= 0:
        n = len(raw)
        return [1.0 / n] * n if n else []
    return [x / s for x in raw]


def _emission_value(emission_tao_day: float, days: float = 1.0) -> float:
    return float(emission_tao_day) * float(days)


def _roi(net_value: float, cost: float) -> float | None:
    if cost <= 0:
        return None
    return round((net_value - cost) / cost * 100, 1)


# ------------------------------------------------------------------- attacks
def attack_sybil(p: Params, k: int = 8) -> dict:
    """Register k fake UIDs (quality ~0) and farm the miner emission."""
    k = max(1, int(k))
    honest_q = [(p.miner_quality_avg + p.quality_dispersion * d)
                for d in (-1.2, -0.6, 0, 0.6, 1.2)]
    while len(honest_q) < p.n_miners:
        honest_q.append(p.miner_quality_avg)
    honest_q = honest_q[:p.n_miners]
    q = honest_q + [0.02] * k                       # fake miners do almost no work
    w = _weights(q, p.gamma)
    n_all = len(w)
    honest_share = sum(w[:p.n_miners])
    attacker_share = sum(w[p.n_miners:])
    # validators vote stake-weighted; every validator sees the same distribution
    miner_pool = _emission_value(p.emission_tao_day) * MINER_SHARE
    attacker_tao = miner_pool * attacker_share
    cost = k * p.burn_tao
    dilution = (attacker_share * 100)
    return {
        "attack": "sybil",
        "title": f"emission farming with {k} fake UIDs",
        "attacker_share_pct": round(attacker_share * 100, 2),
        "honest_share_pct": round(honest_share * 100, 2),
        "attacker_tao_day": round(attacker_tao, 4),
        "cost_tao": round(cost, 4),
        "roi_pct": _roi(attacker_tao, cost),
        "honest_dilution_pct": round(dilution, 2),
        "verdict": _verdict(attacker_tao, cost),
        "detail": {"n_uids": n_all, "gamma": p.gamma, "burn_tao": p.burn_tao},
    }


def attack_copy(p: Params, stake_share: float = 0.05) -> dict:
    """A validator copies the top validator's weights verbatim (no work done)."""
    stakes = _stake_vector(p.n_validators, p.validator_stake_gini)
    # the copier mirrors the largest validator, so it joins the same consensus
    copy_stake = max(1e-6, float(stake_share))
    # consensus reward is proportional to stake; copying earns the full dividend
    pen = 1.0 - (0.85 if (p.commit_reveal and p.copy_penalty <= 0) else p.copy_penalty)
    pen = max(0.0, min(1.0, pen))
    val_pool = _emission_value(p.emission_tao_day) * VALIDATOR_SHARE
    # copier stake share -> dividend share (copying costs zero quality effort)
    gained = val_pool * copy_stake * pen
    cost = copy_stake * p.assumed_stake_tao     # locked capital (opportunity cost)
    return {
        "attack": "copy",
        "title": f"validator weight copying (stake share {copy_stake*100:.0f}%)",
        "attacker_share_pct": round(copy_stake * pen * 100, 2),
        "attacker_tao_day": round(gained, 4),
        "cost_tao": round(cost, 4),
        # locked capital is not consumed, so the return is stated over a 365 day
        # horizon against the capital at risk, never against a single day
        "roi_pct": round(gained * 365 / cost * 100, 1) if cost > 0 else None,
        "apy_pct": round(gained * 365 / cost * 100, 1) if cost > 0 else None,
        "honest_dilution_pct": round(copy_stake * pen * 100, 2),
        "verdict": _verdict_apy(gained, cost, copy_stake, "copying"),
        "detail": {"commit_reveal": p.commit_reveal, "copy_penalty": p.copy_penalty},
    }


def attack_cartel(p: Params, m: int = 8, validator_stake: float = 0.15) -> dict:
    """m miners + 1 validator ring: they only vote for their own members."""
    m = max(2, int(m))
    # the cartel validator splits its whole stake evenly across its m members
    val_pool = _emission_value(p.emission_tao_day) * VALIDATOR_SHARE
    mine_pool = _emission_value(p.emission_tao_day) * MINER_SHARE
    # the cartel earns consensus weight equal to its stake share -> it takes
    # stake share × (all cartel votes going to its own members) from miners
    captured = mine_pool * max(0.0, min(1.0, validator_stake)) + val_pool * validator_stake
    cost = m * p.burn_tao + validator_stake * p.assumed_stake_tao
    return {
        "attack": "cartel",
        "title": f"cartel of {m} miners holding {validator_stake*100:.0f}% of stake",
        "attacker_share_pct": round(max(0.0, min(1.0, validator_stake)) * 100, 2),
        "attacker_tao_day": round(captured, 4),
        "cost_tao": round(cost, 4),
        "roi_pct": round(captured * 365 / cost * 100, 1) if cost > 0 else None,
        "apy_pct": round(captured * 365 / cost * 100, 1) if cost > 0 else None,
        "honest_dilution_pct": round(max(0.0, min(1.0, validator_stake)) * 100, 2),
        "verdict": _verdict_apy(captured, cost, validator_stake, "cartel"),
        "detail": {"m": m, "validator_stake": validator_stake},
    }


def attack_freeride(p: Params) -> dict:
    """A single UID doing zero work; it collects a share under uniform weights."""
    n = max(1, p.n_miners + 1)
    share = 1.0 / n
    miner_pool = _emission_value(p.emission_tao_day) * MINER_SHARE
    got = miner_pool * share
    cost = p.burn_tao
    return {
        "attack": "freeride",
        "title": "zero-work UID (uniform-weight assumption)",
        "attacker_share_pct": round(share * 100, 2),
        "attacker_tao_day": round(got, 4),
        "cost_tao": round(cost, 4),
        "roi_pct": _roi(got, cost),
        "honest_dilution_pct": round(share * 100, 2),
        "verdict": _verdict(got, cost),
        "detail": {"n_uids": n},
    }


def _verdict_apy(gain: float, cost: float, share: float = 0.0,
                 what: str = "copying") -> str:
    """For capital-hungry attacks, look at the annualised yield (APY).

    Cost here is locked capital, not a burn, so a one day gain against it would
    read as a catastrophic loss while the position is plainly profitable.
    The same 365 day horizon is used for the ROI field, so the two agree.
    """
    if cost <= 0:
        return "HIGH RISK: no capital cost at all"
    apy = gain * 365 / cost * 100
    if apy >= 100:
        return f"HIGH RISK: {what} yields {apy:.0f}% APY"
    if apy >= 30:
        return f"RISKY: {what} yields {apy:.0f}% APY"
    return f"resistant ({what} yields {apy:.0f}% APY)"


def _verdict(gain: float, cost: float) -> str:
    """If it is profitable, the mechanism is gameable."""
    if cost <= 0:
        return "HIGH RISK: no cost" if gain > 0 else "acceptable"
    ratio = gain / cost
    if ratio >= 3:
        return f"WEAK: attack is {ratio:.1f}× profitable"
    if ratio >= 1:
        return f"RISKY: attack is {ratio:.1f}× profitable"
    return f"RESISTANT: attack loses money (×{ratio:.2f})"


def run_all(p: Params, k: int = 8, m: int = 8, validator_stake: float = 0.15,
            stake_share: float = 0.05) -> dict:
    rows = [attack_sybil(p, k), attack_copy(p, stake_share),
            attack_cartel(p, m, validator_stake), attack_freeride(p)]
    score = 0.0
    for r in rows:
        # capital-hungry attacks are judged on their annualised yield (APY)
        apy = r.get("apy_pct")
        roi = r.get("roi_pct")
        if apy is not None:
            score += max(0.0, min(100.0, apy / 2.0))        # 200% APY is treated as full risk
        elif roi is not None:
            score += max(0.0, min(100.0, roi / 2.0))
        else:
            score += 25.0
    score = round(score / max(1, len(rows)), 1)
    return {"params": p.as_dict(), "attacks": rows, "attackability": score,
            "verdict": ("MECHANISM WEAK" if score >= 55 else
                        "attention" if score >= 30 else "resistant")}


# -------------------------------------------------------------- suggestions
def recommendations(p: Params, res: dict) -> list[str]:
    """Concrete, actionable suggestions based on the simulation result."""
    out = []
    sy = next(r for r in res["attacks"] if r["attack"] == "sybil")
    if (sy.get("roi_pct") or 0) >= 100:
        mult = max(2, int(math.ceil((sy["roi_pct"] or 100) / 100.0)) + 1)
        out.append(f"Raise the burn cost ≈{mult}× ({p.burn_tao:.3f} → "
                   f"{p.burn_tao * mult:.3f} TAO): Sybil ROI goes negative.")
    if p.gamma < 2.5:
        out.append("Raise validator discrimination (gamma) to 3.0+: low-quality "
                   "UIDs then lose voting weight exponentially.")
    if p.commit_reveal is False:
        out.append("Enable commit-reveal voting: it makes weight copying and "
                   "last-look attacks expensive.")
    if p.copy_penalty <= 0:
        out.append("Add a copy penalty (share × 0.2): copying validators lose dividends.")
    if p.immunity_blocks <= 0:
        out.append("Give new UIDs immunity (e.g. 7200 blocks): a fresh Sybil can no longer "
                   "capture emission right away, and the attack gets pricier.")
    if p.validator_stake_gini < 0.4:
        out.append("Validator stake is too evenly spread: one actor with 15% stake can "
                   "build a cartel easily. Diversify the stake base (delegation).")
    if not out:
        out.append("The mechanism holds up in simulation: keep the parameters, keep watching.")
    return out
