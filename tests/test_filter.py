"""Runs friends-only.user.js against a model of Instagram's phone site in a phone-sized Chromium.
   python3 tests/test_filter.py     (pip install playwright && playwright install chromium)"""
import pathlib, re, sys
from playwright.sync_api import sync_playwright
here = pathlib.Path(__file__).parent
MODEL = (here / "instagram_model.html").read_text()
SCRIPT = (here.parent / "friends-only.user.js").read_text()
IG = "https://www.instagram.com"
results = []
DEVICE = "iPhone 14 Pro"

def check(name, ok, info=""):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   -> {info}"))

def session(pw, app=False, storage=None, script=SCRIPT, strip=False, inject=True, csp="script-src 'nonce-n'"):
    b = pw.chromium.launch()
    c = b.new_context(**pw.devices[DEVICE])
    c.__loads = []
    def serve(route):
        url = route.request.url
        if route.request.resource_type != "document": return route.fulfill(status=204)
        c.__loads.append(url)
        if strip and "variant=" in url: return route.fulfill(status=200, content_type="text/html", body="<script>location.replace('/')</script>")
        route.fulfill(status=200, content_type="text/html", body=MODEL,
                      headers={"content-security-policy": csp})
    c.route("**/*", serve)
    if storage: c.add_init_script(";".join(f"localStorage.setItem('{k}','1')" for k in storage))
    if app: c.add_init_script("window.__friendsOnlyApp = true")
    if inject: c.add_init_script(script)
    p = c.new_page(); p.errors = []
    p.on("pageerror", lambda e: p.errors.append(str(e)))
    return b, c, p

def shown(p, sel): 
    return p.evaluate("s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0 }", sel)
def where(p): return p.evaluate("location.pathname + location.search")

