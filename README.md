<p align="center">
  <img src="assets/logo.svg" alt="ADVERSARY" width="560">
</p>

<p align="center">
  <a href="https://github.com/pitsza/adversary/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/pitsza/adversary/ci.yml?branch=main&label=checks"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-1f2937">
  <img alt="API keys" src="https://img.shields.io/badge/API%20keys-none-1f2937">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-1f2937">
</p>

<p align="center">
  <a href="web/index.html"><b>Live dashboard</b></a> (one file, opens offline) &nbsp;·&nbsp;
  <a href="assets/demo.mp4">Demo video, 68 s</a> &nbsp;·&nbsp;
  <a href="docs/MECHANISM.md">Mechanism notes</a> &nbsp;·&nbsp;
  <a href="docs/SUBMISSION.md">Written pitch</a> &nbsp;·&nbsp;
  <a href="SECURITY.md">Security</a>
</p>

**ADVERSARY is a red-team tool for Bittensor subnet incentives.** It connects to Finney over plain JSON-RPC with no API key and no indexer, reads the on-chain state of every subnet, scores each one on six explainable economic risks, and then prices the four attacks that would actually farm it (Sybil UID farming, weight copying, validator cartels, free riding) in TAO per day with cost of attack, ROI and APY. The result is a number a subnet owner can gate a launch on and a staker can read before allocating capital.

I built this because the tooling gap is real: a subnet owner can ship a mechanism, watch the emissions flow for a week, and still have no way to know whether the mechanism is farming-resistant. Everyone else is reading the same dashboards, and none of them tell you what an attacker pays.

```
$ python -m adversary.cli scan --json data/live.json
wrote data/live.json
Bittensor network · block 9818690 · 146 subnets
total market cap 9,295,063 TAO · solid 125 / attention 11 / high-risk 10

netuid   risk label              mcap TAO   burn TAO 10TAO impact  weakest link
   143   69.6 🔴 high risk             0.0    0.00075       7.90%  liquidity=100
   109   68.7 🔴 high risk             0.0    0.00050       6.89%  liquidity=100
   144   68.1 🔴 high risk             0.0    0.00051       6.46%  liquidity=100
    78   67.7 🔴 high risk           571.0    0.01000      10.47%  liquidity=100
```

## The 60 second judge path

1. Open [`web/index.html`](web/index.html) in a browser. It is one self contained file with the snapshot embedded, so it works from disk with no server and no network. If you prefer live data, `python -m adversary.cli serve` rescans Finney from your machine.
2. Look at the risk board: 146 subnets, sorted, each with the single component that pushed it up. The left column is the leaderboard, the right panel explains the score in one sentence.
3. Run `python -m adversary.cli attack --netuid 1 --k 8`. On subnet 1 a zero work UID costs about 0.0005 TAO and captures 0.126 TAO per day, which is a 252x return. Registration is cheap enough that mass UID farming pays, and nothing in the public dashboards shows that today.
4. Read the last block of that output: it prints the parameter changes that close the hole, with the multipliers the simulator needs to make the attack unprofitable.
5. Watch [`assets/demo.mp4`](assets/demo.mp4) (68 seconds, silent) if you want the same story in one pass.

## Why this matters now

Subnet emissions are real money and the entry price for a UID is often dust. On the block I scanned, 62 of 146 subnets priced a UID under 0.001 TAO, and 10 subnets sat in the high risk band. When registration costs less than a coffee and the reward is a share of daily emission, the rational strategy is to register many UIDs with one coldkey and let the mechanism pay for them. That is not a hypothetical exploit, it is a spreadsheet anyone can build in an afternoon, and it gets built faster when the only defence is a Discord announcement.

ADVERSARY does the spreadsheet for you, per subnet, from chain state, and keeps the assumptions visible.

## What it reads, and how

No indexer, no API key, no Taostats quota. The scanner derives pallet storage keys itself and bulk reads them:

```
key = twox128("SubtensorModule") + twox128(item) + identity(netuid_le_u16)
```

