"""Pitch deck builder — docs/pitch.pptx (16:9, dark theme, English)."""

    python3 tools/make_pitch.py
"""
from __future__ import annotations

import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BG = RGBColor(0x08, 0x0B, 0x10)
PANEL = RGBColor(0x0F, 0x15, 0x1D)
LINE = RGBColor(0x1D, 0x28, 0x36)
TXT = RGBColor(0xDB, 0xE4, 0xEE)
DIM = RGBColor(0x8C, 0x9C, 0xB0)
GREEN = RGBColor(0x3D, 0xDC, 0x97)
AMBER = RGBColor(0xFF, 0xB8, 0x6B)
RED = RGBColor(0xFF, 0x6B, 0x6B)
BLUE = RGBColor(0x6C, 0xB6, 0xFF)

W, H = Inches(13.333), Inches(7.5)
MONO = "Consolas"


def slide(prs, kicker=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(1, 0, 0, W, H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()
    bg.shadow.inherit = False
    if kicker:
        tb = s.shapes.add_textbox(Inches(0.9), Inches(0.55), Inches(11.5), Inches(0.4))
        p = tb.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = kicker.upper()
        r.font.size = Pt(13)
        r.font.color.rgb = DIM
        r.font.name = MONO
    return s


def text(s, x, y, w, h, txt, size=20, color=TXT, bold=False, mono=True,
         align=PP_ALIGN.LEFT, space=6, line=1.25):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    first = True
    for block in str(txt).split("\n"):
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.space_after = Pt(space)
        p.line_spacing = line
        r = p.add_run()
        r.text = block
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
        r.font.name = MONO if mono else "Calibri"
    return tb


def card(s, x, y, w, h, fill=PANEL):
    sh = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.color.rgb = LINE
    sh.line.width = Pt(0.75)
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh


def kpi_row(s, y, items, x0=0.9, width=2.8, gap=0.28, h=1.05):
    for i, (big, small) in enumerate(items):
        x = x0 + i * (width + gap)
        card(s, x, y, width, h)
        text(s, x + 0.22, y + 0.12, width - 0.3, 0.5, big, size=26, color=GREEN, bold=True)
        text(s, x + 0.22, y + 0.62, width - 0.3, 0.35, small, size=11, color=DIM)


def build() -> str:
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # 1 — kapak -----------------------------------------------------------
    s = slide(prs)
    b = card(s, 0.9, 0.9, 6.4, 0.42, PANEL)
    text(s, 1.05, 1.0, 6.2, 0.3,
         "Track 2 · Tools & Infrastructure · 2026 Bittensor Global Hackathon",
         size=12, color=BLUE)
    text(s, 0.9, 1.75, 11.5, 1.2, "ADVERSARY", size=66, bold=True)
    text(s, 0.9, 3.15, 10.6, 1.3,
         "Red-team your subnet's incentives before the farmers do.",
         size=30, color=TXT)
    text(s, 0.9, 4.35, 10.6, 1.2,
         "A scanner + attack simulator for Bittensor subnets: it prices Sybil farming,\n"
         "weight copying, validator cartels and free-riding in TAO per day — then prints\n"
         "the parameter change that kills the attack.",
         size=15, color=DIM)
    kpi_row(s, 5.75, [("146", "subnets scanned live"), ("0", "API keys required"),
                      ("6", "economic risk components"), ("exit 1", "CI gate on weak mechanism")])

    # 2 — problem --------------------------------------------------------
    s = slide(prs, "the problem")
    text(s, 0.9, 1.15, 11.5, 1.0, "A subnet's product is its incentive mechanism.\n"
                                  "Teams ship it blind.", size=34, bold=True)
    y = 2.55
    items = [
        ("No pre-launch test", "Nothing answers: if a miner runs 200 UIDs, or a validator copies weights, what happens?"),
        ("No risk signal for capital", "Stakers pick subnets on price and vibes; nobody quotes mechanism risk in TAO."),
        ("Observability ≠ adversarial", "Dashboards show what already happened, not what an attacker would do next."),
        ("The asymmetry", "Attackers already run this math off-chain. Subnet teams find out after the emission is gone."),
    ]
    for i, (h, d) in enumerate(items):
        x = 0.9 + (i % 2) * 6.0
        yy = y + (i // 2) * 1.95
        card(s, x, yy, 5.75, 1.6)
        text(s, x + 0.3, yy + 0.2, 5.2, 0.4, h, size=18, bold=True, color=AMBER)
        text(s, x + 0.3, yy + 0.72, 5.2, 0.75, d, size=12.5, color=DIM)

    # 3 — solution --------------------------------------------------------
    s = slide(prs, "the solution — one loop")
    text(s, 0.9, 1.1, 11.5, 0.8, "scan  →  price the attack  →  print the parameter delta  →  re-run",
         size=24, color=GREEN, bold=True)
    cols = [
        ("1 · SCAN", "Reads Finney over plain JSON-RPC.\nNo API key, no indexer, no cache farm.\n\nEvery subnet scored 0-100 on six\ncomponents: liquidity, entry cost,\ndepth, slippage, activity, ownership."),
        ("2 · PRICE", "Yuma-lite attack harness:\nSybil UID farming, weight copying,\nvalidator cartel, free-riding.\n\nOutput: TAO/day captured, cost of\nattack, ROI, APY."),
        ("3 · FIX", "Each finding becomes a concrete\nparameter delta: burn multiplier,\ngamma, copy penalty, commit-reveal,\nimmunity window.\n\nRe-run the harness; the number moves."),
    ]
    for i, (t, d) in enumerate(cols):
        x = 0.9 + i * 3.95
        card(s, x, 2.15, 3.65, 4.1)
        text(s, x + 0.3, 2.4, 3.1, 0.4, t, size=19, bold=True, color=GREEN)
        text(s, x + 0.3, 3.0, 3.1, 3.0, d, size=12, color=TXT)

    # 4 — live evidence ---------------------------------------------------
    s = slide(prs, "live proof — real chain, real numbers")
    text(s, 0.9, 1.05, 11.5, 0.6, "Block 9,818,692 · 146 subnets · 9.30M TAO market cap · "
                                  "125 solid / 11 attention / 10 high-risk", size=15, color=TXT)
    shot = os.path.join(ROOT, "docs", "screenshot.png")
    if os.path.exists(shot):
        s.shapes.add_picture(shot, Inches(0.9), Inches(1.75), width=Inches(7.6))
    card(s, 8.75, 1.75, 3.7, 4.7)
    text(s, 9.0, 1.95, 3.2, 4.3,
         "SUBNET 78\n"
         "score 75.0/100\n"
         "MECHANISM WEAK\n\n"
         "copy      1197% APY\n"
         "freeride  12.6× profitable\n\n"
         "A staked validator copies weights\n"
         "and earns 12× the cost of the\n"
         "attack — before anyone notices.",
         size=12.5, color=TXT)
    text(s, 9.0, 5.55, 3.2, 0.8, "Reproducible: one command, one block height.",
         size=11, color=DIM)

    # 5 — mechanism design ------------------------------------------------
    s = slide(prs, "incentive mechanism design — 30% of the score")
    text(s, 0.9, 1.05, 11.5, 0.7, "The harness models the mechanism, not a chart of it.",
         size=26, bold=True)
    rows = [
        ("Emission split", "validator / miner share from Yuma consensus, γ-discriminated weights"),
        ("Copy attack", "validator stake × dividend share vs. cost of copying and slashing risk"),
        ("Commit-reveal", "toggles last-look exposure; the price of copying changes with it"),
        ("Copy penalty", "weight × factor for identical weight vectors — dividend forfeiture"),
        ("Immunity window", "new UIDs cannot capture emission instantly → Sybil ROI collapses"),
        ("Burn cost", "registration price vs. expected TAO/day per UID → ROI sign flip"),
    ]
    for i, (k, v) in enumerate(rows):
        y = 1.95 + i * 0.83
        card(s, 0.9, y, 11.5, 0.72)
        text(s, 1.15, y + 0.15, 2.9, 0.4, k, size=14, bold=True, color=BLUE)
        text(s, 4.15, y + 0.16, 8.0, 0.4, v, size=12.5, color=TXT)
    text(s, 0.9, 6.95, 11.5, 0.35,
         "Every row is a parameter the subnet team can change today — and see the score move.",
         size=12, color=GREEN)

    # 6 — Bittensor'a uygunluk -------------------------------------------
    s = slide(prs, "why Bittensor")
    text(s, 0.9, 1.1, 11.5, 0.8, "The mechanism IS the product. That is Bittensor's whole thesis.",
         size=26, bold=True)
    text(s, 0.9, 2.2, 11.5, 3.4,
         "• The tool reads consensus state directly — the same engine works for a subnet\n"
         "  that launched this morning, with no integration and no permission.\n\n"
         "• Distributed competition is the input to the model: γ, weights, stake distribution\n"
         "  and burn are exactly what determines whether competition stays honest.\n\n"
         "• It makes incentive design cheap to iterate — the thing every subnet team\n"
         "  currently does by guesswork, then pays for in emissions.",
         size=15, color=TXT, space=10)
    kpi_row(s, 5.6, [("30%", "of judging is mechanism design"),
                     ("146", "subnets to sell into on day one"),
                     ("9", "RPC calls for a full scan"),
                     ("MIT", "open source, stdlib only")], width=2.9)

    # 7 — scalability -----------------------------------------------------
    s = slide(prs, "scalability & economic sustainability")
    left = ("TECHNICAL\n\n"
            "• 9 RPC calls per full network scan\n"
            "• snapshot = small JSON, diffable, block-stamped\n"
            "• zero runtime dependencies (stdlib)\n"
            "• CI exit code 1 on a weak mechanism →\n"
            "  fits any subnet repo's pipeline\n")
    right = ("BUSINESS\n\n"
             "• Free: weekly public risk list (146 subnets)\n"
             "• Pro: alerts, API, per-subnet history\n"
             "• Audit sprint: fixed-fee mechanism review\n"
             "• Launchpad licence: gate subnets before\n"
             "  they take staker capital\n"
             "• Not emission-dependent: we sell risk\n"
             "  reduction, priced in TAO saved\n")
    card(s, 0.9, 1.7, 5.75, 4.6)
    text(s, 1.2, 1.95, 5.2, 4.1, left, size=13, color=TXT)
    card(s, 6.9, 1.7, 5.55, 4.6)
    text(s, 7.2, 1.95, 5.0, 4.1, right, size=13, color=TXT)

    # 8 — GTM -------------------------------------------------------------
    s = slide(prs, "go-to-market")
    steps = [
        ("Week 1-2", "Public risk list", "Weekly post: 146 subnets, top-10 weak mechanisms. Free, shareable, quotable."),
        ("Week 3-6", "Mechanism review", "Subnet teams book a 30-min review off the list. Free; the audit is the upsell."),
        ("Month 2-3", "Audit sprint", "Fixed fee: full attack harness on their params + a patch PR with the parameter deltas."),
        ("Month 3+", "Launchpad gate + Pro", "Bitstarter-type launchpads screen subnets with us; Pro tier for funds and stakers."),
    ]
    for i, (when, what, how) in enumerate(steps):
        y = 1.75 + i * 1.25
        card(s, 0.9, y, 11.5, 1.1)
        text(s, 1.15, y + 0.16, 1.6, 0.4, when, size=11, color=DIM)
        text(s, 1.15, y + 0.52, 2.6, 0.4, what, size=15, bold=True, color=GREEN)
        text(s, 4.0, y + 0.35, 8.2, 0.6, how, size=12.5, color=TXT)
    text(s, 0.9, 6.85, 11.5, 0.4,
         "Distribution wedge: subnets are launched weekly; every new subnet is a fresh, "
         "unscored mechanism.", size=12, color=AMBER)

    # 9 — closing ---------------------------------------------------------
    s = slide(prs)
    text(s, 0.9, 1.5, 11.5, 1.0, "Put mechanism risk in CI.", size=44, bold=True)
    text(s, 0.9, 2.75, 11.5, 2.0,
         "python -m adversary.cli scan          # 146 subnets, zero API keys\n"
         "python -m adversary.cli attack --netuid 78 --k 16   # priced, in TAO/day\n"
         "python -m adversary.cli serve         # risk board\n",
         size=16, color=GREEN)
    text(s, 0.9, 4.9, 11.5, 1.2,
         "Repo: github.com/pitsza/adversary   ·   Demo video: docs/demo.mp4   ·   MIT\n"
         "Team: Rıdvan Emir Çavdar", size=14, color=DIM)

    out = os.path.join(ROOT, "docs", "pitch.pptx")
    prs.save(out)
    return out


if __name__ == "__main__":
    print("wrote:", build())
