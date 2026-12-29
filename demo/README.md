# Captured CLI output

Real, unedited output of the tool, kept in the repo so the numbers quoted in the video
and the README can be checked without running anything.

| file | command | captured at |
|---|---|---|
| `scan.txt` | `python -m adversary.cli scan --json data/live.json` | block 9,818,690 · 146 subnets |
| `attack-netuid-1.txt` | `python -m adversary.cli attack --netuid 1` | subnet 1 · freeride 252.3× profitable per day, mechanism score 30.7/100 |
| `attack-netuid-78.txt` | `python -m adversary.cli attack --netuid 78` | subnet 78 · mechanism score 75/100 (`MECHANISM WEAK`) |

Re-running the commands prints fresh numbers: chain state moves, which is why every file
carries the block height or the mechanism score it was captured at.
