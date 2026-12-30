import fs from "fs"; import crypto from "crypto";
import { route } from "./core.mjs";
const key="testkey"; const env={DEVICE_KEY_HASHES:"t:"+crypto.createHash("sha256").update(key).digest("hex"),ALLOWED_ADDRS:"repo/swlshiv-claude-settings"};
for (const f of ["cs","dg"]) { const buf=fs.readFileSync(new URL(f+".json",import.meta.url)); const t=[];
 for(let i=0;i<25;i++){ const up=new Response(buf);
  const c0=process.cpuUsage();
  const r=await route(new Request("https://x/status?addr=repo/swlshiv-claude-settings",{headers:{authorization:"Bearer "+key}}),env,{readStatus:()=>up.text(),readView:()=>""});
  const n=(await r.arrayBuffer()).byteLength; const c=process.cpuUsage(c0); t.push((c.user+c.system)/1000); if(i==0)console.log(f,r.status,n)}
 t.sort((a,b)=>a-b); console.log(f,"cpu ms min",t[0].toFixed(1),"median",t[12].toFixed(1),"max",t[24].toFixed(1)); }
