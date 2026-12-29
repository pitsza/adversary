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
Bittensor network · block 9818690 · 146 subnets
total market cap 9,295,063 TAO · solid 125 / attention 11 / high-risk 10

netuid   risk label              mcap TAO   burn TAO 10TAO impact  weakest link
   143   69.6 🔴 high risk             0.0    0.00075       7.90%  liquidity=100
   109   68.7 🔴 high risk             0.0    0.00050       6.89%  liquidity=100
    78   67.7 🔴 high risk           571.0    0.01000      10.47%  liquidity=100
```

```
$ python -m adversary.cli attack --netuid 1 --k 8
subnet 1 · burn 0.00050 TAO · alpha 0.004887 TAO
mechanism score: 30.7/100 → attention

  sybil     share %0.0    per day 0.000 TAO · cost 0.0040 TAO · ROI -99.1 → RESISTANT: attack loses money (×0.01)
  copy      share %5.0    per day 0.410 TAO · cost 986.1158 TAO · ROI -100.0 → resistant (copying yields 15% APY)
  cartel    share %15.0   per day 2.460 TAO · cost 2958.3515 TAO · ROI -99.9 → RESISTANT: attack loses money (×0.00)
  freeride  share %1.54   per day 0.126 TAO · cost 0.0005 TAO · ROI 25130.8 → WEAK: attack is 252.3× profitable
```

The last line is the point: on subnet 1 a **zero-work UID costs 0.0005 TAO/day-equivalent
and captures 0.126 TAO/day** — registration is so cheap that mass UID farming pays.
No dashboard tells you that today.

![dashboard](docs/screenshot.png)

---

## Demo (68 s, no setup)

* **Video:** [`docs/demo.mp4`](docs/demo.mp4) — 68 seconds, 1080p, silent, no
  voice-over: the problem (30 Sybil UIDs collapse honest emission to **17%**), the
  dashboard, one real `attack --netuid 1` run — free-riding turns **0.0005 TAO** into
  **0.126 TAO/day (252×)** — and the four parameter deltas that fix it.
* **Long cut:** [`docs/demo_full.mp4`](docs/demo_full.mp4) (2:04) — the earlier
  terminal-style walkthrough.
* **Pitch deck:** [`docs/pitch.pptx`](docs/pitch.pptx) · written pitch for the
  HackQuest form: [`docs/SUBMISSION.md`](docs/SUBMISSION.md)
* **Offline dashboard:** `web/index.html` opens straight from disk (snapshot embedded).
  Minimal by design — one accent colour, generous whitespace, no chrome competing with
  the data. Light/dark theme (persisted), keyboard-selectable risk board, animated
  mechanism score, and no motion for visitors who ask for reduced motion.

### Rebuilding the video

Everything in `docs/demo.mp4` is generated from code in this repo:

```bash
pip install playwright imageio-ffmpeg && python3 -m playwright install chromium
bash tools/render_demo.sh            # silent cut, ~3 minutes
MUSIC=1 bash tools/render_demo.sh    # same cut with a generated music bed
```

`tools/demo_video/timeline.html` is the 1920×1080 render surface: every animation is a
pure function of `window.seek(t)`, so any frame can be re-rendered in isolation and the
output is byte-stable. `tools/demo_video/make_music.py` can synthesise an optional
68-second soundtrack (own code, no third-party licence); the shipped cut is silent.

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
python tests/test_all.py                             # 29 checks, no network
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
| `liquidity` | 26% | price impact of a 10 τ swap, from the AMM reserve — can you get out? |
| `entry_cost` | 22% | UID burn vs alpha price — how cheap is a Sybil UID? |
| `depth` | 16% | pool reserve in TAO — manipulable spot price |
| `activity` | 14% | volume / market cap (log-scaled) |
| `slippage` | 12% | spot vs EMA displacement (stale/manipulated pricing) |
| `ownership` | 10% | same coldkey owning many subnets (centralisation) |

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
adversary/chain.py            direct RPC reader (twox128 / Identity hasher / SCALE decoders)
adversary/metrics.py          explainable risk score
adversary/attacks.py          Yuma-lite attack simulator + recommendations
adversary/cli.py              scan / attack / serve (CI-friendly exit codes)
adversary/server.py           stdlib HTTP server, zero dependencies
web/base.html                 dashboard source (data injected at build)
web/index.html                built dashboard, snapshot embedded → opens offline
data/live.json                latest chain scan (real, block-stamped)
demo/*.txt                    captured CLI transcripts (real output, block-stamped)
docs/                         video, screenshots, deck, written pitch
tools/build_web.py            inject data/live.json into the dashboard
tools/render_demo.sh          build docs/demo.mp4 (frames -> mp4, MUSIC=1 adds audio)
tools/demo_video/             video render surface, frame grabber, music synth
tests/test_all.py             unit tests: hashing, metrics, attack model, CLI, dashboard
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
3. CI templates (GitHub Action) so a subnet launch can gate on `attackability < 30`,
4. staker mode: portfolio-level exposure to mechanism risk, alerts via Telegram.

## License

MIT — see [LICENSE](LICENSE).
