import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
const hash=s=>crypto.createHash('sha256').update(s).digest('hex');
const ignored=new Set(['node_modules','dist','build','coverage','.git','.venv','venv','__pycache__','.next','.cache']);
const types={'.js':'JavaScript','.jsx':'React/JavaScript','.ts':'TypeScript','.tsx':'React/TypeScript','.py':'Python','.html':'HTML','.css':'CSS','.cs':'C#','.java':'Java','.rs':'Rust','.go':'Go','.md':'Markdown','.json':'JSON','.csv':'CSV'};
export function initObserver(data){
 data.observer??={enabled:true,workspaces:{},lastScan:null,error:null};
 return data.observer;
}
// Bounded local inventory. Only project metadata is retained.
export async function inventory(root){
 const files=[], manifests=[], modules=[];let visited=0,truncated=false;
 async function walk(dir,depth){
  let entries;try{entries=await fs.readdir(dir,{withFileTypes:true});}catch(e){if(depth===0)throw e;return;}
  entries.sort((a,b)=>a.name.localeCompare(b.name));
  for(const e of entries){
   if(e.name.startsWith('.')||ignored.has(e.name)||e.isSymbolicLink()||/secret|credential|password|token|private|\.pem$|\.key$/i.test(e.name))continue;
   if(++visited>1500){truncated=true;return;}
   const full=path.join(dir,e.name),relative=path.relative(root,full);
   if(e.isDirectory()){if(depth<2)await walk(full,depth+1);continue;}
   if(!e.isFile())continue;
   const ext=path.extname(e.name).toLowerCase();if(!types[ext]&&e.name!=='package.json')continue;
   let stat;try{stat=await fs.stat(full);}catch{continue;}
   files.push({relative,ext,modified:Math.round(stat.mtimeMs),size:stat.size});
   if(e.name==='package.json'&&stat.size<100000){
    try{const p=JSON.parse(await fs.readFile(full,'utf8'));manifests.push({relative,name:typeof p.name==='string'?p.name:'',dependencies:Object.keys({...p.dependencies,...p.devDependencies}).slice(0,40),scripts:Object.keys(p.scripts||{}).slice(0,30)});}catch{}
   }
   if(['.js','.ts','.jsx','.tsx','.py'].includes(ext)&&stat.size<64000&&modules.length<60){
    try{
     const text=await fs.readFile(full,'utf8');
     const symbols=ext==='.py'?[...text.matchAll(/^(?:def|class)\s+([A-Za-z_]\w*)/gm)].map(m=>m[1]):
      [...text.matchAll(/export\s+(?:async\s+)?(?:function|class|const|let)\s+([A-Za-z_$][\w$]*)/g)].map(m=>m[1]);
     const imports=[...text.matchAll(/(?:from\s*|import\s*)['"]([^'"]+)['"]/g)].map(m=>m[1]).filter(s=>s.startsWith('.'));
     modules.push({source:relative,symbols:[...new Set(symbols)].slice(0,20),imports:[...new Set(imports)].slice(0,20)});
    }catch{}
   }
  }
 }
 await walk(root,0);
 const counts={};for(const f of files){const t=types[f.ext];if(t)counts[t]=(counts[t]||0)+1;}
 const facts=[];
 if(files.length)facts.push({source:'.',text:'Projeto em '+root+' contém arquivos de '+Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(([t,n])=>t+' ('+n+')').join(', ')+'.'+(truncated?' Inventário parcial.':'')});
 for(const p of manifests)facts.push({source:p.relative,text:'Projeto '+(p.name||path.dirname(p.relative))+' em '+p.relative+'. Dependências declaradas: '+(p.dependencies.join(', ')||'nenhuma')+'. Scripts: '+(p.scripts.join(', ')||'nenhum')+'.'});
 for(const m of modules)if(m.symbols.length||m.imports.length)facts.push({source:m.source,text:'Módulo '+m.source+'. Símbolos: '+(m.symbols.join(', ')||'nenhum identificado')+'. Importações locais: '+(m.imports.join(', ')||'nenhuma')+'.'});
 const relations=[];
 const sources=new Set(modules.map(m=>path.normalize(m.source)));
 for(const m of modules)for(const imp of m.imports){
  const target=path.normalize(path.join(path.dirname(m.source),imp));
  const resolved=[target,target+'.js',target+'.ts',path.join(target,'index.js')].find(p=>sources.has(p));
  if(resolved)relations.push([m.source,resolved]);
 }
 return {fingerprint:hash(JSON.stringify([files,manifests,modules])),facts,relations,count:files.length,truncated};
}
export function applyInventory(data,root,result){
 const o=initObserver(data),key=hash(root),old=o.workspaces[key];
 if(old?.fingerprint===result.fingerprint){o.lastScan=new Date().toISOString();o.error=null;return false;}
 const now=new Date().toISOString();
 const oldBySource=new Map(data.memory.filter(m=>m.origin?.type==='observation'&&m.origin.workspace===root).map(m=>[m.origin.source,m]));
 const sources=new Set(result.facts.map(f=>f.source));
 const removed=new Set([...oldBySource].filter(([s])=>!sources.has(s)).map(([,m])=>m.id));
 data.memory=data.memory.filter(m=>!removed.has(m.id));
 for(const f of result.facts){
  if(o.suppressed?.some(s=>s.root===root&&s.source===f.source))continue;
  const previous=oldBySource.get(f.source);
  if(previous){previous.text=f.text;previous.updated=now;}
  else data.memory.unshift({id:crypto.randomUUID(),text:f.text,created:now,origin:{type:'observation',workspace:root,source:f.source}});
 }
 const c=data.cognition;c.edges=c.edges.filter(e=>!removed.has(e.from)&&!removed.has(e.to));
 const summary=data.memory.find(m=>m.origin?.type==='observation'&&m.origin.workspace===root&&m.origin.source==='.');
 if(summary){
  for(const m of data.memory.filter(m=>m.origin?.type==='observation'&&m.origin.workspace===root&&m.origin.source!=='.')){
   if(!c.edges.some(e=>(e.from===summary.id&&e.to===m.id)||(e.to===summary.id&&e.from===m.id)))
    c.edges.push({id:crypto.randomUUID(),from:summary.id,to:m.id,origin:'observation'});
  }
 }
 const bySource=new Map(data.memory.filter(m=>m.origin?.type==='observation'&&m.origin.workspace===root).map(m=>[m.origin.source,m.id]));
 c.edges=c.edges.filter(e=>!(e.origin==='module'&&e.workspace===root));
 for(const [a,b] of result.relations||[]){
  const from=bySource.get(a),to=bySource.get(b);
  if(from&&to&&from!==to)c.edges.push({id:crypto.randomUUID(),from,to,origin:'module',workspace:root});
 }
 o.workspaces[key]={root,fingerprint:result.fingerprint,count:result.count,truncated:result.truncated,updated:now};
 o.events??=[];o.events.unshift({root,at:now,count:result.count,facts:result.facts.length});o.events=o.events.slice(0,100);
 o.lastScan=now;o.error=null;return true;
}
export function learnExecution(data,task){
 if(task.status!=='done'||!task.workspace||!['create','zip','unzip','script','verify','diagnose'].includes(task.kind))return;
 if(data.memory.some(m=>m.origin?.taskId===task.id))return;
 const labels={create:'Projeto criado e verificado',zip:'Arquivo ZIP criado',unzip:'ZIP extraído',script:'Script npm concluído',verify:'Verificação concluída',diagnose:'Diagnóstico local concluído'};
 const detail=task.kind==='create'?task.artifact:task.kind==='script'?( /build|compila/i.test(task.input)?'build':'test' ):task.kind==='diagnose'?task.workspace:(task.input.match(/"([^"]+)"/)?.[1]||'');
 const text=labels[task.kind]+': '+detail+' em '+task.workspace+'.';
 if(data.memory.some(m=>m.origin?.type==='execution'&&m.text===text))return;
 const entry={id:crypto.randomUUID(),text,created:new Date().toISOString(),origin:{type:'execution',workspace:task.workspace,taskId:task.id}};
 data.memory.unshift(entry);
 const summary=data.memory.find(m=>m.origin?.type==='observation'&&m.origin.workspace===task.workspace&&m.origin.source==='.');
 if(summary)data.cognition.edges.push({id:crypto.randomUUID(),from:summary.id,to:entry.id,origin:'execution'});
}
