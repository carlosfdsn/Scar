const paths={
 attach:'m8 13 7-7a4 4 0 0 1 6 6L11 22a6 6 0 0 1-8-8L14 3m-7 13 9-9',
 spark:'M12 2 14.5 9.5 22 12 14.5 14.5 12 22 9.5 14.5 2 12 9.5 9.5Z',
 plus:'M12 5v14M5 12h14',chat:'M21 11a8 8 0 0 1-8 8H8l-5 3 1.5-6A8 8 0 1 1 21 11Z',
 folder:'M3 6h7l2 3h9v11H3Z',build:'m8 8-5 4 5 4m8-8 5 4-5 4m-3-12-2 16',
 clock:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 4v5l4 2',
 layers:'m12 3 9 5-9 5-9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5',
 memory:'M8 4h8l4 4v12H4V8Zm0 5h8m-8 4h8m-8 4h5',
 search:'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm5 12 6 6',
 monitor:'M3 4h18v13H3Zm5 17h8m-4-4v4',settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm0-6 2 3 3-1 3 3-1 3 3 2-3 2 1 3-3 3-3-1-2 3-2-3-3 1-3-3 1-3-3-2 3-2-1-3 3-3 3 1Z',
 bell:'M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9Zm-8 12h4',
 moon:'M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z',sun:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm0-6v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2',
 arrow:'M12 19V5m-6 6 6-6 6 6',file:'M5 3h9l5 5v13H5Zm9 0v6h5M8 13h8m-8 4h6',
 check:'m4 12 5 5L20 6',chev:'m9 6 6 6-6 6',play:'m8 4 12 8-12 8Z',stop:'M6 6h12v12H6Z',
 bolt:'m13 2-9 12h7l-1 8 10-13h-7Z',grid:'M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z'
};
const icon=n=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+(paths[n]||paths.spark)+'"/></svg>';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const token=document.querySelector('meta[name=lutic-token]').content;
const app=document.querySelector('#app');
const navs=[['Chat','chat'],['Projects','folder'],['Builder','build'],['Automations','bolt'],['Background','layers'],['Memory','memory'],['Cognition','spark'],['Research','search'],['Computer','monitor']];
let state={},page='Chat',chatId=null,modal='',lastSignature='',busy=false;
async function api(route,body){const r=await fetch('/api/'+route,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','x-lutic-token':token},body:body===undefined?undefined:JSON.stringify(body)});const j=await r.json();if(!r.ok)throw Error(j.error);return j;}
function toast(t){const e=document.querySelector('#toast');e.textContent=t;e.style.display='block';clearTimeout(toast.timer);toast.timer=setTimeout(()=>e.style.display='none',3000);}
async function refresh(force=false){state=await api('state');document.body.className=state.theme==='light'?'light':'';const sig=JSON.stringify(state);if(force||sig!==lastSignature){lastSignature=sig;if(force||!['INPUT','TEXTAREA'].includes(document.activeElement?.tagName))render();}}
async function act(route,body){try{await api(route,body);await refresh(true);}catch(e){toast(e.message);}}
function navButton(name,ico){return '<button title="'+name+'" class="nav '+(page===name?'active':'')+'" data-page="'+name+'">'+icon(ico)+'<span class="navtext">'+name+'</span></button>';}
function sidebar(){return '<aside class="sidebar"><div class="brand"><div class="mark">'+icon('spark')+'</div><div class="brandtext"><strong>LUTIC</strong><small>PERSONAL OS</small></div></div><button class="new" data-new>'+icon('plus')+'<span>New Chat</span></button><div class="section">WORKSPACE</div>'+navs.map(n=>navButton(...n)).join('')+'<div class="section">RECENTES</div>'+state.chats.slice(0,5).map(c=>'<button class="nav history" data-chat="'+c.id+'">'+icon('chat')+'<span class="navtext">'+esc(c.text.slice(0,25))+'</span></button>').join('')+'<div class="bottom">'+navButton('Settings','settings')+'<div class="profile"><div class="avatar">L</div><div class="profiletext"><b>'+esc(state.core?.profile.values.name||'Workspace local')+'</b><small>Perfil pessoal</small></div></div></div></aside>';}
function composer(){return '<form class="composer" id="compose"><textarea name="input" placeholder="Descreva uma tarefa para o LUTIC..." aria-label="Solicitação" required></textarea><div class="composerfoot"><span class="hint">'+icon('spark')+' Núcleo local · Sem LLM</span><div class="topactions"><label class="iconbtn" title="Anexar à pasta de trabalho" style="cursor:pointer"><input id="attachment" type="file" hidden>'+icon('attach')+'</label><button class="primary send" title="Executar" aria-label="Executar">'+icon('arrow')+'</button></div></div></form>';}
const suggestions=[['folder','Analisar arquivos','Analise os arquivos da pasta do projeto','#a78bfa'],['build','Criar um site','Crie um site chamado meu-site','#60a5fa'],['layers','Compactar projeto','Compacte "nome-da-pasta"','#34d399'],['memory','Guardar memória','Lembre que prefiro respostas em português','#e9b949']];
function home(){return '<div class="home"><div class="hero"><div class="orbwrap"><div class="ring"></div><canvas class="knot" aria-label="Núcleo visual LUTIC"></canvas></div><div class="eyebrow">LUTIC CORE</div><h1>Como posso ajudar?</h1><p>Seu espaço de trabalho para transformar ideias em ações.</p></div>'+composer()+'<div class="subhead"><h2>Ações rápidas</h2><span>Comece por aqui</span></div><div class="cards">'+suggestions.map(([i,t,q,c],idx)=>'<button class="card" data-suggest="'+idx+'" style="--tone:'+c+'"><span class="tile">'+icon(i)+'</span><span><b>'+t+'</b><small>'+esc(q)+'</small></span></button>').join('')+'</div><div class="subhead"><h2>Especialidades</h2><span>10 capacidades</span></div><div class="specials">'+state.specialties.map(([n,d,c])=>'<span class="pill" title="'+d+'" style="--tone:'+c+'"><i></i>'+n+'</span>').join('')+'</div></div>';}
function chat(){const c=state.chats.find(x=>x.id===chatId);if(!c)return home();const thread=c.thread||c.id;const messages=state.chats.filter(x=>(x.thread||x.id)===thread).reverse();return '<div class="page"><h1>Conversa</h1><div class="chatlog">'+messages.map(m=>{const t=state.tasks.find(x=>x.id===m.taskId);return '<div class="bubble userbubble">'+esc(m.text)+'</div><div class="bubble"><div class="assistantlabel">'+icon('spark')+' LUTIC · '+esc(t?.roles.join(' + ')||'Core')+'</div><div class="muted">'+esc(t?.status||'')+'</div>'+(t?.result?'<pre>'+esc(t.result)+'</pre>':'')+(t?taskDetail(t):'')+(t?.error?'<p>'+esc(t.error)+'</p>':'')+(['failed','paused'].includes(t?.status)?'<button class="secondary" data-resume="'+t.id+'">Tentar novamente</button>':'')+'</div>';}).join('')+'</div>'+composer()+'</div>';}
function panel(title,desc,content){return '<div class="panel"><h3>'+title+'</h3><div class="muted">'+desc+'</div>'+content+'</div>';}
function empty(t){return '<div class="empty">'+t+'</div>';}
function taskList(){return state.tasks.length?state.tasks.map(t=>'<div class="panel"><div class="row wrap"><b>'+esc(t.input)+'</b><span class="status">'+esc(t.status)+'</span></div><p class="muted">'+esc(t.roles.join(' · '))+'</p>'+taskDetail(t)+(t.error?'<div class="muted">'+esc(t.error)+'</div>':'')+(t.result?'<details><summary>Resultado</summary><pre>'+esc(t.result)+'</pre></details>':'')+(t.status==='running'?'<button class="secondary" data-stop="'+t.id+'">Interromper</button>':['failed','paused'].includes(t.status)?'<button class="secondary" data-resume="'+t.id+'">Tentar novamente</button>':'')+'</div>').join(''):empty('Nenhuma tarefa registrada.');}
function pageContent(){
 if(page==='Chat')return corePanel(page,state.core)+chat();
 const desc={Projects:'Projetos associados à pasta de trabalho.',Builder:'Transforme requisitos em projetos locais verificados.',Automations:'Execute solicitações em intervalos recorrentes.',Background:'Acompanhe a execução e os resultados locais.',Memory:'Fatos declarados, observações e decisões com escopo explícito.',Cognition:'Relações, evidências e resultados das especialidades.',Research:'Pesquise documentação oficial e consulte evidências de validação.',Computer:'Selecione a pasta de trabalho no Windows.',Settings:'Preferências e informações do ambiente.'};
 let body='';
 if(page==='Computer')body=panel('Pasta de trabalho','As ações de arquivos usam a pasta escolhida.', '<form class="form" data-form="workspace"><input class="field" name="path" placeholder="C:\\Projetos" value="'+esc(state.workspace)+'" required><button class="primary">Salvar pasta</button></form>');
 if(page==='Projects')body=panel('Registrar projeto','Associe um nome à pasta de trabalho atual.','<form class="form" data-form="project"><input class="field" name="name" placeholder="Nome do projeto" required><button class="primary">Registrar</button></form>')+(state.projects.length?state.projects.map(p=>panel(esc(p.name),esc(p.workspace),'')).join(''):empty('Nenhum projeto registrado.'));
 if(page==='Builder'||page==='Research')body=page==='Builder'?panel('Sites estáticos existentes','O Builder de sites da versão anterior continua disponível.','<button class="secondary" data-run="Crie um site">Criar site estático</button>'):'';
 if(page==='Background')body=taskList();
 if(page==='Memory'){
  const o=state.observer;
  body=panel('Aprendizado automático','O LUTIC observa somente a pasta de trabalho autorizada para leitura, enquanto está ativo.','<div class="form"><button class="secondary" data-observer>'+(o.enabled?'Pausar observação':'Ativar observação')+'</button>'+(o.enabled?'<button class="secondary" data-scan>Verificar agora</button>':'')+'</div><p class="muted">Pasta: '+esc(state.workspace)+'</p><p class="muted">Aplicação: '+esc(o.applicationRoot)+'</p><p class="muted">Última observação: '+esc(o.lastScan?new Date(o.lastScan).toLocaleString('pt-BR'):'Aguardando')+'</p>'+(o.error?'<p>'+esc(o.error)+'</p>':''))+
   panel('Conhecimento registrado','Fatos locais com origem e atualização automática.',state.memory.filter(m=>!m.id.startsWith('py-')).length?state.memory.filter(m=>!m.id.startsWith('py-')).map(m=>'<div class="panel"><div class="row"><span class="status">'+(m.origin?.type==='execution'?'Execução':m.origin?'Observado':'Manual')+'</span><button class="secondary" data-delete="'+m.id+'">Excluir</button></div><p>'+esc(m.text)+'</p>'+(m.origin?'<small class="muted">'+esc(m.origin.workspace+' / '+(m.origin.source||m.origin.taskId))+'</small>':'')+'</div>').join(''):empty('Nenhum conhecimento registrado ainda.'))+
   panel('Atividade de aprendizado','Alterações detectadas na pasta.',o.events?.length?o.events.slice(0,10).map(e=>'<p class="muted">'+esc(new Date(e.at).toLocaleString('pt-BR')+' · '+e.root+' · '+e.count+' arquivos')+'</p>').join(''):empty('Aguardando a primeira observação.'));
 }
 if(page==='Cognition'){
  const options=state.memory.filter(m=>!m.id.startsWith('py-')).map(m=>'<option value="'+m.id+'">'+esc(m.text.slice(0,70))+'</option>').join('');
  body=panel('Consulta cognitiva','Experimente “Raciocine sobre tema”, “Recupere tema”, “Relacione A com B” ou “Contradições”.','<button class="secondary" data-run="Raciocine sobre projetos">Consultar registros</button>')+
   panel('Relações','Conecte duas memórias existentes.','<form class="form" data-form="memory/link"><select class="field" name="from" required>'+options+'</select><select class="field" name="to" required>'+options+'</select><button class="primary">Conectar</button></form>'+(state.cognition.edges.map(e=>'<p class="muted">'+esc(state.memory.find(m=>m.id===e.from)?.text)+' ↔ '+esc(state.memory.find(m=>m.id===e.to)?.text)+'</p>').join('')))+
   panel('Especialidades','Pontuação baseada em resultados e avaliações locais.',state.skillStats.length?state.skillStats.map(s=>'<div class="row"><b>'+esc(s.role)+'</b><span class="status">'+Math.round(s.confidence*100)+'%</span></div><div class="meter"><i style="width:'+Math.round(s.confidence*100)+'%"></i></div><small class="muted">'+s.success+' concluídas · '+s.failed+' falhas</small>').join(''):empty('Execute tarefas para gerar indicadores.'))+
   panel('Avaliar resultados','Sua avaliação ajusta a pontuação das especialidades.',state.tasks.filter(t=>['done','failed'].includes(t.status)&&t.kind!=='help').slice(0,10).map(t=>'<div class="row wrap"><span>'+esc(t.input)+'</span><span><button class="secondary" data-feedback="'+t.id+'" data-good="true">Útil</button> <button class="secondary" data-feedback="'+t.id+'" data-good="false">Ruim</button></span></div>').join('')||empty('Nenhum resultado disponível.'));
 }
 if(page==='Automations')body=panel('Novo agendamento','Use uma solicitação suportada e um intervalo em minutos. A condição opcional verifica se um caminho existe na pasta atual.','<form class="form" data-form="schedule"><input class="field" name="input" placeholder="Analise os arquivos" required><input class="field" name="minutes" type="number" min="1" value="60" style="max-width:90px" required><input class="field" name="condition" placeholder="Caminho condicional (opcional)"><button class="primary">Agendar</button></form>')+(state.schedules.length?state.schedules.map(s=>'<div class="panel row"><span>'+esc(s.input)+' · '+s.minutes+' min '+esc(s.condition||'')+'</span><button class="secondary" data-toggle="'+s.id+'">'+(s.enabled?'Pausar':'Ativar')+'</button></div>').join(''):empty('Nenhum agendamento.'));
 if(page==='Settings')body=panel('Aparência','Tema salvo neste dispositivo.','<button class="secondary" data-theme>'+(state.theme==='dark'?'Ativar tema claro':'Ativar tema escuro')+'</button>')+panel('Sobre o núcleo','Planejamento determinístico local. Nenhum modelo de linguagem conectado.','')+panel('Processo em segundo plano','Encerrar também interrompe os agendamentos.','<button class="secondary" data-shutdown>Encerrar LUTIC</button>');
 return '<div class="page"><div class="eyebrow">WORKSPACE</div><h1>'+page+'</h1><p>'+desc[page]+'</p>'+corePanel(page,state.core)+body+'</div>';
}
function render(){
 app.innerHTML='<div class="shell">'+sidebar()+'<main class="main"><header class="top"><div class="crumb">'+icon('grid')+' Workspace '+icon('chev')+' <b>'+esc(page)+'</b></div><div class="topactions"><span class="online"><i class="dot"></i> Core online</span><button class="iconbtn" data-search title="Busca global">'+icon('search')+'</button><button class="iconbtn" data-notify title="Notificações">'+icon('bell')+'</button><button class="iconbtn" data-theme title="Alternar tema">'+icon(state.theme==='dark'?'sun':'moon')+'</button></div></header><section class="content">'+pageContent()+'</section></main></div>';
 mountOrb(document.querySelector('.knot'));
 if(modal)showModal();
}
function showModal(){
 document.querySelector('.overlay')?.remove();
 const el=document.createElement('div');el.className='overlay';
 el.innerHTML='<div class="dialog"><div class="row"><b>'+(modal==='search'?'Busca global':'Notificações')+'</b><button class="secondary" data-close>Fechar</button></div>'+(modal==='search'?'<input class="field" id="search" placeholder="Buscar páginas, conversas ou memória..." style="width:100%;margin:12px 0"><div id="results"></div>':'<div id="notices">'+(state.notifications.map(n=>'<p class="muted">'+esc(n.text)+'</p>').join('')||empty('Sem notificações.'))+'</div>')+'</div>';
 document.body.append(el);if(modal==='search'){el.querySelector('input').focus();search('');}
}
function search(q){const items=[...navs.map(n=>({label:n[0],page:n[0]})),...state.chats.map(c=>({label:c.text,chat:c.id})),...state.memory.map(m=>({label:m.text,page:'Memory'}))].filter(x=>x.label.toLowerCase().includes(q.toLowerCase())).slice(0,12);document.querySelector('#results').innerHTML=items.map(x=>'<button class="result" '+(x.chat?'data-chat="'+x.chat+'"':'data-page="'+x.page+'"')+'>'+esc(x.label)+'</button>').join('')||empty('Sem resultados.');}
async function submit(input){if(busy)return;busy=true;try{const thread=state.chats.find(c=>c.id===chatId)?.thread;await api('task',{input,thread});state=await api('state');chatId=state.chats[0]?.id;page='Chat';await refresh(true);}catch(e){toast(e.message);}finally{busy=false;}}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(await coreClick(d,act))return;
 if(d.page){page=d.page;chatId=null;modal='';document.querySelector('.overlay')?.remove();render();}
 else if('new'in d){page='Chat';chatId=null;render();}
 else if(d.chat){page='Chat';chatId=d.chat;modal='';document.querySelector('.overlay')?.remove();render();}
 else if(d.suggest!==undefined){const ta=document.querySelector('textarea');ta.value=suggestions[Number(d.suggest)][2];ta.focus();}
 else if(d.run)await submit(d.run);
 else if(d.theme!==undefined)await act('theme',{theme:state.theme==='dark'?'light':'dark'});
 else if(d.search!==undefined){modal='search';showModal();}
 else if(d.notify!==undefined){modal='notify';showModal();await api('notifications/read',{});}
 else if(d.close!==undefined){modal='';document.querySelector('.overlay')?.remove();}
 else if(d.stop)await act('task/stop',{id:d.stop});
 else if(d.resume)await act('task/resume',{id:d.resume});
 else if(d.delete)await act('memory/delete',{id:d.delete});
 else if(d.toggle)await act('schedule/toggle',{id:d.toggle});
 else if(d.feedback){await act('feedback',{id:d.feedback,good:d.good==='true'});toast('Avaliação registrada.');}
 else if(d.observer!==undefined)await act('observer',{enabled:!state.observer.enabled});
 else if(d.scan!==undefined){await act('observer/scan',{});toast('Verificação solicitada.');}
 else if(d.shutdown!==undefined){if(confirm('Encerrar o processo e os agendamentos?')){try{await api('shutdown',{});app.innerHTML='<div class="page"><h1>LUTIC encerrado</h1><p>Abra LUTIC.vbs para iniciar novamente.</p></div>';}catch(err){toast(err.message);}}}
});
document.addEventListener('submit',async e=>{e.preventDefault();const f=e.target;if(await coreForm(f,api,refresh,toast))return;const data=Object.fromEntries(new FormData(f));if(f.id==='compose')return submit(data.input);if(f.dataset.form)await act(f.dataset.form,data);});
document.addEventListener('input',e=>{if(e.target.id==='search')search(e.target.value);});
document.addEventListener('change',async e=>{if(e.target.id!=='attachment'||!e.target.files[0])return;const f=e.target.files[0];try{if(f.size>10000000)throw Error('Arquivo excede 10 MB.');const bytes=new Uint8Array(await f.arrayBuffer());let binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));await api('attachment',{name:f.name,base64:btoa(binary)});toast('Arquivo salvo na pasta de trabalho.');}catch(err){toast(err.message);}e.target.value='';});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){modal='';document.querySelector('.overlay')?.remove();}if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();modal='search';showModal();}if(e.target.matches('textarea')&&e.key==='Enter'&&!e.shiftKey){e.preventDefault();e.target.form.requestSubmit();}});
refresh(true).catch(e=>toast(e.message));setInterval(()=>refresh().catch(()=>{}),2500);
import {mountOrb} from './orb.js';
import {corePanel,coreClick,coreForm,taskDetail} from './core-ui.js';
