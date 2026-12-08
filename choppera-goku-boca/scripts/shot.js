const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:parseInt(process.argv[4]||900),height:parseInt(process.argv[4]||900)}});
for(const [name,qs] of JSON.parse(process.argv[2])){await p.goto('http://127.0.0.1:'+(process.argv[3]||'8766')+'/view.html?'+qs);await p.waitForFunction(()=>document.title==='done',null,{timeout:300000});await p.screenshot({path:name});console.log(name);}
await b.close();})();
