import test from 'node:test';
import assert from 'node:assert/strict';
import {retrieve,link,connection,contradictions,recordOutcome,skillStats} from '../src/cognition.js';
test('recuperação associa conceitos e encontra caminhos',()=>{
 const d={memory:[{id:'a',text:'Projeto de energia solar'},{id:'b',text:'Painéis fotovoltaicos'},{id:'c',text:'Planejamento financeiro'}]};
 link(d,'a','b');
 assert.deepEqual(connection(d,'Projeto de energia solar','Painéis fotovoltaicos'),['Projeto de energia solar','Painéis fotovoltaicos']);
 const r=retrieve('energia solar',d.memory,d.cognition.edges);
 assert.equal(r[0].document.id,'a');assert.ok(r.some(x=>x.document.id==='b'&&x.via.length));
});
test('divergências e resultados reais são registrados',()=>{
 const pairs=contradictions([{text:'O projeto usa banco local'},{text:'O projeto não usa banco local'}]);
 assert.equal(pairs.length,1);
 const d={memory:[]},t={id:'1',attempt:1,kind:'create',roles:['Indigo'],status:'done'};
 recordOutcome(d,t);recordOutcome(d,t);
 assert.equal(d.cognition.outcomes.length,1);
 assert.equal(skillStats(d)[0].success,1);
});
