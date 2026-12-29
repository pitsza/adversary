"""Long-form demo video builder — 1080p capture of real CLI output + dashboard.

    python3 tools/make_demo.py            # build demo/demo.html and record the video
    python3 tools/make_demo.py --html     # only build the HTML (open it in a browser)

The video is recorded with Playwright (headless Chromium) and then converted to
mp4 with ffmpeg. Every line on screen is **real** `adversary` output — nothing is
typed by hand. The 68-second cut used in the README is built by
tools/render_demo.sh instead.
"""
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, "demo")


def _read(name: str) -> str:
    p = os.path.join(DEMO, name)
    return open(p, encoding="utf8").read().rstrip("\n") if os.path.exists(p) else ""


def _img_b64(rel: str) -> str:
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return ""
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()


def build_html() -> str:
    scan = _read("scan_en.txt").splitlines()
    attack1 = _read("attack_en.txt").splitlines()
    attack78 = _read("attack78_en.txt").splitlines()
    shot = _img_b64("docs/screenshot.png")

    def esc(lines):
        return json.dumps([l.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                           for l in lines], ensure_ascii=False)

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>ADVERSARY — demo</title>
<style>
  :root {{
    --bg:#080b10; --panel:#0f151d; --line:#1d2836; --txt:#dbe4ee; --dim:#7d8ea3;
    --green:#3ddc97; --amber:#ffb86b; --red:#ff6b6b; --blue:#6cb6ff;
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ width:1920px; height:1080px; overflow:hidden; background:var(--bg);
         color:var(--txt); font-family:"DejaVu Sans Mono",ui-monospace,SFMono-Regular,
         Menlo,Consolas,monospace; }}
  .scene {{ position:absolute; inset:0; opacity:0; transition:opacity .55s ease;
            display:flex; flex-direction:column; padding:78px 96px; }}
  .scene.on {{ opacity:1; }}
  .mono {{ font-family:inherit; }}
  h1 {{ font-size:104px; letter-spacing:-3px; font-weight:700; }}
  .accent {{ color:var(--green); }}
  .sub {{ font-size:34px; color:var(--dim); margin-top:18px; line-height:1.45; }}
  .badge {{ display:inline-block; border:1px solid var(--line); background:var(--panel);
            color:var(--blue); padding:12px 20px; border-radius:999px; font-size:22px;
            margin-bottom:34px; letter-spacing:.5px; }}
  .term {{ background:var(--panel); border:1px solid var(--line); border-radius:16px;
           flex:1; margin-bottom:74px; display:flex; flex-direction:column; overflow:hidden;
           box-shadow:0 40px 120px rgba(0,0,0,.55); }}
  .bar {{ height:44px; background:#0b1119; border-bottom:1px solid var(--line);
          display:flex; align-items:center; gap:9px; padding:0 18px; }}
  .dot {{ width:13px; height:13px; border-radius:50%; }}
  .path {{ color:var(--dim); font-size:19px; margin-left:14px; }}
  .body {{ padding:26px 30px; font-size:23px; line-height:1.62; white-space:pre-wrap;
           overflow:hidden; word-break:break-word; }}
  #s6 .body {{ font-size:20px; }}
  .cmd {{ color:var(--green); }}
  .hl {{ color:var(--amber); }}
  .bad {{ color:var(--red); }}
  .good {{ color:var(--green); }}
  .dim {{ color:var(--dim); }}
  .note {{ position:absolute; right:96px; bottom:60px; font-size:26px; color:var(--dim); }}
  .pill {{ display:inline-block; padding:8px 16px; border-radius:10px; font-size:22px;
           border:1px solid var(--line); background:var(--panel); }}
  .shot {{ width:100%; border-radius:16px; border:1px solid var(--line);
           box-shadow:0 40px 120px rgba(0,0,0,.6); }}
  .kpi {{ display:flex; gap:26px; margin-top:26px; }}
  .kpi div {{ flex:1; background:var(--panel); border:1px solid var(--line);
              border-radius:14px; padding:22px 26px; }}
  .kpi b {{ display:block; font-size:52px; color:var(--green); }}
  .kpi span {{ color:var(--dim); font-size:21px; }}
  .fade {{ animation:pop .5s ease both; }}
  @keyframes pop {{ from {{ opacity:0; transform:translateY(10px); }} to {{ opacity:1; }} }}
  .step {{ color:var(--dim); font-size:24px; margin-bottom:16px; letter-spacing:1px; }}
