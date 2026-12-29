# Limitations

Every number ADVERSARY prints is a number someone could act on with real capital. This page is the list of reasons not to act on it too confidently. It is deliberately longer than the "honest limits" section of the README.

## 1. The attack model is Yuma-lite, not the protocol

The simulator uses a stake weighted consensus approximation: validator weight proportional to `quality^gamma`, miner emission split by consensus, and a fixed 41 / 41 / 18 emission split between miners, validators and the subnet owner.

* The emission split is a protocol convention, not something the scanner reads per subnet. If the split changes, the numbers move.
* `gamma` is a free parameter standing in for how sharply a validator discriminates between miners. Real subnets differ, and some mechanisms are not expressible in this form at all, for example ones that reward latency, bandwidth or proof of storage directly.
* Concrete mechanisms outside the family (bonding curves, auction based allocation, tournament selection) are priced *as if* they were stake weighted consensus. For those subnets, treat the ROI column as an order of magnitude.

## 2. Weight matrices are not read

`Bonds` and `Weights` are per neuron maps and are not exposed on the public RPC path this tool uses. So:

* **Weight copying is a priced scenario, not an observation.** The report says what copying would earn an attacker *if* it happened, under stated assumptions. It does not say that any specific validator is copying.
* **Observed copying would look different.** With an archive node, the copy score would be a measured overlap between validator weight vectors, which is a much stronger signal. That is roadmap item one.

## 3. Cost of attack is a lower bound

`assumed_stake_tao` defaults to the subnet's AMM pool reserve, floored at 250 TAO. In practice a cartel needs stake under management, which is usually larger. Therefore:

* cost of attack is a **lower bound**,
* ROI is an **upper bound**,
* APY is an **upper bound**.

The value is an explicit input in the CLI and in the dashboard, so you can replace it with your own estimate. It is never a hidden constant.

## 4. Six components do not cover everything

The risk score sees liquidity, entry cost, depth, activity, slippage and ownership. It does not see:

* reputation or identity systems, and whether they are sybil resistant in practice,
* off chain work quality, which is where most of the real differentiation happens,
* governance capture, meaning owner key control over hyperparameters,
* validator deregistration dynamics and immunity windows, beyond a cost term,
* MEV style ordering games on any on chain swap path,
* anything that depends on a token price after the block that was scanned.

A "solid" band means these six components did not fire. It does not mean the mechanism is safe.

## 5. Point in time, not a trend

`data/live.json` is a single block. The score is a snapshot, and a snapshot cannot tell you whether the owner is tightening or loosening the mechanism. Daily historical snapshots are roadmap item two precisely because drift is the interesting signal.

## 6. Simulator versus realised emissions

Per subnet realised emission in TAO is not read from chain. The model converts a share of emission into TAO per day using an emission figure derived from the reserve and a price. So the absolute TAO per day is an estimate; the *ratio* between attacks and the *sign* of each ROI is the reliable part. Compare attacks to each other, not to your bank statement.

## 7. The depth finding is a correction, not a feature

`swap_simSwapTaoForAlpha` was assumed to be a depth curve. It is not: ten times the input returns ten times the alpha at a constant, slightly worse price, and the markup ranges from about +3% to about -96% across subnets. Depth impact is therefore computed from the AMM reserve with a constant product formula, and the RPC figure is kept only as a cross check. If a subnet's swap path is not constant product, its liquidity component is approximate.

## 8. Single maintainer, no audit

This is a solo project. It has 29 tests and a CI run, not an external audit. The maths is small enough to read in an afternoon, and I would rather you read it than trust it. If you find a case where the model is wrong, the block height plus the raw fields in `data/live.json` are enough to reproduce it.

## 9. Deliberately out of scope

* **No transaction submission**, no key handling, no wallet connection.
* **No price prediction.** Nothing here is investment advice.
* **No hosted service.** The dashboard is a file you open, or a loopback server you run.
* **No per validator reputation scoring.** It would require reading identity and stake history over time, which is a different tool.

## What would make me trust the model more

In order: reading real weight matrices from an archive node, calibrating emission against realised payouts, replaying a documented Sybil incident to see whether the model would have warned before the fact, and two subnet owners disagreeing with me in public about a weight. The last one is the one I am most looking forward to.
