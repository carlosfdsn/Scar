import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {Store,Engine,specialties,inspect} from './core.js';
import {skillStats,link} from './cognition.js';
import {initObserver,inventory,applyInventory} from './observer.js';
import {PythonCore} from './python.js';
const base=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const dataDir=process.env.LUTIC_DATA_DIR||path.join(os.homedir(),'.lutic');
const store=new Store(path.join(dataDir,'state.json'));await store.init();
if(!store.data.workspace){
 const workspace=path.join(dataDir,'workspace');
 await fs.mkdir(workspace,{recursive:true});store.data.workspace=workspace;await store.save();
}
const engine=new Engine(store);
const python=await PythonCore.start(base,path.join(dataDir,'python'));
process.on('exit',()=>python.close());
initObserver(store.data);
store.data.observer.applicationRoot=base;
let observing=false;
async function observe(){
 const d=store.data,o=initObserver(d),root=d.workspace;
 if(observing||!o.enabled||!root)return;
 observing=true;
 try{
  let changed=false;
  const authorized=(await python.call('state')).permissions.some(p=>p.path.toLowerCase()===path.resolve(root).toLowerCase()&&p.rights.includes('read'));
  if(!authorized)return;
  for(const source of new Set([root])){
   const result=await inventory(source);
   if(!o.enabled||d.workspace!==root)return;
   changed=applyInventory(d,source,result)||changed;
  }
  if(changed)await store.save();
 }catch(e){o.error=e.message;await store.save();}
 finally{observing=false;}
}
const token=crypto.randomBytes(24).toString('hex');
const send=(res,code,obj)=>{res.writeHead(code,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(obj));};
const server=http.createServer(async(req,res)=>{
 try{
  const url=new URL(req.url,'http://localhost');
  if(url.pathname.startsWith('/api/')){
   if(req.headers['x-lutic-token']!==token)return send(res,403,{error:'Sessão inválida.'});
   const d=store.data;
   if(req.method==='GET'&&url.pathname==='/api/state'){
    const core=await python.call('state');
    return send(res,200,{...d,tasks:[...core.tasks,...d.tasks].sort((a,b)=>(b.created||'').localeCompare(a.created||'')),memory:[...core.memory,...d.memory],specialties,skillStats:skillStats(d),core});
   }
   if(req.method!=='POST')return send(res,405,{error:'Método inválido.'});
   let body='';for await(const chunk of req){body+=chunk;if(body.length>14000000)throw Error('Solicitação muito grande.');}
   const b=JSON.parse(body||'{}');
   if(url.pathname.startsWith('/api/core/')){
    const action=url.pathname.slice('/api/core/'.length);
    const allowed=new Set(['profile','memory','forget','permission','search','inspect','submit','clarify','resume','pause','research']);
    if(!allowed.has(action))throw Error('Ação não exposta.');
    const result=await python.call(action,{workspace:d.workspace,...b});
    if(['submit','clarify','resume'].includes(action)&&['queued','running'].includes(result.status))python.run(result.id);
    return send(res,200,result);
   }
   if(url.pathname==='/api/task'){
    const input=String(b.input||'').trim().slice(0,4000);if(!input)throw Error('Escreva uma solicitação.');
    const contextual=await python.call('message',{input,workspace:d.workspace,thread:b.thread||null,project:b.project||null});
    const t=contextual.handled?contextual.task:await engine.submit(input);
    if(contextual.handled&&t.status==='queued')python.run(t.id);
    d.chats.unshift({id:crypto.randomUUID(),thread:b.thread&&d.chats.some(c=>c.id===b.thread||c.thread===b.thread)?b.thread:null,text:input,taskId:t.id,created:new Date().toISOString()});
    if(!d.chats[0].thread)d.chats[0].thread=d.chats[0].id;
   }else if(url.pathname==='/api/attachment'){
    if(!d.workspace)throw Error('Selecione uma pasta em Computer.');
    const name=String(b.name||'');if(!name||path.basename(name)!==name||/[\\\\/]/.test(name)||name==='.'||name==='..')throw Error('Nome inválido.');
    const bytes=Buffer.from(String(b.base64||''),'base64');if(bytes.length>10000000)throw Error('Arquivo excede 10 MB.');
    await fs.writeFile(path.join(d.workspace,name),bytes,{flag:'wx'});
    d.notifications.unshift({id:crypto.randomUUID(),text:'Arquivo anexado à pasta: '+name,read:false});
   }else if(url.pathname==='/api/workspace'){
    const root=path.resolve(String(b.path||''));if(!b.path||!(await fs.stat(root)).isDirectory())throw Error('Informe uma pasta existente.');
    d.workspace=root;
    setTimeout(()=>observe().catch(console.error),0);
   }else if(url.pathname==='/api/observer'){
    d.observer.enabled=b.enabled===true;
    if(d.observer.enabled)setTimeout(()=>observe().catch(console.error),0);
   }else if(url.pathname==='/api/observer/scan'){
    if(!d.observer.enabled)throw Error('Ative a observação primeiro.');
    await observe();
   }else if(url.pathname==='/api/theme'){d.theme=b.theme==='light'?'light':'dark';
   }else if(url.pathname==='/api/memory'){
    const text=String(b.text||'').trim().slice(0,4000);if(!text)throw Error('Memória vazia.');
    d.memory.unshift({id:crypto.randomUUID(),text,created:new Date().toISOString()});
   }else if(url.pathname==='/api/memory/delete'){
    if(String(b.id).startsWith('py-'))await python.call('forget',{id:b.id});
    else{
     const removed=d.memory.find(m=>m.id===b.id);
     if(removed?.origin?.type==='observation')(d.observer.suppressed??=[]).push({root:removed.origin.workspace,source:removed.origin.source});
     d.memory=d.memory.filter(m=>m.id!==b.id);d.cognition.edges=d.cognition.edges.filter(e=>e.from!==b.id&&e.to!==b.id);
    }
   }else if(url.pathname==='/api/memory/link'){link(d,b.from,b.to);
   }else if(url.pathname==='/api/feedback'){
    const t=d.tasks.find(x=>x.id===b.id&&['done','failed'].includes(x.status));if(!t)throw Error('Tarefa indisponível.');
    d.cognition.feedback=d.cognition.feedback.filter(f=>f.taskId!==t.id);d.cognition.feedback.push({taskId:t.id,good:b.good===true});
   }else if(url.pathname==='/api/task/stop'){
    if(String(b.id).startsWith('py-'))await python.call('pause',{id:b.id});else engine.stop(b.id);
   }else if(url.pathname==='/api/task/resume'){
    if(String(b.id).startsWith('py-')){await python.call('resume',{id:b.id});python.run(b.id);return send(res,200,{ok:true});}
    const t=d.tasks.find(t=>t.id===b.id);if(!t||!['paused','failed'].includes(t.status))throw Error('Tarefa indisponível.');
    t.error='';engine.execute(t);
   }else if(url.pathname==='/api/schedule'){
    const input=String(b.input||'').trim();const minutes=Number(b.minutes);
    if(!input||!Number.isInteger(minutes)||minutes<1)throw Error('Informe uma tarefa e intervalo em minutos.');
    d.schedules.push({id:crypto.randomUUID(),input,minutes,condition:String(b.condition||'').trim(),workspace:d.workspace,next:Date.now()+minutes*60000,enabled:true});
   }else if(url.pathname==='/api/schedule/toggle'){
    const s=d.schedules.find(x=>x.id===b.id);if(s){s.enabled=!s.enabled;s.next=Date.now()+s.minutes*60000;}
   }else if(url.pathname==='/api/shutdown'){
    if(engine.running.size||python.running.size)throw Error('Pause as tarefas em execução antes de encerrar.');
    await store.save();await python.close();send(res,200,{ok:true});setTimeout(()=>server.close(()=>process.exit(0)),100);return;
   }else if(url.pathname==='/api/notifications/read'){d.notifications.forEach(n=>n.read=true);
   }else if(url.pathname==='/api/project'){
    if(!d.workspace)throw Error('Selecione uma pasta em Computer.');
    const name=String(b.name||'').trim();if(!name)throw Error('Informe um nome.');
    d.projects.unshift({id:crypto.randomUUID(),name,workspace:d.workspace});
   }else throw Error('Ação desconhecida.');
   await store.save();return send(res,200,{ok:true});
  }
  const files={'/':'index.html','/app.js':'app.js','/orb.js':'orb.js','/core-ui.js':'core-ui.js','/style.css':'style.css'};
  const file=files[url.pathname];if(!file){res.writeHead(404);return res.end();}
  let content=await fs.readFile(path.join(base,'public',file),'utf8');
  if(file==='index.html')content=content.replace('__TOKEN__',token);
  res.writeHead(200,{'Content-Type':file.endsWith('.js')?'text/javascript; charset=utf-8':file.endsWith('.css')?'text/css; charset=utf-8':'text/html; charset=utf-8'});res.end(content);
 }catch(e){send(res,400,{error:e.message});}
});
let ticking=false;
setInterval(async()=>{if(ticking)return;ticking=true;try{
 for(const s of store.data.schedules){if(s.enabled&&s.next<=Date.now()){
  s.next=Date.now()+s.minutes*60000;
  let ready=true;if(s.condition){try{const {within}=await import('./core.js');await fs.access(within(s.workspace,s.condition));}catch{ready=false;}}
  if(ready)await engine.submit(s.input,s.workspace??store.data.workspace);
  await store.save();
 }}
}catch(e){console.error(e);}finally{ticking=false;}},5000).unref();
function openDesktop(address){
 if(process.argv.includes('--open')){
  import('node:child_process').then(({spawn})=>{
   const edge=path.join(process.env['ProgramFiles(x86)']||'C:\\Program Files (x86)','Microsoft','Edge','Application','msedge.exe');
   const child=spawn(edge,['--app='+address,'--user-data-dir='+path.join(dataDir,'desktop-profile')],{detached:true,stdio:'ignore',windowsHide:true});
   child.on('error',()=>console.log('Abra '+address+' no navegador.'));child.unref();
  });
 }
}
const port=Number(process.env.LUTIC_PORT||(process.argv.includes('--open')?43127:0));
server.on('error',e=>{
 if(e.code==='EADDRINUSE'&&process.argv.includes('--open')){openDesktop('http://127.0.0.1:'+port);process.exitCode=0;}
 else{console.error(e);process.exitCode=1;}
});
server.listen(port,'127.0.0.1',()=>{
 const address='http://127.0.0.1:'+server.address().port;
 console.log('LUTIC: '+address);
 observe().catch(console.error);
 setInterval(()=>observe().catch(console.error),30000).unref();
 openDesktop(address);
});
