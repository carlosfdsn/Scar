import test from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
test('servidor entrega interface e executa uma tarefa local',async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'lutic-server-'));
 const child=spawn(process.execPath,['src/main.js'],{cwd:process.cwd(),env:{...process.env,LUTIC_DATA_DIR:dir,LUTIC_PORT:'0'},stdio:['ignore','pipe','pipe']});
 let shutdown;
 try{
  const address=await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(Error('Tempo de inicialização excedido.')),15000);
   child.stdout.on('data',buf=>{const m=String(buf).match(/http:\/\/127\.0\.0\.1:\d+/);if(m){clearTimeout(timer);resolve(m[0]);}});
   child.on('error',reject);child.on('exit',code=>{clearTimeout(timer);reject(Error('Processo encerrou: '+code));});
  });
  const html=await (await fetch(address)).text();assert.match(html,/LUTIC/);
  const token=html.match(/name="lutic-token" content="([^"]+)"/)[1];
  const headers={'x-lutic-token':token,'content-type':'application/json'};
  const initial=await (await fetch(address+'/api/state',{headers})).json();
  assert.equal(initial.workspace,path.join(dir,'workspace'));
  assert.ok((await fs.stat(initial.workspace)).isDirectory());
  const post=(route,body)=>fetch(address+'/api/'+route,{method:'POST',headers,body:JSON.stringify(body)});
  shutdown=()=>post('shutdown',{});
  assert.equal((await post('core/profile',{field:'name',value:'Perfil HTTP de teste'})).status,200);
  const profiled=await (await fetch(address+'/api/state',{headers})).json();
  assert.equal(profiled.core.profile.values.name,'Perfil HTTP de teste');
  assert.equal(profiled.core.profile.next.field,'language');
  assert.equal((await post('core/profile',{field:'language',skip:true})).status,200);
  assert.equal((await post('core/step',{})).status,400,'Executor interno não deve ser exposto ao navegador');
  assert.equal((await post('workspace',{path:dir})).status,200);
  assert.equal((await post('task',{input:'Crie um site chamado exemplo'})).status,200);
  let state;
  for(let i=0;i<100;i++){state=await (await fetch(address+'/api/state',{headers})).json();if(state.tasks[0]?.status==='done')break;await new Promise(r=>setTimeout(r,50));}
  assert.equal(state.tasks[0].status,'done',state.tasks[0].error);
  assert.ok((await fs.stat(path.join(dir,'exemplo','index.html'))).isFile());
 }finally{
  const exited=new Promise(r=>child.once('exit',r));
  if(child.exitCode===null){if(shutdown)await shutdown();else child.kill();await exited;}
  await fs.rm(dir,{recursive:true,force:true,maxRetries:10,retryDelay:100});
 }
});