</style></head>
<body>

<section class="scene" id="s1">
  <div class="badge">Track 2 · Tools &amp; Infrastructure · 2026 Bittensor Global Hackathon</div>
  <h1>ADVERSARY<span class="accent">.</span></h1>
  <div class="sub">Red-team your subnet's incentives <i>before</i> the farmers do.<br>
  <span class="dim">Prices the attacks that farm a subnet — in TAO/day, cost of attack, ROI and APY.</span></div>
  <div class="note">zero API key · reads Finney directly · CI exit code</div>
</section>

<section class="scene" id="s2">
  <div class="step">THE PROBLEM</div>
  <h1 style="font-size:74px; line-height:1.2">A subnet's product <span class="accent">is</span> its incentive mechanism.<br>
  Teams ship it <span class="bad">blind</span>.</h1>
  <div class="sub" style="margin-top:34px">
  • No way to test Sybil UID farming, weight copying, cartels or free-riding before launch<br>
  • Stakers pick subnets on price and vibes — no mechanism-risk signal<br>
  • Existing tooling is <i>observability</i>: charts of what already happened<br>
  • Attackers already run the math off-chain. The asymmetry favours them.
  </div>
</section>

<section class="scene" id="s3">
  <div class="step">1 · SCAN — every subnet, scored from the chain itself</div>
  <div class="term">
    <div class="bar"><span class="dot" style="background:#ff5f56"></span>
      <span class="dot" style="background:#ffbd2e"></span>
      <span class="dot" style="background:#27c93f"></span>
      <span class="path">adversary — bash</span></div>
    <div class="body" id="t1"></div>
  </div>
  <div class="note">146 subnets · 9 RPC calls · snapshot stamped with block height</div>
</section>

<section class="scene" id="s4">
  <div class="step">2 · RISK BOARD — six explainable components per subnet</div>
  <img class="shot" src="{shot}" alt="dashboard">
  <div class="kpi">
    <div><b>146</b><span>subnets scored</span></div>
    <div><b>6</b><span>economic components</span></div>
    <div><b>0</b><span>API keys / indexers needed</span></div>
    <div><b>exit 1</b><span>on a weak mechanism → CI gate</span></div>
  </div>
</section>

<section class="scene" id="s5">
  <div class="step">3 · ATTACK — the number nobody else prints</div>
  <div class="term">
    <div class="bar"><span class="dot" style="background:#ff5f56"></span>
      <span class="dot" style="background:#ffbd2e"></span>
      <span class="dot" style="background:#27c93f"></span>
      <span class="path">adversary — bash</span></div>
    <div class="body" id="t2"></div>
  </div>
  <div class="note">live subnet 78 · copying stake earns 1197% APY → MECHANISM WEAK</div>
</section>

<section class="scene" id="s6">
  <div class="step">4 · FIX — every recommendation is a parameter delta</div>
  <div class="term" style="flex:0 0 auto">
    <div class="bar"><span class="dot" style="background:#ff5f56"></span>
      <span class="dot" style="background:#ffbd2e"></span>
      <span class="dot" style="background:#27c93f"></span>
      <span class="path">adversary — bash</span></div>
    <div class="body" id="t3"></div>
  </div>
  <div class="sub" style="margin-top:30px">Same engine, one loop:
  <span class="accent">scan</span> → <span class="accent">price the attack</span> →
  <span class="accent">print the parameter change</span> → re-run.</div>
</section>