* `twox128` implemented from scratch (xxhash64 with seeds 0 and 1, little endian).
* Bittensor's per subnet maps use the `Identity` hasher, not `blake2_128_concat`. This is the detail that breaks naive readers and the reason many scripts get empty results for the right storage key.
* Bulk reads go through `state_queryStorageAt`, so all 146 subnets arrive in about 9 HTTP requests. A naive per key reader gets HTTP 429 from Finney inside a few hundred calls.
* Values are decoded from SCALE into `u16`, `u64`, `u128` and `AccountId32` to ss58 addresses.

Signals per subnet: `Burn` (UID entry cost), `SubnetAlphaIn` (pool reserve), `SubnetAlphaOut` (circulating supply), `SubnetMovingPrice` (EMA, stored around 4.3x scaled and normalised against the network median), `SubnetVolume`, `SubnetMechanism`, `SubnetOwner`, plus `swap_currentAlphaPriceAll` for spot price on every subnet in one call.

One finding worth writing down, because it changed the implementation: `swap_simSwapTaoForAlpha` is not a depth curve. Ten times the input returns ten times the alpha at a constant, slightly worse price, and the markup swings from about +3% to about -96% depending on the subnet. So depth impact is computed from the AMM reserve instead, `tao / (reserve + tao)`, and the RPC number is kept only as a cross check field in the JSON.

## Risk score, 0 to 100, weighted and explainable

| component | weight | what it catches |
|---|---|---|
| `liquidity` | 26% | price impact of a 10 TAO swap from the AMM reserve: can you get out? |
| `entry_cost` | 22% | UID burn against alpha price: how cheap is a Sybil UID? |
| `depth` | 16% | pool reserve in TAO: how manipulable is the spot price? |
| `activity` | 14% | volume over market cap, log scaled |
| `slippage` | 12% | spot against EMA displacement, stale or manipulated pricing |
| `ownership` | 10% | one coldkey owning many subnets, centralisation |

Every component carries its own sentence in the JSON report and in the UI, so a reader can disagree with a weight without having to reverse engineer it. `python tests/test_all.py` pins the weights, the monotonicity in each direction, and the band boundaries.

## Attack simulator

The model is documented in [`docs/MECHANISM.md`](docs/MECHANISM.md). In short:

1. validator weights follow `w[v][m] proportional to quality_m^gamma`, where gamma is discrimination sharpness.
2. miner emission is split by stake weighted consensus.
3. the emission split is 41% miners, 41% validators, 18% subnet owner.
4. cost of attack is burns **plus locked capital**, because a cartel or a copy strategy has to hold stake at risk. ROI is not flattered by pretending that stake is free.

Four attacks are priced, each in TAO per day with cost, ROI and APY: **sybil**, **copy**, **cartel**, **freeride**. Each run ends with concrete parameter recommendations (raise the burn, enable commit reveal, add a copy penalty, give new UIDs immunity, sharpen gamma).

```
$ python -m adversary.cli attack --netuid 1
subnet 1 · burn 0.00050 TAO · alpha 0.004883 TAO
mechanism score: 30.7/100 → attention

  sybil     share %0.0    per day 0.000 TAO · cost 0.0040 TAO · ROI -99.1 → RESISTANT: attack loses money (×0.01)
  copy      share %5.0    per day 0.410 TAO · cost 985.3651 TAO · ROI 15.2 → resistant (copying yields 15% APY)
  cartel    share %15.0   per day 2.460 TAO · cost 2956.0993 TAO · ROI 30.4 → RISKY: cartel yields 30% APY
  freeride  share %1.54   per day 0.126 TAO · cost 0.0005 TAO · ROI 25130.8 → WEAK: attack is 252.3× profitable

recommendations:
  • Enable commit-reveal voting: it makes weight copying and last-look attacks expensive.
  • Add a copy penalty (share × 0.2): copying validators lose dividends.
  • Give new UIDs immunity (e.g. 7200 blocks): a fresh Sybil can no longer capture emission right away, and the attack gets pricier.
```

Both bases are stated because mixing them is how a tool ends up printing a negative ROI next to a four digit yield. **Copy and cartel lock capital**, so they are quoted as a 365 day return on the capital at risk, which is why their ROI and APY agree. **Sybil and free riding spend a burn**, which is consumed rather than locked, so the day's gain is measured against a one-off cost. The verdict word in each line follows the same basis as the number beside it.

