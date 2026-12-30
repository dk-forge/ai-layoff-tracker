/* One top bar for the whole site (Dk 2026-12-30). See includes/site-bar-2027.php. Only loads while the bar is on. */
(function(){try{
  var hdr=document.querySelector('header.atr-header');
  if(!hdr||hdr.querySelector('.alt-bar'))return;
  var APP='https://asktherecruiter.com',BLOG=APP+'/blog/',ALT=BLOG+'ai-layoff-tracker/',TIT=BLOG+'talent-intelligence-tracker/';
  var now=Math.floor(Date.now()/1000),signedIn=false,email='',tokenKey=null;
  for(var i=0;i<localStorage.length;i++){
    var k=localStorage.key(i);
    if(!/^sb-[a-z0-9]+-auth-token$/.test(k))continue;
    var v=null;try{v=JSON.parse(localStorage.getItem(k)||'null');}catch(e){}
    if(v&&v.access_token&&typeof v.expires_at==='number'&&isFinite(v.expires_at)&&v.expires_at>now){signedIn=true;tokenKey=k;email=(v.user&&v.user.email)||'';break;}
  }
  var member=false;try{member=signedIn&&localStorage.getItem('atr_community_member')==='1';}catch(e){}
  var path=location.pathname;
  var sec=null;
  if(path.indexOf('/blog/ai-layoff-tracker')===0){
    sec={label:'This tracker',links:[['Methodology & Sources',ALT+'methodology/'],['Data Sources',ALT+'sources/'],['Press kit and soundbites',ALT+'press/'],['AI layoffs, in the employer\u2019s own words',ALT+'ai-quotes/']]};
  }else if(path.indexOf('/blog/talent-intelligence-tracker')===0){
    sec={label:'This tracker',links:[['Where this data comes from',TIT+'sources/'],['Places and topics we cover',TIT+'places/'],['How much do we miss?',TIT+'recall/'],['Press and media kit',TIT+'press/']]};
  }else{
    sec={label:'Topics',links:[['Career Growth','/blog/category/career-growth/'],['Cover Letters','/blog/category/cover-letters/'],['Interview Prep','/blog/category/interview-prep/'],['Job Search','/blog/category/job-search/'],['Resume Writing','/blog/category/resume-writing/'],['Salary and Negotiation','/blog/category/salary-negotiation/']],
      menu:{label:'Students & Grads',links:[['Student Hub','/blog/students/'],['AI in your job search','/blog/students/using-ai-in-your-job-search/'],['Current students','/blog/students/resources-for-current-students/'],['For career centers','/blog/students/university-career-centers/'],['Graduating soon','/blog/students/guide-for-recent-graduates/'],['Interviews','/blog/students/interview-guide-for-students/'],['Job search guide','/blog/students/student-job-search/'],['Resume','/blog/students/first-resume-with-no-experience/']]}};
  }
  var tail=[['Pricing','/pricing'],['Newsletter','#atr-newsletter']];

  function el(tag,cls,html){var e=document.createElement(tag);if(cls)e.className=cls;if(html!=null)e.innerHTML=html;return e;}
  function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');}
  function a(href,label,cls,attrs){return '<a href="'+esc(href)+'"'+(cls?' class="'+cls+'"':'')+(attrs?' '+attrs:'')+'>'+esc(label)+'</a>';}
  var uid=0;
  function menu(label,groups,cls){
    var id='alt-bar-menu-'+(++uid);
    var items=groups.map(function(g){return (g.title?'<li class="alt-bar-h">'+esc(g.title)+'</li>':'')+g.links.map(function(l){return '<li>'+a(l[1],l[0],'',l[2]||'')+'</li>';}).join('');}).join('');
    return '<div class="alt-bar-menu'+(cls?' '+cls:'')+'"><button type="button" aria-expanded="false" aria-controls="'+id+'"><span class="alt-bar-label">'+esc(label)+'</span></button><ul id="'+id+'" hidden>'+items+'</ul></div>';
  }
  var tools=[['See my match score',APP+'/check-my-match'],['Find a job',APP+'/jobs']];
  var trackers=[['AI Layoff Tracker',ALT],['Talent Intelligence Tracker',TIT]];

  var bar=el('div','alt-bar');
  var logo=hdr.querySelector('a[href="/"]');
  var row=el('div','alt-bar-row');
  var brand=logo?logo.cloneNode(true):el('a','',esc('Ask The Recruiter'));
  brand.className=(brand.className?brand.className+' ':'')+'alt-bar-logo';brand.removeAttribute('style');
  row.appendChild(brand);
  var nav=el('nav','alt-bar-nav');nav.setAttribute('aria-label','Main');
  var html='';
  if(signedIn){
    html+=a(APP+'/jobs','Jobs','alt-bar-link')+a(APP+'/applications','Applications','alt-bar-link')+a(APP+'/account/profile','Career profile','alt-bar-link');
    if(member)html+=a('https://community.asktherecruiter.com/','Community','alt-bar-link alt-bar-member');
    html+=menu(email||'Account',[
      {links:[['Account',APP+'/account'],['My subscriptions',APP+'/email-preferences']]},
      {title:'Tools',links:tools},{title:'Trackers',links:trackers},{links:[['Blog',BLOG]]},
      {links:[['Help',APP+'/help'],['Log out','#','data-alt-logout="1"']]}],'alt-bar-account');
  }else{
    html+=menu('Tools',[{links:tools}])+menu('Trackers',[{links:trackers}])+a(BLOG,'Blog','alt-bar-link')+a(APP+'/?login=1','Log in','alt-bar-link')+a(APP+'/launch?utm_source=blog&utm_medium=nav&utm_campaign=top-bar','Tell me when you launch','alt-bar-pill');
  }
  nav.innerHTML=html;row.appendChild(nav);
  var theme=document.querySelector('.atr-theme-toggle');
  if(theme){var slot=el('span','alt-bar-theme');slot.appendChild(theme);row.appendChild(slot);}
  var burger=el('button','alt-bar-burger','<span aria-hidden="true">\u2630</span>');burger.type='button';burger.setAttribute('aria-label','Open menu');burger.setAttribute('aria-expanded','false');
  row.appendChild(burger);bar.appendChild(row);

  /* Second row: the section links this page used to have in its own menu. Nothing is dropped. */
  var secHtml='<span class="alt-bar-sec-label">'+esc(sec.label)+'</span>'+sec.links.map(function(l){return a(l[1],l[0]);}).join('');
  if(sec.menu)secHtml+=menu(sec.menu.label,[{links:sec.menu.links}],'alt-bar-sec-menu');
  secHtml+=tail.map(function(l){return a(l[1],l[0]);}).join('');
  var secRow=el('nav','alt-bar-sec',secHtml);secRow.setAttribute('aria-label','This section');bar.appendChild(secRow);

  /* Phone menu: everything the bar and the second row hold. */
  var dr='';
  if(signedIn){
    dr+='<h6>Menu</h6>'+a(APP+'/jobs','Jobs')+a(APP+'/applications','Applications')+a(APP+'/account/profile','Career profile');
    if(member)dr+=a('https://community.asktherecruiter.com/','Community','alt-bar-member');
    dr+='<h6>Account</h6>'+a(APP+'/account','Account')+a(APP+'/email-preferences','My subscriptions');
  }
  dr+='<h6>Tools</h6>'+tools.map(function(l){return a(l[1],l[0]);}).join('')+'<h6>Trackers</h6>'+trackers.map(function(l){return a(l[1],l[0]);}).join('')+a(BLOG,'Blog');
  dr+='<h6>'+esc(sec.label)+'</h6>'+sec.links.map(function(l){return a(l[1],l[0]);}).join('');
  if(sec.menu)dr+='<h6>'+esc(sec.menu.label)+'</h6>'+sec.menu.links.map(function(l){return a(l[1],l[0]);}).join('');
  dr+=tail.map(function(l){return a(l[1],l[0]);}).join('');
  if(signedIn)dr+=a(APP+'/help','Help')+a('#','Log out','','data-alt-logout="1"');
  else dr+=a(APP+'/?login=1','Log in')+a(APP+'/launch?utm_source=blog&utm_medium=nav&utm_campaign=top-bar','Tell me when you launch','alt-bar-pill');
  var drawer=el('div','alt-bar-drawer',dr);drawer.hidden=true;bar.appendChild(drawer);
  hdr.appendChild(bar);

  /* One open menu at a time; a click on an open button closes it; so do a click or tap outside, Escape, moving focus
     out, and choosing a link. */
  var open=null;
  function closeAll(refocus){
    var was=open;open=null;
    var bs=bar.querySelectorAll('.alt-bar-menu>button');
    for(var j=0;j<bs.length;j++){bs[j].setAttribute('aria-expanded','false');var u=bs[j].nextElementSibling;if(u)u.hidden=true;}
    burger.setAttribute('aria-expanded','false');drawer.hidden=true;
    if(refocus&&was&&was.focus)was.focus();
  }
  bar.addEventListener('click',function(e){
    var t=e.target;
    var lo=t.closest&&t.closest('[data-alt-logout]');
    if(lo){e.preventDefault();try{if(tokenKey)localStorage.removeItem(tokenKey);localStorage.removeItem('atr_community_member');}catch(x){}location.reload();return;}
    var b=t.closest&&t.closest('.alt-bar-menu>button');
    if(b){
      var wasOpen=b.getAttribute('aria-expanded')==='true';
      closeAll(false);
      if(!wasOpen){b.setAttribute('aria-expanded','true');b.nextElementSibling.hidden=false;open=b;}
      return;
    }
    if(t.closest&&t.closest('.alt-bar-burger')){
      var o=burger.getAttribute('aria-expanded')==='true';closeAll(false);
      if(!o){burger.setAttribute('aria-expanded','true');drawer.hidden=false;open=burger;}
      return;
    }
    if(t.closest&&t.closest('a'))closeAll(false);
  });
  document.addEventListener('pointerdown',function(e){if(open&&!bar.contains(e.target))closeAll(false);});
  document.addEventListener('focusin',function(e){if(open&&!bar.contains(e.target))closeAll(false);});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&open)closeAll(true);});
  hdr.className+=' alt-bar-on';
}catch(e){}})();
