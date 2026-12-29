# ADVERSARY, pitch

## One line

**A red-team for Bittensor incentives: it prices the attacks that farm your subnet,
before someone runs them.**

## Problem

Bittensor's product is an incentive mechanism. Today a subnet team ships that
mechanism blind:

* no way to test it against Sybil UID farming, weight copying, validator cartels
  or free-riding before launch;
* no way to answer an investor's question "what is my exposure if one actor
  controls 15% of validator stake?";
* stakers pick subnets on price and vibes, with no mechanism-risk signal;
* the tooling that does exist is *observability* (charts of what already
  happened), not *adversarial simulation* (what an attacker would do next).

Attackers, meanwhile, run exactly this math off-chain. The asymmetry favours them.

## Solution

ADVERSARY is two halves of one loop:

| half | what it does | who pays for it |
|---|---|---|
| **Scanner** | 146 subnets scored on six explainable economic risks, read straight from Finney with **no API key / no indexer** | stakers, funds, subnet analysts |
| **Attack simulator** | prices Sybil / copy / cartel / free-ride attacks in TAO per day, cost of attack, ROI, APY, then prints the parameter changes that kill the attack | subnet teams, especially pre-launch |

The scanner gives distribution. The simulator gives defensibility.

## Why this can only work on Bittensor

The signal we need *is* the mechanism: burn cost, pool depth, alpha flows,
validator stake concentration, emission split. On a centralised exchange none of
this is inspectable. Bittensor exposes the entire incentive surface on-chain
which is exactly what makes it attackable, and therefore exactly what makes it
measurable.

## Market & customers

1. **Subnet teams (primary, ~146 and growing).** Pre-launch mechanism audit and
   post-launch drift monitoring. Bitstarter-style incubators need this as a
   gate in their pipeline: *"we don't launch a subnet whose attackability > 30"*.
2. **Stakers / delegators.** "Which subnets carry mechanism risk?", a risk
   overlay on top of APY hunting.
3. **Funds & validators.** Due diligence artifacts: reproducible JSON reports
   with block numbers, safe to attach to an investment memo.
4. **Infra providers** (wallets, subnet dashboards), embed our risk badge.

## Differentiation

| existing | what it is | what it lacks |
|---|---|---|
| Taostats / TaoMarketCap / taostat dashboards | observability, price & emission charts | no adversarial model, no cost of attack |
| subnet repos | reference implementations | no risk output |
| generic security audits | manual, one-off | expensive, not repeatable, not per-launch |

Nobody prices an attack in TAO/day with the locked capital included. That single
number is our wedge, and it is language judges, subnet owners and investors all
already think in.

## Business model (beyond emissions)

* **Free**: scanner + one simulated subnet, OSS repo (adoption, distribution).
* **Pro ($250 to 500/subnet/month)**: unlimited simulations, historical drift
  alerts, CI integration, private subnets, PDF reports for investors.
* **Incubator licence ($5 to 10k/yr)**: white-label the audit gate for launchpads
  (Bitstarter, Yuma, General Tensor ecosystems), includes quarterly mechanism reviews.
* **Audit sprints ($3 to 8k)**: pre-launch mechanism design review with the team,
  delivered as a signed report, the wedge into the Pro plan.

The product is emissions-independent: it sells *risk reduction*, not yield.

## Go-to-market

1. **Wedge**: publish the free scan weekly on X/HackQuest ("this week's 5 riskiest
   subnets"), cheap, viral, useful, and it generates inbound from subnet teams
   whose number looks bad.
2. **Conversion**: teams that appear on the list get a free 30-minute mechanism
   review → paid audit sprint → Pro subscription.
3. **Distribution**: PRs that add the `attackability` badge + GitHub Action into
   subnet repos; a `/risk` endpoint that wallets can embed.
4. **Partnerships**: launchpads (Bitstarter) need a repeatable due-diligence gate;
   we are that gate.

## Traction plan (post-hackathon, 90 days)

* weeks 1 and 2: historical snapshots + GitHub Action + badge
* weeks 3 and 4: 3 design-partner subnet teams (free audits in exchange for case studies)
* weeks 5 to 8: Pro tier, alerts, PDF export
* weeks 9 to 12: first paid audits (target: 2 × $5k), launchpad conversation

## Team ask

Hackathon outcome we want: **Bitstarter / Yuma / General Tensor intros** and one
design-partner subnet to run a real pre-launch audit on.