## The dashboard

![ADVERSARY dashboard](assets/screenshot.png)

The built file is `web/index.html`, one page, no CDN, no fonts fetched, no tracking. It has a light and dark theme that persists, a keyboard selectable risk board, an animated mechanism score, and it respects `prefers-reduced-motion`. Data comes from `data/live.json`, which is a real scan of block 9818690, rebuilt with `python tools/build_web.py`.

Served through `adversary.cli serve` the same page can rescan the chain on request through `/api/snapshot` and `/api/attack`. The server is Python stdlib only, binds to loopback by default, sends a strict Content Security Policy, and rate limits the scan endpoint.

## Demo and pitch

* **Video:** [`assets/demo.mp4`](assets/demo.mp4), 68 seconds, 1080p, silent by design (no voice over, no music bed). It shows the Sybil problem, the dashboard, one real `attack --netuid 1` run, and the four parameter deltas that fix it.
* **Long cut:** [`assets/demo_full.mp4`](assets/demo_full.mp4), 2:04, the earlier terminal style walkthrough.
* **Deck:** [`assets/pitch.pptx`](assets/pitch.pptx). **Written pitch:** [`docs/SUBMISSION.md`](docs/SUBMISSION.md). **Judge map:** [`docs/JUDGING.md`](docs/JUDGING.md).

Everything in the video is generated from code in this repo:

```bash
pip install playwright imageio-ffmpeg && python3 -m playwright install chromium
bash tools/render_demo.sh            # silent cut, about three minutes
MUSIC=1 bash tools/render_demo.sh    # same cut with a generated music bed
```

`tools/demo_video/timeline.html` is the 1920x1080 render surface. Every animation is a pure function of `window.seek(t)`, so any frame can be rendered in isolation and the output is byte stable. `tools/demo_video/make_music.py` can synthesise an optional 68 second bed from my own code, with no third party sample. The shipped cut is silent.

## Verify it yourself

Nothing here asks you to trust a screenshot. Each of these runs in seconds.

```bash
git clone https://github.com/pitsza/adversary && cd adversary
pip install -r requirements.txt

python tests/test_all.py                         # 29 checks, no network needed
python -m adversary.cli scan --json /tmp/s.json  # hits Finney live, compare against data/live.json
python -m adversary.cli attack --netuid 1        # exit code 1 when the mechanism is weak
python -m adversary.cli serve                    # dashboard on loopback, live rescan on demand
python tools/build_web.py                        # rebuild the offline page from data/live.json
```

The scan is deterministic given a block, so if your numbers differ from `data/live.json` you can check the block height in the header. If they differ at the same block, that is a bug and I want the report.

## Security and trust boundaries

* **No keys, no accounts.** The scanner uses the public Finney RPC endpoint. There is no API key, no wallet, no signing, no transaction. ADVERSARY never writes to chain.
* **Read only by construction.** The CLI has no code path that submits an extrinsic. `dry_run` style flags do not exist because there is nothing to dry run.
* **Local by default.** `serve` binds to `127.0.0.1`. If you expose it, put a proxy in front; the server has a CSP, no CORS wildcard and no auth layer, and it is not built to face the internet.
* **No telemetry.** The dashboard makes zero outbound requests. Open devtools and watch: the file is self contained by design.
* **No secrets in the repo.** No environment files, no tokens, no private keys, and no captured request headers in `data/` or `demo/`. CI greps for common credential shapes on every push.
* **Untrusted input is treated as such.** Chain responses are decoded with bounds checks (`u16` netuid, fixed width account ids), and the CLI fails loudly on a short or malformed response rather than scoring garbage.

Reporting a vulnerability: see [`SECURITY.md`](SECURITY.md). Please do not open a public issue for anything that could be used against a live subnet.

## What ADVERSARY does not claim

