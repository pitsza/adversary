"""Çıktı yerelleştirmesi / output localisation.

Kod tabanı Türkçe yazıldı (ekip dili), ama depo ve demo İngilizce sunuluyor.
Bu modül **yalnız sunum katmanını** çevirir: CLI'ın bastığı metinler, verdict
cümleleri, öneriler ve risk bileşeni gerekçeleri. Hesap/istatistik dokunulmaz.

    python -m adversary.cli scan --lang en
    ADVERSARY_LANG=en python -m adversary.cli attack --netuid 1

Çeviri "en iyi çaba"dır: tanınmayan bir metin aynen geçer (asla çökmez).
"""
from __future__ import annotations

import re

# --- bileşen adları -------------------------------------------------------
COMPONENTS = {
    "likidite": "liquidity",
    "giris_maliyeti": "entry_cost",
    "derinlik": "depth",
    "sapma": "slippage",
    "aktivite": "activity",
    "sahiplik": "ownership",
}

# --- etiketler ------------------------------------------------------------
LABELS = {
    "🔴 yüksek risk": "🔴 high risk",
    "🟠 dikkat": "🟠 attention",
    "🟢 sağlam": "🟢 solid",
    "MEKANİZMA ZAYIF": "MECHANISM WEAK",
}

# --- sabit cümleler -------------------------------------------------------
EXACT = {
    # tablo başlıkları / genel etiketler
    "etiket": "label",
    "10TAO etki": "10TAO impact",
    "en zayıf halka": "weakest link",
    # mekanizma verdict'leri
    "dikkat": "attention",
    "dayanıklı": "resistant",
    "kabul edilebilir": "acceptable",
    "YÜKSEK RİSK: maliyet yok": "HIGH RISK: no cost",
    "YÜKSEK RİSK: sermaye maliyeti yok": "HIGH RISK: no capital cost",
    # metrik gerekçeleri
    "likidite verisi yok (havuz rezervi de okunamadı)":
        "no liquidity data (pool reserve unreadable)",
    "burn/fiyat verisi eksik": "burn/price data missing",
    "havuz rezervi okunamadı": "pool reserve unreadable",
    "EMA fiyatı yok": "no EMA price",
    "piyasa değeri hesaplanamadı": "market cap not computable",
    "sahip bilgisi yok": "no owner data",
    # öneriler
    "Validator ayırt etme keskinliğini (gama) 3.0+ yap: düşük kaliteli "
    "UID'lerin oy ağırlığı üstel olarak düşer.":
        "Raise validator discrimination (gamma) to 3.0+: low-quality UIDs then lose "
        "vote weight exponentially.",
    "Commit-reveal oylamayı aç: oy kopyalama ve sondan bakma (last-look) "
    "saldırısını pahalı hâle getirir.":
        "Turn on commit-reveal voting: it makes weight copying and last-look "
        "attacks expensive.",
    "Kopya oy cezası ekle (pay × 0.2): kopyalayan validator dividend kaybeder.":
        "Add a copy penalty (weight × 0.2): copying validators forfeit dividends.",
    "Yeni UID'lere immunity (ör. 7200 blok) tanı: Sybil kaydı anında "
    "emisyon kapamaz, maliyeti artar.":
        "Grant immunity to new UIDs (e.g. 7200 blocks): Sybil registrations can no "
        "longer capture emission immediately, and the attack gets pricier.",
    "Validator stake dağılımı çok eşit: tek aktörün %15 stake ile kartel "
    "kurması kolay. Stake tabanı çeşitlendir (delegasyon kampanyası).":
        "Validator stake is very evenly spread: a single actor can build a cartel "
        "with 15% stake. Diversify the stake base (delegation campaign).",
    "Mekanizma simülasyonda dayanıklı: parametreleri koru, izlemeye devam et.":
        "The mechanism holds up in simulation: keep the parameters, keep watching.",
}

