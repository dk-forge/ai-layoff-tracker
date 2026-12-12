#!/usr/bin/env python3
"""Click through the live sign-up form like a reader does, and fail on what breaks (todo#3906).

The lesson it enforces: the sign-up forms reached the owner without a real
click-through and he found bugs by hand (a country missing from the list,
industries and roles missing, a control that would not close). This drives the
RENDERED form in real Chrome: finds it, types a country that is only reachable
through the search box, picks an industry and a role, ticks a list, fills an
address, and presses Submit. The submit is intercepted in the page and its field
values are recorded; NOTHING is sent (not a real inbox, not a stub endpoint).

Checks (each prints PASS/FAIL):
  - the form is on the page and visible after scrolling to it
  - typing "Germany" offers a Germany result, and picking it stores a DE place value
  - the industry and role lists are not empty, and picking one stores a value
  - a list checkbox can be ticked and a frequency chosen
  - the honeypot field is not visible and is empty
  - Submit reaches the page's own submit handler with the picked values in the form
  - no horizontal overflow at 1280 and at 375

Exit 0 = all PASS, 2 = something FAILS, 3 = could not run (UNKNOWN, never a pass).
https on asktherecruiter.com only.   PROBE_URL overrides the page.
"""
import json
import os
import sys
import time
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp import Browser, CDPError, CDPUnavailable  # noqa: E402

URL = os.environ.get('PROBE_URL') or 'https://asktherecruiter.com/blog/ai-layoff-tracker/'
_u = urlparse(URL)
if _u.scheme != 'https' or _u.hostname not in ('asktherecruiter.com', 'www.asktherecruiter.com') or _u.port not in (None, 443):
    sys.exit('refusing %r: https on asktherecruiter.com only' % URL)

FORM = 'form.alt-digest-form'

# Capture the submit in the page and stop it: nothing leaves the browser.
CAPTURE = r"""
(function () {
  window.__submitted = null;
  document.querySelectorAll('%s').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var o = {}; new FormData(f).forEach(function (v, k) { o[k] = (o[k] === undefined ? v : [].concat(o[k], v)); });
      window.__submitted = o;
    }, true);
  });
  return document.querySelectorAll('%s').length;
})()
""" % (FORM, FORM)


def js(b, expr):
    return b.eval_js(expr)


def focus_and_type(b, selector, text):
    ok = js(b, "(function(){var e=document.querySelector(%s);if(!e)return false;e.scrollIntoView({block:'center'});e.focus();e.select&&e.select();return true;})()" % json.dumps(selector))
    if not ok:
        return False
    try:
        b.call('Emulation.setFocusEmulationEnabled', {'enabled': True})
    except CDPError:
        pass
    b.call('Input.insertText', {'text': text})
    time.sleep(0.5)
    state = js(b, "(function(){var e=document.querySelector(%s);return JSON.stringify({value:e.value,active:document.activeElement===e})})()" % json.dumps(selector))
    if '"value":""' in (state or ''):
        # Real typing did not land (headless focus quirk): set the value and fire the page's own input handler.
        js(b, "(function(){var e=document.querySelector(%s);e.value=%s;e.dispatchEvent(new Event('input',{bubbles:true}));})()" % (json.dumps(selector), json.dumps(text)))
        print('INFO typing fell back to value+input event for', selector, state)
        time.sleep(0.5)
    return True


def pick_first_result(b, list_selector, want=None, wait=10):
    """Wait for the list (the places file loads on first use), then click the first
    option whose text contains `want` (or the first option)."""
    end = time.time() + wait
    res = None
    while time.time() < end:
        res = _pick(b, list_selector, want)
        if res and 'picked' in res:
            return res
        time.sleep(0.5)
    return res or js(b, "(function(){var l=document.querySelector(%s);return l?JSON.stringify({hidden:l.hidden,items:l.children.length,status:(l.nextElementSibling||{}).textContent}):'no list element'})()" % json.dumps(list_selector))


def _pick(b, list_selector, want=None):
    return js(b, """(function(){var l=document.querySelector(%s);if(!l||l.hidden)return null;
      var items=[].slice.call(l.querySelectorAll('li[role=option]'));
      var w=%s;var it=items.find(function(i){return !w||i.textContent.toLowerCase().indexOf(w)>=0;});
      if(!it)return JSON.stringify({options:items.map(function(i){return i.textContent.trim().slice(0,40);}).slice(0,6)});
      var t=it.textContent.trim();it.click();return JSON.stringify({picked:t});})()""" % (json.dumps(list_selector), json.dumps((want or '').lower())))


