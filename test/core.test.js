import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {Store,Engine,plan,within,inspect} from '../src/core.js';
test('planejamento seleciona capacidades locais',()=>{
 assert.equal(plan('Analise os arquivos').kind,'inspect');
 assert.equal(plan('Crie um site chamado exemplo').kind,'create');
 assert.equal(plan('Mostre memórias').kind,'recall');
 assert.equal(plan('Olá').kind,'help');
 assert.equal(plan('Pode criar um site chamado exemplo').kind,'create');
 assert.equal(plan('Crie um site e depois compacte o site').kind,'sequence');
});
test('sequência usa o resultado da etapa anterior',async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'lutic-sequence-'));
 try{
  const store=new Store(path.join(dir,'state.json'));await store.init();store.data.workspace=dir;
  const engine=new Engine(store);
  const t=await engine.submit('Crie um site de lista de tarefas chamado tarefas e depois verifique o site');
  for(let i=0;i<300&&['queued','running'].includes(t.status);i++)await new Promise(r=>setTimeout(r,20));
  assert.equal(t.status,'done',t.error);
  assert.equal(t.children.length,2);
  assert.ok((await fs.stat(path.join(dir,'tarefas','app.js'))).isFile());
  await store.queue;
 }finally{await fs.rm(dir,{recursive:true,force:true});}
});
test('tarefas criam arquivos e memória persistente',async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'lutic-test-'));
 try{
  const store=new Store(path.join(dir,'state.json'));await store.init();store.data.workspace=dir;
  const engine=new Engine(store);
  async function finish(t){for(let i=0;i<200&&['queued','running'].includes(t.status);i++)await new Promise(r=>setTimeout(r,10));assert.equal(t.status,'done',t.error);}
  await finish(await engine.submit('Crie um site chamado exemplo'));
  assert.match(await fs.readFile(path.join(dir,'exemplo','index.html'),'utf8'),/exemplo/);
  await finish(await engine.submit('Lembre preferência por português'));
  await store.save();const restored=new Store(store.file);await restored.init();
  assert.ok(restored.data.memory.some(m=>m.text==='preferência por português'));
  assert.ok((await inspect(dir)).files.some(f=>f.name==='exemplo'));
  assert.throws(()=>within(dir,'../fora'));
  await store.queue;
 }finally{await fs.rm(dir,{recursive:true,force:true});}
});
test('ZIP e extração no Windows',{skip:process.platform!=='win32'},async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'lutic-zip-'));
 try{
  await fs.mkdir(path.join(dir,'demo'));await fs.writeFile(path.join(dir,'demo','a.txt'),'olá');
  const store=new Store(path.join(dir,'state.json'));await store.init();store.data.workspace=dir;
  const engine=new Engine(store);
  for(const input of ['Compacte "demo"','Extraia "demo.zip"']){
   const t=await engine.submit(input);
   for(let i=0;i<1000&&['running','queued'].includes(t.status);i++)await new Promise(r=>setTimeout(r,20));
   assert.equal(t.status,'done',t.error);
  }
  assert.equal(await fs.readFile(path.join(dir,'demo-extraido','a.txt'),'utf8'),'olá');
 }finally{await fs.rm(dir,{recursive:true,force:true});}
});
