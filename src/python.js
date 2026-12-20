import {spawn, execFile} from 'node:child_process';
import {promisify} from 'node:util';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import readline from 'node:readline';
const exec=promisify(execFile);

export async function findPython(){
 const candidates=process.env.LUTIC_PYTHON?[process.env.LUTIC_PYTHON]:[];
 if(!process.env.LUTIC_PYTHON&&process.platform==='win32'){
  for(const root of new Set([path.join(process.env.LOCALAPPDATA||'','Python'),path.join(os.homedir(),'AppData','Local','Python')])){
   try{for(const entry of (await fs.readdir(root)).filter(n=>n.startsWith('pythoncore-')).sort().reverse())candidates.push(path.join(root,entry,'python.exe'));}catch{}
  }
 }
 if(!process.env.LUTIC_PYTHON)candidates.push('python','python3');
 for(const exe of candidates){try{await exec(exe,['-c','import sys,sqlite3; assert sys.version_info >= (3,11)'],{windowsHide:true,timeout:5000});return exe;}catch{}}
 throw Error('Python 3.11+ com sqlite3 não encontrado. Configure LUTIC_PYTHON com o caminho do executável.');
}

export class PythonCore{
 constructor(child){
  this.child=child;this.pending=new Map();this.next=0;this.error='';this.running=new Set();
  readline.createInterface({input:child.stdout}).on('line',line=>{
   try{const reply=JSON.parse(line),job=this.pending.get(reply.id);if(!job)return;this.pending.delete(reply.id);reply.error?job.reject(Error(reply.error)):job.resolve(reply.result);}catch(e){this.fail(e);}
  });
  child.stderr.on('data',b=>{this.error=(this.error+b).slice(-4000);});
  child.on('error',e=>this.fail(e));
  child.on('exit',code=>this.fail(Error('Núcleo Python encerrou ('+code+'). '+this.error)));
 }
 fail(error){this.closed=true;for(const job of this.pending.values())job.reject(error);this.pending.clear();}
 call(action,body={}){
  if(this.closed)return Promise.reject(Error('Núcleo Python indisponível. Reinicie o LUTIC.'));
  return new Promise((resolve,reject)=>{
   const id=++this.next;this.pending.set(id,{resolve,reject});
   this.child.stdin.write(JSON.stringify({id,action,body})+'\n',e=>{if(e){this.pending.delete(id);reject(e);}});
  });
 }
 run(id){
  if(this.running.has(id))return;
  this.running.add(id);
  const tick=async()=>{try{const t=await this.call('step',{id});if(['queued','running'].includes(t.status)){setImmediate(tick);return;}}catch(e){console.error(e.message);}this.running.delete(id);};
  setImmediate(tick);
 }
 close(){
  if(this.child.exitCode!==null||this.closed)return Promise.resolve();
  return new Promise(resolve=>{
   const timer=setTimeout(()=>{this.child.kill();},5000);timer.unref();
   this.child.once('exit',()=>{clearTimeout(timer);resolve();});
   this.child.stdin.end();
  });
 }
 static async start(base,data){
  const exe=await findPython();
  const child=spawn(exe,['-u','-m','lutic.worker',data],{cwd:base,env:{...process.env,PYTHONUTF8:'1',PYTHONDONTWRITEBYTECODE:'1'},windowsHide:true,stdio:['pipe','pipe','pipe']});
  const core=new PythonCore(child);await core.call('state');return core;
 }
}
