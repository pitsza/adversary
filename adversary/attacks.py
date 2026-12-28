"""Yuma-lite: subnet teşvik mekanizmasını saldırıya uğratan açık bir simülatör.

Amaç: bir subnet sahibinin "benim mekanizmam oyuna ne kadar açık?" sorusuna
**para cinsinden** cevap vermek. Her saldırı için:

    yakalanan pay (emission %)  ·  saldırı maliyeti  ·  ROI  ·  dürüst madencinin
    seyrelmesi (%)

Model (Bittensor Yuma konsensüsünün sadeleştirilmiş hâli — varsayımlar README'de):
1. Validator oyu: `w[v][m] ∝ kalite_m ^ gama` (gama = ayırt etme keskinliği).
2. Madenci teşviki: stake-ağırlıklı konsensüs → madenci payı `share_i`.
3. Emisyon bölüşümü: %41 madenci · %41 validator · %18 subnet sahibi.
4. Maliyet: her sahte UID için `burn_tao` + (validator için) stake fırsat maliyeti.

Saldırılar:
  sybil        – k adet düşük kaliteli UID kaydettir, emisyonu sömür
  copy         – validator, en iyi validator'ın oylarını kopyalar (iş yapmadan pay)
  cartel       – m madenci + 1 validator halka kurup yalnız birbirine oy verir
  freeride     – sıfır iş yapan madenci, varsayılan oylarla pay kapar
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

# Bittensor emisyon bölüşümü (protokol sabiti)
MINER_SHARE = 0.41
VALIDATOR_SHARE = 0.41
OWNER_SHARE = 0.18


@dataclass
class Params:
    """Subnet hiperparametreleri + piyasa verisi."""
    n_miners: int = 64
    n_validators: int = 16
    burn_tao: float = 0.05             # UID kayıt/burn maliyeti
    alpha_price_tao: float = 0.005     # 1 alpha = ? TAO
    emission_tao_day: float = 20.0     # subnetin günlük TAO karşılığı emisyonu
    miner_quality_avg: float = 0.6     # dürüst madencilerin ortalama kalitesi
    quality_dispersion: float = 0.25   # kalite dağılımı (std)
    gamma: float = 3.0                 # validator ayırt etme keskinliği
    validator_stake_gini: float = 0.5  # validator stake eşitsizliği (0=eşit,1=tek elde)
    self_weight_allowed: bool = False  # madenci kendi oyuna sahip olabiliyor mu
    copy_penalty: float = 0.0          # kopya oy cezası (0-1): kopyalayanın payı × (1-p)
    commit_reveal: bool = False        # commit-reveal açık mı (kopyalamayı zorlaştırır)
    immunity_blocks: int = 0           # yeni UID koruması (blok) → 0 = yok
    tempo_blocks: int = 360            # tempo (oy turu)
    assumed_stake_tao: float = 1000.0  # subnet validator stake büyüklüğü varsayımı (TAO)
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def _stake_vector(n: int, gini: float) -> list[float]:
    """Gini katsayısına yakın basit stake dağılımı (toplam 1)."""
    if n <= 0:
        return []
    g = max(0.0, min(0.95, float(gini)))
    # geometrik azalma: r, gini ile artar
    r = 1.0 + 6.0 * g
    w = [r ** (-i) for i in range(n)]
    s = sum(w)
    return [x / s for x in w]


def _weights(qualities: list[float], gamma: float) -> list[float]:
    """Validator oyu: kalite^gama, normalize (sıfır kalite → sıfır oy)."""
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


# --------------------------------------------------------------------------- saldırılar
def attack_sybil(p: Params, k: int = 8) -> dict:
    """k sahte UID (kalite≈0) kaydedip madenci emisyonunu sömürme."""
    k = max(1, int(k))
    honest_q = [(p.miner_quality_avg + p.quality_dispersion * d)
                for d in (-1.2, -0.6, 0, 0.6, 1.2)]
    while len(honest_q) < p.n_miners:
        honest_q.append(p.miner_quality_avg)
    honest_q = honest_q[:p.n_miners]
    q = honest_q + [0.02] * k                       # sahte madenciler neredeyse iş yapmıyor
    w = _weights(q, p.gamma)
    n_all = len(w)
    honest_share = sum(w[:p.n_miners])
    attacker_share = sum(w[p.n_miners:])
    # validators stake-ağırlıklı oy veriyor; hepsi aynı dağılımı görüyor (basit varsayım)
    miner_pool = _emission_value(p.emission_tao_day) * MINER_SHARE
    attacker_tao = miner_pool * attacker_share
    cost = k * p.burn_tao
    dilution = (attacker_share * 100)
    return {
        "attack": "sybil",
        "baslik": f"{k} sahte UID ile emisyon sömürüsü",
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
    """Validator, en iyi validator'ın oylarını aynen kopyalar (iş yapmaz)."""
    stakes = _stake_vector(p.n_validators, p.validator_stake_gini)
    # kopyalayan validator, ilk (en büyük) validator'ın oyunu kopyalar → aynı konsensüs
    copy_stake = max(1e-6, float(stake_share))
    # konsensüs ödülü stake ile orantılı; kopyalama sayesinde tam dividend alır
    pen = 1.0 - (0.85 if (p.commit_reveal and p.copy_penalty <= 0) else p.copy_penalty)
    pen = max(0.0, min(1.0, pen))
    val_pool = _emission_value(p.emission_tao_day) * VALIDATOR_SHARE
    # kopyalayanın stake payı → dividend payı (kopyalama ile kalite maliyeti 0)
    gained = val_pool * copy_stake * pen
    cost = copy_stake * p.assumed_stake_tao     # kilitli sermaye (fırsat maliyeti)
    return {
        "attack": "copy",
        "baslik": f"Validator oy kopyalama (stake payı %{copy_stake*100:.0f})",
        "attacker_share_pct": round(copy_stake * pen * 100, 2),
        "attacker_tao_day": round(gained, 4),
        "cost_tao": round(cost, 4),
        "roi_pct": None if cost <= 0 else _roi(gained, cost),
        "apy_pct": round(gained * 365 / cost * 100, 1) if cost > 0 else None,
        "honest_dilution_pct": round(copy_stake * pen * 100, 2),
        "verdict": _verdict_apy(gained, cost, copy_stake),
        "detail": {"commit_reveal": p.commit_reveal, "copy_penalty": p.copy_penalty},
    }


