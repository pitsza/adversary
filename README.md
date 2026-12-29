# ADVERSARY — red-team your subnet's incentives before the farmers do

**Track 2 — Tools & Infrastructure · 2026 Bittensor Global Hackathon**

ADVERSARY is a zero-API-key scanner + attack simulator for Bittensor subnets.
It reads Finney **directly over JSON-RPC**, scores every subnet on six explainable
economic risks, and then *prices the attacks* that would farm it: Sybil UID
farming, weight copying, validator cartels and free-riding — in TAO/day, cost of
attack, ROI and APY.

> Subnet owners ship incentive mechanisms with no way to test them.
> Stakers allocate TAO with no way to see mechanism risk.
> ADVERSARY turns both into a number you can put in CI.

```
$ python -m adversary.cli scan
Bittensor ağı · blok 9817791 · 146 subnet
toplam piyasa değeri 9,283,334 TAO · sağlam 106 / dikkat 40 / riskli 0

netuid   risk etiket        mcap TAO   burn TAO  10TAO etki  en zayıf halka
   143   56.6 🟠 dikkat          0.0    0.00066       0.00%  giris_maliyeti=100
    78   55.9 🟠 dikkat        551.9    0.01000       0.00%  giris_maliyeti=98
```

```
$ python -m adversary.cli attack --netuid 1 --k 8
subnet 1 · burn 0.00050 TAO · alpha 0.004887 TAO
mekanizma skoru: 30.7/100 → dikkat

  sybil     pay %0.0    günlük 0.000 TAO · maliyet 0.0040 TAO · ROI -99.1 → DAYANIKLI
  copy      pay %5.0    günlük 0.410 TAO · maliyet 986.18 TAO · ROI -100.0 → dayanıklı (15 APY)
  cartel    pay %15.0   günlük 2.460 TAO · maliyet 2958.54 TAO · ROI -99.9 → DAYANIKLI
  freeride  pay %1.54   günlük 0.126 TAO · maliyet 0.0005 TAO · ROI 25130 → ZAYIF (252× kârlı)
```

The last line is the point: on subnet 1 a **zero-work UID costs 0.0005 TAO/day-equivalent
and captures 0.126 TAO/day** — registration is so cheap that mass UID farming pays.
No dashboard tells you that today.

![dashboard](docs/screenshot.png)

---

## Demo (62 s, no setup)

* **Video:** [`docs/demo.mp4`](docs/demo.mp4) — 62 seconds, no voice-over: the problem
  (30 Sybil UIDs collapse honest emission to **17%**), the dashboard, one real
  `attack --netuid 1` run — free-riding turns **0.0005 TAO** into **0.126 TAO/day (252×)** —
  and the parameter deltas that fix it.
  Longer terminal-style walkthrough: [`docs/demo_full.mp4`](docs/demo_full.mp4) (2:04).
  Rebuild it with `tools/render_demo.sh` (Playwright frames → ffmpeg, deterministic).
* **Pitch deck:** [`docs/pitch.pptx`](docs/pitch.pptx) · written pitch for the HackQuest
  form: [`docs/SUBMISSION.md`](docs/SUBMISSION.md)
* **Offline dashboard:** `web/index.html` opens straight from disk (snapshot embedded).
  Minimal by design — one accent colour, generous whitespace, no chrome competing with the data.
  Light/dark theme (persisted), keyboard-selectable risk board, animated mechanism score, and
  no motion for visitors who ask for reduced motion.

### Output language

The codebase is written in Turkish (team language); the CLI speaks English with
`--lang en` (or `ADVERSARY_LANG=en`) — that is what the demo and the screenshots use.

```bash
python -m adversary.cli scan --lang en
python -m adversary.cli attack --netuid 78 --k 16 --lang en
```

---

## Quickstart

```bash
git clone <this repo> && cd adversary
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m adversary.cli scan --json data/live.json   # scan all subnets
python -m adversary.cli attack --netuid 1            # attack report (exit 1 if weak)
python -m adversary.cli serve                        # dashboard on :8080
python tools/build_web.py                            # rebuild offline dashboard
python tests/test_all.py                             # 14 checks, no network
```

The dashboard is a **single self-contained HTML file** (`web/index.html`, snapshot
embedded) — it opens with no server, no CDN, no API key. Served through
`adversary.cli serve` it can re-scan the chain live (`/api/snapshot`, `/api/attack`).

---

## What it actually reads (no indexer, no API key)

Other Bittensor tooling depends on Taostats/TaoMarketCap keys. ADVERSARY derives
storage keys itself:

