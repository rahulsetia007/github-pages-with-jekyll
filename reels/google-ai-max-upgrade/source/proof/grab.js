const {chromium}=require('playwright');const fs=require('fs');
const urls={blog:'https://blog.google/products/ads-commerce/dsa-upgrade-to-ai-max-2026/',help:'https://support.google.com/google-ads/answer/15910187?hl=en',report:'https://support.google.com/google-ads/answer/16470459?hl=en'};
(async()=>{const br=await chromium.launch();
 for(const [k,u] of Object.entries(urls)){const pg=await br.newPage({viewport:{width:1080,height:1500},deviceScaleFactor:2});
  try{await pg.goto(u,{waitUntil:'networkidle',timeout:60000});await pg.waitForTimeout(1500);
   fs.writeFileSync(k+'.txt',await pg.evaluate(()=>document.body.innerText));
   await pg.screenshot({path:k+'.png',fullPage:true});console.log(k,'ok',(await pg.title()));}catch(e){console.log(k,'ERR',e.message.slice(0,200));}
  await pg.close();}
 await br.close();})();
