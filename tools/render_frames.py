"""Kare kare yakala (deterministik): seek(t) → JPEG. Sonra ffmpeg ile mp4."""
import asyncio, os, sys
from playwright.async_api import async_playwright

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/adversary_frames"
FPS = 30
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = "file://" + os.path.join(ROOT, "demo", "video", "timeline.html")

async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--force-device-scale-factor=1",
                                          "--font-render-hinting=none"])
        pg = await b.new_page(viewport={"width": 1920, "height": 1080},
                              device_scale_factor=1)
        await pg.goto(HTML, wait_until="load")
        await pg.wait_for_timeout(600)          # görsel yüklenmesi
        dur = await pg.evaluate("window.__dur")
        n = int(dur / 1000 * FPS)
        for i in range(n + 1):
            t = i * 1000.0 / FPS
            await pg.evaluate("window.seek(%f)" % t)
            await pg.screenshot(path=f"{OUT}/f{i:05d}.jpg", type="jpeg", quality=90)
            if i % 120 == 0:
                print(f"  {i}/{n}", flush=True)
        await b.close()
    print(f"bitti: {n+1} kare → {OUT}")

asyncio.run(main())
