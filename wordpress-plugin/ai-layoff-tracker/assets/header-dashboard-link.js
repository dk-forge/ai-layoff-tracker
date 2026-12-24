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
  var a=document.createElement('a');
  /* Signed out: the bar had no way to sign in (Dk 2026-12-24), so show Sign in in the same slot. */
  a.setAttribute('href',signedIn?'https://asktherecruiter.com/dashboard':'https://asktherecruiter.com/?login=1');
  a.setAttribute('data-alt-dashboard-link',signedIn?'1':'signin');
  a.textContent=signedIn?'Dashboard':'Sign in';
  a.style.cssText='font-weight:600;white-space:nowrap;text-decoration:none;color:inherit;margin-right:16px';
  var cta=hdr.querySelector('a.wp-block-button__link');
  var slot=cta&&(cta.closest('.wp-block-buttons')||cta.parentNode);
  if(slot&&slot.parentNode)slot.parentNode.insertBefore(a,slot);else hdr.appendChild(a);
}catch(e){}})();
