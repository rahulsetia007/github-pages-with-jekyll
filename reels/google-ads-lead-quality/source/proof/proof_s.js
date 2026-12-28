const {chromium}=require('playwright');
const shots=[
 ['h','https://support.google.com/google-ads/answer/11461796?hl=en','used for bidding as long as','c_primary'],
 ['h','https://support.google.com/google-ads/answer/11461796?hl=en','They are used for reporting in the','c_secondary'],
 ['h','https://support.google.com/google-ads/answer/11461796?hl=en','give the system 1 to 2 conversion cycles','c_cycles'],
 ['h','https://support.google.com/google-ads/answer/7012522?hl=en','Misconfiguring these settings can prevent Smart Bidding','c_misconfig'],
 ['h','https://support.google.com/google-ads/answer/2998031?hl=en','save these IDs along with whatever lead information','c_gclid'],
 ['h','https://support.google.com/google-ads/answer/2998031?hl=en','median 10% increase in conversions','c_median'],
 ['h','https://support.google.com/google-ads/answer/11021502?hl=en','highly recommended to choose either','c_qualified'],
];
(async()=>{const br=await chromium.launch();const pg=await br.newPage({viewport:{width:400,height:1400},deviceScaleFactor:2});let cur='';
 for(const [k,u,needle,out] of shots){ if(cur!==u){await pg.goto(u,{waitUntil:'networkidle',timeout:60000});await pg.waitForTimeout(1000);cur=u;}
  const box=await pg.evaluate((needle)=>{document.querySelectorAll('mark.cl').forEach(m=>{m.outerHTML=m.innerHTML});
   const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
   while(n=w.nextNode()){const i=n.textContent.indexOf(needle);if(i>=0){const r=document.createRange();r.setStart(n,i);r.setEnd(n,i+needle.length);
     const m=document.createElement('mark');m.className='cl';m.style.cssText='background:#22E06F66;padding:2px 0;border-radius:4px';r.surroundContents(m);
     const p=m.closest('tr,p,li,h1,div');p.scrollIntoView({block:'center'});const b=p.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height};}}return null;},needle);
  if(!box){console.log(out,'NOT FOUND');continue;} await pg.waitForTimeout(1500); const b2=await pg.evaluate(()=>{const p=document.querySelector('mark.cl').closest('tr,p,li,h1,div');const b=p.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height};}); Object.assign(box,b2);
  const pad=24;await pg.screenshot({path:'s_'+out+'.png',clip:{x:Math.max(0,box.x-pad),y:Math.max(0,box.y-pad),width:Math.min(400,box.w+pad*2),height:Math.min(700,box.h+pad*2)}});console.log(out,'ok',Math.round(box.w),Math.round(box.h));}
 await br.close();})();
