#!/usr/bin/env python3
"""Screenshot and measure the site header menus in dark mode (read-only).

For each viewport it forces data-theme=dark, saves a PNG of the top of the page,
prints the computed colours of every menu link, the menu toggle and its icon,
then (narrow viewport) opens the menu overlay and does the same.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp import Browser  # noqa: E402

URL = os.environ.get('PROBE_URL') or 'https://asktherecruiter.com/blog/ai-layoff-tracker/'
from urllib.parse import urlparse  # noqa: E402

_u = urlparse(URL)
if _u.scheme != 'https' or _u.hostname not in ('asktherecruiter.com', 'www.asktherecruiter.com') or _u.port not in (None, 443):
    sys.exit('refusing to probe %r: https on asktherecruiter.com only' % URL)

OUT = os.environ.get('PROBE_OUT', 'shots')
TAG = os.environ.get('PROBE_TAG', 'run')

MEASURE = r"""
(function () {
  function cs(el, p) { return getComputedStyle(el)[p]; }
  var rows = [];
  var sel = '.wp-block-navigation a, .wp-block-navigation button, .wp-block-navigation__responsive-container-open, .wp-block-navigation__responsive-container-close, header a, header button';
  document.querySelectorAll(sel).forEach(function (el) {
    var r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return;
    var bgEl = el, bg = 'rgba(0, 0, 0, 0)';
    while (bgEl && (bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent')) {
      bg = cs(bgEl, 'backgroundColor'); bgEl = bgEl.parentElement;
    }
    rows.push({tag: el.tagName + '.' + String(el.className).slice(0, 50),
      text: (el.textContent || '').trim().slice(0, 24),
      color: cs(el, 'color'), fill: cs(el, 'fill'), bg: bg, op: cs(el, 'opacity'),
      y: Math.round(r.top)});
  });
  document.querySelectorAll('.wp-block-navigation__submenu-container *').forEach(function (el) {
    var own = Array.prototype.some.call(el.childNodes, function (n) { return n.nodeType === 3 && n.textContent.trim(); });
    var r = el.getBoundingClientRect();
    if (!own || r.width < 1 || r.height < 1 || el.tagName === 'A') return;
    var bgEl = el, bg = 'rgba(0, 0, 0, 0)';
    while (bgEl && (bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent')) { bg = cs(bgEl, 'backgroundColor'); bgEl = bgEl.parentElement; }
    rows.push({tag: 'SUB ' + el.tagName + '.' + String(el.className).slice(0, 40), text: el.textContent.trim().slice(0, 24),
      color: cs(el, 'color'), fill: '', bg: bg, op: cs(el, 'opacity'), y: Math.round(r.top)});
  });
  document.querySelectorAll('.wp-block-navigation__submenu-container *').forEach(function (el) {
    if (el.children.length === 0 && /Free daily|^Where|^Read/.test(el.textContent) && el.getBoundingClientRect().width > 0) {
      var bgE = el, b2 = 'rgba(0, 0, 0, 0)';
      while (bgE && (b2 === 'rgba(0, 0, 0, 0)')) { b2 = cs(bgE, 'backgroundColor'); bgE = bgE.parentElement; }
      rows.push({tag: 'DESC ' + el.tagName + '.' + String(el.className).slice(0, 40), text: el.textContent.trim().slice(0, 24),
        color: cs(el, 'color'), fill: 'op' + cs(el, 'opacity'), bg: b2, op: cs(el, 'opacity'), y: 0});
    }
  });
  return JSON.stringify(rows);
})()
"""


def snap(b, name):
    import base64
    res = b.call('Page.captureScreenshot', {'format': 'png'})
    path = os.path.join(OUT, '%s-%s.png' % (TAG, name))
    with open(path, 'wb') as f:
        f.write(base64.b64decode(res['data']))
    print('saved', path)


def dump(b, label):
    print('==', label)
    for r in json.loads(b.eval_js(MEASURE)):
        print('  %-44s %-24s color=%s fill=%s bg=%s op=%s y=%s' % (
            r['tag'], repr(r['text']), r['color'], r['fill'], r['bg'], r['op'], r['y']))


CHAIN = r"""
(function () {
  var a = Array.prototype.filter.call(document.querySelectorAll('.wp-block-navigation a'),
    function (x) { return /Data Sources/.test(x.textContent) && x.getBoundingClientRect().width > 0; })[0];
  var out = [];
  while (a && a.nodeType === 1) {
    var c = getComputedStyle(a);
    out.push(a.tagName + '.' + String(a.className).slice(0, 90) + ' bg=' + c.backgroundColor + ' color=' + c.color + ' inline=' + (a.getAttribute('style') || '').slice(0, 80));
    a = a.parentElement;
  }
  return out.join('\n');
})()
"""


def mouse(b, x, y):
    b.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x, 'y': y})


def center(b, js_sel):
    return json.loads(b.eval_js(
        "(function(){var e=document.querySelector(%s);if(!e)return 'null';"
        "e.scrollIntoView({block:'center'});var r=e.getBoundingClientRect();"
        "return JSON.stringify({x:r.left+r.width/2,y:r.top+r.height/2});})()" % json.dumps(js_sel)))


def scenario(b, width, variant):
    import time
    b.resize(width, 900)
    b.navigate(URL)
    b.eval_js("document.documentElement.setAttribute('data-theme','dark')")
    css = os.environ.get('PROBE_CSS')
    if variant == 'after' and css:
        b.eval_js("var s=document.createElement('style');s.textContent=%s;document.head.appendChild(s);" % json.dumps(open(css).read()))
    tag = '%s-%d' % (variant, width)
    b.eval_js("window.scrollTo(0,0)")
    snap(b, tag + '-1-top')
    dump(b, tag + ' top')
    if width >= 782:
        pt = center(b, '.wp-block-navigation__container > .has-child')
        b.eval_js("window.scrollTo(0,0)")
        pt = json.loads(b.eval_js("(function(){var r=document.querySelector('.wp-block-navigation__container > .has-child').getBoundingClientRect();return JSON.stringify({x:r.left+r.width/2,y:r.top+r.height/2});})()"))
        mouse(b, pt['x'], pt['y'])
        time.sleep(0.8)
        snap(b, tag + '-2-dropdown-hover')
        print('CTAAFTER ' + str(b.eval_js("(function(){var a=document.querySelector('li.atr-nav-view a');var o=[];['a','li'].forEach(function(k){var e=k==='a'?a:a.parentElement;['::before','::after'].forEach(function(ps){var c=getComputedStyle(e,ps);o.push(k+ps+' '+c.color+' content='+c.content.slice(0,50)+' bg='+c.backgroundColor)})});return o.join(' | ')})()")))
        print('PSEUDO ' + str(b.eval_js("(function(){var out=[];document.querySelectorAll('header *').forEach(function(e){['::before','::after'].forEach(function(ps){var c=getComputedStyle(e,ps).content;if(c&&c!=='none'&&c!=='normal'&&c.length>6)out.push(e.tagName+'.'+String(e.className).slice(0,50)+ps+' '+c.slice(0,70)+' color='+getComputedStyle(e,ps).color+' bg='+getComputedStyle(e,ps).backgroundColor+' disp='+getComputedStyle(e,ps).display)})});return out.join(' || ')})()")))
        print('CTAHTML ' + str(b.eval_js("(document.querySelector('li.atr-nav-view')||{outerHTML:'none'}).outerHTML.slice(0,900)")))
        print('CTACHAIN\n' + b.eval_js(CHAIN.replace('Data Sources', 'View AI Layoff')))
        dump(b, tag + ' dropdown hover')
        # keyboard focus ring on a submenu link
        b.eval_js("var l=document.querySelector('.wp-block-navigation__submenu-container a'); if(l) l.focus();")
        snap(b, tag + '-3-dropdown-focus')
        mouse(b, 5, 700)
        b.eval_js("document.activeElement && document.activeElement.blur()")
    b.eval_js("window.scrollTo(0,900)")
    time.sleep(0.5)
    snap(b, tag + '-4-scrolled-header')
    dump(b, tag + ' scrolled')
    for name, sel in (('5-tabs', '#alt-tabs'), ('6-filterbar', '#alt-filterbar-body')):
        if center(b, sel):
            time.sleep(0.4)
            snap(b, '%s-%s' % (tag, name))
    if width < 782:
        b.eval_js("window.scrollTo(0,0)")
        b.eval_js("var o=document.querySelector('.wp-block-navigation__responsive-container-open'); if(o) o.click();")
        time.sleep(1)
        snap(b, tag + '-7-menu-open')
        dump(b, tag + ' menu open')
        print('CHAIN\n' + b.eval_js(CHAIN))


def main():
    os.makedirs(OUT, exist_ok=True)
    variants = ['before'] + (['after'] if os.environ.get('PROBE_CSS') else [])
    for variant in variants:
        for width in (1280, 375):
            with Browser(width=width, height=900) as b:
                scenario(b, width, variant)
    return 0


if __name__ == '__main__':
    sys.exit(main())