<section class="scene" id="s7">
  <h1 style="font-size:88px">Put mechanism risk <span class="accent">in CI</span>.</h1>
  <div class="sub" style="margin-top:26px; font-size:32px">
    Subnet teams: test your incentive design before launch.<br>
    Stakers &amp; funds: a risk score you can put in a memo.<br>
    Launchpads: a gate that screens mechanisms, not vibes.
  </div>
  <div class="kpi" style="margin-top:44px">
    <div><b>MIT</b><span>open source · 14 tests</span></div>
    <div><b>python</b><span>stdlib only · no deps</span></div>
    <div><b>1 cmd</b><span>python -m adversary.cli scan</span></div>
  </div>
  <div class="note">github.com/pitsza/adversary</div>
</section>

<script>
const SCAN = {esc(scan)};
const ATK78 = {esc(attack78)};
const REC = {esc(attack1[attack1.index("recommendations:")+1:] if "recommendations:" in attack1 else [])};

const show = id => document.querySelectorAll('.scene').forEach(s =>
  s.classList.toggle('on', s.id === id));

function type(el, lines, speed=16, gap=70, done) {{
  let i = 0, j = 0, cur = '';
  el.innerHTML = '';
  const tick = () => {{
    if (i >= lines.length) {{ done && done(); return; }}
    const line = lines[i];
    if (j < line.length) {{
      // line by line: previous lines plus the current one
      el.textContent = (el.textContent.slice(0, el.textContent.length - (i === 0 ? 0 : 0))) ;
      // line by line: previous lines plus the current one
      el.innerHTML = lines.slice(0, i).join('\\n') + (i ? '\\n' : '') + colorize(cur);
      setTimeout(tick, speed);
    }} else {{
      i++; j = 0; cur = '';
      setTimeout(tick, gap);
    }}
  }};
  tick();
}}

function colorize(t) {{
  return t.replace(/&/g,'&amp;').replace(/</g,'&lt;')
    .replace(/WEAK|HIGH RISK/g, '<span class="bad">$&</span>')
    .replace(/RESISTANT|resistant/g, '<span class="good">$&</span>')
    .replace(/🔴/g, '<span class="bad">●</span>')
    .replace(/🟠/g, '<span class="hl">●</span>')
    .replace(/^\\$.*$/gm, '<span class="cmd">$&</span>');
}}

const plan = [
  [0,     () => show('s1')],
  [9000,  () => show('s2')],
  [20000, () => {{ show('s3'); type(document.getElementById('t1'),
                 ['$ python -m adversary.cli scan --lang en', ''].concat(SCAN), 9, 55); }}],
  [52000, () => show('s4')],
  [74000, () => {{ show('s5'); type(document.getElementById('t2'),
                 ['$ python -m adversary.cli attack --netuid 78 --k 16 --lang en', ''].concat(ATK78), 10, 60); }}],
  [100000,() => {{ show('s6'); type(document.getElementById('t3'),
                 ['$ # every finding comes back as a parameter delta', ''].concat(REC), 12, 120); }}],
  [112000,() => show('s7')],
];
plan.forEach(([t, fn]) => setTimeout(fn, t));
window.__DONE_AT = 122000;
</script>
</body></html>
"""


def main() -> int:
    os.makedirs(DEMO, exist_ok=True)
    html = build_html()
    print("wrote:", out_html)
    open(out_html, "w", encoding="utf8").write(html)
    print("wrote:", out_html)
    if "--html" in sys.argv:
        return 0

    from playwright.sync_api import sync_playwright
    title = "ADVERSARY demo"
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 1920, "height": 1080},
                             record_video_dir=os.path.join(DEMO, "_video"),
                             record_video_size={"width": 1920, "height": 1080})
        page = ctx.new_page()
        # wait in real time so each scene is captured
        page.wait_for_timeout(600)
        # wait in real time so each scene is captured
        page.wait_for_timeout(124000)
        path = page.video.path()
        ctx.close()
        br.close()
    print("webm:", path)

    ff = None
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = "ffmpeg"
    mp4 = os.path.join(ROOT, "docs", "demo_full.mp4")
    cmd = [ff, "-y", "-i", path, "-c:v", "libx264", "-preset", "medium", "-crf", "21",
           "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", mp4]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("ffmpeg hata:", r.stderr[-800:])
        return 1
    print("mp4:", mp4, os.path.getsize(mp4) // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
