// node compose.js <spec.json> <out.jpg>   renders a thumbnail from a layer spec (see compose.html)
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
(async()=>{const spec=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));const out=process.argv[3];
 const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:720},deviceScaleFactor:1});
 await p.addInitScript(s=>{window.SPEC=s},spec);
 await p.goto('file://'+path.resolve(__dirname,'compose.html'));
 await p.waitForFunction(()=>window.READY,null,{timeout:20000});await p.waitForTimeout(600);
 await p.locator('#stage').screenshot({path:out,type:'jpeg',quality:95});
 await b.close();console.log('wrote',out)})();
