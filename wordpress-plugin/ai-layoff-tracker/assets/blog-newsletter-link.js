/* "Newsletter" item in the blog's top menu (owner 2026-12-29). A plain menu item after Pricing on
   desktop and the last item before the sign-up button in the phone menu. It only scrolls to the footer
   newsletter and puts the cursor in its email field; the footer form opens its choices and consent note
   on focus (assets/site-footer.js). It adds no link to the bar itself and never reads or sends anything. */
(function () {
  function add() {
    var hdr = document.querySelector('header.atr-header');
    var nav = hdr && hdr.querySelector('.wp-block-navigation__container');
    if (!nav || nav.querySelector('[data-alt-newsletter-link]')) return;
    var li = document.createElement('li');
    li.className = 'wp-block-navigation-item atr-nav-newsletter';
    li.setAttribute('data-alt-newsletter-link', '1');
    var a = document.createElement('a');
    a.className = 'wp-block-navigation-item__content';
    a.setAttribute('href', '#atr-newsletter');
    a.textContent = 'Newsletter';
    li.appendChild(a);
    var cta = nav.querySelector('.atr-nav-cta');
    if (cta && cta.parentNode === nav) nav.insertBefore(li, cta); else nav.appendChild(li);
    a.addEventListener('click', function (e) {
      var target = document.getElementById('atr-newsletter');
      if (!target) return;
      e.preventDefault();
      var close = hdr.querySelector('.wp-block-navigation__responsive-container-close');
      if (close && close.offsetParent !== null) close.click();
      var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      target.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'center' });
      var email = target.querySelector('input[type="email"]');
      if (email) setTimeout(function () { email.focus({ preventScroll: true }); }, calm ? 0 : 400);
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add);
  else add();
})();
