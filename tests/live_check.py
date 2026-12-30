"""Loads the real Instagram phone site, signed out, and reports how the filter does on it.
   python3 tests/live_check.py     (pip install playwright && playwright install chromium webkit)"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright
SCRIPT = (pathlib.Path(__file__).parent.parent / "friends-only.user.js").read_text()
IG = "https://www.instagram.com"

PROBE = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 };
  const d = e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return `${e.tagName.toLowerCase()}${e.getAttribute('role') ? '[role=' + e.getAttribute('role') + ']' : ''}${e.hasAttribute('data-fo-hide') ? '[HIDDEN]' : ''} ${c.position} ${c.display} ${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}` };
  const chain = e => { const o = []; for (let n = e; n && n !== document.documentElement && o.length < 14; n = n.parentElement) o.push(d(n)); return o };
  const low = [...document.querySelectorAll('a[href],[role=button],button,[role=link]')].filter(e => vis(e) && e.getBoundingClientRect().top > innerHeight - 110);
  const open = [...document.querySelectorAll('*')].filter(e => !e.childElementCount && /^(open instagram|open app|use the app)$/i.test((e.textContent || '').trim()));
  const style = document.getElementById('friends-only');
  return { url: location.href, view: innerWidth + 'x' + innerHeight, title: document.title,
    script: !!window.__friendsOnly, styleRules: style ? (style.sheet ? style.sheet.cssRules.length : 'blocked') : 'none', adopted: document.adoptedStyleSheets.length,
    hidden: [...document.querySelectorAll('[data-fo-hide]')].map(d).slice(0, 8),
    allLinks: [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')).slice(0, 40),
    bottom: low.map(e => ({ href: e.getAttribute('href'), label: e.getAttribute('aria-label') || (e.querySelector('[aria-label]') || { getAttribute: () => '' }).getAttribute('aria-label') || e.textContent.trim().slice(0, 30), chain: chain(e) })),
    openButton: open.map(e => ({ text: e.textContent.trim(), chain: chain(e).slice(0, 6), href: (e.closest('a') || { getAttribute: () => null }).getAttribute('href') })) };
}"""

def note(title, data):
    text = data if isinstance(data, str) else json.dumps(data, indent=1)
    print(f"\n== {title}\n{text}")
    print(f"::notice title={title}::" + text.replace("%", "%25").replace("\r", "").replace("\n", "%0A"))

with sync_playwright() as pw:
    for engine, device in (("chromium", "Pixel 7"), ("webkit", "iPhone 14 Pro")):
        for filtered in (False, True):
            b = getattr(pw, engine).launch()
            c = b.new_context(**pw.devices[device], locale="en-US")
            if filtered:
                c.add_init_script("window.__friendsOnlyApp = true")
                c.add_init_script(SCRIPT)
            p = c.new_page()
            errors, codes = [], []
            p.on("pageerror", lambda e: errors.append(str(e)[:300]))
            p.on("response", lambda r: codes.append(f"{r.status} {r.url[:90]}") if r.request.resource_type == "document" else None)
            try:
                p.goto(IG + "/?variant=following", wait_until="domcontentloaded", timeout=45000)
                p.wait_for_timeout(9000)
                r = p.evaluate(PROBE)
            except Exception as e:
                r = {"failed": str(e)[:400]}
            r["pages"], r["errors"] = codes[:], errors[:5]
            note(f"{device} {'filtered' if filtered else 'plain'}", r)
            if filtered:
                codes.clear()
                for path in ("/direct/inbox/", "/accounts/login/"):
                    try: p.goto(IG + path, wait_until="domcontentloaded", timeout=45000); p.wait_for_timeout(3000)
                    except Exception as e: codes.append(f"{path}: {str(e)[:120]}")
                note(f"{device} sign-in pages", {"pages": codes, "now": p.url, "boxes": p.locator("input").count()})
            b.close()
