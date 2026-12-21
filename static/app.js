const $ = selector => document.querySelector(selector);
const commandInput = $('#command');
const conversation = $('#conversation');
const mascot = $('#mascot');
let history = [], historyIndex = -1, previousEventIds = new Set(), resultUntil = 0;
let lastPointerAt = 0;
let currentConversationId = null;
let isSending = false;
let isCreatingConversation = false;
let memorySimulation = null;
let language = localStorage.getItem('cater-language') || (navigator.language.toLowerCase().startsWith('pt') ? 'pt' : 'en');
const sprites = new Set(['idle', 'coding', 'thinking', 'sleeping', 'idea']);
const copy = {
  pt: {newChat:'Nova conversa',memoryGraph:'Grafo de memórias',memoryLabel:'MEMÓRIA LOCAL',conversations:'CONVERSAS',brand:'COMPANHEIRO LOCAL',shortcuts:'ATALHOS',history:'COMANDOS RECENTES',topbar:'SEU ESPAÇO DE TRABALHO, A UM COMANDO',language:'IDIOMA',ready:'PRONTO PARA AJUDAR',headline1:'O que posso fazer',headline2:'por você?',subtitle:'Arquivos, projetos e tarefas do dia a dia. É só pedir.',enter:'ENTER PARA ENVIAR',historyHint:'HISTÓRICO',suggestions:'EXPERIMENTE',statusLabel:'Estado do sistema',statusDesc:'Veja seu computador',unzipLabel:'Descompactar recente',unzipDesc:'Extraia o último arquivo',organizeLabel:'Organizar Downloads',organizeDesc:'Arrume seus arquivos',helpLabel:'Todos os comandos',helpDesc:'Veja o que posso fazer',footer1:'FEITO PARA AS PEQUENAS TAREFAS DO DIA',footer2:'SEM NUVEM. SEM ADIVINHAÇÃO.',placeholder:'Tente “estado” ou “descompactar recente”',welcome:'Olá! Sou o Cater. O que vamos fazer?',confirm:'Confirmar',cancel:'Cancelar',empty:'Seus comandos aparecerão aqui.',download:'Novo arquivo detectado',reminder:'Lembrete concluído',extract:'Extrair',openFolder:'Abrir pasta',ignore:'Ignorar',indexing:'Indexando',indexed:'itens indexados',starting:'Iniciando índice…',error:'Não consegui concluir o comando.'},
  en: {newChat:'New conversation',memoryGraph:'Memory graph',memoryLabel:'LOCAL MEMORY',conversations:'CONVERSATIONS',brand:'LOCAL COMPANION',shortcuts:'SHORTCUTS',history:'RECENT COMMANDS',topbar:'YOUR WORKSPACE, ONE COMMAND AWAY',language:'LANGUAGE',ready:'READY WHEN YOU ARE',headline1:'What can I help',headline2:'you do?',subtitle:'Files, projects, and everyday tasks. Just type it in.',enter:'PRESS ENTER TO SEND',historyHint:'HISTORY',suggestions:'A FEW THINGS TO TRY',statusLabel:'System status',statusDesc:'Check your machine',unzipLabel:'Unzip recent',unzipDesc:'Extract latest archive',organizeLabel:'Organize downloads',organizeDesc:'Tidy up your files',helpLabel:'All commands',helpDesc:'See what Cater can do',footer1:'MADE FOR THE LITTLE THINGS THAT ADD UP',footer2:'NO CLOUD. NO GUESSWORK.',placeholder:'Try “unzip recent” or “status”',welcome:'Hi! I’m Cater. What shall we do?',confirm:'Confirm',cancel:'Cancel',empty:'Your commands will appear here.',download:'A new file arrived',reminder:'Reminder finished',extract:'Extract',openFolder:'Open folder',ignore:'Ignore',indexing:'Indexing',indexed:'items indexed',starting:'Index starting…',error:'I could not complete that command.'}
};
const t = key => copy[language][key];

