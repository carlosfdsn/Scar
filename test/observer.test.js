import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {inventory,applyInventory,learnExecution,initObserver} from '../src/observer.js';
test('observação aprende alterações e relações sem apagar memórias manuais',async()=>{
 const root=await fs.mkdtemp(path.join(os.tmpdir(),'lutic-observe-'));
 try{
  await fs.writeFile(path.join(root,'package.json'),JSON.stringify({name:'demo',dependencies:{react:'1'},scripts:{test:'test'}}));
  await fs.writeFile(path.join(root,'a.js'),"import {b} from './b.js'; export const a=1;");
  await fs.writeFile(path.join(root,'b.js'),'export const b=2;');
  const d={memory:[{id:'manual',text:'Preferência'}],cognition:{edges:[],outcomes:[],feedback:[]}};initObserver(d);
  const first=await inventory(root);assert.equal(applyInventory(d,root,first),true);
  assert.ok(d.memory.some(m=>m.text.includes('react')));
  assert.ok(d.cognition.edges.some(e=>e.origin==='module'));
  assert.equal(applyInventory(d,root,await inventory(root)),false);
  learnExecution(d,{id:'task',kind:'create',status:'done',workspace:root,artifact:path.join(root,'site')});
  await fs.writeFile(path.join(root,'package.json'),JSON.stringify({name:'demo',dependencies:{vue:'1'}}));
  assert.equal(applyInventory(d,root,await inventory(root)),true);
  assert.ok(d.memory.some(m=>m.text.includes('vue')));
  assert.ok(d.memory.some(m=>m.id==='manual'));
  assert.ok(d.memory.some(m=>m.origin?.type==='execution'));
 }finally{await fs.rm(root,{recursive:true,force:true});}
});
