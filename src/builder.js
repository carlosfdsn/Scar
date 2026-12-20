import fs from 'node:fs/promises';
import path from 'node:path';
const escape=s=>s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export async function buildSite(root,name,request){
 const title=escape(name.replace(/[-_]/g,' '));
 const todo=/tarefas|todo|to.do/i.test(request);
 const portfolio=/portf[oó]lio|portfolio/i.test(request);
 const subtitle=todo?'Organize suas tarefas e acompanhe o progresso.':portfolio?'Projetos selecionados e apresentação profissional.':'Conheça nosso projeto e explore o que oferecemos.';
 const body=todo?
  '<form id="task-form"><input id="task" placeholder="Nova tarefa" required maxlength="160"><button>Adicionar</button></form><p id="count"></p><ul id="tasks"></ul>':
  '<section><h2>'+(portfolio?'Projetos':'Sobre o projeto')+'</h2><p>'+(portfolio?'Adicione seus projetos nesta seção.':'Edite esta seção para apresentar seu trabalho.')+'</p></section>';
 const html='<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><link rel="stylesheet" href="style.css"></head><body><header><strong>'+title+'</strong><a href="#conteudo">Explorar</a></header><main><div class="hero"><span>PROJETO</span><h1>'+title+'</h1><p>'+subtitle+'</p></div><div id="conteudo">'+body+'</div></main>'+(todo?'<script src="app.js"></script>':'')+'</body></html>';
 const css='*{box-sizing:border-box}body{margin:0;background:#11101b;color:#f5f0ff;font:16px/1.6 system-ui,sans-serif}header{display:flex;justify-content:space-between;padding:22px 7%;border-bottom:1px solid #332b48}a{color:#bd9fff}main{max-width:900px;margin:auto;padding:50px 24px}.hero{padding:46px 0;background:radial-gradient(ellipse at top left,#633cb733,transparent 70%)}h1{font-size:clamp(38px,7vw,76px);letter-spacing:-.06em;line-height:1.1;margin:12px 0}span{color:#b595ff;font-size:12px;letter-spacing:.18em}p{color:#b9b1cb}section,form,li{background:#1d192a;border:1px solid #392e50;border-radius:14px;padding:18px}form{display:flex;gap:10px}input{min-width:0;flex:1}input,button{font:inherit;border:0;border-radius:8px;padding:10px}button{background:#8456e6;color:white;cursor:pointer}ul{padding:0;list-style:none}li{margin:8px 0;display:flex;align-items:center;gap:10px}li label{flex:1}';
 const js=`const form=document.querySelector('#task-form'), list=document.querySelector('#tasks'), count=document.querySelector('#count');
let tasks=[];try{tasks=JSON.parse(localStorage.getItem('tasks')||'[]')}catch{}
function render(){list.replaceChildren();tasks.forEach((t,i)=>{const li=document.createElement('li'), check=document.createElement('input'), label=document.createElement('label'), del=document.createElement('button');check.type='checkbox';check.checked=t.done;check.style.flex='none';check.onchange=()=>{t.done=check.checked;render()};label.textContent=t.text;del.textContent='Excluir';del.onclick=()=>{tasks.splice(i,1);render()};li.append(check,label,del);list.append(li)});count.textContent=tasks.filter(t=>t.done).length+' de '+tasks.length+' concluídas';localStorage.setItem('tasks',JSON.stringify(tasks))}
form.onsubmit=e=>{e.preventDefault();const input=document.querySelector('#task');if(input.value.trim())tasks.push({text:input.value.trim(),done:false});input.value='';render()};render();`;
 const dest=path.join(root,name);await fs.mkdir(dest);
 await fs.writeFile(path.join(dest,'index.html'),html);
 await fs.writeFile(path.join(dest,'style.css'),css);
 if(todo)await fs.writeFile(path.join(dest,'app.js'),js);
 await fs.access(path.join(dest,'index.html'));return dest;
}