* It is **not** a protocol exact Yuma implementation. It is Yuma lite. The emission split and the quality to weight curve are documented assumptions, not chain reads. A subnet that changed its mechanism may be mispriced by the simulator.
* **Weight matrices are not read.** Per neuron storage is not exposed on the public RPC path used here, so "weight copying" is a *priced scenario* under stated assumptions, not an observed fact about any specific subnet. An archive node would close this gap, and that is first on the roadmap.
* `assumed_stake_tao` (validator stake under management) defaults to the subnet's AMM reserve, floored at 250 TAO. That is a **lower bound** on capital an attacker must lock, so cost of attack is a lower bound and APY an upper bound. The value is an explicit, editable input in both CLI and UI, never hidden in a constant.
* Risk bands are a screening device, not an audit. A "solid" subnet can still have a mechanism flaw that these six components do not see.
* This is not investment advice and it does not predict prices.

More detail in [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

## Repository layout

```
adversary/chain.py            direct RPC reader: twox128, Identity hasher, SCALE decoders
adversary/metrics.py          six component risk score, each with an explanation string
adversary/attacks.py          Yuma lite attack simulator and parameter recommendations
adversary/cli.py              scan / attack / serve, with CI friendly exit codes
adversary/server.py           stdlib HTTP server, loopback by default, CSP, rate limited

web/base.html                 dashboard source, data is injected at build time
web/index.html                built dashboard with the snapshot embedded, opens offline
data/live.json                latest chain scan, block stamped
data/attack-1.json            saved attack report for subnet 1
demo/*.txt                    captured CLI transcripts, real output, block stamped

assets/demo.mp4               68 second demo cut, silent
assets/demo_full.mp4          long cut, 2:04
assets/screenshot.png         dashboard capture used in this README
assets/pitch.pptx             deck
docs/MECHANISM.md             attack model, formulas, assumptions
docs/JUDGING.md               where each judging criterion is evidenced
docs/SUBMISSION.md            written pitch for the hackathon form
docs/PITCH.md                 pitch narrative and go to market
docs/LIMITATIONS.md           what the model does not cover
docs/ARCHITECTURE.md          module map and data flow

tools/build_web.py            inject data/live.json into the dashboard
tools/render_demo.sh          build assets/demo.mp4 (frames to mp4, MUSIC=1 adds audio)
tools/demo_video/             render surface, frame grabber, music synth
tools/make_demo.py            render the HTML demo variant
tools/make_pitch.py           generate the deck
tests/test_all.py             unit tests: hashing, metrics, attack model, CLI, dashboard
```

## Development and tests

```bash
pip install -r requirements-dev.txt
python tests/test_all.py
```

The suite is plain Python with no test runner dependency, because a runner that collects zero tests is worse than no runner at all. It covers the storage key layout (`twox128` seed vectors, the `Identity` hasher, ss58 encoding), score monotonicity in each component, the band boundaries, the attack economics (higher burn lowers ROI, sharper gamma lowers the attacker's share, cost of attack is burn plus locked capital, recommendations are produced), the CLI exit code that fails a build on a weak mechanism, and that the shipped data is English only and 146 subnets wide.

Fourteen of the twenty nine checks are about the security posture instead of the maths: the dashboard CSP, the absence of eval and inline handlers, the HTML escape helper, the absence of shell execution, the server headers, the removal of wildcard CORS, the per IP rate limit, query parameter clamping (`k=999999` becomes 64, `k=abc` becomes 8, `stake=nan` becomes the default), loopback by default, and the guarded storage wrapper that keeps the page alive in a sandbox.

CI runs the same suite on every push plus a dashboard build check, a dash check and a credential sweep. See [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Roadmap

1. Read real validator weight matrices (`Bonds`, `Weights` via archive node) and turn copying into an observed score instead of a scenario.
2. Historical snapshots on a daily cron into `data/`, so risk deltas and mechanism drift become visible.
3. A GitHub Action template so a subnet launch can gate on `attackability < 30`.
4. Staker mode: portfolio level exposure to mechanism risk, with alerts.

## Maintainer

Built and maintained by **pitsza** ([github.com/pitsza](https://github.com/pitsza)).

Issues and pull requests are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) first, and keep new scores explainable: a number nobody can argue with is not a measurement.

## License

MIT, see [LICENSE](LICENSE).
