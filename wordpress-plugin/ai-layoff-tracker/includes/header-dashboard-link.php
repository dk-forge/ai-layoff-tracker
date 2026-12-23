<?php
/**
 * ONE LOGIN, ONE DASHBOARD (Dk 2026-12-23): when a person is signed in to the
 * Ask The Recruiter app, the blog header's "Sign in" menu item reads
 * "Dashboard" and opens the app dashboard.
 *
 * The blog is served from the same origin as the app (asktherecruiter.com), so
 * the app's browser session (supabase-js stores it under a localStorage key
 * shaped sb-<project>-auth-token) is readable here. The page HTML is cached and
 * identical for everyone, so this runs in the browser and changes one link's
 * text and href. It reads only whether an unexpired session EXISTS; it never
 * reads, sends or stores the token. No session, no change, no error.
 */
if (!defined('ABSPATH')) exit;

function alt_header_dashboard_link_script() {
    if (is_admin() || (function_exists('wp_doing_ajax') && wp_doing_ajax())) return;
    ?>
<script id="alt-header-dashboard-link">
(function(){try{
  var signedIn=false,now=Math.floor(Date.now()/1000);
  for(var i=0;i<localStorage.length;i++){
    var k=localStorage.key(i);
    if(!/^sb-[a-z0-9]+-auth-token$/.test(k))continue;
    var v=JSON.parse(localStorage.getItem(k)||'null');
    if(v&&v.access_token&&(!v.expires_at||v.expires_at>now)){signedIn=true;break;}
  }
  if(!signedIn)return;
  var links=document.querySelectorAll('a[href*="asktherecruiter.com/?login=1"],a[href^="/?login=1"]');
  for(var j=0;j<links.length;j++){
    var a=links[j];
    if(a.closest('footer'))continue;
    a.textContent='Dashboard';
    a.setAttribute('href','https://asktherecruiter.com/dashboard');
    a.setAttribute('data-alt-dashboard-link','1');
  }
}catch(e){}})();
</script>
    <?php
}
add_action('wp_footer', 'alt_header_dashboard_link_script', 99);
