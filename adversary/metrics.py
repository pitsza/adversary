"""Zincir verisinden açıklanabilir subnet risk skoru.

Her bileşen 0-100 arası ve **neden** öyle olduğu yazılı. Amaç kara kutu değil:
subnet sahibi "skorum neden 72?" sorusunun cevabını satır satır görsün.
"""
from __future__ import annotations

import math
from statistics import median


def _clip(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _pct_rank(values: list[float], v: float) -> float:
    if not values:
        return 0.0
    less = sum(1 for x in values if x < v)
    return less / len(values) * 100.0


# --------------------------------------------------------------------- bileşenler
def liquidity_risk(slip_pct: float | None, reserve_tao: float | None = None
                   ) -> tuple[float, str]:
    """10 TAO'luk satışın fiyatı kaç % bozuyor → çıkış likiditesi.

    Zincir simülasyonu cevap vermezse sabit-çarpım tahmini kullanılır
    (10 TAO / havuz rezervi) ve bunun **tahmin** olduğu yazılır.
    """
    est = False
    if slip_pct is None:
        if not reserve_tao:
            return 60.0, "likidite verisi yok (havuz rezervi de okunamadı)"
        slip_pct = 10.0 / max(1e-9, reserve_tao) * 100.0
        est = True
    s = abs(float(slip_pct))
    score = _clip(s / 5.0 * 100)         # %5 etki = tam risk
    why = (f"10 TAO ile giriş/çıkış fiyatı %{s:.2f} kaydırıyor"
           + (" (derin havuz)" if s < 0.5 else " (sığ havuz — çıkış zor)")
           + (" [havuz rezervinden, sabit çarpım]" if est else ""))
    return score, why


def entry_cost_risk(burn_tao: float, price_tao: float) -> tuple[float, str]:
    """UID kaydı ne kadar pahalı? Ucuzsa Sybil ucuzlar."""
    if not burn_tao or not price_tao:
        return 50.0, "burn/fiyat verisi eksik"
    # burn'ün alpha karşılığı: kaç alpha değerinde
    alpha_equiv = burn_tao / price_tao if price_tao else 0
    score = _clip(100 - min(100, alpha_equiv / 200 * 100))   # 200 alpha ≈ güvenli
    why = (f"1 UID kaydı {burn_tao:.4f} TAO (≈{alpha_equiv:,.0f} alpha)"
           + (" — Sybil için ucuz" if score > 60 else " — makul"))
    return score, why


def depth_risk(reserve_tao: float) -> tuple[float, str]:
    """Havuz rezervi (TAO): sığ havuz = manipülasyona açık fiyat."""
    if not reserve_tao:
        return 55.0, "havuz rezervi okunamadı"
    score = _clip(100 - min(100, reserve_tao / 300 * 100))   # 300 TAO = derin
    why = (f"havuzda {reserve_tao:,.0f} TAO rezerv"
           + (" — sığ (fiyat kolay oynar)" if score > 60 else " — makul derinlik"))
    return score, why


def price_displacement_risk(price: float, moving: float) -> tuple[float, str]:
    """Spot fiyat EMA'dan ne kadar koptu? (bayat/manipüle fiyat göstergesi)"""
    if not price or not moving:
        return 40.0, "EMA fiyatı yok"
    gap = abs(price - moving) / moving * 100
    score = _clip(gap / 30 * 100)                            # %30 sapma = tam risk
    why = f"spot {price:.6f} vs EMA {moving:.6f} (%{gap:.2f} sapma)"
    return score, why


def activity_risk(volume: float, mcap: float) -> tuple[float, str]:
    """Hacim / piyasa değeri: subnet gerçekten kullanılıyor mu? (log ölçek)"""
    if not mcap:
        return 50.0, "piyasa değeri hesaplanamadı"
    turn = (volume / mcap) if mcap else 0
    score = _clip(100 - min(100, math.log10(1 + max(0.0, turn)) / 2 * 100))
    why = f"hacim/piyasa değeri oranı {turn:.2f}×"
    return score, why


def owner_concentration_risk(owner: str | None, owner_counts: dict[str, int],
                             total: int) -> tuple[float, str]:
    """Aynı cüzdan kaç subneti yönetiyor? (merkezîleşme)"""
    if not owner:
        return 40.0, "sahip bilgisi yok"
    k = owner_counts.get(owner, 1)
    share = k / max(1, total)
    score = _clip(min(100, (k - 1) * 18 + share * 100))
    why = (f"bu sahip ağda {k} subnet yönetiyor"
           + (" — merkezîleşme riski" if k >= 3 else ""))
    return score, why


WEIGHTS = {
    "likidite": 0.26,          # 10 TAO'luk işlemin fiyat etkisi
    "giris_maliyeti": 0.22,    # UID kaydı ne kadar pahalı (Sybil kalkanı)
    "derinlik": 0.16,          # havuz rezervi (fiyat manipülasyonu)
    "aktivite": 0.14,          # hacim / piyasa değeri
    "fiyat_sapmasi": 0.12,     # spot vs EMA
    "sahiplik": 0.10,          # aynı sahip kaç subnet yönetiyor
}


def score_subnet(row: dict, owner_counts: dict[str, int], total: int) -> dict:
    parts = {
        "likidite": liquidity_risk(row.get("slip10"), row.get("reserve_tao")),
        "giris_maliyeti": entry_cost_risk(row.get("burn_tao") or 0, row.get("price_tao") or 0),
        "derinlik": depth_risk(row.get("reserve_tao") or 0),
        "fiyat_sapmasi": price_displacement_risk(
            row.get("price_tao") or 0,
            row.get("moving_price_norm") or row.get("moving_price_tao") or 0),
        "aktivite": activity_risk(row.get("volume_tao") or 0, row.get("market_cap_tao") or 0),
        "sahiplik": owner_concentration_risk(row.get("owner"), owner_counts, total),
    }
    total_score = sum(WEIGHTS[k] * v[0] for k, v in parts.items())
    label = ("🔴 yüksek risk" if total_score >= 60 else
             "🟠 dikkat" if total_score >= 40 else "🟢 sağlam")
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
    """Tüm subnetler + ağ geneli özet."""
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
        # simülatör ve detay paneli için ek alanlar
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
        "subnet_sayisi": len(rows),
        "toplam_piyasa_degeri_tao": round(sum(caps), 2),
        "medyan_piyasa_degeri_tao": round(median(caps), 2) if caps else 0,
        "en_riskli": scored[0]["netuid"] if scored else None,
        "saglam_sayisi": sum(1 for s in scored if s["risk"] < 40),
        "dikkat_sayisi": sum(1 for s in scored if 40 <= s["risk"] < 60),
        "riskli_sayisi": sum(1 for s in scored if s["risk"] >= 60),
        "tek_sahip_subnet_sayisi": max(owner_counts.values()) if owner_counts else 0,
        "benzersiz_sahip": len(owner_counts),
        "medyan_burn_tao": round(median([r.get("burn_tao") or 0 for r in rows]), 6) if rows else 0,
        "ucuz_kayit_sayisi": sum(1 for r in rows if (r.get("burn_tao") or 0) < 0.001),
        "medyan_rezerv_tao": round(median([r.get("reserve_tao") or 0 for r in rows]), 2) if rows else 0,
    }
    return {"block": snap.get("block"), "ts": snap.get("ts"),
            "network": net, "subnets": scored}
