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

URL = os.environ.get('PROBE_URL', 'https://asktherecruiter.com/blog/ai-layoff-tracker/')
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


def main():
    os.makedirs(OUT, exist_ok=True)
    for width in (1280, 375):
        with Browser(width=width, height=900) as b:
            b.resize(width, 900)
            b.navigate(URL)
            b.eval_js("document.documentElement.setAttribute('data-theme','dark')")
            css = os.environ.get('PROBE_CSS')
            if css:  # prove a not-yet-deployed stylesheet by appending it last
                b.eval_js("var s=document.createElement('style');s.textContent=%s;document.head.appendChild(s);" % json.dumps(open(css).read()))
            snap(b, 'dark-%d' % width)
            dump(b, 'dark %d' % width)
            if width < 782:
                b.eval_js("var o=document.querySelector('.wp-block-navigation__responsive-container-open'); if(o) o.click();")
                import time
                time.sleep(1)
                snap(b, 'dark-%d-menu-open' % width)
                dump(b, 'dark %d menu open' % width)
                print('CHAIN\n' + b.eval_js(CHAIN))
    return 0


if __name__ == '__main__':
    sys.exit(main())
