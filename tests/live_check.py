import json, pathlib
from playwright.sync_api import sync_playwright
SCRIPT = (pathlib.Path(__file__).parent.parent / "friends-only.user.js").read_text()
SPY = """window.__log=[]; { const M = window.MutationObserver; window.MutationObserver = class extends M { constructor(cb) { super((r, o) => { window.__calls = (window.__calls||0)+1; try { return cb(r, o) } catch (e) { if (__log.length < 40) __log.push(String(e && e.stack || e).slice(0, 500)); throw e } }) } } }
addEventListener('error', e => { if (__log.length < 40) __log.push('error: ' + e.message + ' ' + e.filename + ':' + e.lineno) }, true);"""
def note(t, d):
    s = json.dumps(d, indent=1); print(s); print(f"::notice title={t}::" + s.replace("%", "%25").replace("\n", "%0A"))
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices["Pixel 7"], locale="en-US")
    c.add_init_script(SPY); c.add_init_script("new MutationObserver(rs => rs.forEach(r => { if (r.type === 'attributes') __log.push('attr ' + r.target.tagName + ' now ' + r.target.hasAttribute('data-fo-hide') + ' t=' + Math.round(performance.now())); else for (const n of r.addedNodes) { const t = n.textContent || ''; if (/open instagram/i.test(t) && t.length < 400) __log.push('added ' + n.nodeName + ' conn=' + n.isConnected + ' t=' + Math.round(performance.now())) } })).observe(document, {childList: true, subtree: true, attributes: true, attributeFilter: ['data-fo-hide']})"); c.add_init_script("window.__friendsOnlyApp = true"); c.add_init_script(SCRIPT.replace("function start() {", "function start() { __log.push('start root=' + !!root() + ' ready=' + document.readyState);").replace("const button = leaf.closest(", "if (/open instagram/i.test(leaf.textContent||'')) __log.push('leaf ' + leaf.tagName + ' [' + textOf(leaf) + '] rx=' + APP_PROMPT.test(textOf(leaf)) + ' btn=' + !!leaf.closest('button') + ' dlg=' + !!leaf.closest('[role=\\"dialog\\"]') + ' path=' + path + ' conn=' + leaf.isConnected + ' t=' + Math.round(performance.now())); const button = leaf.closest(").replace("function onChanges(changes) {", "function onChanges(changes) { window.__mine = (window.__mine||0)+1;"))
    p = c.new_page(); con = []; p.on("console", lambda m: con.append(m.text[:200]) if m.type == "error" else None); p.on("pageerror", lambda e: con.append("PE " + str(e)[:300]))
    p.goto("https://www.instagram.com/?variant=following", wait_until="domcontentloaded"); p.wait_for_timeout(8000)
    a = p.evaluate("({log: __log, calls: window.__calls, mine: window.__mine, home: document.documentElement.hasAttribute('data-fo-home'), attrs: document.documentElement.getAttributeNames(), hidden: document.querySelectorAll('[data-fo-hide]').length, toggle: String(Element.prototype.toggleAttribute).slice(0,80), closest: String(Element.prototype.closest).slice(0,60)})")
    p.evaluate("document.body.insertAdjacentHTML('beforeend', '<button id=fo-test><div>Use the app</div></button>')"); p.wait_for_timeout(600)
    a["testHidden"] = p.evaluate("document.getElementById('fo-test').outerHTML"); a["mine2"] = p.evaluate("window.__mine")
    a["btn"] = p.evaluate("[...document.querySelectorAll('button')].map(b => b.outerHTML.slice(0, 700)).slice(0, 2)")
    a["console"] = con[:8]; note("debug", a); b.close()