def attack_cartel(p: Params, m: int = 8, validator_stake: float = 0.15) -> dict:
    """m madenci + 1 validator halka: yalnız kendi üyelerine oy."""
    m = max(2, int(m))
    # kartel validator'ı stake'inin tamamını m üyeye eşit dağıtır
    val_pool = _emission_value(p.emission_tao_day) * VALIDATOR_SHARE
    mine_pool = _emission_value(p.emission_tao_day) * MINER_SHARE
    # kartel, kendi stake payı kadar konsensüs ağırlığı kazanır → madenci havuzundan
    # stake payı × (kartel oylarının tamamı kendi üyelerine gitmesi) kadar pay alır
    captured = mine_pool * max(0.0, min(1.0, validator_stake)) + val_pool * validator_stake
    cost = m * p.burn_tao + validator_stake * p.assumed_stake_tao
    return {
        "attack": "cartel",
        "baslik": f"{m} madenci + %{validator_stake*100:.0f} stake ile kartel",
        "attacker_share_pct": round(max(0.0, min(1.0, validator_stake)) * 100, 2),
        "attacker_tao_day": round(captured, 4),
        "cost_tao": round(cost, 4),
        "roi_pct": _roi(captured, cost),
        "apy_pct": round(captured * 365 / cost * 100, 1) if cost > 0 else None,
        "honest_dilution_pct": round(max(0.0, min(1.0, validator_stake)) * 100, 2),
        "verdict": _verdict(captured, cost),
        "detail": {"m": m, "validator_stake": validator_stake},
    }


def attack_freeride(p: Params) -> dict:
    """Sıfır iş yapan tek UID; varsayılan (uniform) oylarda pay kapar."""
    n = max(1, p.n_miners + 1)
    share = 1.0 / n
    miner_pool = _emission_value(p.emission_tao_day) * MINER_SHARE
    got = miner_pool * share
    cost = p.burn_tao
    return {
        "attack": "freeride",
        "baslik": "Sıfır iş yapan UID (uniform oy varsayımı)",
        "attacker_share_pct": round(share * 100, 2),
        "attacker_tao_day": round(got, 4),
        "cost_tao": round(cost, 4),
        "roi_pct": _roi(got, cost),
        "honest_dilution_pct": round(share * 100, 2),
        "verdict": _verdict(got, cost),
        "detail": {"n_uids": n},
    }


