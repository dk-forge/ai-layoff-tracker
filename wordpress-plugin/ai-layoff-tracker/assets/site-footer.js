/* Fold "Make it local (optional)" in the footer newsletter. Moves the legend
   text into a real button; the form, its fields and what it sends are untouched. */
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
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fold);
  else fold();
})();