function setLanguage(value) {
  language = value === 'en' ? 'en' : 'pt';
  localStorage.setItem('cater-language', language);
  document.documentElement.lang = language === 'pt' ? 'pt-BR' : 'en';
  $('#language').value = language;
  document.querySelectorAll('[data-i18n]').forEach(node => node.textContent = t(node.dataset.i18n));
  commandInput.placeholder = t('placeholder');
  $('#memory-query').placeholder = language === 'pt' ? 'Buscar nas memórias' : 'Search memories';
  $('#theme').title = language === 'pt' ? 'Alternar tema' : 'Toggle theme';
  $('#theme').setAttribute('aria-label', $('#theme').title);
  const welcome = $('#welcome-message'); if (welcome) welcome.textContent = t('welcome');
  document.querySelectorAll('.result-title[data-original]').forEach(node => node.textContent = localizeMessage(node.dataset.original));
  refresh();
}

function localizeMessage(message) {
  if (language === 'en') return message;
  const exact = {'Available commands':'Comandos disponíveis','Note saved.':'Nota salva.','Unknown command. Type help to see commands.':'Comando desconhecido. Digite ajuda para ver os comandos.','Enter a command.':'Digite um comando.','No supported archive in Downloads.':'Não há arquivo compactado compatível em Downloads.','QR code':'Código QR','Clipboard history':'Histórico da área de transferência','Aliases':'Atalhos','Notas salvas':'Notas salvas','No search results found.':'Nenhum resultado encontrado.'};
  if (exact[message]) return exact[message];
  if (/^CPU .* RAM .* Disk /.test(message)) return message.replace('Disk','Disco');
  if (message.startsWith('Several matches found.')) return 'Encontrei várias opções. Escolha um caminho completo:';
  if (message.startsWith('Extracted to ')) return message.replace('Extracted to ','Extraído em ');
  if (message.startsWith('Opened ')) return message.replace('Opened ','Aberto: ');
  if (message.startsWith('Created ')) return message.replace('Created ','Criado: ');
  if (message.startsWith('No match for ')) return message.replace('No match for ','Nenhum resultado para ');
  if (/^Move \d+ loose files into type folders\?$/.test(message)) return message.replace(/^Move (\d+) loose files into type folders\?$/, 'Mover $1 arquivos para pastas por tipo?');
  if (message.startsWith('Replace existing folder ')) return message.replace('Replace existing folder ','Substituir a pasta existente ');
  if (message.startsWith('Delete contents of ')) return message.replace('Delete contents of ','Excluir o conteúdo de ');
  if (message.startsWith('Rename ')) return message.replace('Rename ','Renomear ').replace(' files in ',' arquivos em ');
  if (message.startsWith('Terminate ')) return message.replace('Terminate ','Encerrar ');
  if (message.startsWith('Run git pull ')) return message.replace('Run git pull ','Executar git pull ');
  if (message.startsWith('Organized ')) return message.replace('Organized ','Organizados: ').replace(' files.',' arquivos.');
  if (message.startsWith('Renamed ')) return message.replace('Renamed ','Renomeados: ').replace(' files.',' arquivos.');
  if (message.startsWith('Watching ')) return message.replace('Watching ','Monitorando ');
  if (/^\d+ listening ports$/.test(message)) return message.replace(' listening ports',' portas em escuta');
  if (/^Copied a \d+-character password to clipboard\.$/.test(message)) return message.replace('Copied a ','Senha de ').replace('-character password to clipboard.',' caracteres copiada.');
  if (message.startsWith('Known docs: ')) return message.replace('Known docs: ','Documentações disponíveis: ');
  if (message.startsWith('Create local commit: ')) return message.replace('Create local commit: ', 'Criar commit local: ');
  if (message.startsWith('Git repository already exists in ')) return message.replace('Git repository already exists in ', 'Repositório Git já existe em ');
  if (message.startsWith('Largest files in ')) return message.replace('Largest files in ','Maiores arquivos em ');
  return message;
}

