import json, pathlib
from playwright.sync_api import sync_playwright
SCRIPT = (pathlib.Path(__file__).parent.parent / "friends-only.user.js").read_text()
SPY = r"""window.__log = [];
const say = m => { if (__log.length < 60) __log.push(Math.round(performance.now()) + ' ' + m) };
new MutationObserver(rs => rs.forEach(r => {
  if (r.type === 'attributes') return say('attr ' + r.target.tagName + ' hidden=' + r.target.hasAttribute('data-fo-hide'));
  for (const n of r.addedNodes) { const t = n.textContent || ''; if (/open instagram/i.test(t) && n.nodeName !== 'SCRIPT') say('added ' + n.nodeName + ' len=' + t.length + ' conn=' + n.isConnected + ' in ' + r.target.nodeName) }
})).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-fo-hide'] });"""
TRACE = r"""if (/open instagram/i.test(leaf.textContent || '') && leaf.tagName !== 'SCRIPT') __log.push('leaf ' + leaf.tagName + ' len=' + leaf.textContent.length + ' kids=' + leaf.childElementCount + ' rx=' + APP_PROMPT.test(textOf(leaf)) + ' btn=' + !!leaf.closest('button') + ' dlg=' + !!leaf.closest('[role=dialog]') + ' path=' + path);
    """
def note(t, d):
    s = json.dumps(d, indent=1); print(s); print(f"::notice title={t}::" + s.replace("%", "%25").replace("\n", "%0A"))
anchor = "const button = leaf.closest("
assert SCRIPT.count(anchor) == 1
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices["Pixel 7"], locale="en-US")
    c.add_init_script(SPY); c.add_init_script("window.__friendsOnlyApp = true"); c.add_init_script(SCRIPT.replace(anchor, TRACE + anchor))
    p = c.new_page(); p.on("pageerror", lambda e: print("PE", e))
    p.goto("https://www.instagram.com/?variant=following", wait_until="domcontentloaded"); p.wait_for_timeout(8000)
    note("trace", p.evaluate("({log: __log, loads: performance.getEntriesByType('navigation').length})")); b.close()
