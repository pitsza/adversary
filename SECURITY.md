# Security Policy

ADVERSARY reads a public blockchain and scores it. It holds no funds, signs no transactions and stores no user data, so the interesting failure modes are not "someone steals a key" but "someone makes the tool lie" or "someone uses the tool as an entry point into their own machine".

## Reporting a vulnerability

Use GitHub's private reporting: open the `Security` tab and choose `Report a vulnerability`. That route reaches me without publishing anything. If you cannot use it, open a bare issue titled `security contact request` with no details and I will open a channel from there. Please include:

* what you did, step by step,
* what you expected and what happened,
* the commit you tested (`git rev-parse HEAD`),
* whether the issue is already public anywhere.

I answer within 72 hours on weekdays. If the issue is a live risk to a subnet operator or a staker reading the scores, I will ship a fix before writing a public note, and credit you in it unless you ask me not to.

Do **not** open a public issue for anything that could be used against a live subnet before it is fixed. A wrong score that favours an attacker is exactly the kind of bug that should be quiet until it is patched.

## What counts as in scope

| Area | In scope |
|---|---|
| Scanner correctness | wrong storage key derivation, wrong SCALE decoding, silently accepting a malformed RPC response, scores that move in the wrong direction |
| Attack model | an economic identity that breaks (cost of attack below the burn, negative cost, ROI sign inverted, APY that ignores locked capital) |
| Dashboard | CSP bypass, HTML injection through chain-derived strings, a path that phones home, storage access that throws and blanks the page |
| Local server | request that causes an unbounded scan, header injection, CORS or auth bypass, escaping the loopback bind, denial of service through the rate limiter |
| Repository | a committed secret, a captured request header, a demo artifact that leaks a token |

## Out of scope

* Findings that need the user to run a modified copy of the code or a hostile browser extension.
* "The server has no authentication." It is a loopback-only developer server, documented as such, and not meant to face the internet. Put a proxy in front if you need to expose it.
* Denial of service against the public Finney RPC endpoint, or anything that tests it without permission.
* Being wrong about a subnet's future behaviour. The score is a screening device; disagreements about the model belong in an issue, not a security report.

## Security posture as it stands

The properties below are enforced by `tests/test_all.py`, so a change that breaks one fails CI:

1. **Read only.** No extrinsic is constructed anywhere in the codebase. There is no wallet, no seed phrase, no signing path, and no key material of any kind.
2. **No secrets in the tree.** No `.env`, no tokens, no private keys. CI greps for common credential shapes on every push, and demo transcripts are captured with headers stripped.
3. **No outbound calls from the dashboard.** `web/index.html` is self contained. The only external string in it is the SVG namespace, which is not fetched, and the tests assert that no CDN, font or analytics host appears.
4. **Strict CSP.** The page ships a restrictive `Content-Security-Policy` meta tag and the server sends the same policy plus `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`.
5. **No dynamic code.** No `eval`, no `new Function`, no inline event handlers, and data-driven text goes through an HTML escape helper.
6. **No shell.** The terminal panel uses a command allow list and renders via `textContent`. Nothing is passed to a shell.
7. **Loopback by default.** `serve` binds `127.0.0.1:8080`. Passing `--host 0.0.0.0` is an explicit decision by the operator.
8. **Rate limited and clamped.** 40 requests per 10 seconds per IP, and every query parameter is clamped before use (`k` to 1..64, stake fractions to 0..1, NaN and infinity rejected).

## Known gaps

* The server has no authentication and no TLS. Loopback only, by design.
* The scanner trusts the RPC endpoint it is pointed at. A malicious node could return a plausible but wrong snapshot. `block` is printed in every report so a second source can be compared, and the JSON keeps raw fields next to derived ones for exactly that reason.
* There is no signed release artifact yet. Install from source at a pinned commit if that matters to you.

## Disclosure

Fixes ship with a commit that names the class of bug and the affected version range. Advisories are published after the fix lands. There is no bug bounty; this is a solo project and I would rather say that plainly than imply otherwise.
