# Architecture

Four modules do the work, one builds a page, one serves it. No framework, no database, no background daemon. The runtime dependencies are `requests` and `xxhash`.

```
                 ┌──────────────────────────────┐
                 │  Finney JSON-RPC endpoint    │
                 └──────────────┬───────────────┘
                                │  state_queryStorageAt (bulk)
                    ┌───────────▼────────────┐
                    │  adversary/chain.py    │  key derivation: twox128 + Identity
                    │  Chain, snapshot()     │  SCALE decode: u16/u64/u128/AccountId32
                    └───────────┬────────────┘
                                │  per subnet row (raw fields kept)
                    ┌───────────▼────────────┐
                    │  adversary/metrics.py  │  6 components, weights, band
                    │  score_snapshot()      │  each component returns a sentence
                    └───────────┬────────────┘
                                │  scored snapshot
        ┌───────────────────────┼─────────────────────────┐
        │                       │                         │
┌───────▼────────┐   ┌──────────▼──────────┐   ┌──────────▼─────────┐
│ cli.py scan    │   │ attacks.py          │   │ data/live.json     │
│ exit 0 or 1    │   │ Params, run_all()   │   │ demo/*.txt         │
└───────┬────────┘   │ 4 attacks + advice  │   └──────────┬─────────┘
        │            └──────────┬──────────┘              │
        │                       │                         │
        └───────────┬───────────┘                         │
                    │                                     │
          ┌─────────▼─────────┐                 ┌─────────▼──────────┐
          │ cli.py attack     │                 │ tools/build_web.py │
          │ exit 1 if weak    │                 │ inject + minify    │
          └─────────┬─────────┘                 └─────────┬──────────┘
                    │                                     │
          ┌─────────▼─────────┐                 ┌─────────▼──────────┐
          │ server.py         │◀────────────────│ web/index.html     │
          │ /api/snapshot     │  serves the     │ self contained     │
          │ /api/attack       │  built page     │ opens from disk    │
          └───────────────────┘                 └────────────────────┘
```

## Data flow, one scan

1. `Chain.block()` reads the current head so the snapshot can be stamped.
2. `Chain.storage_many(item, netuids)` derives one key per netuid and packs the whole set into a single `state_queryStorageAt` call. 146 subnets take about 9 requests.
3. `ss58()` turns `AccountId32` values into addresses. `u16`/`u64`/`u128` decoders take the little endian slice and refuse short values.
4. `alpha_prices()` gets spot price for every subnet in one `swap_currentAlphaPriceAll` call. `impact_from_reserve()` computes depth from the AMM reserve with a constant product formula.
5. `subnet_snapshot()` assembles one row per subnet: burn, reserve, supply, EMA price, volume, mechanism id, owner. Raw values stay next to derived ones.
6. `score_snapshot()` counts owners across the network, scores six components, applies the weights, and returns the band plus the weakest link.
7. `run_all(Params)` prices the four attacks for a chosen netuid, then `recommendations()` turns the weak points into parameter advice.

## Why the pieces sit where they do

* **`chain.py` knows nothing about risk.** It is a storage reader with decoders. If the chain changes a storage item, one constant moves.
* **`metrics.py` is pure.** Numbers in, numbers plus sentences out. No network, no file, no clock, which is why the scoring tests run instantly.
* **`attacks.py` is pure too.** It takes a `Params` dataclass and returns dicts. The CLI, the server and the tests all call the same function, so the number in the video is the number in the test.
* **`server.py` is stdlib.** `ThreadingHTTPServer`, a 60 second snapshot cache behind a lock, a per IP rate limiter, clamped query parameters. It serves `web/index.html` and two JSON endpoints. No auth, loopback only.
* **`web/base.html` holds a placeholder; `build_web.py` swaps in the JSON.** The built file is checked in so the dashboard works with no build step and no network. The test suite asserts that no external reference, CDN or font host crept into the built page, so a careless edit fails CI rather than shipping a page that phones home.

## Rendering the video

`tools/demo_video/timeline.html` is a single 1920x1080 page whose animation is a pure function of `window.seek(t)`. `tools/demo_video/render_frames.py` drives it with Playwright, stepping t by one frame at 30 fps and grabbing a JPEG per step. `tools/render_demo.sh` encodes those frames with `imageio_ffmpeg`, which ships its own ffmpeg binary, and tags the output bt709. `MUSIC=1` adds a synthesised bed from `make_music.py`. The default is silent.

The consequence of the pure `seek(t)` design: any frame can be re-rendered alone to check a claim, and the output is stable across runs. That is how the numbers in the video were verified against the CLI.

## Failure behaviour

* A malformed or short RPC response raises rather than scoring zeros. A subnet that returns nothing is reported as missing, not as safe.
* HTTP 429 from Finney is retried with backoff, up to four times, before the scan fails.
* `attack` exits 1 when attackability reaches 55, so a CI job can gate on it.
* The dashboard boots in guarded steps: storage access goes through a wrapper, so a sandbox that blocks `localStorage` cannot blank the page.
