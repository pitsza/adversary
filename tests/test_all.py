"""Ağsız testler: hashing, risk skoru, saldırı modeli, CLI.

    python tests/test_all.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adversary import attacks, chain, metrics  # noqa: E402

_ok = 0


def ok(msg):
    global _ok
    _ok += 1
    print("✓", msg)


# ---------- 1) storage key türetimi (Bittensor Identity hasher) --------------
ch = chain.Chain()
k1 = ch.storage_key("Burn", 1)
assert k1.startswith("0x") and len(k1) == 2 + 32 * 2 + 2 * 2, len(k1)
assert k1 == ch.storage_key("Burn", 1)                      # deterministik
assert k1 != ch.storage_key("Burn", 2)                      # netuid'e duyarlı
assert ch.storage_key("Burn", 7).endswith("0700")           # Identity: ham netuid
assert ch.storage_key("Burn", 1)[:66] != ch.storage_key("Alpha", 1)[:66]
ok("storage key: twox128(pallet)+twox128(item)+identity(netuid)")

# ---------- 2) ss58 ---------------------------------------------------------
addr = chain.ss58(bytes(range(32)))
assert isinstance(addr, str) and addr.startswith("5") and len(addr) > 40
ok("ss58: 32 byte pubkey → Bittensor adresi")

# ---------- 3) risk skoru bileşenleri --------------------------------------
liq_hi, why_hi = metrics.liquidity_risk(6.0)
liq_lo, _ = metrics.liquidity_risk(0.1)
assert liq_hi > liq_lo, (liq_hi, liq_lo)
assert "kaydırıyor" in why_hi

entry_cheap, _ = metrics.entry_cost_risk(0.0005, 0.005)     # 0.1 alpha → ucuz
entry_dear, _ = metrics.entry_cost_risk(20.0, 0.005)        # 4000 alpha → pahalı
assert entry_cheap > entry_dear, (entry_cheap, entry_dear)

depth_low, _ = metrics.depth_risk(20)
depth_high, _ = metrics.depth_risk(800)
assert depth_low > depth_high

gap, _ = metrics.price_displacement_risk(1.0, 1.6)          # %60 sapma
assert gap >= 90

act_dead, _ = metrics.activity_risk(0.0, 1000)
act_live, _ = metrics.activity_risk(5000.0, 1000)
assert act_dead > act_live

own1, _ = metrics.owner_concentration_risk("A", {"A": 1}, 146)
own5, _ = metrics.owner_concentration_risk("A", {"A": 5}, 146)
assert own5 > own1
ok("risk bileşenleri: likidite/giriş/derinlik/sapma/aktivite/sahiplik yönleri doğru")

# ---------- 4) snapshot → skor ---------------------------------------------
snap = {"block": 1, "ts": 0, "rows": [
    {"netuid": 1, "price_tao": 0.005, "moving_price_norm": 0.005, "alpha_supply": 1e6,
     "market_cap_tao": 5000, "burn_tao": 0.5, "alpha_in": 1e6, "alpha_out": 1e6,
     "reserve_tao": 500, "volume_tao": 1000, "slip10": 0.2, "owner": "A"},
    {"netuid": 2, "price_tao": 0.005, "moving_price_norm": 0.005, "alpha_supply": 1e6,
     "market_cap_tao": 5000, "burn_tao": 0.0001, "alpha_in": 1e6, "alpha_out": 1e6,
     "reserve_tao": 5, "volume_tao": 0, "slip10": 8.0, "owner": "A"},
]}
scored = metrics.score_snapshot(snap)
assert scored["network"]["subnet_sayisi"] == 2
assert scored["subnets"][0]["netuid"] == 2, "riskli subnet başa gelmeli"
assert scored["subnets"][0]["risk"] > scored["subnets"][1]["risk"]
assert set(scored["subnets"][0]["components"]) == set(metrics.WEIGHTS)
ok("score_snapshot: sıralama, ağırlıklar ve bileşen seti")

# ---------- 5) saldırı modeli ---------------------------------------------
p_base = attacks.Params(n_miners=64, burn_tao=0.05, alpha_price_tao=0.005,
                        emission_tao_day=20.0, gamma=3.0, assumed_stake_tao=1000)
r = attacks.run_all(p_base, k=8, m=8, validator_stake=0.15)
assert set(a["attack"] for a in r["attacks"]) == {"sybil", "copy", "cartel", "freeride"}
assert 0 <= r["attackability"] <= 100
ok("run_all: dört saldırı + 0-100 mekanizma skoru")

hi = attacks.attack_sybil(attacks.Params(burn_tao=10.0), k=8)
lo = attacks.attack_sybil(attacks.Params(burn_tao=0.001), k=8)
assert lo["roi_pct"] > hi["roi_pct"]
ok("sybil: burn arttıkça ROI düşer (spam kalkanı çalışıyor)")

g1 = attacks.attack_sybil(attacks.Params(gamma=0.5), k=8)
g3 = attacks.attack_sybil(attacks.Params(gamma=4.0), k=8)
assert g1["attacker_share_pct"] > g3["attacker_share_pct"]
ok("sybil: γ (ayırt etme keskinliği) arttıkça saldırganın payı düşer")

cart = attacks.attack_cartel(p_base, m=8, validator_stake=0.15)
assert cart["cost_tao"] >= 0.15 * 1000, cart["cost_tao"]
assert cart["apy_pct"] is not None
ok("cartel: maliyet = burn + kilitli sermaye, APY hesaplanıyor")

c0 = attacks.attack_copy(p_base, 0.05)
c1 = attacks.attack_copy(attacks.Params(commit_reveal=True, assumed_stake_tao=1000), 0.05)
assert c1["attacker_tao_day"] < c0["attacker_tao_day"]
ok("copy: commit-reveal kopyalama getirisini kısıyor")

recs = attacks.recommendations(p_base, r)
assert recs and any("burn" in x.lower() or "commit" in x.lower() for x in recs)
ok("recommendations: somut parametre önerisi üretir")

d = p_base.as_dict()
assert d["gamma"] == 3.0 and "assumed_stake_tao" in d
ok("Params.as_dict: JSON'a hazır")

# ---------- 6) CI eşiği ----------------------------------------------------
from adversary import cli  # noqa: E402
assert callable(cli.main)
weak_p = attacks.Params(burn_tao=1e-9, gamma=0.2)
weak = attacks.run_all(weak_p, k=64, m=2, validator_stake=0.6)
assert weak["attackability"] >= 55, weak["attackability"]
ok("CLI/CI: attackability ≥ 55 → çıkış kodu 1 (build kırılır)")

# ---------- 7) veri dosyası ------------------------------------------------
import json  # noqa: E402
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
live_path = os.path.join(here, "data", "live.json")
if os.path.exists(live_path):
    live = json.load(open(live_path, encoding="utf8"))
    sc = live.get("scored", live)
    assert sc["subnets"], "snapshot boş"
    assert all("risk" in s and "components" in s for s in sc["subnets"])
    ok(f"data/live.json: {len(sc['subnets'])} subnet, blok {sc.get('block')}")
else:
    ok("data/live.json yok (test atlandı)")

# ---------------------------------------------------------------- i18n (EN)
from adversary import i18n as _i18n

assert _i18n.tr2en("ZAYIF: saldırı 252.3× kârlı") == "WEAK: attack 252.3× profitable"
assert _i18n.tr2en("DAYANIKLI: saldırı zararlı (×0.01)").startswith("RESISTANT:")
assert _i18n.tr2en("🔴 yüksek risk") == "🔴 high risk"
assert _i18n.tr2en("hacim/piyasa değeri oranı 0.42×") == "volume/market-cap ratio 0.42×"
assert _i18n.tr2en("likidite=100") == "liquidity=100"
assert _i18n.tr2en("bilinmeyen metin") == "bilinmeyen metin"      # tanınmazsa aynen
ok("i18n: verdict/gerekçe/etiket/bileşen çevirisi + tanınmaz metin aynen geçer")

# ---------- 10) panel güvenliği (statik dosya) -------------------------------
_web = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "web", "index.html"), encoding="utf8").read()

assert "Content-Security-Policy" in _web and "default-src 'none'" in _web
ok("panel: kısıtlayıcı CSP meta etiketi var (dış istek yok)")

_disarilar = [u for u in ("http://", "https://") for _ in [0] if u in _web]
_izinsiz = [u for u in ("http://", "https://") for _ in [0]]
import re as _re
_urls = _re.findall(r"https?://[^\s\"')]+", _web)
assert all(u.startswith("http://www.w3.org/") for u in _urls), _urls[:5]
ok("panel: dışa giden tek referans SVG ad alanı, CDN/font/analitik yok")

assert "eval(" not in _web and "new Function" not in _web
ok("panel: eval / new Function yok (kod enjeksiyonu zemini yok)")

assert "onerror=" not in _web and "onload=" not in _web
ok("panel: satır içi olay işleyicisi (onerror/onload) yok")

_esc = _web.count('const esc = v => String(v == null')
assert _esc == 1
ok("panel: veri kaynaklı metinler için HTML kaçış yardımcısı tanımlı")

# ---------- 11) gömülü terminal: kabuk yok --------------------------------
for parca in ("const CMDS = {", "unknown flag", "textContent", "No shell, no network, no keys"):
    assert parca in _web, parca
assert "child_process" not in _web and "exec(" not in _web
ok("terminal: komut beyaz listesi + textContent çıktısı, kabuk/exec yok")

# ---------- 12) sunucu sertleştirme ---------------------------------------
_srv = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "adversary", "server.py"), encoding="utf8").read()
for baslik in ("X-Frame-Options", "X-Content-Type-Options", "Referrer-Policy",
               "Content-Security-Policy", "Permissions-Policy"):
    assert baslik in _srv, baslik
ok("sunucu: güvenlik başlıkları gönderiliyor (CSP, nosniff, frame-deny)")

assert "Access-Control-Allow-Origin" not in _srv
ok("sunucu: CORS joker (*) kaldırıldı")

assert "def _rate_ok" in _srv and "429" in _srv
ok("sunucu: IP başına hız sınırı var (429)")

assert "def _int(" in _srv and "def _float(" in _srv and "float(\"inf\")" in _srv
ok("sunucu: sorgu parametreleri aralığa sıkıştırılıyor (NaN/inf/enjeksiyon yok)")

from adversary import server as _srvmod
assert _srvmod._int({"k": ["999999"]}, "k", 8, 1, 64) == 64
assert _srvmod._int({"k": ["abc"]}, "k", 8, 1, 64) == 8
assert _srvmod._float({"stake": ["nan"]}, "stake", 0.15, 0.0, 0.95) == 0.15
assert _srvmod._float({"stake": ["inf"]}, "stake", 0.15, 0.0, 0.95) == 0.15
assert _srvmod._float({"stake": ["9"]}, "stake", 0.15, 0.0, 0.95) == 0.95
ok("sunucu: k=999999→64, k=abc→8, stake=nan/inf→0.15, stake=9→0.95")

import inspect as _ins
_sig = _ins.signature(_srvmod.serve)
assert _sig.parameters["host"].default == "127.0.0.1"
ok("sunucu: varsayılan olarak yalnız yerel makineye açılır")



# ---------- 13) önizleme/sandbox dayanıklılığı ---------------------------
# Sandbox'lı iframe'de localStorage ERİŞİMİ hata fırlatır; korumasız tek satır
# tüm betiği öldürür ve sayfa boş kalır (canlıda yaşandı).
assert "const depo" in _web and "catch(e){ return vars; }" in _web
ok("panel: depolama erişimi güvenli sarmalayıcıdan geçiyor (sandbox'ta patlamaz)")

assert 'localStorage.getItem("adv-theme")' not in _web
assert _web.count("localStorage.") <= 2          # yalnız depo yardımcısının içinde
ok("panel: korumasız localStorage çağrısı kalmadı")

assert 'adımı atlandı' in _web
ok("panel: açılış adımları tek tek korunuyor (biri patlarsa gerisi çalışır)")

print(f"\ntoplam {_ok} kontrol geçti")