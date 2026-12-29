/* Footer newsletter, two small behaviours. The form, its fields and what it sends are untouched.
   1) Fold "Make it local (optional)": moves the legend text into a real button.
   2) Slim form: the choices, place fields and consent note open when someone starts to sign up
      (focus or typing in the email field, or pressing the send button), and the first press of
      the button only opens them, so nobody sends before the consent text and choices are on screen. */
(function () {
  function fold() {
    var sets = document.querySelectorAll('.atr-ft-inner .tit-signup-local');
    for (var i = 0; i < sets.length; i++) {
      var fs = sets[i];
      if (fs.classList.contains('atr-ft-fold')) continue;
      var lg = fs.querySelector(':scope > legend');
      if (!lg) continue;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'atr-ft-fold-btn';
      btn.setAttribute('aria-expanded', 'false');
      while (lg.firstChild) btn.appendChild(lg.firstChild);
      lg.appendChild(btn);
      fs.classList.add('atr-ft-fold');
      btn.addEventListener('click', function (e) {
        var f = e.currentTarget.closest('.tit-signup-local');
        var open = f.classList.toggle('is-open');
        e.currentTarget.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    }
  }
  function slim() {
    var forms = document.querySelectorAll('.atr-ft-inner .tit-signup form');
    for (var i = 0; i < forms.length; i++) {
      (function (form) {
        if (form.classList.contains('atr-ft-slim')) return;
        form.classList.add('atr-ft-slim');
        function open() { form.classList.add('is-open'); }
        form.addEventListener('focusin', function (e) {
          if (e.target && e.target.closest && e.target.closest('.tit-signup-submit')) return;
          open();
        });
        form.addEventListener('input', open);
        form.addEventListener('click', function (e) {
          var t = e.target;
          if (!t || !t.closest || !t.closest('.tit-signup-submit')) return;
          if (form.classList.contains('is-open')) return;
          e.preventDefault();
          open();
          var first = form.querySelector('input[name="consent"]');
          if (first) first.focus();
        }, true);
      })(forms[i]);
    }
  }
  function init() { fold(); slim(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