```
key = twox128("SubtensorModule") + twox128(item) + identity(netuid_le_u16)
```

* twox128 implemented from scratch (xxhash64 seeds 0/1, little-endian),
* **Bittensor's per-subnet maps use the `Identity` hasher**, not `blake2_128_concat`
  — this is the detail that breaks naive readers,
* bulk reads go through `state_queryStorageAt` → 146 subnets in ~9 requests
  (a naive per-key reader gets HTTP 429 from Finney within 300 calls),
* values decoded from SCALE: `u16 / u64 / u128 / AccountId32 → ss58`.

Signals used per subnet: `Burn` (UID entry cost), `SubnetAlphaIn` (pool reserve),
`SubnetAlphaOut` (circulating supply), `SubnetMovingPrice` (EMA; stored ≈4.3× scaled,
normalised by the network median), `SubnetVolume`, `SubnetMechanism`, `SubnetOwner`,
plus `swap_currentAlphaPriceAll` (spot price for every subnet in one call).

**A finding while building this:** `swap_simSwapTaoForAlpha` is *not* a depth curve —
10× the input returns 10× the alpha at a constant (slightly worse) price, and the
markup swings from +3% to −96% between subnets. So depth impact is computed from the
AMM reserve instead (`tao / (reserve + tao)`, constant product), and the RPC value is
kept only as a cross-check field. Read the JSON, not the marketing.

---

## Risk score (0–100, weighted, explainable)

| component | weight | what it catches |
|---|---|---|
| `likidite` | 26% | price impact of a 10 τ swap, from the AMM reserve — can you get out? |
| `giris_maliyeti` | 22% | UID burn vs alpha price — how cheap is a Sybil UID? |
| `derinlik` | 16% | pool reserve in TAO — manipulable spot price |
| `aktivite` | 14% | volume / market cap (log-scaled) |
| `fiyat_sapmasi` | 12% | spot vs EMA displacement (stale/manipulated pricing) |
| `sahiplik` | 10% | same coldkey owning many subnets (centralisation) |

Every component explains itself in one sentence in the UI and in the JSON report.

## Attack simulator (Yuma-lite)

Documented in [`docs/MECHANISM.md`](docs/MECHANISM.md). Summary:

1. validator weight `w[v][m] ∝ quality_m^γ` (γ = discrimination sharpness),
2. miner emission split by stake-weighted consensus,
3. emission split 41% miners / 41% validators / 18% subnet owner,
4. cost of attack = burns **+ locked capital** (cartel/copy must hold stake at risk),
   so ROI is not flattered by ignoring the stake an attacker must lock.

Four attacks priced in TAO/day + ROI + APY: **sybil**, **copy**, **cartel**, **freeride**.
Output ends with concrete parameter recommendations (raise burn N×, enable
commit-reveal, add copy penalty, immunity for new UIDs, sharpen γ).

---

## Repo layout

```
adversary/chain.py     direct RPC reader (twox128 / Identity hasher / SCALE decoders)
adversary/metrics.py   explainable risk score
adversary/attacks.py   Yuma-lite attack simulator + recommendations
adversary/cli.py       scan / attack / serve (CI-friendly exit codes)
adversary/server.py    stdlib HTTP server, zero dependencies
web/base.html          dashboard source (data injected at build)
web/index.html         built dashboard, snapshot embedded → opens offline
tools/build_web.py     inject data/live.json into the dashboard
data/live.json         latest chain scan (real, block-stamped)
tests/test_all.py      unit tests: hashing, metrics, attack model, CLI plumbing
```

## Honest limits

* The simulator is **Yuma-lite**, not a protocol-exact re-implementation; the
  emission split and quality→weight curve are documented assumptions.
* `assumed_stake_tao` (validator stake under management) defaults to the subnet's AMM
  pool reserve, floored at 250 τ. That is a **lower bound** on the capital an attacker
  must lock, so cost of attack is a lower bound and APY an upper bound. It is an
  explicit, editable input in both CLI and UI — never hidden.
* Weight matrices are not read yet (per-neuron storage is not exposed over the
  public RPC path we use); copying detection is a *priced scenario*, not an
  observed fact. Roadmap below.

## Roadmap

1. read actual validator weight matrices (`Bonds`/`Weights` via archive node) → observed copy-score,
2. historical snapshots (daily cron into `data/`) → risk deltas and "mechanism drift" alerts,
3 Aaron-style CI templates (GitHub Action) so a subnet launch can gate on `attackability < 30`,
4. staker mode: portfolio-level exposure to mechanism risk, alerts via Telegram.
