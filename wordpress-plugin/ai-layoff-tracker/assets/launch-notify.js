(function (root) {
  'use strict';
  var doc = root.document;
  var MESSAGES = {
    422: 'That email address does not look right. Please check it.',
    403: 'The security check did not pass. Please try again.',
    429: 'Too many tries from this connection. Please try again later.',
    503: 'We could not save that just now. Please try again later.'
  };
  var tsLoading = false;
  function loadTurnstile(cb) {
    if (root.turnstile) return cb();
    if (!tsLoading) {
      tsLoading = true;
      var s = doc.createElement('script');
      s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
      s.async = true;
      doc.head.appendChild(s);
    }
    var tries = 0;
    var t = setInterval(function () {
      if (root.turnstile || ++tries > 50) { clearInterval(t); if (root.turnstile) cb(); }
    }, 100);
  }
  function init(box) {
    var cfg;
    try { cfg = JSON.parse(box.getAttribute('data-alt-launch')); } catch (e) { return; }
    var form = box.querySelector('form');
    var email = form.elements.email;
    var consent = form.elements.consent;
    var hp = form.elements.website;
    var btn = form.querySelector('button');
    var status = form.querySelector('.alt-launch-status');
    var widget = form.querySelector('.alt-launch-ts');
    var token = '';
    var rendered = false;
    function say(text, err) { status.textContent = text; status.className = 'alt-launch-status' + (err ? ' is-error' : ''); }
    function prepare() {
      if (rendered || !cfg.siteKey) return;
      rendered = true;
      loadTurnstile(function () {
        root.turnstile.render(widget, { sitekey: cfg.siteKey, callback: function (t) { token = t; } });
      });
    }
    email.addEventListener('focus', prepare);
    consent.addEventListener('focus', prepare);
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var addr = (email.value || '').trim();
      if (!addr || addr.indexOf('@') < 1) { say('Please enter your email address.', true); email.focus(); return; }
      if (!consent.checked) { say('Please tick the box so we know you want the email.', true); consent.focus(); return; }
      prepare();
      if (!token) { say('One moment, the security check is loading. Press the button again.', true); return; }
      btn.disabled = true;
      say('Sending...', false);
      var utm = {};
      (root.location.search || '').replace(/^\?/, '').split('&').forEach(function (kv) {
        var p = kv.split('=');
        if (/^utm_/.test(p[0])) utm[p[0]] = decodeURIComponent(p[1] || '').slice(0, 100);
      });
      launchIsOpen(cfg).then(function (open) {
        if (!open) { box.hidden = true; return null; }
        return fetch(cfg.endpoint, {
        method: 'POST', credentials: 'omit',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: addr, website: hp.value || '', turnstile_token: token,
          consent_version: cfg.version,
          landing_path: (root.location.pathname || '').slice(0, 200),
          utm: utm, referrer: (doc.referrer || '').slice(0, 200)
        })
      }); }).then(function (r) {
        if (r === null) return;
        if (r.ok) {
          // Honest answer: only an explicit confirmation_sent === true says "check your inbox".
          return r.json().catch(function () { return null; }).then(function (j) {
            if (j && j.confirmation_sent === true) { say(cfg.done, false); form.querySelector('.alt-launch-row').hidden = true; return; }
            say("That didn't work, please try again.", true);
            btn.disabled = false;
            if (root.turnstile) { try { root.turnstile.reset(widget); } catch (e) { /* ignore */ } token = ''; }
          });
        }
        say(MESSAGES[r.status] || 'We could not save that just now. Please try again later.', true);
        btn.disabled = false;
        if (root.turnstile) { try { root.turnstile.reset(widget); } catch (e) { /* ignore */ } token = ''; }
      }).catch(function () {
        say('We could not save that just now. Please try again later.', true);
        btn.disabled = false;
      });
    });
  }
  // Fail closed: true only when the app answers 200 with launch_open === true.
  function launchIsOpen(cfg) {
    if (!cfg.statusEndpoint || !root.fetch) return Promise.resolve(false);
    var ctl = root.AbortController ? new root.AbortController() : null;
    var timer = setTimeout(function () { if (ctl) ctl.abort(); }, 4000);
    return fetch(cfg.statusEndpoint, { credentials: 'omit', signal: ctl ? ctl.signal : undefined })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { return !!(j && j.launch_open === true); })
      .catch(function () { return false; })
      .then(function (ok) { clearTimeout(timer); return ok; });
  }
  root.altLaunchIsOpen = launchIsOpen;
  function reveal(box) {
    var cfg;
    try { cfg = JSON.parse(box.getAttribute('data-alt-launch')); } catch (e) { return; }
    launchIsOpen(cfg).then(function (ok) { if (ok) { box.hidden = false; init(box); } });
  }
  Array.prototype.forEach.call(doc.querySelectorAll('[data-alt-launch]'), reveal);
})(window);
