# Attack model: Yuma-lite, assumptions stated plainly

Goal: give a subnet owner a **price** for each attack, not a vibe. Everything
below is a documented simplification; the numbers are only meaningful relative to
each other and to the parameter you change.

## 1. Emission split

Bittensor's protocol emission is commonly described as **41% miners / 41%
validators / 18% subnet owner**. We use that split (`MINER_SHARE`, `VALIDATOR_SHARE`,
`OWNER_SHARE` in `attacks.py`). Change it in one place if the protocol changes.

Daily emission for a subnet is an input (`emission_tao_day`), default 20 TAO/day,
overridable from CLI/UI. It is **not** read from chain: per-subnet emission is not
exposed on the RPC path we use, and guessing would be worse than an explicit knob.

## 2. Validator → miner weights

```
w[v][m] = q_m^γ / Σ_m q_m^γ         (γ ≥ 0.1, default 3.0)
```

* `q_m` = miner quality in [0, 1]. Honest miners default to 0.6; a Sybil UID is 0.02.
* `γ` is *discrimination sharpness*: how strongly a validator's weight collapses for
  low-quality miners. γ = 1 is linear (bad), γ = 3 to 4 is what a healthy scoring
  function looks like.
* All validators are assumed to see the same quality (no per-validator noise).
  This **favours the attacker** (no independent disagreement to exploit) but also
  makes copying-payoff directly comparable.

Miner emission share is the stake-weighted consensus: with identical weight vectors
it reduces to `w[m]`.

## 3. Cost of attack includes locked capital

Because of that, the return has to be quoted on a horizon that matches the cost:

* **copy and cartel** lock capital, so their return is `gain × 365 / cost`, a one
  year return on the capital at risk. `roi_pct` and `apy_pct` are the same figure
  under two labels, and the verdict word uses the same basis.
* **sybil and free riding** spend a burn, which is consumed instead of locked, so
  the day's gain is measured against a one-off cost (`gain / cost`).

Quoting a one day gain against locked capital would show a healthy attack as a
99% loss, and quoting a 365 day gain against a consumed burn would show a losing
attack as a fortune. Neither is a modelling detail; both change the recommendation.

The single most common mistake in these models is counting only the spend (burns)
and forgetting the capital an attacker must lock:

```
cost_sybil    = k · burn
cost_freeride = burn
cost_cartel   = m · burn + stake_share · assumed_stake_tao
cost_copy     = stake_share · assumed_stake_tao
```

`assumed_stake_tao` = subnet validator stake under management. The CLI/UI fills it
from the **on-chain pool reserve** (`price × SubnetAlphaIn`, floored at 50 TAO) when
the user does not provide a value. Locked capital is *not* lost, so we report both:

* **ROI**, `(gain − cost) / cost`, useful for pure-spend attacks;
* **APY**, `gain · 365 / cost`, the honest measure for capital-locked attacks
  (a cartel that locks 3 000 TAO to earn 2.5 TAO/day is a 30% APY business).

Verdicts use APY for `copy`/`cartel` and ROI for `sybil`/`freeride`.

## 4. The four attacks

| attack | actor | what they gain | why it matters |
|---|---|---|---|
| **sybil** | miner | miner pool × extra UID share | mass cheap registration; blocked only if γ is high **and** burn is meaningful |
| **copy** | validator | validator pool × stake share × (1 − penalty) | no scoring work, no quality signal; enables collusion rings |
| **cartel** | m miners + 1 validator | miner pool × stake share + validator pool × stake share | the "we only vote for each other" ring |
| **freeride** | 1 miner | miner pool / (N+1) | zero-work UID; the purest measure of whether entry cost is too low |

`commit_reveal = true` with no explicit penalty applies a 0.85 haircut to copying
payoff (last-look / copying becomes expensive). `copy_penalty` overrides it.

## 5. Attackability score

```
score = mean( min(100, APY_or_ROI / 2) )      → 0 = resilient, 100 = free money
```

Thresholds: `< 30` resilient · `30 to 55` needs tuning · `≥ 55` mechanism is weak
(the CLI exits non-zero here, so it can gate CI).

## 6. Recommendations

The simulator ends with parameter advice derived from *which* attack cleared the
threshold: burn multiplier needed to flip Sybil ROI negative, γ floor, commit-reveal,
copy penalty, immunity for new UIDs, validator-stake diversification.

## 7. What would falsify this model

* Reading the actual `Weights`/`Bonds` matrices (archive node) to replace the
  quality→weight assumption with observed copying.
* Calibrating `emission_tao_day` against realised subnet emissions once per-subnet
  emission is reachable.
* Replaying a known farming incident (subnet with documented Sybil wave) and
  checking that the model would have flagged it before the fact. **This is the
  first experiment we want to run with a design-partner subnet.**
