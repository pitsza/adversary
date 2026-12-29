# Contributing

Small project, one maintainer, so the rules are short.

## Before you open a pull request

```bash
pip install -r requirements-dev.txt
python tests/test_all.py          # must be 29 of 29
python tools/build_web.py         # only if you touched web/base.html
```

`web/index.html` is generated. Edit `web/base.html` and rebuild; a pull request that patches the built file directly will be asked to regenerate.

## What I am glad to merge

* **A better number.** If a risk component is wrong, show me the case where it is wrong, with a block height and the raw values from chain. `data/live.json` keeps raw fields next to derived ones so a disagreement can be priced out in a minute.
* **A missing attack.** Another farming strategy that is cheap to model and honest to price, with its assumptions written down in `docs/MECHANISM.md`.
* **A real weight matrix reader**, meaning the archive node path behind `Bonds` and `Weights`. That is roadmap item one and it would remove the biggest caveat in the README.
* **Dashboard fixes**, especially anything that makes the score easier to argue with: an explanation string that is wrong, a label that hides an assumption, an accessibility bug.
* **Docs corrections.** If a sentence in the README overstates what the code does, that is a bug and I want it.

## What I will push back on

* New dependencies in the runtime path. The scanner uses the standard library and `requests`; the dashboard has no dependencies at all. That is a feature, not a gap.
* Scores that cannot be explained in one sentence. A component that a subnet owner cannot interrogate is a black box with a number attached, which is the thing this project exists to replace.
* Any telemetry, analytics, remote font, CDN script or "usage ping".
* Any code path that writes to chain, holds a key, or asks for a wallet connection.
* Simulated numbers presented as measured ones. If a figure is an assumption, it has to say so in the same sentence.

## Style and language

All code, comments, docs, commit messages and UI strings are in English. Use plain ASCII punctuation in prose: commas, colons and parentheses instead of em dashes and en dashes. CI fails on em dash, en dash and non-ASCII letters outside the allow list, so this is not a matter of taste here.

Python: standard library typing, no framework, functions small enough to read in a browser tab. Keep the scoring maths pure and side-effect free so it stays testable without a network.

Commits: imperative mood, one concern per commit, body explaining the *why* when it is not obvious. Example:

```
raise burn weight, floor entry cost at the median

subnet 143 scored 69.6 with a burn of 0.00075 TAO, which is dust next to
its alpha price. entry_cost now compares against the network median too,
so a cheap UID cannot hide behind a cheap token.
```

## Reporting a bug

Include the block height, the command you ran, and the JSON output if you have it. A score disagreement without the block height cannot be reproduced, because the chain moves.

Security issues do not belong in an issue. See [SECURITY.md](SECURITY.md).

## License

By contributing you agree your work is released under the MIT license in [LICENSE](LICENSE).
