// node render_range.js A B  -> renders frames A..B-1 into frames/ (no clearing), for parallel rendering
const {chromium}=require('playwright');const fs=require('fs');
const segs=JSON.parse(fs.readFileSync(__dirname+'/segs.json'));const last=segs.segs.at(-1);
const END=+(last.start+last.dur+0.9).toFixed(3);const [A,B]=process.argv.slice(2).map(Number);
(async()=>{const br=await chromium.launch();const pg=await br.newPage({viewport:{width:1080,height:1920}});
 await pg.addInitScript(d=>{window.__DATA__=d},{segs:segs.segs,end:END});
 await pg.goto('file://'+__dirname+'/reel.html');await pg.evaluate(()=>window.__ready);
 const N=Math.min(B,Math.round(END*30));fs.mkdirSync(__dirname+'/frames',{recursive:true});
 for(let f=A;f<N;f++){await pg.evaluate(t=>seek(t),f/30);await pg.screenshot({path:`${__dirname}/frames/f${String(f).padStart(5,'0')}.jpg`,type:'jpeg',quality:94});}
 await br.close();console.log('done',A,N);})();