# --- kalıplar (regex → şablon) -------------------------------------------
PATTERNS: list[tuple[str, str]] = [
    # verdicts (attacks.py)
    (r"^ZAYIF: saldırı ([\d.]+)× kârlı$", "WEAK: attack {0}× profitable"),
    (r"^RİSKLİ: saldırı ([\d.]+)× kârlı$", "RISKY: attack {0}× profitable"),
    (r"^DAYANIKLI: saldırı zararlı \(×([\d.]+)\)$", "RESISTANT: attack unprofitable (×{0})"),
    (r"^YÜKSEK RİSK: kopyalama %(\d+) APY getiriyor$", "HIGH RISK: copying earns {0}% APY"),
    (r"^RİSKLİ: kopyalama %(\d+) APY$", "RISKY: copying {0}% APY"),
    (r"^dayanıklı \(kopyalama %(\d+) APY\)$", "resistant (copying {0}% APY)"),
    # burn önerisi
    (r"^Burn maliyetini ≈(\d+)× artır \(([\d.]+) → ([\d.]+) TAO\): Sybil ROI negatife iner\.$",
     "Raise the burn cost ≈{0}× ({1} → {2} TAO): Sybil ROI goes negative."),
    # metrik gerekçeleri
    (r"^10 TAO ile giriş/çıkış fiyatı %([\d.]+) kaydırıyor \(derin havuz\)$",
     "10 TAO entry/exit moves the price {0}% (deep pool)"),
    (r"^10 TAO ile giriş/çıkış fiyatı %([\d.]+) kaydırıyor \(sığ havuz — çıkış zor\)$",
     "10 TAO entry/exit moves the price {0}% (shallow pool — hard to exit)"),
    (r"^10 TAO ile giriş/çıkış fiyatı %([\d.]+) kaydırıyor \(derin havuz\) \[havuz rezervinden, sabit çarpım\]$",
     "10 TAO entry/exit moves the price {0}% (deep pool) [from pool reserve, constant product]"),
    (r"^10 TAO ile giriş/çıkış fiyatı %([\d.]+) kaydırıyor \(sığ havuz — çıkış zor\) \[havuz rezervinden, sabit çarpım\]$",
     "10 TAO entry/exit moves the price {0}% (shallow pool — hard to exit) "
     "[from pool reserve, constant product]"),
    (r"^1 UID kaydı ([\d.]+) TAO \(≈([\d,]+) alpha\) — Sybil için ucuz$",
     "1 UID registration {0} TAO (≈{1} alpha) — cheap for Sybil"),
    (r"^1 UID kaydı ([\d.]+) TAO \(≈([\d,]+) alpha\) — makul$",
     "1 UID registration {0} TAO (≈{1} alpha) — reasonable"),
    (r"^havuzda ([\d,]+) TAO rezerv — sığ \(fiyat kolay oynar\)$",
     "{0} TAO in the pool — shallow (price easily moved)"),
    (r"^havuzda ([\d,]+) TAO rezerv — makul derinlik$",
     "{0} TAO in the pool — reasonable depth"),
    (r"^spot ([\d.]+) vs EMA ([\d.]+) \(%([\d.]+) sapma\)$",
     "spot {0} vs EMA {1} ({2}% gap)"),
    (r"^hacim/piyasa değeri oranı ([\d.]+)×$", "volume/market-cap ratio {0}×"),
    (r"^bu sahip ağda (\d+) subnet yönetiyor — merkezîleşme riski$",
     "this owner controls {0} subnets — centralisation risk"),
    (r"^bu sahip ağda (\d+) subnet yönetiyor$", "this owner controls {0} subnets"),
]

_COMP = [(re.compile(re.escape(k)), v) for k, v in COMPONENTS.items()]


def tr2en(text: str) -> str:
    """Türkçe sunum metnini İngilizceye çevir (tanınmazsa aynen döner)."""
    if not text:
        return text
    s = str(text)
    if s in EXACT:
        return EXACT[s]
    if s in LABELS:
        return LABELS[s]
    for pat, rep in PATTERNS:
        m = re.match(pat, s)
        if m:
            return rep.format(*[g for g in m.groups()])
    # bileşen adları: "likidite=100" → "liquidity=100"
    for rx, en in _COMP:
        s = rx.sub(en, s)
    return s


def pick(lang: str | None) -> callable:
    """'en' → çevirici, aksi hâlde kimlik fonksiyonu."""
    return tr2en if (lang or "").lower().startswith("en") else (lambda x: x)
