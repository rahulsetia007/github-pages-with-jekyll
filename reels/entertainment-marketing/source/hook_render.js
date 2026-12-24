// node hook_render.js  -> hookframes/ (hook + wipe + opening line, 30 fps)
const {chromium}=require('playwright');const fs=require('fs');
const segs=JSON.parse(fs.readFileSync(__dirname+'/segs.json'));const DUR=+process.argv[2]||8.4;
(async()=>{const br=await chromium.launch();const pg=await br.newPage({viewport:{width:1080,height:1920}});
 pg.on('pageerror',e=>console.log('ERR',e.message));
 await pg.addInitScript(d=>{window.__DATA__=d},{segs:segs.segs,end:60});
 await pg.goto('file://'+__dirname+'/hook_preview.html');await pg.evaluate(()=>window.__ready);
 const out=__dirname+'/hookframes';fs.rmSync(out,{recursive:true,force:true});fs.mkdirSync(out);
 for(let f=0;f<Math.round(DUR*30);f++){await pg.evaluate(t=>seek(t),f/30);await pg.screenshot({path:`${out}/f${String(f).padStart(5,'0')}.jpg`,type:'jpeg',quality:92});}
 await br.close();console.log('ok');})();
