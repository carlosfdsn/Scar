// Executes the actual served browser script against the actual HTTP API.
// Minimal DOM adapter: a contract test, not a screenshot/full browser test.
import vm from 'node:vm';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const [address, file] = process.argv.slice(2);
const {spec} = JSON.parse(await fs.readFile(file, 'utf8'));
const html = await (await fetch(address)).text();
assert.match(html, /src="\/app.js"/);
const form = {elements:{}, reset(){}};
const filters = {elements:{}};
for (const f of spec.fields) {
 assert.ok(html.includes(`name="${f.name}"`));
 form.elements[f.name] = {value:f.type==='number'?'23':'Incluído pelo JavaScript', checked:true};
}
for (const f of spec.filters) filters.elements[f] = {value:''};
const list = {children:[], replaceChildren(){this.children=[];}, append(item){this.children.push(item);}};
const status = {textContent:''};
const calls=[];
const context=vm.createContext({URLSearchParams, document:{querySelector:s=>({'#create':form,'#filters':filters,'#items':list,'#status':status})[s],createElement:()=>({textContent:''})},fetch:async(url,options)=>{calls.push([url,options?.method||'GET']);return fetch(new URL(url,address),options);}});
const js = await (await fetch(address+'/app.js')).text();
vm.runInContext(js,context,{timeout:1000});
await context.luticReady;
const initial = list.children.length;
await form.onsubmit({preventDefault(){}});
assert.ok(calls.some(([url,method])=>url===spec.endpoint&&method==='POST'));
assert.equal(list.children.length,initial+1,status.textContent);
assert.ok(list.children.some(item=>item.textContent.includes(spec.fields.some(f=>f.type==='string')?'Incluído pelo JavaScript':spec.fields[0].name)));
if(spec.filters.length){
 filters.elements[spec.filters[0]].value='ausente';
 await filters.onsubmit({preventDefault(){}});
 assert.equal(list.children.length,0,'O filtro do formulário deve alterar a requisição.');
}
console.log('Consumidor JS servido: GET, POST pelo formulário, renderização e filtros passaram.');
