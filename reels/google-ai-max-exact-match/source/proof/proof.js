const {chromium}=require('playwright');
const shots=[
 ['h','https://support.google.com/google-ads/answer/15910187?hl=en','broad keywords are not treated as exact match keywords in prioritization','p_notexact'],
 ['h','https://support.google.com/google-ads/answer/15910187?hl=en','add copies of exact match keywords','p_copies'],
 ['b','https://support.google.com/google-ads/answer/13389795?hl=en','as if both broad match and an exact match version','p_both'],
 ['b','https://support.google.com/google-ads/answer/13389795?hl=en','is prioritized over any other broad or phrase keyword or a Performance Max campaign','p_rank1'],
 ['b','https://support.google.com/google-ads/answer/13389795?hl=en','will be prioritized as if they are both exact and broad match','p_footnote'],
];const _old=[
 ['blog','https://blog.google/products/ads-commerce/dsa-upgrade-to-ai-max-2026/','will automatically be upgraded to AI Max','p_upgrade'],
 ['blog','https://blog.google/products/ads-commerce/dsa-upgrade-to-ai-max-2026/','February 2027','p_feb'],
 ['help','https://support.google.com/google-ads/answer/15910187?hl=en','pinning of RSA assets will not be respected','p_pins'],
 ['help','https://support.google.com/google-ads/answer/15910187?hl=en','as a new match type','p_match'],
 ['help','https://support.google.com/google-ads/answer/15910187?hl=en','Google automatically sends users to the landing page','p_lp'],
 ['blog','https://blog.google/products/ads-commerce/dsa-upgrade-to-ai-max-2026/','Starting in September, legacy features','p_title'],
];
(async()=>{const br=await chromium.launch();const pg=await br.newPage({viewport:{width:900,height:1400},deviceScaleFactor:2});let cur='';
 for(const [k,u,needle,out] of shots){ if(cur!==u){await pg.goto(u,{waitUntil:'networkidle',timeout:60000});await pg.waitForTimeout(1000);cur=u;}
  const box=await pg.evaluate((needle)=>{document.querySelectorAll('mark.cl').forEach(m=>{m.outerHTML=m.innerHTML});
   const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
   while(n=w.nextNode()){const i=n.textContent.indexOf(needle);if(i>=0){const r=document.createRange();r.setStart(n,i);r.setEnd(n,i+needle.length);
     const m=document.createElement('mark');m.className='cl';m.style.cssText='background:#22E06F66;padding:2px 0;border-radius:4px';r.surroundContents(m);
     const p=m.closest('tr,p,li,h1,div');p.scrollIntoView({block:'center'});const b=p.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height};}}return null;},needle);
  if(!box){console.log(out,'NOT FOUND');continue;} await pg.waitForTimeout(1500); const b2=await pg.evaluate(()=>{const p=document.querySelector('mark.cl').closest('tr,p,li,h1,div');const b=p.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height};}); Object.assign(box,b2);
  const pad=24;await pg.screenshot({path:out+'.png',clip:{x:Math.max(0,box.x-pad),y:Math.max(0,box.y-pad),width:Math.min(900,box.w+pad*2),height:Math.min(700,box.h+pad*2)}});console.log(out,'ok',Math.round(box.w),Math.round(box.h));}
 await br.close();})();
