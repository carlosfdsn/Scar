import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import {validatePlan} from './planner.js';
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
 }
 save(){const job=this.queue.then(async()=>{await fs.mkdir(path.dirname(this.file),{recursive:true});await fs.writeFile(this.file+'.tmp',JSON.stringify(this.data,null,2));await fs.rename(this.file+'.tmp',this.file);});this.queue=job.catch(()=>{});return job;}
}
export function plan(input){
 const s=input.trim(), l=s.toLowerCase();
 if(/^(diagnosticar|diagnostique|diagnostico)\b/.test(l))return {kind:'diagnose',roles:['Red','Blue','Silver']};
 if(/^(redigir|redija)\s*:/i.test(s))return {kind:'draft',roles:['Pink','Purple']};
 if(/^(verificar|verifique)\s+/.test(l))return {kind:'verify',roles:['Silver','Green']};
 if(/^(executar|execute|rodar|rode)\s+(testes|test|build|compilação|compilacao)\b/.test(l))return {kind:'script',roles:['Indigo','Silver']};
 if(/^(ler|leia|resumir|resuma)\s+(o |a )?(arquivo|documento|planilha)\b/.test(l)&&s.includes('"'))return {kind:'read',roles:['Blue','Teal','Silver']};
 if(/^(consultar|consulte|mostrar|mostre|listar|liste).*mem[oó]rias/.test(l)) return {kind:'recall',roles:['Purple','Blue']};
 if(/^(listar|liste|list|arquivos|analisar|analise|resumir|resuma)/.test(l)) return {kind:'inspect',roles:['Blue','Green','Silver']};
 if(/^(criar|crie|create|gerar|gere)/.test(l)&&/(site|página|pagina|projeto|project)/.test(l)) return {kind:'create',roles:['Purple','Indigo','Silver']};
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
  const key=crypto.createHash('sha256').update(JSON.stringify([input.trim().toLowerCase(),workspace])).digest('hex');
  const duplicate=d.tasks.find(t=>t.key===key&&['running','queued'].includes(t.status));
  if(duplicate)return duplicate;
  const t={id:crypto.randomUUID(),input,key,workspace,...p,status:'queued',created:new Date().toISOString(),logs:[]};
  d.tasks.unshift(t);await this.store.save();this.execute(t);return t;
 }
 async execute(t){
  if(this.running.has(t.id))return;
  const controller=new AbortController();this.running.set(t.id,controller);
  t.status='running';t.logs.push('Planejamento concluído.');await this.store.save();
  const d=this.store.data;
  try{
   const root=t.workspace??d.workspace;
   if(['inspect','create','zip','unzip','read','script','diagnose','verify'].includes(t.kind)&&!root)throw Error('Selecione uma pasta em Computer.');
   if(root)await fs.access(root);
   if(controller.signal.aborted)throw Error('Tarefa interrompida.');
   if(t.kind==='inspect'){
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
    const dest=within(root,name);await fs.mkdir(dest);
    const title=name.replace(/[-_]/g,' ');
    await fs.writeFile(path.join(dest,'index.html'),'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><link rel="stylesheet" href="style.css"><main><h1>'+title+'</h1><p>Seu novo projeto está pronto.</p></main></html>');
    await fs.writeFile(path.join(dest,'style.css'),'body{font:18px system-ui;background:#171321;color:#f5efff;display:grid;place-items:center;min-height:95vh}main{padding:3rem;border:1px solid #7058a0;border-radius:20px}');
    await fs.access(path.join(dest,'index.html'));t.result='Site criado em '+dest;
   }else if(t.kind==='recall'){
    t.result=d.memory.length?d.memory.map(m=>m.text).join('\n'):'Nenhuma memória salva.';
   }else if(t.kind==='remember'){
    const value=t.input.replace(/^\S+\s*/,'');if(!value)throw Error('Informe o que deseja lembrar.');
    d.memory.unshift({id:crypto.randomUUID(),text:value,created:new Date().toISOString()});t.result='Memória salva.';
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
   }else t.result='Posso analisar arquivos da pasta, criar um site, compactar ou extrair ZIP e guardar uma memória. Experimente “Analise os arquivos” ou “Crie um site chamado exemplo”.';
   if(controller.signal.aborted)throw Error('Tarefa interrompida.');
   t.status='done';t.logs.push('Resultado verificado.');
  }catch(e){t.status=controller.signal.aborted?'paused':'failed';t.error=e.message;t.logs.push(e.message);}
  finally{this.running.delete(t.id);d.notifications.unshift({id:crypto.randomUUID(),text:'Tarefa '+(t.status==='done'?'concluída':'interrompida')+': '+t.input,read:false});await this.store.save();}
 }
 stop(id){this.running.get(id)?.abort();}
}