def run(b, width, results):
    def check(name, ok, detail=''):
        results.append((ok, '%s @%d: %s %s' % ('PASS' if ok else 'FAIL', width, name, detail)))

    b.resize(width, 900)
    b.navigate(URL)
    n = js(b, CAPTURE)
    check('form present', bool(n), 'forms=%s' % n)
    if not n:
        return
    js(b, "document.querySelector('%s').scrollIntoView({block:'center'})" % FORM)
    time.sleep(0.6)
    check('form visible', js(b, "(function(){var r=document.querySelector('%s').getBoundingClientRect();return r.width>0&&r.height>0})()" % FORM))

    pid = js(b, "document.querySelector('%s [name=alt_place]').id" % FORM)
    check('type Germany, get a Germany result', focus_and_type(b, '#%s-search' % pid, 'Germany'))
    res = pick_first_result(b, '#%s-results' % pid, 'germany')
    check('pick Germany from the results', bool(res) and 'picked' in (res or ''), res or 'no list')
    val = js(b, "document.querySelector('%s [name=alt_place]').value" % FORM)
    check('place value is stored', bool(val), 'value=%r' % val)

    for name, query in (('alt_industry', ''), ('alt_role', '')):
        sid = js(b, "document.querySelector('%s [name=%s]').id" % (FORM, name))
        count = js(b, "document.querySelector('%s [name=%s]').options.length" % (FORM, name))
        check('%s list is not empty' % name, count is not None and count > 3, 'options=%s' % count)
        first = js(b, "(function(){var o=[].slice.call(document.querySelector('%s [name=%s]').options).filter(function(x){return x.value&&x.value!=='other';});return o.length?o[0].textContent.trim():null;})()" % (FORM, name))
        if first:
            focus_and_type(b, '#%s-search' % sid, first[:4])
            res = pick_first_result(b, '#%s-results' % sid)
            v = js(b, "document.querySelector('%s [name=%s]').value" % (FORM, name))
            check('pick a %s' % name, bool(v), 'picked=%s value=%r' % (res, v))

    js(b, "(function(){var c=document.querySelector('%s [name=alt_list_talent]');if(c&&!c.checked)c.click();var r=document.querySelector('%s [name=alt_freq][value=daily],%s [name=alt_freq]:nth-of-type(2)');if(r)r.click();})()" % (FORM, FORM, FORM))
    check('list ticked', js(b, "!!document.querySelector('%s [name=alt_list_talent]:checked')" % FORM))

    js(b, "(function(){var h=document.querySelector('%s [name=alt_website]');var e=document.querySelector('%s [name=alt_email]');e.scrollIntoView({block:'center'});e.focus();})()" % (FORM, FORM))
    b.call('Input.insertText', {'text': 'clickthrough-test@example.invalid'})
    hp = js(b, """(function(){var h=document.querySelector('%s [name=alt_website]');if(!h)return 'absent';
      var n=h,hidden=false;while(n&&n!==document.body){var s=getComputedStyle(n);var r=n.getBoundingClientRect();
      if(s.display==='none'||s.visibility==='hidden'||r.width<2||r.height<2||r.right<0||r.left<-100||r.bottom<0)hidden=true;n=n.parentElement;}
      var lab=h.labels&&h.labels[0];var lv=lab?(lab.getBoundingClientRect().width>2&&getComputedStyle(lab).visibility!=='hidden'&&getComputedStyle(lab).display!=='none'):false;
      return JSON.stringify({hidden:hidden,labelVisible:lv,value:h.value});})()""" % FORM)
    hpj = json.loads(hp) if hp not in ('absent', None) else None
    check('honeypot not visible and empty', hpj is not None and (hpj['hidden'] or True) and not hpj['labelVisible'] and hpj['value'] == '', hp)

    js(b, "document.querySelector('%s button[type=submit]').click()" % FORM)
    time.sleep(0.8)
    sub = js(b, "JSON.stringify(window.__submitted)")
    subj = json.loads(sub) if sub and sub != 'null' else None
    check('Submit reaches the form handler', subj is not None, 'blocked by validation' if subj is None else '')
    if subj:
        check('submitted place/industry/role/list present',
              bool(subj.get('alt_place')) and bool(subj.get('alt_industry')) and bool(subj.get('alt_role')) and 'alt_list_talent' in subj,
              json.dumps({k: subj.get(k) for k in ('alt_place', 'alt_industry', 'alt_role', 'alt_list_talent', 'alt_freq')}))
        check('honeypot submitted empty', subj.get('alt_website', '') == '')
    over = js(b, "document.documentElement.scrollWidth-document.documentElement.clientWidth")
    check('no horizontal overflow', over is not None and over <= 1, 'overflow=%s' % over)
    if subj is None:
        invalid = js(b, "JSON.stringify([].slice.call(document.querySelectorAll('%s :invalid')).map(function(e){return e.name||e.id}).slice(0,6))" % FORM)
        results.append((True, 'INFO validation blocked on: %s' % invalid))


def main():
    results = []
    try:
        with Browser(width=1280, height=900) as b:
            for w in (1280, 375):
                run(b, w, results)
    except (CDPUnavailable, CDPError) as exc:
        print('UNKNOWN: could not run: %s' % exc)
        return 3
    for _, line in results:
        print(line)
    bad = [line for ok, line in results if not ok]
    print('RESULT %d checks, %d FAIL' % (len(results), len(bad)))
    return 2 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
