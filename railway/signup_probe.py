#!/usr/bin/env python3
"""Read-only: describe the sign-up forms and pop-up on a live page (todo#3906, step 1).

Prints, per viewport, the forms, their fields and labels, the buttons that look like
sign-up triggers, any dialog, and what Escape does to it. It
submits nothing and posts nothing; it does not test outside-click dismissal (the ALT form is inline, there is no pop-up to dismiss) (the page's fetch is replaced by a stub before
anything is clicked). https on asktherecruiter.com only.
"""
import json
import os
import sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp import Browser  # noqa: E402

URL = os.environ.get('PROBE_URL') or 'https://asktherecruiter.com/blog/ai-layoff-tracker/'
_u = urlparse(URL)
if _u.scheme != 'https' or _u.hostname not in ('asktherecruiter.com', 'www.asktherecruiter.com') or _u.port not in (None, 443):
    sys.exit('refusing to probe %r: https on asktherecruiter.com only' % URL)

STUB = "window.__posts=[];window.fetch=(function(o){return function(u,i){if(i&&i.method&&i.method.toUpperCase()!=='GET'){window.__posts.push(String(u));return Promise.resolve(new Response('{\"ok\":true}',{status:200,headers:{'Content-Type':'application/json'}}));}return o.apply(this,arguments);};})(window.fetch);"

DESCRIBE = r"""
(function () {
  function vis(el) { var r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; }
  function d(el) { return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 3).join('.') : ''); }
  var out = {forms: [], triggers: [], dialogs: [], overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
  document.querySelectorAll('form').forEach(function (f) {
    out.forms.push({el: d(f), visible: vis(f), action: f.getAttribute('action') || '', fields: Array.prototype.map.call(
      f.querySelectorAll('input,select,textarea,button'), function (x) {
        var lab = x.labels && x.labels[0] ? x.labels[0].textContent.trim().slice(0, 30) : (x.getAttribute('aria-label') || '');
        return x.tagName.toLowerCase() + ':' + (x.type || '') + ':' + (x.name || x.id || '') + ':' + lab + (vis(x) ? '' : ':HIDDEN');
      }).slice(0, 40)});
  });
  document.querySelectorAll('a,button').forEach(function (b) {
    var t = (b.textContent || '').trim().toLowerCase();
    if (/subscribe|sign.?up|newsletter|get the|join|notify|alert/.test(t) && vis(b))
      out.triggers.push(d(b) + ' | ' + t.slice(0, 40) + ' | href=' + (b.getAttribute('href') || ''));
  });
  document.querySelectorAll('dialog,[role=dialog],[aria-modal=true],.modal,[class*=modal],[class*=popup],[class*=pop-up]').forEach(function (m) {
    out.dialogs.push({el: d(m), visible: vis(m), open: m.open === true, closeButtons: Array.prototype.map.call(
      m.querySelectorAll('button,[role=button],a'), function (x) { return d(x) + '|' + (x.getAttribute('aria-label') || x.textContent.trim().slice(0, 12)); })
      .filter(function (s) { return /close|×|✕|x\b/i.test(s); }).slice(0, 5)});
  });
  return JSON.stringify(out);
})()
"""


def main():
    with Browser(width=1280, height=900) as b:
        for w in (1280, 375):
            b.resize(w, 900)
            b.navigate(URL)
            b.eval_js(STUB)
            print('== viewport', w, URL)
            print(b.eval_js(DESCRIBE))
            trig = b.eval_js("""(function(){var c=[].slice.call(document.querySelectorAll('a,button')).filter(function(b){
              var t=(b.textContent||'').trim().toLowerCase();var r=b.getBoundingClientRect();
              return /subscribe|sign.?up|newsletter|get the|notify/.test(t)&&r.width>0&&b.tagName!=='A'||(/subscribe|sign.?up/.test(t)&&r.width>0&&(b.getAttribute('href')||'#').charAt(0)==='#');});
              if(!c.length)return null;c[0].scrollIntoView({block:'center'});var r=c[0].getBoundingClientRect();
              return JSON.stringify({text:c[0].textContent.trim().slice(0,40),x:r.left+r.width/2,y:r.top+r.height/2});})()""")
            print('first trigger:', trig)
            if not trig:
                continue
            t = json.loads(trig)
            for kind in ('click', 'escape'):
                if kind == 'click':
                    b.call('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': t['x'], 'y': t['y'], 'button': 'left', 'clickCount': 1})
                    b.call('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': t['x'], 'y': t['y'], 'button': 'left', 'clickCount': 1})
                    import time
                    time.sleep(1.2)
                    print('after click:', b.eval_js(DESCRIBE))
                elif kind == 'escape':
                    for ty in ('keyDown', 'keyUp'):
                        b.call('Input.dispatchKeyEvent', {'type': ty, 'key': 'Escape', 'code': 'Escape', 'windowsVirtualKeyCode': 27})
                    time.sleep(0.8)
                    print('after Escape: dialogs=', json.loads(b.eval_js(DESCRIBE))['dialogs'])


if __name__ == '__main__':
    main()
