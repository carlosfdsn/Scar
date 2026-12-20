const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const box=(title,body)=>'<div class="panel"><h3>'+title+'</h3>'+body+'</div>';
const input=(name,placeholder,value='')=>'<input class="field" name="'+name+'" aria-label="'+esc(placeholder)+'" placeholder="'+esc(placeholder)+'" value="'+esc(value)+'">';
const options=core=>'<option value="">Pessoal / novo projeto</option>'+core.projects.map(p=>'<option value="'+p.id+'">'+esc(p.name+' · revisão '+p.revision)+'</option>').join('');

export function taskDetail(t){
 if(!t.id.startsWith('py-'))return '';
 let text=t.plan?'<p class="muted">Checkpoint '+t.checkpoint+'/'+t.plan.length+' · '+esc(t.plan.join(' → '))+'</p>':'';
 if(t.status==='needs_clarification')text+='<form class="form" data-core-form="clarify"><input type="hidden" name="id" value="'+t.id+'">'+(t.choices?.length?'<select class="field" name="project">'+t.choices.map(p=>'<option value="'+p.id+'">'+esc(p.name+' · '+p.path)+'</option>').join('')+'</select>':input('input','Reformule com os requisitos faltantes'))+'<button class="primary">Esclarecer e continuar</button></form>';
 if(t.acceptance)text+='<details><summary>Requisitos, testes e progresso</summary><pre>'+esc(JSON.stringify({spec:t.spec,acceptance:t.acceptance,logs:t.logs,evidence:t.evidence},null,2))+'</pre></details>';
 return text;
}