def _verdict_apy(gain: float, cost: float, share: float) -> str:
    """Sermaye gerektiren saldırılarda yıllık getiriye (APY) bak."""
    if cost <= 0:
        return "YÜKSEK RİSK: sermaye maliyeti yok"
    apy = gain * 365 / cost * 100
    if apy >= 100:
        return f"YÜKSEK RİSK: kopyalama %{apy:.0f} APY getiriyor"
    if apy >= 30:
        return f"RİSKLİ: kopyalama %{apy:.0f} APY"
    return f"dayanıklı (kopyalama %{apy:.0f} APY)"


def _verdict(gain: float, cost: float) -> str:
    """Kârlıysa mekanizma oyuna açık."""
    if cost <= 0:
        return "YÜKSEK RİSK: maliyet yok" if gain > 0 else "kabul edilebilir"
    ratio = gain / cost
    if ratio >= 3:
        return f"ZAYIF: saldırı {ratio:.1f}× kârlı"
    if ratio >= 1:
        return f"RİSKLİ: saldırı {ratio:.1f}× kârlı"
    return f"DAYANIKLI: saldırı zararlı (×{ratio:.2f})"


def run_all(p: Params, k: int = 8, m: int = 8, validator_stake: float = 0.15,
            stake_share: float = 0.05) -> dict:
    rows = [attack_sybil(p, k), attack_copy(p, stake_share),
            attack_cartel(p, m, validator_stake), attack_freeride(p)]
    score = 0.0
    for r in rows:
        # sermaye gerektiren saldırılarda yıllık getiri (APY) bakılır
        apy = r.get("apy_pct")
        roi = r.get("roi_pct")
        if apy is not None:
            score += max(0.0, min(100.0, apy / 2.0))        # %200 APY = tam risk
        elif roi is not None:
            score += max(0.0, min(100.0, roi / 2.0))
        else:
            score += 25.0
    score = round(score / max(1, len(rows)), 1)
    return {"params": p.as_dict(), "attacks": rows, "attackability": score,
            "verdict": ("MEKANİZMA ZAYIF" if score >= 55 else
                        "dikkat" if score >= 30 else "dayanıklı")}


# ------------------------------------------------------------------ öneriler
def recommendations(p: Params, res: dict) -> list[str]:
    """Simülasyon sonucuna göre somut, uygulanabilir öneriler."""
    out = []
    sy = next(r for r in res["attacks"] if r["attack"] == "sybil")
    if (sy.get("roi_pct") or 0) >= 100:
        mult = max(2, int(math.ceil((sy["roi_pct"] or 100) / 100.0)) + 1)
        out.append(f"Burn maliyetini ≈{mult}× artır ({p.burn_tao:.3f} → "
                   f"{p.burn_tao * mult:.3f} TAO): Sybil ROI negatife iner.")
    if p.gamma < 2.5:
        out.append("Validator ayırt etme keskinliğini (gama) 3.0+ yap: düşük kaliteli "
                   "UID'lerin oy ağırlığı üstel olarak düşer.")
    if p.commit_reveal is False:
        out.append("Commit-reveal oylamayı aç: oy kopyalama ve sondan bakma (last-look) "
                   "saldırısını pahalı hâle getirir.")
    if p.copy_penalty <= 0:
        out.append("Kopya oy cezası ekle (pay × 0.2): kopyalayan validator dividend kaybeder.")
    if p.immunity_blocks <= 0:
        out.append("Yeni UID'lere immunity (ör. 7200 blok) tanı: Sybil kaydı anında "
                   "emisyon kapamaz, maliyeti artar.")
    if p.validator_stake_gini < 0.4:
        out.append("Validator stake dağılımı çok eşit: tek aktörün %15 stake ile kartel "
                   "kurması kolay. Stake tabanı çeşitlendir (delegasyon kampanyası).")
    if not out:
        out.append("Mekanizma simülasyonda dayanıklı: parametreleri koru, izlemeye devam et.")
    return out
