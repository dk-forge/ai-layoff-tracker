/* One login, one dashboard (Dk 2026-12-23): see includes/header-dashboard-link.php. */
(function(){try{
  var signedIn=false,now=Math.floor(Date.now()/1000);
  for(var i=0;i<localStorage.length;i++){
    var k=localStorage.key(i);
    if(!/^sb-[a-z0-9]+-auth-token$/.test(k))continue;
    var v=null;try{v=JSON.parse(localStorage.getItem(k)||'null');}catch(e2){}
    if(v&&v.access_token&&typeof v.expires_at==='number'&&isFinite(v.expires_at)&&v.expires_at>now){signedIn=true;break;}
  }
  var hdr=document.querySelector('header.atr-header');
  if(!hdr||hdr.querySelector('[data-alt-dashboard-link]'))return;
  var cta=hdr.querySelector('a.wp-block-button__link');
  var slot=cta&&(cta.closest('.wp-block-buttons')||cta.parentNode);
  function put(a){if(slot&&slot.parentNode)slot.parentNode.insertBefore(a,slot);else hdr.appendChild(a);}
  function link(href,label,flag,extra){
    var a=document.createElement('a');
    a.setAttribute('href',href);a.setAttribute(flag[0],flag[1]);a.textContent=label;
    a.style.cssText='font-weight:600;white-space:nowrap;text-decoration:none;color:inherit;margin-right:16px'+(extra||'');
    put(a);
  }
  /* Jobs is open to everyone, signed in or not (Dk 2026-12-24). */
  link('https://asktherecruiter.com/jobs','Jobs',['data-alt-jobs-link','1']);
  /* Community: only for an approved member, and only while signed in. The app sets this yes/no
     after asking the server and clears it at sign-out; unknown or missing means hidden. */
  var member=false;try{member=signedIn&&localStorage.getItem('atr_community_member')==='1';}catch(e3){}
  if(member)hdr.className+=' atr-has-community';
  if(member)link('https://community.asktherecruiter.com/','Community',['data-alt-community-link','1'],';border:1px solid currentColor;border-radius:8px;padding:4px 10px');
  /* Signed out: the bar had no way to sign in (Dk 2026-12-24), so show Log in in the same slot.
     Same words as the app: "Log in" and the launch button (see below). Only the label and link of the
     main button change, and only when signed out. */
  link(signedIn?'https://asktherecruiter.com/dashboard':'https://asktherecruiter.com/?login=1',signedIn?'Dashboard':'Log in',['data-alt-dashboard-link',signedIn?'1':'signin']);
  /* Dk 2026-12-30: the top button matches the new homepage's ("Tell me when I can try it") and opens the launch page. */
  if(!signedIn&&cta){
    cta.setAttribute('href','https://asktherecruiter.com/launch');
    /* The full words ran past the screen edge up to about 700px wide (checked at 320 to 700), so narrow screens read "Notify me". */
    var longLabel='Tell me when I can try it',mq2=(typeof window!=='undefined'&&window.matchMedia)?window.matchMedia('(max-width:700px)'):null;
    var fit2=function(){cta.textContent=mq2&&mq2.matches?'Notify me':longLabel;};
    fit2();if(mq2&&mq2.addEventListener)mq2.addEventListener('change',fit2);
  }
  /* Signed in on a phone the long label "Tailor my resume" pushed the button off the screen next to
     Dashboard (checked at 375 and 320 px), so up to 1100px it reads "Tailor"; wider screens keep the full label. */
  if(signedIn&&cta&&typeof window!=='undefined'&&window.matchMedia){
    var full=cta.textContent,mq=window.matchMedia('(max-width:1100px)');
    var fit=function(){cta.textContent=mq.matches?'Tailor':full;};
    fit();if(mq.addEventListener)mq.addEventListener('change',fit);
  }
  /* Phones: the bar has no room for Jobs or Community, so the same two links go into the menu list
     (hidden above 600px in blog-legacy-css.php, where the bar already shows them). Same rules as above:
     Jobs for everyone, Community only for a signed-in member. */
  var nav=hdr.querySelector('.wp-block-navigation__container');
  if(nav&&!nav.querySelector('[data-alt-phone-menu]')){
    var before=nav.querySelector('.atr-nav-cta');
    var item=function(href,label){
      var li=document.createElement('li');li.className='wp-block-navigation-item atr-nav-phone-only';li.setAttribute('data-alt-phone-menu','1');
      var a=document.createElement('a');a.className='wp-block-navigation-item__content';a.setAttribute('href',href);a.textContent=label;
      li.appendChild(a);if(before&&before.parentNode===nav)nav.insertBefore(li,before);else nav.appendChild(li);
    };
    item('https://asktherecruiter.com/jobs','Jobs');
    if(member)item('https://community.asktherecruiter.com/','Community');
  }
}catch(e){}})();
/* Escape closes an open header submenu and returns focus to its toggle (Dk 2026-12-29: menus needed a second click). */
(function(){try{
  if(typeof document==='undefined'||!document.addEventListener)return;
  document.addEventListener('keydown',function(e){
    if(e.key!=='Escape')return;
    var open=document.querySelectorAll('.atr-header .wp-block-navigation__submenu-icon[aria-expanded="true"]');
    for(var i=0;i<open.length;i++){open[i].click();if(open[i].focus)open[i].focus();}
  });
}catch(e){}})();