def run(pw):
    print("- model really shows the junk without the filter")
    b, c, p = session(pw, inject=False); p.goto(IG + "/"); p.wait_for_timeout(500)
    check("unfiltered: algorithm feed, ads, reels tab all visible", all(shown(p, s) for s in ["#ALGORITHM", "#adOne", "#stranger", "#people", '.bar a[href="/reels/"]']))
    b.close()

    print("- feed")
    b, c, p = session(pw); p.goto(IG + "/"); p.wait_for_timeout(900)
    check("home opens the Following feed", where(p) == "/?variant=following", where(p))
    for who in ["ana", "ben", "cara", "dev", "eve"]: check(f"friend's post stays: {who}", shown(p, "#" + who))
    for ad in ["adOne", "adTwo", "adThree", "lateAd"]: check(f"ad gone: {ad}", not shown(p, "#" + ad))
    for s in ["sugOne", "stranger", "people", "reelsrow"]: check(f"suggestion gone: {s}", not shown(p, "#" + s))
    check("stories row gone, no empty strip left", not shown(p, "#trayouter"))
    check("top bar stays", shown(p, "#logo") and shown(p, "#heart"))
    check("Reels and Explore buttons gone, others stay", not shown(p, '.bar a[href="/reels/"]') and not shown(p, '.bar a[href="/explore/"]') and all(shown(p, f'.bar a[href="{h}"]') for h in ["/", "/direct/inbox/", "/me/"]))
    check("remaining buttons spaced evenly", (lambda x: abs((x[1]-x[0])-(x[2]-x[1])) < 2)(p.evaluate("[...document.querySelectorAll('.bar a')].filter(a=>a.getClientRects().length).map(a=>a.getBoundingClientRect().x)")))
    p.screenshot(path=f"/tmp/fo_{DEVICE.split()[0]}.png")
    doc = p.evaluate("__doc")
    p.click("#tag"); p.wait_for_timeout(300)
    check("hashtag tap goes nowhere, text still visible", where(p) == "/?variant=following" and shown(p, "#tag") and p.evaluate("__doc") == doc, where(p))
    p.click('#ana a[data-spa]'); p.wait_for_timeout(300)
    check("friend's profile opens", where(p) == "/ana/")
    p.click('.bar a[href="/"]'); p.wait_for_timeout(700)
    check("Home button returns to Following, never the algorithm feed", where(p) == "/?variant=following" and shown(p, "#ana") and not p.query_selector("#ALGORITHM"), where(p))
    check("no script errors", not p.errors, p.errors); b.close()

    print("- blocked pages")
    for bad in ["/reels/", "/explore/", "/explore/people/", "/explore/tags/x/", "/shop/"]:
        b, c, p = session(pw); p.goto(IG + bad); p.wait_for_timeout(600)
        check(f"{bad} -> Following feed", where(p) == "/?variant=following", where(p)); b.close()
    for fine in ["/direct/inbox/", "/p/ABC/", "/accounts/login/?next=%2F", "/challenge/x/", "/stories/ana/1/", "/ana/reel/Q1/"]:
        b, c, p = session(pw); p.goto(IG + fine); p.wait_for_timeout(500)
        check(f"{fine} left alone", where(p) == fine, where(p)); b.close()
    b, c, p = session(pw); p.goto(IG + "/direct/inbox/"); p.evaluate("history.pushState(null,'','/reels/'); render()"); p.wait_for_timeout(800)
    check("in-page jump to Reels is sent back", where(p) == "/?variant=following", where(p)); b.close()

    print("- no reload loops")
    b, c, p = session(pw, storage=["dropQuery"]); p.goto(IG + "/"); p.wait_for_timeout(2500)
    check("Instagram tidying the address: no reload, address restored", len(c.__loads) == 2 and where(p) == "/?variant=following", (c.__loads, where(p))); b.close()
    b, c, p = session(pw, strip=True); p.goto(IG + "/"); p.wait_for_timeout(3000)
    check("server refusing the feed: stops trying, page still usable and filtered", len(c.__loads) <= 9 and shown(p, "#ALGORITHM") and not shown(p, "#adOne"), c.__loads); b.close()
    b, c, p = session(pw); p.goto(IG + "/?variant=following"); p.wait_for_timeout(300)
    p.evaluate("document.querySelector('#heart').addEventListener('click', e => { e.preventDefault(); e.stopImmediatePropagation(); history.pushState(null,'','/'); render() })")
    p.click("#heart"); p.wait_for_timeout(900)
    check("a tap that opens the normal feed is sent back to Following", where(p) == "/?variant=following" and not p.query_selector("#ALGORITHM"), where(p)); b.close()

    print("- messages")
    b, c, p = session(pw); p.goto(IG + "/direct/t/1/"); p.wait_for_timeout(400)
    check("a friend's words are never hidden", shown(p, "#msg") and shown(p, "#msg2"))
    p.click("#dmreel"); p.wait_for_timeout(600)
    check("reel from a chat opens as that one video", where(p) == "/reel/XYZ/" and shown(p, "#onereel"), where(p))
    p.goto(IG + "/direct/t/1/"); p.wait_for_timeout(300); p.click("#card"); p.wait_for_timeout(200)
    cdp = c.new_cdp_session(p)
    def swipe(x, y0, y1):
        pt = lambda y: [{"x": x, "y": y}]
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": pt(y0)})
        for i in range(1, 11): cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": pt(y0 + (y1 - y0) * i / 10)}); p.wait_for_timeout(16)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); p.wait_for_timeout(500)
    swipe(200, 450, 100)
    check("swiping up does not reach the next reel", p.evaluate("document.querySelector('#player').scrollTop") == 0 and p.evaluate("__playerMoved") == 0, p.evaluate("document.querySelector('#player').scrollTop"))
    h = p.evaluate("innerHeight"); swipe(200, h - 20, h - 110)
    check("comments in the player still scroll", p.evaluate("document.querySelector('#comments').scrollTop") > 20)
    b.close()
    b, c, p = session(pw, inject=False); p.goto(IG + "/direct/t/1/"); p.click("#card"); cdp = c.new_cdp_session(p); swipe(200, 450, 100)
    check("(without the filter that swipe does scroll on)", p.evaluate("document.querySelector('#player').scrollTop") > 50); b.close()

    print("- pop-ups, end of feed")
    b, c, p = session(pw, storage=["prompt", "end"]); p.goto(IG + "/"); p.wait_for_timeout(1000)
    check("'Use the app' pop-up answered with Not now", not p.query_selector("#prompt"))
    check("'Suggested posts' and all after it gone, loader too", not any(shown(p, s) for s in ["#endmark", "#zed", "#loader"]) and shown(p, "#eve")); b.close()

    print("- inside the iPhone app")
    b, c, p = session(pw, app=True); p.goto(IG + "/?variant=following"); p.wait_for_timeout(600)
    check("Instagram's bottom bar hidden, top bar stays", not shown(p, ".bar") and shown(p, "#logo")); b.close()

    for app in (True, False):
        b, c, p = session(pw, app=app, storage=["signedOut"]); p.goto(IG + "/"); p.wait_for_timeout(700)
        check(f"signed out, {'app' if app else 'browser'}: no Open Instagram button, Log in stays", not shown(p, "#openapp") and shown(p, "#login") and shown(p, "#landing"))
        if app: check("signed out, app: Instagram's bottom bar gone", not shown(p, ".bar"))
        else: check("signed out, browser: bar keeps Home, Messages, Profile, evenly spaced", (lambda x: len(x) == 3 and abs((x[1]-x[0])-(x[2]-x[1])) < 2)(p.evaluate("[...document.querySelectorAll('.bar.inner a')].filter(a=>a.getClientRects().length).map(a=>a.getBoundingClientRect().x)")))
        b.close()

    print("- options")
    b, c, p = session(pw, script=SCRIPT.replace("stories: false", "stories: true").replace("search: false", "search: true").replace("FEED_OF = 'following'", "FEED_OF = 'favorites'"))
    p.goto(IG + "/"); p.wait_for_timeout(700)
    check("stories, search and Favorites can be switched on", where(p) == "/?variant=favorites" and shown(p, "#trayouter") and shown(p, '.bar a[href="/explore/"]') and not shown(p, '.bar a[href="/reels/"]'), where(p))
    p.click('.bar a[href="/explore/"]'); p.wait_for_timeout(500)
    check("search opens the search page, not the grid", where(p) == "/explore/search/", where(p)); b.close()

    print("- nothing flashes up first")
    b, c, p = session(pw)
    c.add_init_script("""window.__flash = []; const tick = () => { for (const id of ['adOne','adTwo','sugOne','stranger','people','reelsrow']) { const e = document.getElementById(id); if (e && e.getClientRects().length) __flash.push(id) } requestAnimationFrame(tick) }; requestAnimationFrame(tick)""")
    p.goto(IG + "/?variant=following"); p.wait_for_timeout(600)
    p.click('.bar a[href="/me/"]'); p.wait_for_timeout(200); p.go_back(); p.wait_for_timeout(500)
    check("no ad or suggestion was on screen for even one frame", p.evaluate("__flash.length") == 0, p.evaluate("__flash")); b.close()

    print("- a page that refuses inline styles")
    b, c, p = session(pw, app=True, csp="script-src 'nonce-n'; style-src 'nonce-n'; style-src-attr 'unsafe-inline'")
    p.goto(IG + "/?variant=following"); p.wait_for_timeout(700)
    check("filter still hides ads and Reels links", shown(p, "#ana") and not any(shown(p, x) for x in ["#adOne", "#stranger", '#reelsrow', '.bar'])); b.close()

with sync_playwright() as pw:
    for DEVICE in ["iPhone 14 Pro", "Pixel 7"]:
        print(f"\n===== {DEVICE} =====")
        run(pw)

print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(not all(results))
