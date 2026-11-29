/* Vendored from IzzoSol/shaddai-design-studio tools/dash-visual-lint.js (unchanged). Reads only window.SHADDAI. */
/* Dashboard visual lint — browser half.
   Reads ONLY window.SHADDAI (see CONTRACT.md). Paste into the console of /dashboard, or let
   tools/dash-visual-lint.mjs inject it headlessly.

   Usage:  await window.__dashLint()            -> every view in SHADDAI.views
           await window.__dashLint(['media'])   -> named views only
   Returns { views, global, contract } and sets window.__dashLint.exit. */
(function () {
  'use strict';

  var FLOOR = { tiny: 26, smallText: 9.5, contrast: 3.0, greySpread: 24, greyLum: 0.6, overflowPad: 4 };

  function rgb(s) {
    var m = /rgba?\(([^)]+)\)/.exec(s || '');
    if (!m) return null;
    var p = m[1].split(',').map(parseFloat);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  function lum(c) {
    function f(v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function bgOf(el) {
    while (el && el.nodeType === 1) {
      var c = rgb(getComputedStyle(el).backgroundColor);
      if (c && c.a > 0.5) return c;
      el = el.parentElement;
    }
    return { r: 6, g: 8, b: 11, a: 1 };
  }
  function ratio(a, b) { var l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); }
  function visible(el) {
    if (!el) return false;
    var r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0';
  }
  function sel(el) {
    return el.tagName.toLowerCase() +
      (el.id ? '#' + el.id : '') +
      (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
  }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function top(a, n) {
    var c = {};
    a.forEach(function (x) { var k = x.split(' ')[0]; c[k] = (c[k] || 0) + 1; });
    return Object.keys(c).sort(function (x, y) { return c[y] - c[x]; }).slice(0, n).map(function (k) { return k + '×' + c[k]; });
  }

  function lintRoot(root) {
    var out = { defaultCtl: [], tiny: [], smallText: [], lowContrast: [], unnamed: [], brokenImg: [], overflowX: false };
    var scroll = root.scrollWidth > root.clientWidth + FLOOR.overflowPad;
    out.overflowX = scroll;

    root.querySelectorAll('button,select,input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]),textarea').forEach(function (el) {
      if (!visible(el)) return;
      var s = getComputedStyle(el), bg = rgb(s.backgroundColor);
      // browser-default look: light grey/white fill on a dark UI. Accent fills are intentional,
      // so require low channel spread to call it grey rather than coloured.
      if (bg && bg.a > 0.5 && lum(bg) > FLOOR.greyLum &&
          Math.max(bg.r, bg.g, bg.b) - Math.min(bg.r, bg.g, bg.b) < FLOOR.greySpread) out.defaultCtl.push(sel(el));
      var r = el.getBoundingClientRect();
      if ((r.height < FLOOR.tiny || r.width < FLOOR.tiny) && el.tagName !== 'TEXTAREA') {
        out.tiny.push(sel(el) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
      }
      if (el.tagName === 'BUTTON' && !(el.textContent || '').trim() &&
          !el.getAttribute('aria-label') && !el.getAttribute('title')) out.unnamed.push(sel(el));
    });

    var n = 0;
    root.querySelectorAll('*').forEach(function (el) {
      if (n > 600) return;
      var own = [].some.call(el.childNodes, function (c) { return c.nodeType === 3 && c.textContent.trim().length > 1; });
      if (!own || !visible(el)) return;
      n++;
      var s = getComputedStyle(el), fs = parseFloat(s.fontSize);
      if (fs < FLOOR.smallText) out.smallText.push(sel(el) + ' ' + fs + 'px');
      var fg = rgb(s.color), bg = bgOf(el);
      if (fg && ratio(fg, bg) < FLOOR.contrast) out.lowContrast.push(sel(el) + ' ' + ratio(fg, bg).toFixed(1));
    });

    root.querySelectorAll('img').forEach(function (im) {
      if (visible(im) && im.complete && im.naturalWidth === 0) out.brokenImg.push((im.getAttribute('src') || '').slice(0, 50));
    });
    return out;
  }

  function contractState() {
    var S = window.SHADDAI;
    var miss = [];
    if (!S) return { ok: false, missing: ['window.SHADDAI'], views: [] };
    if (S.ready !== true) miss.push('SHADDAI.ready');
    if (!Array.isArray(S.views) || !S.views.length) miss.push('SHADDAI.views[]');
    if (typeof S.showView !== 'function') miss.push('SHADDAI.showView()');
    return { ok: miss.length === 0, missing: miss, views: (S && S.views) || [] };
  }

  window.__dashLint = async function (only, opts) {
    opts = opts || {};
    var settle = opts.settleMs || 700;
    var cs = contractState();

    if (!cs.ok) {
      window.__dashLint.exit = 2;
      return {
        contract: { ok: false, missing: cs.missing, views: 0 },
        listed: [],
        views: [],
        global: {},
        note: 'page contract missing — see tools/CONTRACT.md. Nothing was checked.'
      };
    }

    var names = only && only.length ? cs.views.filter(function (v) { return only.indexOf(v) > -1; }) : cs.views;
    var res = [], unshown = [], missingEl = [], redirected = [];

    for (var k = 0; k < names.length; k++) {
      var name = names[k], el = document.getElementById(name + 'View');
      if (!el) { missingEl.push(name); continue; }
      var out;
      try { out = await window.SHADDAI.showView(name); } catch (e) { unshown.push(name + ' (showView threw: ' + e.message + ')'); continue; }
      await sleep(settle);
      if (!visible(el)) {
        // showView may hand the request to a different view on purpose — a retired view routed
        // into its new home, or a gate that asks for a PIN first. That is a redirect, not a bug,
        // so it must not be counted as a failure. The test is deliberately name-agnostic: did
        // showView return the view that actually became active? Only a view that requested
        // nothing at all is genuinely unreachable.
        var activated = (out && typeof out === 'object' && out.activated) || null;
        if (activated && activated !== name) redirected.push(name + ' -> ' + activated);
        else unshown.push(name);
        continue;
      }
      var r = lintRoot(el);
      res.push({
        view: name,
        defaultCtl: r.defaultCtl.length, tiny: r.tiny.length, smallText: r.smallText.length,
        lowContrast: r.lowContrast.length, unnamed: r.unnamed.length, brokenImg: r.brokenImg.length,
        overflowX: r.overflowX,
        worst: {
          smallText: top(r.smallText, 5), defaultCtl: top(r.defaultCtl, 3),
          tiny: top(r.tiny, 3), lowContrast: top(r.lowContrast, 3), unnamed: top(r.unnamed, 3)
        }
      });
    }

    // fixed-position overlap (global)
    var fx = [].filter.call(document.querySelectorAll('body *'), function (e) {
      var s = getComputedStyle(e); return s.position === 'fixed' && visible(e);
    }).map(function (e) { return { s: sel(e), r: e.getBoundingClientRect() }; })
      .filter(function (o) { return o.r.width > 20 && o.r.height > 20 && o.r.width < innerWidth * 0.6; });
    var overlaps = [];
    for (var i = 0; i < fx.length; i++) for (var j = i + 1; j < fx.length; j++) {
      var a = fx[i].r, b = fx[j].r;
      if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) overlaps.push(fx[i].s + ' x ' + fx[j].s);
    }

    var findings = res.reduce(function (a, v) {
      return a + v.defaultCtl + v.tiny + v.smallText + v.lowContrast + v.unnamed + v.brokenImg + (v.overflowX ? 1 : 0);
    }, 0) + overlaps.length;

    window.__dashLint.exit = findings > 0 ? 1 : 0;
    return {
      contract: { ok: true, missing: [], views: cs.views.length },
      // the ids the contract claimed, so a caller can prove every one of them got walked
      listed: cs.views.slice(),
      views: res,
      global: { fixedOverlaps: overlaps.slice(0, 8), viewport: innerWidth + 'x' + innerHeight },
      unshown: unshown,
      redirected: redirected,
      missingViewEl: missingEl,
      findings: findings
    };
  };
  window.__dashLint.exit = 2;
})();
