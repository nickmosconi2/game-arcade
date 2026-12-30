// ==UserScript==
// @name         Friends Only
// @namespace    friends-only
// @version      1.1.0
// @description  Instagram with only your messages and posts from people you follow.
// @match        https://www.instagram.com/*
// @run-at       document-start
// @inject-into  content
// @noframes
// @grant        none
// ==/UserScript==

(() => {
  'use strict';
  if (window.__friendsOnly) return;
  window.__friendsOnly = true;

  // ---- Your choices: change false to true to bring something back ----------
  const SHOW = {
    stories: false, // the row of story circles above the feed
    search: false,  // finding accounts by name (the Explore grid stays blocked)
  };
  // 'following' = everyone you follow. 'favorites' = only accounts on your Instagram Favorites list.
  const FEED_OF = 'following';

  // Set by the iPhone and Android apps, which draw their own Friends and Messages tabs.
  const IN_APP = !!window.__friendsOnlyApp;
  const FEED = `/?variant=${FEED_OF}`; // Instagram's own feed of just those people, newest first
  const isFeed = (url) => url.pathname === '/' && url.searchParams.get('variant') === FEED_OF;
  const here = () => new URL(location.href);
  const root = () => document.documentElement;

  // ==== 1. Pages: anything that isn't messages or people you follow is closed

  // Where a link should go instead. null = fine as it is, '' = go nowhere.
  function reroute(url) {
    const p = url.pathname;
    if (p === '/') return isFeed(url) ? null : FEED;
    const reel = p.match(/^\/reels\/([\w-]+)\/?$/);
    if (reel && reel[1] !== 'audio') return `/reel/${reel[1]}/`; // that one video, not the endless player
    if (/^\/reels(\/|$)/.test(p)) return '';
    if (SHOW.search && /^\/explore\/search\/?$/.test(p)) return null;
    if (SHOW.search && /^\/explore\/?$/.test(p)) return '/explore/search/';
    if (/^\/(explore|shop|shopping)(\/|$)/.test(p)) return '';
    return null;
  }

  // Never bounce between two pages: at most 3 redirects in 10 seconds.
  function mayRedirect() {
    try {
      const now = Date.now();
      const recent = JSON.parse(sessionStorage.getItem('fo:hops') || '[]').filter((t) => now - t < 10000);
      if (recent.length >= 3) return false;
      sessionStorage.setItem('fo:hops', JSON.stringify([...recent, now]));
    } catch { /* storage blocked: carry on without the guard */ }
    return true;
  }

  let path = null;
  let onFeed = false;   // this visit to the home page began on the right feed
  let restored = false; // its address was already put back once
  let lastTap = 0;
  function onPage() {
    const url = here();
    if (url.pathname === path) {
      // Still the home page, but "?variant=..." is gone from the address. Right after a tap
      // that means the normal feed was opened: go back. Otherwise Instagram only tidied the
      // address while showing the same feed: put it back, once, without reloading.
      if (path !== '/' || !onFeed || isFeed(url)) return;
      if (Date.now() - lastTap < 1500) { onFeed = false; if (mayRedirect()) location.replace(FEED); }
      else if (!restored) { restored = true; history.replaceState(history.state, '', FEED); }
      return;
    }
    path = url.pathname;
    onFeed = isFeed(url);
    restored = false;
    root().toggleAttribute('data-fo-home', path === '/');
    const to = reroute(url);
    if (to !== null && mayRedirect()) location.replace(to || FEED);
  }

  // Catch taps before Instagram's own code sees them.
  addEventListener('click', (e) => {
    lastTap = Date.now();
    const a = e.target instanceof Element && e.target.closest('a[href]');
    if (!a) return;
    let url;
    try { url = new URL(a.href, location.href); } catch { return; }
    if (url.origin !== location.origin) return;
    const to = reroute(url);
    if (to === null) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    if (to === FEED && location.pathname === '/') scrollTo({ top: 0, behavior: 'smooth' });
    else if (to) location.assign(to);
  }, true);

  // ==== 2. Things that can be hidden by their link alone

  const STORY = '[aria-label^="Story by" i]:not(article *)';
  const REELS = 'a[href="/reels/"], a[href^="/reels/?"]';
  const EXPLORE = 'a[href="/explore/"], a[href^="/explore/?"]';
  const css = `
    [data-fo-hide] { display: none !important; }
    ${REELS}, a[href="/explore/people/"],
    a[href^="instagram://"], a[href*="apps.apple.com"][href*="389801252"] { display: none !important; }
    ${SHOW.search ? '' : `${EXPLORE} { display: none !important; }`}
    ${SHOW.stories ? '' : `html[data-fo-home] [data-pagelet="story_tray"],
    html[data-fo-home] ${STORY} { display: none !important; }`}
    /* "Suggested posts" ends the feed: it and everything after it goes, including
       the loader, so nothing more is fetched behind your back. */
    html[data-fo-home] [data-fo-end], html[data-fo-home] [data-fo-end] ~ * { display: none !important; }
  `;

  const hide = (el, on = true) => el && el !== document.body && el.toggleAttribute('data-fo-hide', on);

  // ==== 3. The feed: every post has to pass

  const AD = /^sponsored(\s*[·•|].*)?$/i;
  const SUGGESTED = /^suggested( for you| posts?| reels?| threads?| accounts?)?$/i;
  const FEED_END = /^suggested posts?$/i;
  const FOLLOW = /^follow$/i; // someone you follow shows no Follow button
  const AD_BUTTON = /^(shop now|learn more|install now|sign up|book now|get offer|download|order now|subscribe|get quote|apply now|contact us|watch more|play game)$/i;

  const leaves = (el) => [el, ...el.querySelectorAll('span,h1,h2,h3,h4,div,a,button')].filter((n) => !n.childElementCount);
  const textOf = (el) => (el.textContent || '').trim();

  // The part of a post above its photo or video: name, label, Follow button.
  function inHeader(post, node) {
    const media = [...post.querySelectorAll('video, img')].find((m) => !/profile picture/i.test(m.alt || '') && !m.closest('header'));
    return !media || !!(media.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_PRECEDING);
  }

  const leavesInstagram = (a) => {
    try {
      const h = new URL(a.href).hostname;
      return h === 'l.instagram.com' || !/(^|\.)(instagram|facebook|meta|threads)\.(com|net)$/.test(h);
    } catch { return false; }
  };

  function isUnwanted(post) {
    for (const leaf of leaves(post)) {
      const t = textOf(leaf);
      if (!t || t.length > 40) continue;
      if ((AD.test(t) || SUGGESTED.test(t)) && inHeader(post, leaf)) return true;
      if (FOLLOW.test(t) && leaf.closest('button,[role="button"]') && inHeader(post, leaf)) return true;
      const link = AD_BUTTON.test(t) && leaf.closest('a[href]');
      if (link && leavesInstagram(link)) return true;
    }
    return false;
  }

  // The biggest box around `el` that holds no post and no navigation.
  function blockAround(el) {
    let box = el;
    while (box.parentElement && !/^(MAIN|SECTION|BODY)$/.test(box.parentElement.tagName)
      && !box.parentElement.querySelector(`article, ${HOME}, a[href^="/direct/"]`)) box = box.parentElement;
    return box;
  }

  // Suggestion rows between posts ("Suggested for you", "Suggested reels").
  function checkLabel(leaf) {
    const t = textOf(leaf);
    if (!t || t.length > 40 || !SUGGESTED.test(t)) return;
    if (!document.querySelector('article')) return; // too early to tell what surrounds it; looked at again later
    const box = blockAround(leaf);
    if (FEED_END.test(t)) box.setAttribute('data-fo-end', '');
    else hide(box);
  }

  // ==== 4. "Use the app" pop-ups

  const APP_PROMPT = /^(open|use|get|switch to)( the)? (app|instagram)( app)?$/i;
  function checkAppPrompt(leaf) {
    const button = leaf.closest('a,button,[role="button"]');
    if (!button || !APP_PROMPT.test(textOf(leaf))) return;
    const dialog = leaf.closest('[role="dialog"]');
    if (!dialog) { if (!path.startsWith('/direct/')) hide(button); return; } // a friend may well write "use the app"
    const no = leaves(dialog).find((n) => /^(not now|cancel|close)$/i.test(textOf(n)));
    if (no) no.click(); else hide(dialog);
  }

  // ==== 5. Instagram's own bottom bar

  const HOME = 'a[href="/"], a[href^="/?"]';
  function checkBar() {
    for (const link of document.querySelectorAll(HOME)) {
      // The bar is the outermost thing around the Home button that is pinned to the bottom edge.
      let bar = null;
      for (let n = link.parentElement; n && n !== document.body; n = n.parentElement) {
        const r = n.getBoundingClientRect();
        if (r.height > 130 || (r.height && r.top < innerHeight / 2)) break;
        if (/fixed|sticky/.test(getComputedStyle(n).position)) bar = n;
      }
      if (!bar) continue;
      if (IN_APP) { hide(bar); continue; }
      // In Safari the bar stays; the empty slots of the hidden buttons go, so the rest space evenly.
      let row = link.parentElement;
      while (row !== bar && row.querySelectorAll('a[href]').length < 3) row = row.parentElement;
      for (const gone of row.querySelectorAll(REELS + (SHOW.search ? '' : ', ' + EXPLORE))) {
        let slot = gone;
        while (slot.parentElement !== row && slot.parentElement.querySelectorAll('a[href]').length === 1) slot = slot.parentElement;
        hide(slot);
      }
    }
  }

  // ==== 6. A reel someone sent you plays, but you can't swipe on to the next one

  let held = null; // the full-screen player under the finger
  let from = null;
  function playerUnder(target) {
    for (let n = target; n && n !== document.body && n !== root(); n = n.parentElement) {
      if (!/auto|scroll/.test(getComputedStyle(n).overflowY) || n.scrollHeight <= n.clientHeight + 10) continue;
      // The first scrolling box decides: a comments list inside the player still scrolls.
      const full = [...n.querySelectorAll('video')].some((v) => {
        const r = v.getBoundingClientRect();
        return r.height >= innerHeight * 0.75 && r.width >= innerWidth * 0.6;
      });
      return full ? n : null;
    }
    return null;
  }
  const nonPassive = { capture: true, passive: false };
  addEventListener('touchstart', (e) => {
    held = e.touches.length === 1 && e.target instanceof Element && path !== '/' ? playerUnder(e.target) : null;
    from = held && { x: e.touches[0].clientX, y: e.touches[0].clientY };
  }, nonPassive);
  addEventListener('touchmove', (e) => {
    if (!held || e.touches.length !== 1) return;
    const dx = Math.abs(e.touches[0].clientX - from.x), dy = Math.abs(e.touches[0].clientY - from.y);
    if (dy >= dx) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, nonPassive);
  addEventListener('touchend', () => { held = null; }, true);
  addEventListener('wheel', (e) => {
    if (path !== '/' && e.target instanceof Element && playerUnder(e.target)) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, nonPassive);

  // ==== 7. Keep up with the page as Instagram builds it

  // Runs before each repaint, so what gets hidden never flashes up first.
  let seenPost = false;
  function onChanges(changes) {
    onPage();
    const home = path === '/';
    const posts = new Set();
    const added = new Set();
    const inPosts = new Set();
    for (const c of changes) {
      const nodes = c.type === 'characterData' ? [c.target.parentElement] : c.addedNodes;
      for (let n of nodes) {
        if (n && n.nodeType === Node.TEXT_NODE) n = n.parentElement;
        if (!n || n.nodeType !== Node.ELEMENT_NODE || !n.isConnected) continue;
        const post = n.closest('article');
        if (post) { posts.add(post); inPosts.add(n); }
        else { added.add(n); for (const a of n.querySelectorAll('article')) posts.add(a); }
      }
    }
    if (home) {
      for (const post of posts) hide(post, isUnwanted(post));
      if (!seenPost && document.querySelector('article')) { seenPost = true; added.add(document.body); } // labels that came before the first post
    } else seenPost = false;
    for (const n of added) {
      if (home && !SHOW.stories && seenPost) for (const s of n.querySelectorAll(STORY)) hide(blockAround(s));
      for (const leaf of leaves(n)) {
        if (home && !leaf.closest('article')) checkLabel(leaf);
        checkAppPrompt(leaf);
      }
    }
    // Instagram wraps its signed-out page in a "post" too, "Open Instagram" button included.
    for (const n of inPosts) for (const leaf of leaves(n)) checkAppPrompt(leaf);
    if (added.size) checkBar();
  }

  function start() {
    const style = document.createElement('style');
    style.id = 'friends-only';
    style.textContent = css;
    root().append(style);
    if (!style.sheet?.cssRules.length) { // the page refused an inline style: same rules, another door
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(css);
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
    }
    onPage();
    new MutationObserver(onChanges).observe(root(), { childList: true, subtree: true, characterData: true });
    if (document.body) onChanges([{ type: 'childList', addedNodes: [document.body] }]); // started late
    addEventListener('popstate', onPage);
    addEventListener('pageshow', (e) => { if (e.persisted) { path = null; onPage(); } });
    setInterval(onPage, 500); // a page change that touched nothing we watch
  }

  if (root()) start();
  else new MutationObserver((_, o) => { if (root()) { o.disconnect(); start(); } }).observe(document, { childList: true });
})();
