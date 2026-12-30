import fs from "fs"; import crypto from "crypto"; import http from "http"; import { createRequire } from "module";
import { route } from "./core.mjs";
const D=new URL("./",import.meta.url).pathname, rd=f=>fs.readFileSync(D+f,"utf8");
const key="testkey"; const env={DEVICE_KEY_HASHES:"t:"+crypto.createHash("sha256").update(key).digest("hex"),ALLOWED_ADDRS:"repo/swlshiv-claude-settings",MAILBOX_REPO:"x/y"};
const seen=[];
const deps={ fetch: async (u)=> String(u).includes("page.html") ? new Response(rd("page.html")) : new Response("{}",{status:500}),
  readView:async()=>rd("cs-view.json"), readStatus:async()=>rd("cs.json")};
const srv=http.createServer(async (q,s)=>{ const u="http://127.0.0.1:8931"+q.url; let r;
  if(q.url.startsWith("/state")) { r=new Response(`{"v":1,"view":${rd("cs-view.json")},"mail":[],"takesSends":false}`,{headers:{"content-type":"application/json"}}); }
  else r=await route(new Request(u,{method:q.method,headers:q.headers}),env,deps);
  const b=Buffer.from(await r.arrayBuffer()); seen.push(q.url.split("?")[0]+" "+r.status+" "+b.length); s.writeHead(r.status,Object.fromEntries(r.headers)); s.end(b); }).listen(8931);
const { chromium }=createRequire("/opt/")("playwright");
const b=await chromium.launch({args:["--use-mock-keychain","--password-store=basic"]});
for (const [name,w,h,mobile] of [["phone",390,844,true],["desk",1100,900,false]]) {
  const c=await b.newContext({viewport:{width:w,height:h},isMobile:mobile,hasTouch:mobile});
  await c.addInitScript(k=>localStorage.setItem("waiting.key",k),key);
  const p=await c.newPage(); const errs=[]; p.on("pageerror",e=>errs.push(e.message)); p.on("console",m=>{if(m.type()=="error")errs.push(m.text())});
  await p.goto("http://127.0.0.1:8931/?addr=repo/swlshiv-claude-settings"); await p.waitForTimeout(2500);
  const L=p.locator('[role=tab]:visible,nav button:visible,nav a:visible'); console.log(name,"tabs",JSON.stringify(await L.allInnerTexts()).slice(0,300));
  await L.filter({hasText:/status/i}).first().click({timeout:5000}); await p.waitForTimeout(5000);
  await p.screenshot({path:D+name+".png"}); const tx=await p.evaluate(()=>document.body.innerText); console.log(name,"len",tx.length,"not read:",(tx.match(/not read|could not|unknown/gi)||[]).length,"errors",errs.slice(0,4)); fs.writeFileSync(D+name+".txt",tx);
}
console.log([...new Set(seen)].join("\n")); await b.close(); srv.close(); process.exit(0);
