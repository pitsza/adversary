"""ADVERSARY CLI, subnet scanning and attack simulation.

    python -m adversary.cli scan                          # network risk table
    python -m adversary.cli scan --json data/live.json    # JSON snapshot
    python -m adversary.cli attack --netuid 1 --k 8       # one-subnet attack report
    python -m adversary.cli serve                         # web dashboard (localhost:8080)

Exit code of `attack` is 1 when the mechanism is weak, so it can gate CI.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import attacks, chain, metrics


def _table(scored: list[dict], limit: int = 15) -> str:
    out = [f"{'netuid':>6} {'risk':>6} {'label':<14} {'mcap TAO':>12} "
           f"{'burn TAO':>10} {'10TAO impact':>11}  weakest link"]
    for s in scored[:limit]:
        weak = max(s["components"].items(), key=lambda kv: kv[1])
        out.append(f"{s['netuid']:>6} {s['risk']:>6.1f} {s['label']:<14} "
                   f"{s.get('market_cap_tao', 0):>12,.1f} {s.get('burn_tao') or 0:>10.5f} "
                   f"{(s.get('slip10') if s.get('slip10') is not None else 0):>10.2f}%  "
                   f"{weak[0]}={weak[1]:.0f}")
    return "\n".join(out)


def cmd_scan(args) -> int:
    ch = chain.Chain()
    snap = chain.subnet_snapshot(ch, with_slippage=not args.fast,
                                 slip_top=args.slip_top)
    res = metrics.score_snapshot(snap)
    if args.json:
        with open(args.json, "w", encoding="utf8") as f:
            json.dump({"snapshot": snap, "scored": res}, f, ensure_ascii=False, indent=1)
        print(f"wrote {args.json}")
    n = res["network"]
    print(f"Bittensor network · block {res['block']} · {n['subnet_count']} subnets")
    print(f"total market cap {n['total_market_cap_tao']:,.0f} TAO · "
          f"solid {n['solid_count']} / attention {n['attention_count']} / "
          f"high-risk {n['high_risk_count']}")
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
        assumed_stake_tao=max(250.0, reserve),   # same floor as the dashboard
    )
    res = attacks.run_all(p, k=args.k, m=args.m, validator_stake=args.stake,
                          stake_share=args.copy_stake)
    print(f"subnet {args.netuid} · burn {p.burn_tao:.5f} TAO · "
          f"alpha {p.alpha_price_tao:.6f} TAO")
    print(f"mechanism score: {res['attackability']}/100 → {res['verdict']}\n")
    for a in res["attacks"]:
        print(f"  {a['attack']:<9} share {str(a['attacker_share_pct']) + '%':<7}"
              f"per day {a['attacker_tao_day']:.3f} TAO · cost {a['cost_tao']:.4f} TAO"
              f" · ROI {a['roi_pct']} → {a['verdict']}")
    print("\nrecommendations:")
    for r in attacks.recommendations(p, res):
        print("  •", r)
    if args.json:
        with open(args.json, "w", encoding="utf8") as f:
            json.dump({"result": res, "recommendations": attacks.recommendations(p, res)},
                      f, ensure_ascii=False, indent=1)
        print(f"\nwrote {args.json}")
    # CI usage: a weak mechanism fails the build
    return 1 if res["attackability"] >= 55 else 0


def cmd_serve(args) -> int:
    from .server import serve
    serve(host=args.host, port=args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    ap = argparse.ArgumentParser(prog="adversary", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="risk scan of the whole network")
    s.add_argument("--json", default="data/live.json")
    s.add_argument("--limit", type=int, default=15)
    s.add_argument("--fast", action="store_true", help="skip the liquidity simulation")
    s.add_argument("--slip-top", type=int, default=20)
    s.set_defaults(func=cmd_scan)

    a = sub.add_parser("attack", help="attack simulation for one subnet")
    a.add_argument("--netuid", type=int, default=1)
    a.add_argument("--k", type=int, default=8, help="number of fake UIDs")
    a.add_argument("--m", type=int, default=8, help="cartel miners")
    a.add_argument("--stake", type=float, default=0.15, help="cartel validator stake share")
    a.add_argument("--copy-stake", type=float, default=0.05, help="copying validator stake share")
    a.add_argument("--miners", type=int, default=64)
    a.add_argument("--validators", type=int, default=16)
    a.add_argument("--emission", type=float, default=20.0, help="daily emission (TAO)")
    a.add_argument("--gamma", type=float, default=3.0)
    a.add_argument("--copy-penalty", type=float, default=0.0)
    a.add_argument("--self-weight", action="store_true")
    a.add_argument("--commit-reveal", action="store_true")
    a.add_argument("--json", default="")
    a.set_defaults(func=cmd_attack)

    sv = sub.add_parser("serve", help="web dashboard")
    sv.add_argument("--host", default="127.0.0.1",
                    help="127.0.0.1 = local only (default), 0.0.0.0 = expose to the network")
    sv.add_argument("--port", type=int, default=8080)
    sv.set_defaults(func=cmd_serve)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
