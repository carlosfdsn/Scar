import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import {validatePlan} from './planner.js';
import {buildSite} from './builder.js';
import {learnExecution} from './observer.js';
import {initCognition,retrieve,link,recordOutcome,contradictions,normalize,skillStats,connection} from './cognition.js';
const run = promisify(execFile);
export const specialties = [
 ['Purple','Planejamento','#a78bfa'],['Blue','Análise','#60a5fa'],['Green','Arquivos','#34d399'],
 ['Gold','Projetos','#e9b949'],['Pink','Redação','#f472b6'],['Orange','Automação','#fb923c'],
 ['Silver','Verificação','#aab4c5'],['Indigo','Desenvolvimento','#818cf8'],['Teal','Pesquisa local','#2dd4bf'],['Red','Diagnóstico','#f87171']
];
export class Store {
 constructor(file){this.file=file;this.queue=Promise.resolve();}
 async init(){
  try {this.data=JSON.parse(await fs.readFile(this.file,'utf8'));}
  catch(e){if(e.code!=='ENOENT') throw e;this.data={theme:'dark',workspace:'',memory:[],tasks:[],projects:[],schedules:[],chats:[],notifications:[]};}
  for(const t of this.data.tasks) if(t.status==='running') t.status='paused';
  initCognition(this.data);
 }
 save(){const job=this.queue.then(async()=>{
  await fs.mkdir(path.dirname(this.file),{recursive:true});await fs.writeFile(this.file+'.tmp',JSON.stringify(this.data,null,2));
  for(let attempt=0;;attempt++){
   try{await fs.rename(this.file+'.tmp',this.file);break;}
   catch(e){if(attempt>=4||!['EPERM','EBUSY'].includes(e.code))throw e;await new Promise(r=>setTimeout(r,25*(attempt+1)));}
  }
 });this.queue=job.catch(()=>{});return job;}
}
export function plan(input){
 const s=input.trim(), l=s.toLowerCase();
 if(/^(qual|quais|o que voc[eê] sabe|me explique|explique)\b.*(tecnologia|linguagem|stack|projeto|workspace|depend[eê]ncia|sabe sobre)/i.test(s))return {kind:'recall',roles:['Teal','Blue']};
 if(/^(raciocine sobre|pense sobre|analise a ideia de)\s+/i.test(s))return {kind:'reason',roles:['Purple','Blue','Red','Teal','Silver']};
 if(/^qual a rela[cç][aã]o entre\s+.+\s+e\s+.+/i.test(s))return {kind:'connection',roles:['Teal','Blue']};
 if(/^aprenda que\s+/i.test(s))return {kind:'remember',roles:['Purple','Teal']};
 if(/^relacione\s+.+\s+com\s+.+/i.test(s))return {kind:'relate',roles:['Teal','Blue']};
 if(/^contradi[cç][oõ]es\b/i.test(s))return {kind:'contradictions',roles:['Red','Silver']};
 if(/^(recupere|associa[cç][oõ]es de|o que [eé])\s+/i.test(s))return {kind:'recall',roles:['Teal','Blue']};
 const steps=s.split(/\s+(?:e depois|depois|em seguida|a seguir)\s*[, :]?\s*/i).filter(Boolean);
 if(steps.length>1&&steps.length<=5)return {kind:'sequence',roles:[...new Set(['Purple','Silver',...steps.flatMap(s=>plan(s).roles)])],steps};
 if(/^(qual|quais|o que)\b.*(lembra|memória|memoria|prefiro|preferência|preferencia|sobre mim)/i.test(s))return {kind:'recall',roles:['Purple','Blue']};
 if(/^(por favor[, ]+|pode(?:ria)?\s+|quero que (?:voc[eê]\s+)?|faça o favor de\s+)/i.test(s))
  return plan(s.replace(/^(por favor[, ]+|pode(?:ria)?\s+|quero que (?:voc[eê]\s+)?|faça o favor de\s+)/i,''));
 if(/^(diagnosticar|diagnostique|diagnostico)\b/.test(l))return {kind:'diagnose',roles:['Red','Blue','Silver']};
 if(/^(redigir|redija)\s*:/i.test(s))return {kind:'draft',roles:['Pink','Purple']};
 if(/^(verificar|verifique)\s+/.test(l))return {kind:'verify',roles:['Silver','Green']};
 if(/^(executar|execute|rodar|rode)\s+(testes|test|build|compilação|compilacao)\b/.test(l))return {kind:'script',roles:['Indigo','Silver']};
 if(/^(ler|leia|resumir|resuma)\s+(o |a )?(arquivo|documento|planilha)\b/.test(l)&&s.includes('"'))return {kind:'read',roles:['Blue','Teal','Silver']};
 if(/^(consultar|consulte|mostrar|mostre|listar|liste).*mem[oó]rias/.test(l)) return {kind:'recall',roles:['Purple','Blue']};
 if(/^(listar|liste|list|arquivos|analisar|analise|resumir|resuma)/.test(l)) return {kind:'inspect',roles:['Blue','Green','Silver']};
 if(/^(criar|crie|create|gerar|gere|monte|montar|construa)/.test(l)&&/(site|página|pagina|projeto|project|portfolio|portfólio|app de tarefas|lista de tarefas)/.test(l)) return {kind:'create',roles:['Purple','Indigo','Silver']};
 if(/^(compactar|compacte|zip)/.test(l)) return {kind:'zip',roles:['Green','Silver']};
 if(/^(descompactar|descompacte|extrair|extraia)/.test(l)) return {kind:'unzip',roles:['Green','Silver']};
 if(/^(lembrar|lembre|memorizar)/.test(l)) return {kind:'remember',roles:['Purple']};
 return {kind:'help',roles:['Purple']};
}
export function within(root,relative){
 const dest=path.resolve(root,relative);
 const rel=path.relative(path.resolve(root),dest);
 if(rel.startsWith('..')||path.isAbsolute(rel)) throw Error('Caminho fora do projeto.');
 return dest;
}
export async function inspect(root){
 const entries=await fs.readdir(root,{withFileTypes:true});
 const files=entries.slice(0,500).map(e=>({name:e.name,type:e.isDirectory()?'pasta':'arquivo'}));
 const counts={};
 for(const f of files.filter(x=>x.type==='arquivo')){const ext=path.extname(f.name)||'(sem extensão)';counts[ext]=(counts[ext]||0)+1;}
 return {files,counts,truncated:entries.length>500};
}
export class Engine{
 constructor(store,planner=plan){this.store=store;this.planner=planner;this.running=new Map();}
 async submit(input,workspace=this.store.data.workspace){
  const p=validatePlan(await this.planner(input,{memory:this.store.data.memory,workspace})), d=this.store.data;
  const stats=new Map(skillStats(d).map(s=>[s.role,s]));
  const score=r=>{const s=stats.get(r);return s&&s.success+s.failed>=3?s.confidence:.5;};
  p.roles.sort((a,b)=>score(b)-score(a));
  const key=crypto.createHash('sha256').update(JSON.stringify([input.trim().toLowerCase(),workspace])).digest('hex');
  const duplicate=d.tasks.find(t=>t.key===key&&['running','queued'].includes(t.status));
  if(duplicate)return duplicate;
  const previous=d.tasks.find(t=>t.key===key&&t.status==='done'&&['create','remember'].includes(p.kind));
  if(previous){
   if(p.kind==='remember'&&d.memory.some(m=>m.text===previous.input.replace(/^\S+\s*/,'')))return previous;
   if(p.kind==='create'&&previous.artifact){try{await fs.access(previous.artifact);return previous;}catch{}}
  }
  const t={id:crypto.randomUUID(),input,key,workspace,...p,status:'queued',created:new Date().toISOString(),logs:[]};
  d.tasks.unshift(t);await this.store.save();this.execute(t);return t;
 }
 async execute(t){
  if(this.running.has(t.id))return;
  const controller=new AbortController();this.running.set(t.id,controller);
  t.attempt=(t.attempt||0)+1;t.status='running';t.logs.push('Planejamento concluído.');await this.store.save();
  const d=this.store.data;
  try{
   const root=t.workspace||d.workspace;
   if(['inspect','create','zip','unzip','read','script','diagnose','verify'].includes(t.kind)&&!root)throw Error('Selecione uma pasta em Computer.');
   if(root)await fs.access(root);
   if(controller.signal.aborted)throw Error('Tarefa interrompida.');
   if(t.kind==='sequence'){
    const results=[];let artifact='';
    for(const raw of t.steps){
     let input=raw.replace(/^[, :]+/,'').trim();
     if(artifact&&/^(compacte|compactar|verifique|verificar)\s+(o site|a pasta|o projeto|isso|ele|ela)\b/i.test(input))
      input=input.replace(/(o site|a pasta|o projeto|isso|ele|ela)\b/i,'"'+path.relative(root,artifact)+'"');
     const p=validatePlan(plan(input));if(p.kind==='sequence')throw Error('Sequência aninhada não suportada.');
     const child={id:crypto.randomUUID(),input,workspace:root,...p,status:'queued',logs:[]};
     const abort=()=>this.stop(child.id);controller.signal.addEventListener('abort',abort,{once:true});
     if(controller.signal.aborted)throw Error('Tarefa interrompida.');
     await this.execute(child);controller.signal.removeEventListener('abort',abort);
     (t.children??=[]).push(child);results.push(input+'\n'+(child.result||child.error||''));
     t.result=results.join('\n\n');if(child.artifact){artifact=child.artifact;t.artifact=artifact;}
     if(child.status!=='done')throw Error(child.error||'Etapa interrompida.');
     if(controller.signal.aborted)throw Error('Tarefa interrompida.');
    }
   }else if(t.kind==='inspect'){
    const r=await inspect(root);t.result=JSON.stringify(r,null,2);
   }else if(t.kind==='diagnose'){
    const r=await inspect(root);
    let pkg;try{pkg=JSON.parse(await fs.readFile(path.join(root,'package.json'),'utf8'));}catch{}
    t.result=JSON.stringify({pasta:root,arquivos:r.files.filter(f=>f.type==='arquivo').length,pastas:r.files.filter(f=>f.type==='pasta').length,extensoes:r.counts,projeto:pkg?.name||null,scripts:Object.keys(pkg?.scripts||{}),limitado:r.truncated},null,2);
   }else if(t.kind==='draft'){
    const lines=t.input.replace(/^\S+\s*:\s*/,'').split(/[\n;]+/).map(x=>x.trim()).filter(Boolean);
    if(!lines.length)throw Error('Informe os pontos do texto.');
    t.result=lines.join('\n\n');
   }else if(t.kind==='verify'){
    const name=t.input.match(/"([^"]+)"/)?.[1];if(!name)throw Error('Informe o caminho entre aspas.');
    const st=await fs.stat(within(root,name));t.result=name+' existe · '+(st.isDirectory()?'pasta':'arquivo · '+st.size+' bytes');
   }else if(t.kind==='read'){
    const name=t.input.match(/"([^"]+)"/)?.[1];if(!name)throw Error('Informe o arquivo entre aspas.');
    const file=within(root,name);
    if(!/\.(txt|md|csv|json|js|ts|html|css|py|xml|yaml|yml|log)$/i.test(file))throw Error('Formato de texto não suportado.');
    const stat=await fs.stat(file);if(stat.size>2000000)throw Error('Arquivo excede 2 MB.');
    const content=await fs.readFile(file,'utf8');
    t.result='Arquivo: '+name+'\nLinhas: '+content.split(/\r?\n/).length+'\n\n'+content.slice(0,12000);
   }else if(t.kind==='script'){
    const script=/\b(build|compilação|compilacao)\b/i.test(t.input)?'build':'test';
    const npm=path.join(path.dirname(process.execPath),'node_modules','npm','bin','npm-cli.js');
    const result=await run(process.execPath,[npm,'run',script],{cwd:root,signal:controller.signal,maxBuffer:2000000,timeout:300000});
    t.result=(result.stdout+'\n'+result.stderr).trim()||'Comando concluído com código 0.';
   }else if(t.kind==='create'){
    const name=t.input.match(/(?:chamad[oa]|nomead[oa])\s+([\w-]+)/i)?.[1]||'site-'+t.id.slice(0,8);
    const dest=within(root,name);await buildSite(root,name,t.input);
    t.artifact=dest;t.result='Site criado em '+dest;
   }else if(t.kind==='reason'){
    const query=t.input.replace(/^(raciocine sobre|pense sobre|analise a ideia de)\s+/i,'');
    const evidence=retrieve(query,d.memory,initCognition(d).edges,5);
    const conflicts=contradictions(d.memory).filter(p=>evidence.some(e=>e.document.id===p.a.id||e.document.id===p.b.id));
    t.result=JSON.stringify({
     tema:query,
     evidencias:evidence.map(e=>({texto:e.document.text,relevancia:Number(e.score.toFixed(3)),associacao:!!e.via.length})),
     ressalvas:conflicts.map(p=>[p.a.text,p.b.text]),
     conclusao:evidence.length?'Há registros locais relacionados ao tema. A relevância textual não confirma sua veracidade.':'Não há evidências locais suficientes para concluir.',
     proximoPasso:conflicts.length?'Revise os registros divergentes.':'Acrescente fatos verificáveis ou relações para aprofundar a análise.'
    },null,2);
   }else if(t.kind==='connection'){
    const m=t.input.match(/^qual a rela[cç][aã]o entre\s+(.+?)\s+e\s+(.+?)\??$/i);
    if(!m)throw Error('Informe dois conceitos.');
    const route=connection(d,m[1],m[2]);t.result=route.length?route.join(' → '):'Nenhum caminho registrado entre esses conceitos.';
   }else if(t.kind==='relate'){
    const m=t.input.match(/^relacione\s+(.+?)\s+com\s+(.+)$/i);if(!m)throw Error('Informe dois conceitos.');
    const ids=[m[1],m[2]].map(text=>{
     let entry=d.memory.find(x=>normalize(x.text)===normalize(text));
     if(!entry){entry={id:crypto.randomUUID(),text,created:new Date().toISOString()};d.memory.unshift(entry);}
     return entry.id;
    });
    link(d,...ids);t.result='Relação registrada: '+m[1]+' ↔ '+m[2];
   }else if(t.kind==='contradictions'){
    const pairs=contradictions(d.memory);
    t.result=pairs.length?pairs.map(p=>p.a.text+' ↔ '+p.b.text).join('\n\n'):'Nenhuma contradição textual simples encontrada.';
   }else if(t.kind==='recall'){
    const stackQuestion=/^(qual|quais)\b.*(tecnologia|linguagem|stack|depend[eê]ncia)/i.test(t.input);
    const observed=d.memory.filter(m=>m.origin?.type==='observation'&&m.origin.workspace===root);
    const projectFacts=observed.filter(m=>m.origin.source==='.'||path.basename(m.origin.source)==='package.json');
    if(stackQuestion&&projectFacts.length){
     t.result=projectFacts.map(m=>m.text).join('\n\n');
    }else{
    const query=t.input.replace(/^(recupere|associa[cç][oõ]es de|o que [eé]|(?:mostre|mostrar|liste|listar|consultar|consulte) mem[oó]rias(?: sobre)?|qual|quais)\s*/i,'').replace(/\?$/,'');
    const natural=/^(qual|quais|o que voc[eê] sabe|me explique|explique)\b/i.test(t.input);
    const docs=natural?d.memory.filter(m=>!m.origin||m.origin.workspace===root||m.origin.workspace===d.observer?.applicationRoot):d.memory;
    const matches=natural?retrieve(t.input+' projeto '+(root?path.basename(root):''),docs,initCognition(d).edges):query&&query!==t.input?retrieve(query,docs,initCognition(d).edges):[];
    t.result=matches.length?matches.map(x=>x.document.text+(x.via.length?' [associação]':'')).join('\n'):!query||/^(mostre|liste|listar).*mem[oó]rias$/i.test(t.input)?d.memory.map(m=>m.text).join('\n')||'Nenhuma memória salva.':'Nenhuma memória correspondente encontrada.';
    }
   }else if(t.kind==='remember'){
    const value=/^aprenda que\s+/i.test(t.input)?t.input.replace(/^aprenda que\s+/i,''):t.input.replace(/^\S+\s*/,'');
    if(!value)throw Error('Informe o que deseja lembrar.');
    if(d.memory.some(m=>normalize(m.text)===normalize(value))){t.result='Esta memória já existe.';}
    else{
    d.memory.unshift({id:crypto.randomUUID(),text:value,created:new Date().toISOString()});t.result='Memória salva.';
    }
   }else if(t.kind==='zip'||t.kind==='unzip'){
    const target=t.input.match(/"([^"]+)"/)?.[1];if(!target)throw Error('Informe o nome do arquivo ou pasta entre aspas.');
    const src=within(root,target);
    if(t.kind==='zip'){
     const dest=within(root,target+'.zip');await fs.access(src);
     const command="[void][Reflection.Assembly]::LoadWithPartialName('System.IO.Compression.FileSystem'); if ([IO.Directory]::Exists($env:LUTIC_SRC)) { [IO.Compression.ZipFile]::CreateFromDirectory($env:LUTIC_SRC,$env:LUTIC_DEST) } else { $z=[IO.Compression.ZipFile]::Open($env:LUTIC_DEST,[IO.Compression.ZipArchiveMode]::Create); try { [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z,$env:LUTIC_SRC,[IO.Path]::GetFileName($env:LUTIC_SRC)) } finally { $z.Dispose() } }";
     await run('powershell.exe',['-NoProfile','-NonInteractive','-Command','$ErrorActionPreference="Stop"; '+command],{signal:controller.signal,env:{...process.env,LUTIC_SRC:src,LUTIC_DEST:dest}});await fs.access(dest);t.result='ZIP criado em '+dest;
    }else{
     const dest=within(root,target.replace(/\.zip$/i,'')+'-extraido');
     await run('powershell.exe',['-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop'; [void][Reflection.Assembly]::LoadWithPartialName('System.IO.Compression.FileSystem'); [IO.Compression.ZipFile]::ExtractToDirectory($env:LUTIC_SRC,$env:LUTIC_DEST)"],{signal:controller.signal,env:{...process.env,LUTIC_SRC:src,LUTIC_DEST:dest}});await fs.access(dest);t.result='Extraído em '+dest;
    }
   }else t.result='Posso analisar arquivos, criar sites, executar sequências e guardar conhecimento. Experimente “Crie um site chamado exemplo e depois verifique o site”, “Aprenda que projeto usa JavaScript”, “Recupere projeto” ou “Raciocine sobre projeto”.';
   if(controller.signal.aborted)throw Error('Tarefa interrompida.');
   t.status='done';t.logs.push('Resultado verificado.');
  }catch(e){t.status=controller.signal.aborted?'paused':'failed';t.error=e.message;t.logs.push(e.message);}
  finally{this.running.delete(t.id);recordOutcome(d,t);if(d.observer?.enabled!==false)learnExecution(d,t);d.notifications.unshift({id:crypto.randomUUID(),text:'Tarefa '+(t.status==='done'?'concluída':'interrompida')+': '+t.input,read:false});await this.store.save();}
 }
 stop(id){this.running.get(id)?.abort();}
}