function setMascot(state) {
  const name = sprites.has(state) ? state : 'idle';
  mascot.src = `/static/sprites/${name}.svg?v=eyes2`;
  mascot.alt = `Cater is ${name}`;
  $('.cat-stage').dataset.state = name;
  $('.eye-overlay').style.display = name === 'sleeping' ? 'none' : '';
}
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function openConversation() {
  $('.main').classList.remove('chat-resetting');
  $('.main').classList.add('chat-open');
}
function setCommand(command) { openConversation(); commandInput.value = command; commandInput.focus(); }
function appendMessage(role, content) {
  const row = element('div', '', `chat-row ${role}`);
  const avatar = element('div', role === 'assistant' ? '' : '↗', 'chat-avatar');
  if (role === 'assistant') { const face = element('img'); face.src = matchMedia('(prefers-reduced-motion: reduce)').matches ? '/static/sprites/cater-logo.png?v=3' : '/static/sprites/cater-higgsfield.webp?v=1'; face.alt = 'Cater'; avatar.append(face); }
  const bubble = element('div', '', 'chat-bubble');
  if (typeof content === 'string') bubble.textContent = content;
  else bubble.append(content);
  row.append(avatar, bubble); conversation.append(row);
  conversation.scrollTop = conversation.scrollHeight;
  return bubble;
}
function showResult(data, restore = false) {
  const resultBox = element('div', '', `result ${data.ok ? '' : 'error'}`);
  const head = element('div', '', 'result-head');
  const title = element('div', localizeMessage(data.message || ''), 'result-title');
  title.dataset.original = data.message || '';
  head.append(title);
  resultBox.append(head);
  if (data.cached) resultBox.append(element('small', language === 'pt' ? 'Da memória local · resposta recente' : 'From local memory · recent answer', 'memory-cached'));
  if (data.sources?.length) {
    const pills = element('div', '', 'source-pills');
    data.sources.forEach(source => {
      try {
        const url = new URL(source.url);
        if (!['https:', 'http:'].includes(url.protocol)) return;
        const link = element('a', source.label, 'source-pill');
        link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer';
        link.title = source.title || source.label;
        pills.append(link);
      } catch (_) { /* Ignore invalid source URL. */ }
    });
    resultBox.append(pills);
  }
  if (data.graph) renderGraph(resultBox, data);
  if (data.image) { const img = element('img'); img.src = data.image; img.alt = 'QR code'; resultBox.append(img); }
  if (data.output) resultBox.append(element('pre', data.output));
  if (data.items || data.options) {
    const list = element('ul', '', 'result-items');
    const values = data.options || (Array.isArray(data.items) ? data.items : Object.entries(data.items).map(([key,value]) => `${key}: ${value}`));
    values.forEach(value => {
      const item = element('li');
      const label = typeof value === 'object' ? (value.port ? `${value.port} · ${value.process} (PID ${value.pid})` : value.text ? `${value.text} · ${value.at}` : value.path ? `${value.path}${value.bytes ? ` · ${(value.bytes / 1048576).toFixed(1)} MB` : ''}` : value.title && value.url ? `${value.title || value.url} · ${value.url}` : JSON.stringify(value)) : String(value);
      if (data.options) {
        const button = element('button', label);
        button.addEventListener('click', () => {
          const current = commandInput.value.trim();
          const prefix = /^(git\s+(?:init|status|pull|commit)|batch rename|convert|unzip|zip|backup|open|largest|watch)\b/i.exec(current);
          if (prefix) setCommand(`${prefix[0]} ${label}`);
          else setCommand(label);
        });
        item.append(button);
      } else item.textContent = label;
      list.append(item);
    });
    resultBox.append(list);
  }
  if (data.confirm && !restore) {
    const actions = element('div', '', 'result-actions');
    const yes = element('button', t('confirm'), 'action');
    const cancel = element('button', t('cancel'), 'action');
    cancel.style.background = 'var(--panel2)'; cancel.style.color = 'var(--text)';
    yes.addEventListener('click', async () => {
      yes.disabled = true;
      appendMessage('user', t('confirm'));
      try { showResult(await api('/api/confirm', {token: data.confirm, conversation_id: currentConversationId})); await refreshConversationList(); await refresh(); }
      catch (error) { showResult({ok:false, message:error.message}); }
    });
    cancel.addEventListener('click', () => { actions.remove(); setMascot('idle'); });
    actions.append(yes, cancel); resultBox.append(actions);
  }
  appendMessage('assistant', resultBox);
  if (!restore) { setMascot(data.state || 'idle'); resultUntil = Date.now() + 5500; }
}
async function api(path, payload) {
  const response = await fetch(path, payload ? {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)} : {});
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}
async function refreshConversationList() {
  try {
    const data = await api('/api/conversations');
    const box = $('#conversation-list'); box.replaceChildren();
    if (!data.conversations.length) { box.append(element('div', t('empty'), 'empty')); return; }
    data.conversations.forEach(item => {
      const button = element('button', item.title, 'conversation-link');
      button.title = item.title;
      if (item.id === currentConversationId) button.classList.add('active');
      button.addEventListener('click', () => loadConversation(item.id));
      box.append(button);
    });
  } catch (error) { console.error(error); }
}
function showWelcome() {
  conversation.replaceChildren();
  appendMessage('assistant', element('span', t('welcome')));
  conversation.querySelector('.chat-row:last-child span').id = 'welcome-message';
}
async function newConversation() {
  if (isCreatingConversation) return;
  isCreatingConversation = true;
  const button = $('#new-conversation');
  button.disabled = true;
  button.classList.add('creating');
  try {
    const item = await api('/api/conversations', {});
    currentConversationId = item.id;
    localStorage.setItem('cater-current-conversation', item.id);
    commandInput.blur();
    commandInput.value = '';
    const main = $('.main');
    main.classList.remove('chat-open');
    main.classList.add('chat-resetting');
    showWelcome();
    $('#sidebar').classList.remove('open');
    await refreshConversationList();
    await new Promise(resolve => setTimeout(resolve, 720));
    main.classList.remove('chat-resetting');
  } finally {
    $('.main').classList.remove('chat-resetting');
    isCreatingConversation = false;
    button.disabled = false;
    button.classList.remove('creating');
  }
}
async function loadConversation(id) {
  const data = await api(`/api/conversations/${encodeURIComponent(id)}`);
  currentConversationId = id;
  localStorage.setItem('cater-current-conversation', id);
  conversation.replaceChildren();
  conversation.classList.add('restoring');
  for (const message of data.messages) {
    if (message.role === 'user') appendMessage('user', message.content);
    else showResult(message.content, true);
  }
  conversation.classList.remove('restoring');
  if (!data.messages.length) showWelcome();
  openConversation();
  await refreshConversationList();
  $('#sidebar').classList.remove('open');
}
async function ensureConversation() {
  if (currentConversationId) return currentConversationId;
  const item = await api('/api/conversations', {});
  currentConversationId = item.id;
  localStorage.setItem('cater-current-conversation', item.id);
  return item.id;
}
async function execute(command) {
  command = command.trim(); if (!command || isSending) return;
  isSending = true;
  openConversation();
  const form = $('#command-form'); form.classList.add('sending');
  let loading;
  try {
    const threadId = await ensureConversation();
    appendMessage('user', command);
    commandInput.value = '';
    setMascot('thinking');
    loading = appendMessage('assistant', element('span', '', 'typing-dots'));
    const response = await api('/api/command', {command, conversation_id: threadId, language});
    loading.closest('.chat-row').remove();
    showResult(response);
    await refreshConversationList();
    await refresh();
  } catch (error) {
    if (loading) loading.closest('.chat-row').remove();
    showResult({ok:false, message:error.message || t('error')});
  } finally {
    isSending = false;
    form.classList.remove('sending');
    commandInput.focus();
  }
}
function renderHistory(items) {
  history = items.map(item => item.command);
  const box = $('#history'); box.replaceChildren();
  if (!items.length) { box.append(element('div', t('empty'), 'empty')); return; }
  items.slice(0,20).forEach(item => { const button = element('button', item.command); button.title = item.command; button.addEventListener('click', () => setCommand(item.command)); box.append(button); });
}
function renderShortcuts(items) {
  const icons = ['◴','▣','▤','⊞','⌘']; const box = $('#shortcuts'); box.replaceChildren();
  items.forEach((item,index) => { const button = element('button'); button.append(element('span',icons[index] || '›','side-icon'),element('span',item)); button.addEventListener('click',() => setCommand(item)); box.append(button); });
}
function renderEvents(events) {
  const box = $('#events'); box.replaceChildren();
  events.slice(0,3).forEach(event => {
    const card = element('div','','event');
    card.append(element('strong', event.kind === 'download' ? t('download') : t('reminder')), element('p',event.message));
    const actions = element('div','','event-actions');
    if (event.kind === 'download' && event.path) {
      if (/\.(zip|tar|tgz|gz)$/i.test(event.path)) {
        const extract = element('button',t('extract')); extract.addEventListener('click', () => { setCommand(`unzip "${event.path}"`); execute(`unzip ${event.path}`); }); actions.append(extract);
      }
      const open = element('button',t('openFolder')); open.addEventListener('click', () => execute(`open ${event.path.replace(/[\\/][^\\/]+$/, '')}`)); actions.append(open);
    }
    const ignore = element('button',t('ignore')); ignore.addEventListener('click', async () => { await api(`/api/events/${event.id}/ignore`,{}); await refresh(); }); actions.append(ignore);
    card.append(actions); box.append(card);
  });
  const ids = new Set(events.map(e => e.id));
  if (events.some(e => !previousEventIds.has(e.id))) setMascot('idea');
  previousEventIds = ids;
}
async function refresh() {
  try {
    const data = await api('/api/state');
    renderHistory(data.history); renderShortcuts(data.shortcuts); renderEvents(data.events);
    const info = data.index;
    $('#background-status').textContent = info?.scanning ? `${t('indexing')} ${info.files.toLocaleString()} ${language === 'pt' ? 'itens' : 'items'}` : info?.ready ? `${info.files.toLocaleString()} ${t('indexed')}` : t('starting');
    if (Date.now() > resultUntil) setMascot(data.mascot === 'sleeping' && Date.now() - lastPointerAt < 15000 ? 'idle' : data.mascot || 'idle');
  }
  catch (error) { console.error(error); }
}
commandInput.addEventListener('focus', openConversation);
$('#command-form').addEventListener('submit', event => { event.preventDefault(); historyIndex = -1; execute(commandInput.value); });
document.querySelectorAll('[data-command]').forEach(button => button.addEventListener('click', () => { setCommand(button.dataset.command); execute(button.dataset.command); }));
commandInput.addEventListener('keydown', event => {
  if (event.key === 'ArrowUp' && history.length) { event.preventDefault(); historyIndex = Math.min(historyIndex + 1, history.length - 1); commandInput.value = history[historyIndex]; }
  if (event.key === 'ArrowDown' && historyIndex >= 0) { event.preventDefault(); historyIndex--; commandInput.value = historyIndex < 0 ? '' : history[historyIndex]; }
});
document.addEventListener('keydown', event => { if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); commandInput.focus(); commandInput.select(); } });
$('#new-conversation').addEventListener('click', () => newConversation().catch(error => showResult({ok:false,message:error.message})));
$('#menu').addEventListener('click', () => $('#sidebar').classList.toggle('open'));
$('#theme').addEventListener('click', () => { const dark = document.documentElement.dataset.theme !== 'dark'; document.documentElement.dataset.theme = dark ? 'dark' : 'light'; localStorage.setItem('cater-theme',dark ? 'dark' : 'light'); });
$('#language').addEventListener('change', event => setLanguage(event.target.value));
document.documentElement.dataset.theme = localStorage.getItem('cater-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
showWelcome();
setLanguage(language);
(async () => { const saved = localStorage.getItem('cater-current-conversation'); if (saved) { try { await loadConversation(saved); } catch (_) { localStorage.removeItem('cater-current-conversation'); await refreshConversationList(); } } else await refreshConversationList(); })();
setInterval(refresh, 5000);
let eyeFrame = 0;
document.addEventListener('pointermove', event => {
  lastPointerAt = Date.now();
  if (mascot.src.includes('sleeping.svg')) setMascot('idle');
  if (eyeFrame) cancelAnimationFrame(eyeFrame);
  eyeFrame = requestAnimationFrame(() => {
    const bounds = $('.cat-stage').getBoundingClientRect();
    const x = (event.clientX - (bounds.left + bounds.width / 2)) / Math.max(bounds.width, 1);
    const y = (event.clientY - (bounds.top + bounds.height / 2)) / Math.max(bounds.height, 1);
    const dx = Math.max(-0.7, Math.min(0.7, x * 1.5));
    const dy = Math.max(-0.5, Math.min(0.5, y));
    $('#cat-eyes').setAttribute('transform', `translate(${dx.toFixed(2)} ${dy.toFixed(2)})`);
    eyeFrame = 0;
  });
});


function renderGraph(container, data) {
  const wrap = element('div', '', 'graph-card');
  const heading = element('div', '', 'graph-toolbar');
  heading.append(element('strong', 'Mapa interativo'));
  if (data.download_url) {
    const link = element('a', language === 'pt' ? 'Baixar vault .zip ↗' : 'Download vault .zip ↗');
    link.href = data.download_url; link.target = '_blank'; link.rel = 'noopener';
    heading.append(link);
  }
  wrap.append(heading);
  const detail = element('div', 'Clique em um nó para ler os detalhes.', 'graph-detail');
  wrap.append(detail);
  container.append(wrap);
  if (!window.d3) { wrap.append(element('pre', data.markdown || '')); return; }
  const width = 620, height = 340;
  const nodes = data.graph.nodes.map(node => ({...node}));
  const links = data.graph.edges.map(edge => ({...edge}));
  const svg = d3.select(wrap).append('svg').attr('viewBox', `0 0 ${width} ${height}`).attr('role','img').attr('aria-label','Grafo interativo');
  const layer = svg.append('g');
  svg.call(d3.zoom().scaleExtent([0.5, 3]).on('zoom', event => layer.attr('transform', event.transform)));
  const lines = layer.append('g').selectAll('line').data(links).join('line').attr('stroke','var(--line)').attr('stroke-width',1.5);
  const groups = layer.append('g').selectAll('g').data(nodes).join('g').attr('class', d => `graph-node ${d.type}`);
  groups.append('circle').attr('r', d => d.type === 'root' ? 24 : d.type === 'section' ? 18 : 12).attr('fill', d => d.type === 'root' ? 'var(--accent)' : d.type === 'source' ? 'var(--muted)' : 'var(--panel)') .attr('stroke','var(--accent)').attr('stroke-width',1.5);
  groups.append('text').text(d => d.label.length > 22 ? d.label.slice(0, 20) + '…' : d.label).attr('y', d => d.type === 'root' ? 39 : 31).attr('text-anchor','middle').attr('fill','var(--text)').attr('font-size',11);
  groups.on('click', (_, d) => {
    detail.replaceChildren(element('strong', d.label), element('p', d.detail || (d.type === 'source' ? d.url : 'Parte do grafo.')));
    if (d.url && /^https?:\/\//.test(d.url)) { const a = element('a','Abrir fonte ↗'); a.href=d.url; a.target='_blank'; a.rel='noopener noreferrer'; detail.append(a); }
  });
  const simulation = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(links).id(d => d.id).distance(d => d.type === 'source' ? 105 : 95))
    .force('charge', d3.forceManyBody().strength(-260))
    .force('center', d3.forceCenter(width/2,height/2))
    .force('collision', d3.forceCollide(44))
    .on('tick', () => {
      lines.attr('x1', d => d.source.x).attr('y1', d => d.source.y).attr('x2', d => d.target.x).attr('y2', d => d.target.y);
      groups.attr('transform', d => `translate(${Math.max(38,Math.min(width-38,d.x))},${Math.max(30,Math.min(height-45,d.y))})`);
    });
  groups.call(d3.drag().on('start',(event,d)=>{if(!event.active)simulation.alphaTarget(.3).restart();d.fx=d.x;d.fy=d.y;}).on('drag',(event,d)=>{d.fx=event.x;d.fy=event.y;}).on('end',(event,d)=>{if(!event.active)simulation.alphaTarget(0);d.fx=null;d.fy=null;}));
}

function memoryDetail(node) {
  const box = $('#memory-detail'); box.replaceChildren();
  box.append(element('small', node.type === 'note' ? (language === 'pt' ? 'NOTA' : 'NOTE') : node.type === 'web' ? 'WEB' : (language === 'pt' ? 'TEMA' : 'TOPIC')));
  box.append(element('h3', node.label));
  box.append(element('p', node.detail || ''));
  if (node.sources?.length) {
    const links = element('div', '', 'source-pills');
    node.sources.forEach(source => {
      try {
        const url = new URL(source.url);
        if (!['https:', 'http:'].includes(url.protocol)) return;
        const link = element('a', source.label || url.hostname, 'source-pill');
        link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer';
        links.append(link);
      } catch (_) { /* Ignore invalid URLs stored in old data. */ }
    });
    box.append(links);
  }
}

function drawMemoryGraph(data) {
  const root = $('#memory-graph'); root.replaceChildren();
  if (memorySimulation) memorySimulation.stop();
  if (!data.nodes.length) {
    root.append(element('p', language === 'pt' ? 'Ainda não há memórias. Salve uma nota ou use /web.' : 'No memories yet. Save a note or use /web.', 'memory-empty'));
    $('#memory-detail').replaceChildren();
    return;
  }
  const nodes = data.nodes.map(node => ({...node}));
  const edges = data.edges.map(edge => ({...edge}));
  const width = 760, height = 500;
  const svg = d3.select(root).append('svg').attr('viewBox', `0 0 ${width} ${height}`).attr('role', 'img').attr('aria-label', language === 'pt' ? 'Grafo de memórias' : 'Memory graph');
  const layer = svg.append('g');
  svg.call(d3.zoom().scaleExtent([.35, 3]).on('zoom', event => layer.attr('transform', event.transform)));
  const lines = layer.append('g').selectAll('line').data(edges).join('line').attr('stroke','var(--line)').attr('stroke-width',1.5);
  const groups = layer.append('g').selectAll('g').data(nodes).join('g').attr('class', d => `memory-node ${d.type}`);
  groups.append('circle').attr('r', d => d.type === 'topic' ? 8 : 13).attr('fill', d => d.type === 'web' ? 'var(--accent)' : d.type === 'note' ? 'var(--panel)' : 'var(--muted)').attr('stroke','var(--accent)').attr('stroke-width', d => d.type === 'note' ? 2 : 0);
  groups.append('text').text(d => d.label.length > 24 ? `${d.label.slice(0,22)}…` : d.label).attr('y', d => d.type === 'topic' ? 24 : 30).attr('text-anchor','middle').attr('fill','var(--text)').attr('font-size',11);
  groups.on('click', (_, node) => memoryDetail(node));
  memorySimulation = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(edges).id(node => node.id).distance(90))
    .force('charge', d3.forceManyBody().strength(-160))
    .force('center', d3.forceCenter(width/2,height/2))
    .force('collision', d3.forceCollide(38))
    .on('tick', () => {
      lines.attr('x1', d => d.source.x).attr('y1', d => d.source.y).attr('x2', d => d.target.x).attr('y2', d => d.target.y);
      groups.attr('transform', d => `translate(${Math.max(36,Math.min(width-36,d.x))},${Math.max(30,Math.min(height-42,d.y))})`);
    });
  groups.call(d3.drag().on('start',(event,d)=>{if(!event.active)memorySimulation.alphaTarget(.3).restart();d.fx=d.x;d.fy=d.y;}).on('drag',(event,d)=>{d.fx=event.x;d.fy=event.y;}).on('end',(event,d)=>{if(!event.active)memorySimulation.alphaTarget(0);d.fx=null;d.fy=null;}));
  memoryDetail(nodes.find(node => node.type !== 'topic') || nodes[0]);
}

