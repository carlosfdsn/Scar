import crypto from 'node:crypto';
export const normalize=s=>String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim();
const stop=new Set('para como uma com dos das que por aos sobre este essa esse minha meu meus suas seus qual quais'.split(' '));
function features(text){
 const words=normalize(text).match(/[a-z0-9]+/g)||[];
 const f=new Map();
 const add=k=>f.set(k,(f.get(k)||0)+1);
 for(const w of words){
  if(w.length<3||stop.has(w))continue;
  add('w:'+w);
  const padded='^'+w+'$';for(let i=0;i<padded.length-2;i++)add('c:'+padded.slice(i,i+3));
 }
 return f;
}
// TF-IDF cosine similarity over words and character trigrams.
export function retrieve(query,documents,edges=[],limit=8){
 if(!documents.length)return [];
 const vectors=documents.map(d=>features(d.text)), q=features(query), df=new Map();
 for(const v of vectors)for(const k of v.keys())df.set(k,(df.get(k)||0)+1);
 const weight=(k,n)=>(k.startsWith('c:') ? .35 : 1)*(1+Math.log(n))*Math.log(1+(documents.length+1)/(1+(df.get(k)||0)));
 function weighted(v){const m=new Map();for(const [k,n] of v)m.set(k,weight(k,n));return m;}
 function norm(v){return Math.sqrt([...v.values()].reduce((a,b)=>a+b*b,0));}
 const qw=weighted(q), qn=norm(qw);
 const scores=documents.map((d,i)=>{
  const v=weighted(vectors[i]);let dot=0;for(const [k,n] of qw)dot+=n*(v.get(k)||0);
  return {document:d,score:qn&&norm(v)?dot/(qn*norm(v)):0,via:[]};
 });
 // One-hop associations can contribute only from directly matched documents.
 const direct=new Map(scores.map(s=>[s.document.id,s.score]));
 const byId=new Map(scores.map(s=>[s.document.id,s]));
 for(const e of edges){
  for(const [from,to] of [[e.from,e.to],[e.to,e.from]]){
   const target=byId.get(to), strength=(direct.get(from)||0)*.35;
   if(target&&strength>target.score){target.score=strength;target.via=[from];}
  }
 }
 return scores.filter(s=>s.score>0).sort((a,b)=>b.score-a.score).slice(0,limit);
}
export function initCognition(data){
 data.cognition??={edges:[],outcomes:[],feedback:[]};
 return data.cognition;
}
export function link(data,from,to){
 const c=initCognition(data);
 if(from===to||!data.memory.some(m=>m.id===from)||!data.memory.some(m=>m.id===to))throw Error('Selecione duas memórias existentes.');
 if(!c.edges.some(e=>(e.from===from&&e.to===to)||(e.from===to&&e.to===from)))
  c.edges.push({id:crypto.randomUUID(),from,to});
}
export function recordOutcome(data,task){
 if(!['done','failed','paused'].includes(task.status)||task.kind==='help')return;
 const c=initCognition(data);
 if(c.outcomes.some(o=>o.taskId===task.id&&o.attempt===task.attempt))return;
 c.outcomes.push({taskId:task.id,attempt:task.attempt,kind:task.kind,roles:task.roles,status:task.status,at:new Date().toISOString()});
}
export function skillStats(data){
 const outcomes=initCognition(data).outcomes, stats={};
 for(const o of outcomes){
  if(o.status==='paused')continue;
  for(const role of o.roles){
   const s=stats[role]??={success:0,failed:0};s[o.status==='done'?'success':'failed']++;
  }
 }
 const c=initCognition(data);
 for(const f of c.feedback){
  const o=c.outcomes.find(o=>o.taskId===f.taskId);if(!o)continue;
  for(const role of o.roles){const s=stats[role]??={success:0,failed:0};s[f.good?'positive':'negative']=(s[f.good?'positive':'negative']||0)+1;}
 }
 return Object.entries(stats).map(([role,s])=>({role,...s,confidence:(s.success+1+(s.positive||0))/(s.success+s.failed+(s.positive||0)+(s.negative||0)+2)}));
}
export function contradictions(memory){
 const tokens=s=>new Set((normalize(s).match(/[a-z0-9]+/g)||[]).filter(w=>w!=='nao'));
 const found=[];
 for(let i=0;i<memory.length;i++)for(let j=i+1;j<memory.length;j++){
  const a=memory[i],b=memory[j];
  if(/\bnao\b/.test(normalize(a.text))===/\bnao\b/.test(normalize(b.text)))continue;
  const x=tokens(a.text),y=tokens(b.text);
  if(x.size>=3&&x.size===y.size&&[...x].every(w=>y.has(w)))found.push({a,b});
 }
 return found;
}
export function connection(data,a,b){
 const find=s=>data.memory.find(m=>normalize(m.text)===normalize(s));
 const start=find(a),end=find(b);if(!start||!end)return [];
 const edges=initCognition(data).edges,queue=[[start.id]],seen=new Set([start.id]);
 while(queue.length){
  const route=queue.shift(),last=route.at(-1);
  if(last===end.id)return route.map(id=>data.memory.find(m=>m.id===id)?.text).filter(Boolean);
  for(const e of edges){const next=e.from===last?e.to:e.to===last?e.from:null;
   if(next&&!seen.has(next)){seen.add(next);queue.push([...route,next]);}
  }
 }
 return [];
}
