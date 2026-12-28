"""web/base.html + data/live.json → web/index.html (veri gömülü, çevrimdışı çalışır)."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base = open(os.path.join(ROOT, "web", "base.html"), encoding="utf8").read()
live = json.load(open(os.path.join(ROOT, "data", "live.json"), encoding="utf8"))
scored = live.get("scored") or live
payload = json.dumps(scored, ensure_ascii=False, separators=(",", ":"), default=str)
html = base.replace("__SNAPSHOT_JSON__", payload)
out = os.path.join(ROOT, "web", "index.html")
open(out, "w", encoding="utf8").write(html)
print(f"yazıldı: {out} ({len(html)/1024:.0f} KB, {len(scored.get('subnets', []))} subnet)")
