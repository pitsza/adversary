"""Adversary CLI — subnet taraması ve saldırı simülasyonu.

    python -m adversary.cli scan                 # tüm ağ risk taraması (tablo)
    python -m adversary.cli scan --json out.json # JSON çıktı
    python -m adversary.cli attack --netuid 1 --k 8   # tek subnet saldırı raporu
    python -m adversary.cli serve                # web paneli (http://localhost:8080)
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import attacks, chain, i18n, metrics

# Sunum katmanı: --lang en ile tüm etiketler İngilizce (hesap değişmez)
_LANG = "tr"
_T = i18n.pick("tr")


def _table(scored: list[dict], limit: int = 15, t=None) -> str:
    t = t or _T
    out = [f"{'netuid':>6} {'risk':>6} {t('etiket'):<14} {'mcap TAO':>12} "
           f"{'burn TAO':>10} {t('10TAO etki'):>11}  {t('en zayıf halka')}"]
    for s in scored[:limit]:
        weak = max(s["components"].items(), key=lambda kv: kv[1])
        out.append(f"{s['netuid']:>6} {s['risk']:>6.1f} {t(s['label']):<14} "
                   f"{s.get('market_cap_tao', 0):>12,.1f} {s.get('burn_tao') or 0:>10.5f} "
                   f"{(s.get('slip10') if s.get('slip10') is not None else 0):>10.2f}%  "
                   f"{t(weak[0])}={weak[1]:.0f}")
    return "\n".join(out)


def cmd_scan(args) -> int:
    ch = chain.Chain()
    snap = chain.subnet_snapshot(ch, with_slippage=not args.fast,
                                 slip_top=args.slip_top)
    res = metrics.score_snapshot(snap)
    if args.json:
        with open(args.json, "w", encoding="utf8") as f:
            json.dump({"snapshot": snap, "scored": res}, f, ensure_ascii=False, indent=1)
        print(_T(f"yazıldı: {args.json}"))
    n = res["network"]
    if _LANG == "tr":
        print(f"Bittensor ağı · blok {res['block']} · {n['subnet_sayisi']} subnet")
        print(f"toplam piyasa değeri {n['toplam_piyasa_degeri_tao']:,.0f} TAO · "
              f"sağlam {n['saglam_sayisi']} / dikkat {n['dikkat_sayisi']} / "
              f"riskli {n['riskli_sayisi']}")
    else:
        print(f"Bittensor network · block {res['block']} · {n['subnet_sayisi']} subnets")
        print(f"total market cap {n['toplam_piyasa_degeri_tao']:,.0f} TAO · "
              f"solid {n['saglam_sayisi']} / attention {n['dikkat_sayisi']} / "
              f"high-risk {n['riskli_sayisi']}")
    print()
    print(_table(res["subnets"], args.limit))
    return 0


def cmd_attack(args) -> int:
    ch = chain.Chain()
    prices = chain.alpha_prices(ch)
    burn = ch.u64("Burn", args.netuid) or 0
    alpha_in = ch.u64("SubnetAlphaIn", args.netuid) or 0
    reserve = prices.get(args.netuid, 0.0) * (alpha_in / chain.RAO)
    p = attacks.Params(
        n_miners=args.miners, n_validators=args.validators,
        burn_tao=burn / chain.RAO,
        alpha_price_tao=prices.get(args.netuid, 0.005),
        emission_tao_day=args.emission,
        gamma=args.gamma, commit_reveal=args.commit_reveal,
        copy_penalty=args.copy_penalty, self_weight_allowed=args.self_weight,
        assumed_stake_tao=max(250.0, reserve),   # UI ile aynı taban
    )
    res = attacks.run_all(p, k=args.k, m=args.m, validator_stake=args.stake,
                          stake_share=args.copy_stake)
    print(f"subnet {args.netuid} · burn {p.burn_tao:.5f} TAO · "
          f"alpha {p.alpha_price_tao:.6f} TAO")
    if _LANG == "tr":
        print(f"mekanizma skoru: {res['attackability']}/100 → {_T(res['verdict'])}\n")
        _pay, _gun, _mal, _one = "pay", "günlük", "maliyet", "öneriler:"
    else:
        print(f"mechanism score: {res['attackability']}/100 → {_T(res['verdict'])}\n")
        _pay, _gun, _mal, _one = "share", "per day", "cost", "recommendations:"
    for a in res["attacks"]:
        print(f"  {a['attack']:<9} {_pay} %{a['attacker_share_pct']:<6} "
              f"{_gun} {a['attacker_tao_day']:.3f} TAO · {_mal} {a['cost_tao']:.4f} TAO"
              f" · ROI {a['roi_pct']} → {_T(a['verdict'])}")
    print(f"\n{_one}")
    for r in attacks.recommendations(p, res):
        print("  •", _T(r))
    if args.json:
        with open(args.json, "w", encoding="utf8") as f:
            json.dump({"result": res, "recommendations": attacks.recommendations(p, res)},
                      f, ensure_ascii=False, indent=1)
        print(_T(f"\nyazıldı: {args.json}"))
    # CI kullanımı: zayıf mekanizma = çıkış kodu 1
    return 1 if res["attackability"] >= 55 else 0


def cmd_serve(args) -> int:
    from .server import serve
    serve(host=args.host, port=args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    # --lang hem komuttan önce hem sonra kabul edilir (env: ADVERSARY_LANG)
    global _T, _LANG
    argv = list(sys.argv[1:] if argv is None else argv)
    _lang = os.environ.get("ADVERSARY_LANG", "tr")
    for _i, _a in enumerate(list(argv)):
        if _a == "--lang" and _i + 1 < len(argv):
            _lang = argv[_i + 1]
            del argv[_i:_i + 2]
            break
        if _a.startswith("--lang="):
            _lang = _a.split("=", 1)[1]
            del argv[_i]
            break
    _LANG = "en" if str(_lang).lower().startswith("en") else "tr"
    _T = i18n.pick(_LANG)

    ap = argparse.ArgumentParser(prog="adversary", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="tüm ağ risk taraması")
    s.add_argument("--json", default="data/live.json")
    s.add_argument("--limit", type=int, default=15)
    s.add_argument("--fast", action="store_true", help="likidite simülasyonunu atla")
    s.add_argument("--slip-top", type=int, default=20)
    s.set_defaults(func=cmd_scan)

    a = sub.add_parser("attack", help="saldırı simülasyonu")
    a.add_argument("--netuid", type=int, default=1)
    a.add_argument("--k", type=int, default=8, help="sahte UID sayısı")
    a.add_argument("--m", type=int, default=8, help="kartel madenci sayısı")
    a.add_argument("--stake", type=float, default=0.15, help="kartel validator stake payı")
    a.add_argument("--copy-stake", type=float, default=0.05, help="kopyalayan stake payı")
    a.add_argument("--miners", type=int, default=64)
    a.add_argument("--validators", type=int, default=16)
    a.add_argument("--emission", type=float, default=20.0, help="günlük emisyon (TAO)")
    a.add_argument("--gamma", type=float, default=3.0)
    a.add_argument("--copy-penalty", type=float, default=0.0)
    a.add_argument("--self-weight", action="store_true")
    a.add_argument("--commit-reveal", action="store_true")
    a.add_argument("--json", default="")
    a.set_defaults(func=cmd_attack)

    sv = sub.add_parser("serve", help="web paneli")
    sv.add_argument("--host", default="127.0.0.1",
                    help="127.0.0.1 = sadece yerel (varsayılan), 0.0.0.0 = ağa aç")
    sv.add_argument("--port", type=int, default=8080)
    sv.set_defaults(func=cmd_serve)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
