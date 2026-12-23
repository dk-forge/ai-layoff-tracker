/* One login, one dashboard (Dk 2026-12-23): see includes/header-dashboard-link.php. */
(function(){try{
  var signedIn=false,now=Math.floor(Date.now()/1000);
  for(var i=0;i<localStorage.length;i++){
    var k=localStorage.key(i);
    if(!/^sb-[a-z0-9]+-auth-token$/.test(k))continue;
    var v=JSON.parse(localStorage.getItem(k)||'null');
    if(v&&v.access_token&&typeof v.expires_at==='number'&&isFinite(v.expires_at)&&v.expires_at>now){signedIn=true;break;}
  }
  if(!signedIn)return;
  var hdr=document.querySelector('header.atr-header');
  if(!hdr||hdr.querySelector('[data-alt-dashboard-link]'))return;
  var a=document.createElement('a');
  a.setAttribute('href','https://asktherecruiter.com/dashboard');
  a.setAttribute('data-alt-dashboard-link','1');
  a.textContent='Dashboard';
  a.style.cssText='font-weight:600;white-space:nowrap;text-decoration:none;color:inherit;margin-right:16px';
  var cta=hdr.querySelector('a.wp-block-button__link');
  var slot=cta&&(cta.closest('.wp-block-buttons')||cta.parentNode);
  if(slot&&slot.parentNode)slot.parentNode.insertBefore(a,slot);else hdr.appendChild(a);
}catch(e){}})();