async function openMemoryGraph() {
  $('#memory-panel').classList.remove('hidden');
  $('#sidebar').classList.remove('open');
  $('#memory-summary').textContent = language === 'pt' ? 'Carregando memórias…' : 'Loading memories…';
  try {
    const data = await api('/api/memory/graph');
    $('#memory-summary').textContent = language === 'pt' ? `${data.count} memórias · notas e respostas com fontes, ligadas por temas` : `${data.count} memories · notes and sourced answers connected by topics`;
    drawMemoryGraph(data);
  } catch (error) { $('#memory-summary').textContent = error.message; }
}

$('#memory-open').addEventListener('click', openMemoryGraph);
$('#memory-close').addEventListener('click', () => { $('#memory-panel').classList.add('hidden'); if (memorySimulation) memorySimulation.stop(); });
$('#memory-panel').addEventListener('click', event => { if (event.target.id === 'memory-panel') $('#memory-close').click(); });
document.addEventListener('keydown', event => { if (event.key === 'Escape' && !$('#memory-panel').classList.contains('hidden')) $('#memory-close').click(); });
let memorySearchTimer;
$('#memory-query').addEventListener('input', event => {
  clearTimeout(memorySearchTimer);
  const query = event.target.value.trim();
  if (!query) return;
  memorySearchTimer = setTimeout(async () => {
    try {
      const data = await api(`/api/memory/search?q=${encodeURIComponent(query)}`);
      const box = $('#memory-detail'); box.replaceChildren(element('small', language === 'pt' ? 'RESULTADOS' : 'RESULTS'));
      if (!data.results.length) box.append(element('p', language === 'pt' ? 'Nenhuma memória encontrada.' : 'No memories found.'));
      data.results.forEach(item => {
        const button = element('button', item.title, 'memory-result');
        button.addEventListener('click', () => memoryDetail({...item, label:item.title, detail:item.content}));
        box.append(button);
      });
    } catch (error) { $('#memory-detail').replaceChildren(element('p', error.message)); }
  }, 180);
});