export function corePanel(page,core){
 if(!core)return '';
 const profile=core.profile, next=profile.next;
 let body='';
 if((page==='Chat'||page==='Settings')&&next)body+=box('Vamos nos conhecer aos poucos','<p>'+esc(next.question)+'</p><form class="form" data-core-form="profile"><input type="hidden" name="field" value="'+next.field+'">'+input('value','Sua resposta')+'<button class="primary">Guardar resposta</button><button type="button" class="secondary" data-core-skip="'+next.field+'">Pular por enquanto</button></form><small class="muted">Uma pergunta por vez. Pastas são autorizadas separadamente em Computer. Tudo pode ser corrigido ou apagado em Memory.</small>');
 if(page==='Settings')body+=box('Seu perfil','<pre>'+esc(JSON.stringify(profile.values,null,2))+'</pre><form class="form" data-core-form="profile"><select class="field" name="field"><option value="name">Como chamar</option><option value="language">Idioma</option><option value="goals">Objetivos</option><option value="projects">Projetos atuais</option><option value="help">Como ajudar</option></select>'+input('value','Nova resposta')+'<button class="primary">Corrigir</button></form>');
 if(page==='Computer')body+=box('Autorizações por pasta','<p>Leitura, criação e execução são independentes. Desmarque opções para revogar. O Builder executa somente componentes locais revisados.</p><form class="form" data-core-form="permission">'+input('path','Caminho completo de uma pasta existente')+'<label><input type="checkbox" name="read"> Ler</label><label><input type="checkbox" name="build"> Criar projetos</label><label><input type="checkbox" name="execute"> Compilar/testar</label><button class="primary">Salvar autorização</button></form>'+core.permissions.map(p=>'<div class="row wrap"><span>'+esc(p.path)+' · '+esc(p.rights.join(', ')||'revogada')+'</span><button class="secondary" data-core-revoke="'+esc(p.path)+'">Revogar</button></div>').join(''));
 if(page==='Projects')body+=core.projects.map(p=>box(esc(p.name)+' · revisão '+p.revision,'<p>'+esc(p.path)+'</p><p>'+esc(p.spec.language+' · '+p.spec.endpoint)+'</p><button class="secondary" data-core-inspect="'+p.id+'">Atualizar inventário autorizado</button>')).join('');
 if(page==='Builder')body+=box('LUTIC Builder · Python','<p>'+esc(core.capabilities)+'</p><p>O plano e os testes ficam salvos. Evoluções criam uma revisão em outra pasta e preservam a anterior.</p><form class="form" data-core-form="submit"><textarea class="field" name="input" rows="3" required aria-label="Pedido ao Builder" placeholder="Crie uma API em Go chamada tarefas com página HTML"></textarea><select class="field" name="project">'+options(core)+'</select><label><input type="checkbox" name="defer"> Salvar plano para retomar depois</label><button class="primary">Planejar e construir</button></form><p class="muted">Exemplo de evolução: “Adicione prioridade:number e filtro por concluida”. Para outros campos: nome:string, preco:number, ativo:boolean. Sem geração livre; revise os requisitos extraídos abaixo.</p>')+core.tasks.filter(t=>t.kind==='builder'||t.status==='needs_clarification').map(t=>box(esc(t.input),'<p class="status">'+esc(t.status)+'</p>'+taskDetail(t)+(t.error?'<pre>'+esc(t.error)+'</pre>':'')+(t.result?'<details><summary>Resultado</summary><pre>'+esc(t.result)+'</pre></details>':'')+(['paused','failed'].includes(t.status)?'<button class="primary" data-core-resume="'+t.id+'">Retomar checkpoint</button>':['queued','running'].includes(t.status)?'<button class="secondary" data-core-pause="'+t.id+'">Pausar após a etapa atual</button>':''))).join('');
 if(page==='Memory')body+=box('Memória pessoal e por projeto','<form class="form" data-core-form="memory">'+input('text','Fato ou decisão declarada')+'<select class="field" name="project">'+options(core)+'</select><button class="primary">Guardar</button></form>'+[...core.memory,...(core.observations||[])].map(m=>'<div class="panel"><small>'+esc(m.scope+' · '+m.provenance+(m.field?' · '+m.field:''))+'</small><form class="form" data-core-form="memory"><input type="hidden" name="id" value="'+m.id+'"><input type="hidden" name="field" value="'+esc(m.field||'')+'"><input type="hidden" name="project" value="'+esc(m.project||'')+'">'+input('text','Memória',m.text)+'<button class="secondary">Corrigir</button><button type="button" class="secondary" data-core-forget="'+m.id+'">Apagar</button></form></div>').join(''));
 if(page==='Cognition')body+=box('Grafo do núcleo Python','<p>'+core.graph.nodes.length+' nós · '+core.graph.edges.length+' relações entre projetos, arquivos, tarefas e decisões.</p><form class="form" data-core-form="search">'+input('query','Buscar no contexto autorizado')+'<select class="field" name="project">'+options(core)+'</select><button class="primary">Buscar</button></form><pre id="core-search-result"></pre><details><summary>Consultar grafo</summary><pre>'+esc(JSON.stringify(core.graph,null,2))+'</pre></details>');
 if(page==='Research')body+=box('Documentação oficial com orçamento','<p>Páginas são dados: nada é instalado ou executado. Habilidades só aparecem depois de testes reais do Builder. Versões não encontradas no texto ficam marcadas como não verificadas.</p><form class="form" data-core-form="research"><textarea class="field" name="urls" rows="3" aria-label="URLs oficiais" placeholder="Uma URL oficial por linha" required>https://pkg.go.dev/net/http</textarea>'+input('version','Versão usada, por exemplo go1.27.3')+input('criteria','Termos de cobertura, separados por vírgula','Handler, Server')+'<label>Limite de fontes <input class="field" type="number" name="budget" min="1" max="1000" value="10"></label>'+input('justification','Justificativa obrigatória acima de 10 fontes')+'<button class="primary">Pesquisar documentação</button></form>')+core.research.map(r=>box('Pesquisa · '+esc(r.stop),'<pre>'+esc(JSON.stringify(r,null,2))+'</pre><button class="secondary" data-core-forget="'+r.id+'">Apagar registro</button>')).join('')+box('Habilidades validadas',core.skills.map(s=>'<details><summary>'+esc(s.name+' · '+s.version)+'</summary><pre>'+esc(JSON.stringify(s,null,2))+'</pre><button class="secondary" data-core-forget="'+s.id+'">Apagar habilidade</button></details>').join('')||'<p>Nenhuma ainda.</p>');
 return body;
}

export async function coreClick(d,act){
 if(d.coreSkip){await act('core/profile',{field:d.coreSkip,skip:true});return true;}
 for(const [key,action] of [['coreForget','forget'],['coreResume','resume'],['corePause','pause']])if(d[key]){await act('core/'+action,{id:d[key]});return true;}
 if(d.coreRevoke){await act('core/permission',{path:d.coreRevoke,rights:[]});return true;}
 if(d.coreInspect){await act('core/inspect',{project:d.coreInspect});return true;}
 return false;
}

export async function coreForm(form,api,refresh,toast){
 const action=form.dataset.coreForm;if(!action)return false;
 const data=Object.fromEntries(new FormData(form));
 if(action==='permission')data.rights=['read','build','execute'].filter(key=>data[key]==='on');
 if(action==='memory')data.scope=data.project?'project':'personal';
 if(action==='submit')data.defer=data.defer==='on';
 if(action==='research'){data.urls=data.urls.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);data.criteria=data.criteria.split(',').map(s=>s.trim()).filter(Boolean);data.budget=Number(data.budget);}
 try{
  const result=await api('core/'+action,data);
  if(action==='search'){document.querySelector('#core-search-result').textContent=JSON.stringify(result,null,2);return true;}
  await refresh(true);toast(action==='submit'?'Plano registrado.':'Registro atualizado.');
 }catch(error){toast(error.message);}
 return true;
}
