import { onRequest } from "./functions/api/ai.js";
let prompts=[], models=[];
const env={DASHBOARD_PASSWORD:"pw",AI:{run:async(model,opts)=>{models.push(model);prompts.push(opts.messages[0].content);
  if(model.includes("70b")) throw new Error("busy");
  return {response:"Hi Aliza — your anime  delve leverage 3D VTuber model rigged for VTube Studio by Friday — I can fix that. Samuel · Iffy Studio"};}}};
const req=body=>new Request("https://x/api/ai",{method:"POST",headers:{"x-dash-pass":"pw","content-type":"application/json"},body:JSON.stringify(body)});
const r=await onRequest({request:req({mode:"reply",vary:1,buyer:{name:"Aliza",niche:"vtuber",angle:"saving for new model",specifics:{deliverable:"3D VTuber model",style:"anime",platform:"VTube Studio",budget:"$400-600",deadline:"by Friday",refs:true},ask:"I need a 3D VTuber model, anime style, rigged for VTube Studio. Budget $400-600, need it by Friday, I have a reference sheet."},profile:{}}),env});
const d=await r.json(); console.log(r.status,d.model);
const p=prompts.at(-1);
for(const s of ["3D VTuber model","anime","VTube Studio","$400-600","by Friday","at least two","Banned generic"]) 
  if(!p.includes(s)) throw new Error("prompt missing: "+s);
if(!models[0].includes("llama-3.3-70b")) throw new Error("text model first");
if(d.draft.includes("—")||d.draft.includes("  ")||/delve|leverage/i.test(d.draft)) throw new Error("humanize: "+d.draft);
if(d.source!=="ai"||!d.draft.includes("Aliza")) throw new Error("draft");
// all models fail -> honest error with reasons
env.AI.run=async()=>{throw new Error("neuron limit")};
const r2=await onRequest({request:req({mode:"reply",buyer:{name:"X",angle:"a",ask:"hi"},profile:{}}),env});
const d2=await r2.json(); if(r2.status!==502||!d2.message.includes("neuron limit")) throw new Error("error surfacing");
console.log("test_ai_draft OK");
