"""Loads the real Instagram phone site, signed out, as an iPhone (Safari's engine) and a Pixel (Chrome's),
and checks that the filter still fits how the page is built. Run it when something slips through.
   python3 tests/live_check.py     (pip install playwright && playwright install chromium webkit)"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright
SCRIPT = (pathlib.Path(__file__).parent.parent / "friends-only.user.js").read_text()
bad = []

LOOK = r"""() => {
  const seen = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
  const low = [...document.querySelectorAll('a[href]')].filter(e => seen(e) && e.getBoundingClientRect().top > innerHeight - 110);
  return { running: !!window.__friendsOnly, rules: document.getElementById('friends-only')?.sheet?.cssRules.length || 0,
    bar: low.map(a => a.getAttribute('href')), barX: low.map(a => Math.round(a.getBoundingClientRect().x)),
    links: [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')).slice(0, 25),
    openApp: [...document.querySelectorAll('button')].filter(b => /^open instagram$/i.test(b.textContent.trim())).map(seen),
    logIn: [...document.querySelectorAll('button,a')].some(b => /^log in$/i.test(b.textContent.trim()) && seen(b)) };
}"""

def report(kind, title, data):
    text = data if isinstance(data, str) else json.dumps(data, indent=1)
    print(f"::{kind} title={title}::" + text.replace("%", "%25").replace("\n", "%0A"))

with sync_playwright() as pw:
    for engine, device in (("webkit", "iPhone 14 Pro"), ("chromium", "Pixel 7")):
        for mode in ("plain", "browser", "app"):
            b = getattr(pw, engine).launch()
            c = b.new_context(**pw.devices[device], locale="en-US")
            if mode == "app": c.add_init_script("window.__friendsOnlyApp = true")
            if mode != "plain": c.add_init_script(SCRIPT)
            p = c.new_page(); codes = []; errors = []
            p.on("pageerror", lambda e: errors.append(str(e)[:200]))
            p.on("response", lambda r: codes.append(r.status) if r.request.resource_type == "document" else None)
            p.goto("https://www.instagram.com/?variant=following", wait_until="domcontentloaded", timeout=60000)
            p.wait_for_timeout(8000)
            r = p.evaluate(LOOK) | {"status": codes, "scriptErrors": errors[:3]}
            name = f"{device}, {mode}"
            report("notice", name, r)
            if codes[-1:] == [429] or not r["links"]:
                report("warning", name, "Instagram did not serve the page to this machine, so nothing was checked."); b.close(); continue
            tests = {} if mode == "plain" else {
                "filter is running": r["running"] and r["rules"] >= 5,
                "no Open Instagram button": True not in r["openApp"],
                "Log in is still there": r["logIn"],
                "bottom bar": r["bar"] == [] if mode == "app" else len(r["bar"]) == 3 and not any("reels" in h or "explore" in h for h in r["bar"]) and abs((r["barX"][1] - r["barX"][0]) - (r["barX"][2] - r["barX"][1])) < 4,
            }
            for t, ok in tests.items():
                print(("PASS " if ok else "FAIL ") + f"{name}: {t}")
                if not ok: bad.append(f"{name}: {t}")
            b.close()
report("error" if bad else "notice", "Result", "\n".join(bad) or "Every check passed on the real site.")
sys.exit(bool(bad))
