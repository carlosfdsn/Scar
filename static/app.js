const $ = selector => document.querySelector(selector);
const commandInput = $('#command');
const conversation = $('#conversation');
const mascot = $('#mascot');
let history = [], historyIndex = -1;
let currentConversationId = null;
let isSending = false;
let fnMode = localStorage.getItem('scar-fn-mode') || 'auto';
let isCreatingConversation = false;
let language = localStorage.getItem('scar-language') || (navigator.language.toLowerCase().startsWith('pt') ? 'pt' : 'en');
const workingFrames = [1, 2, 3, 4].map(number => `/static/sprites/scar-working-${String(number).padStart(2, '0')}.png?v=1`);
workingFrames.forEach(src => { const image = new Image(); image.src = src; });
let mascotTimer = null;
let mascotAnimating = false;
let desktopAvailable = null;
let desktopError = false;
let desktopMessage = '';
let quickbarAvailable = false;
const copy = {
  pt: {newChat:'Nova conversa',allSkills:'Skills',skillsEyebrow:'RECURSOS',conversations:'CONVERSAS',shortcuts:'ATALHOS',history:'COMANDOS RECENTES',language:'IDIOMA',ready:'PRONTO PARA AJUDAR',headline1:'O que posso fazer',headline2:'por você?',subtitle:'Arquivos, projetos e tarefas do dia a dia. É só pedir.',enter:'ENTER PARA ENVIAR',historyHint:'HISTÓRICO',suggestions:'EXPERIMENTE',statusLabel:'Estado do sistema',statusDesc:'Veja seu computador',unzipLabel:'Descompactar recente',unzipDesc:'Extraia o último arquivo',organizeLabel:'Organizar Downloads',organizeDesc:'Arrume seus arquivos',helpLabel:'Todos os comandos',helpDesc:'Veja o que posso fazer',placeholder:'Tente “estado” ou “descompactar recente”',welcome:'Olá! Sou o Scar. O que vamos fazer?',confirm:'Confirmar',cancel:'Cancelar',empty:'Seus comandos aparecerão aqui.',download:'Novo arquivo detectado',reminder:'Lembrete concluído',extract:'Extrair',openFolder:'Abrir pasta',ignore:'Ignorar',indexing:'Indexando',indexed:'itens indexados',starting:'Iniciando índice…',error:'Não consegui concluir o comando.',tasks:'Tarefas',tasksEyebrow:'ORGANIZAÇÃO',taskText:'Tarefa',reminderTimes:'Horários de lembrete',addTime:'+ Adicionar horário',saveTask:'Salvar tarefa',enableNotifications:'Ativar notificações do navegador'},
  en: {newChat:'New conversation',allSkills:'Skills',skillsEyebrow:'CAPABILITIES',conversations:'CONVERSATIONS',shortcuts:'SHORTCUTS',history:'RECENT COMMANDS',language:'LANGUAGE',ready:'READY WHEN YOU ARE',headline1:'What can I help',headline2:'you do?',subtitle:'Files, projects, and everyday tasks. Just type it in.',enter:'PRESS ENTER TO SEND',historyHint:'HISTORY',suggestions:'A FEW THINGS TO TRY',statusLabel:'System status',statusDesc:'Check your machine',unzipLabel:'Unzip recent',unzipDesc:'Extract latest archive',organizeLabel:'Organize downloads',organizeDesc:'Tidy up your files',helpLabel:'All commands',helpDesc:'See what Scar can do',placeholder:'Try “unzip recent” or “status”',welcome:'Hi! I’m Scar. What shall we do?',confirm:'Confirm',cancel:'Cancel',empty:'Your commands will appear here.',download:'A new file arrived',reminder:'Reminder finished',extract:'Extract',openFolder:'Open folder',ignore:'Ignore',indexing:'Indexing',indexed:'items indexed',starting:'Index starting…',error:'I could not complete that command.',tasks:'Tasks',tasksEyebrow:'ORGANIZATION',taskText:'Task',reminderTimes:'Reminder times',addTime:'+ Add time',saveTask:'Save task',enableNotifications:'Enable browser notifications'}
};
const settingsCopy = {
  pt: {settings:'Configurações',preferences:'PREFERÊNCIAS',languageSetting:'Idioma',themeSetting:'Tema',systemTheme:'Sistema',lightTheme:'Claro',darkTheme:'Escuro',progressSetting:'Mostrar etapas do comando',glowSetting:'Brilho ao mover o mouse',motionSetting:'Animações da interface',pauseAlerts:'Pausar avisos',startWithWindows:'Iniciar com o Windows',desktopUnavailable:'Disponível apenas no Windows',desktopError:'Não consegui alterar essa configuração.',quickbarHotkey:'Atalho da barra rápida',saveHotkey:'Salvar',quickbarUnavailable:'Abra o Scar pela bandeja para configurar o atalho.',deleteChat:'Excluir conversa',deleteConfirm:'Excluir esta conversa e todas as mensagens?',deleteError:'Não foi possível excluir a conversa.'},
  en: {settings:'Settings',preferences:'PREFERENCES',languageSetting:'Language',themeSetting:'Theme',systemTheme:'System',lightTheme:'Light',darkTheme:'Dark',progressSetting:'Show command progress',glowSetting:'Cursor glow',motionSetting:'Interface animations',pauseAlerts:'Pause alerts',startWithWindows:'Start with Windows',desktopUnavailable:'Available only on Windows',desktopError:'Could not change this setting.',quickbarHotkey:'Quick bar shortcut',saveHotkey:'Save',quickbarUnavailable:'Start Scar from the tray launcher to configure the shortcut.',deleteChat:'Delete conversation',deleteConfirm:'Delete this conversation and all messages?',deleteError:'Could not delete the conversation.'}
};
const projectCopy = {
  pt: {projects:'Projetos',projectsEyebrow:'REPOSITÓRIOS LOCAIS',projectName:'Nome',projectPath:'Caminho',saveProject:'Salvar projeto',selectProject:'Selecionar',editProject:'Editar',deleteProject:'Remover',activeProject:'Ativo',leaveProject:'Sair',leaveProjectTitle:'Desativar projeto',validRepo:'Git válido',invalidRepo:'Git inválido',noProjects:'Nenhum projeto cadastrado.',noActiveProject:'Nenhum projeto ativo',deleteProjectConfirm:'Remover este projeto da lista?',projectLoadError:'Não foi possível carregar os projetos.'},
  en: {projects:'Projects',projectsEyebrow:'LOCAL REPOSITORIES',projectName:'Name',projectPath:'Path',saveProject:'Save project',selectProject:'Select',editProject:'Edit',deleteProject:'Remove',activeProject:'Active',leaveProject:'Leave',leaveProjectTitle:'Deactivate project',validRepo:'Valid Git',invalidRepo:'Invalid Git',noProjects:'No projects registered.',noActiveProject:'No active project',deleteProjectConfirm:'Remove this project from the list?',projectLoadError:'Could not load projects.'}
};
const menuCopy = {
  pt:{appMenu:'Menu',workspaceMenu:'Organização',knowledgeMenu:'Conhecimento',plansMenu:'Planos',localSkillsMenu:'Skills locais',automationMenu:'Automações',toolsMenu:'Recursos',timelineMenu:'Linha do tempo',themeMenu:'Alternar tema',createdBy:'Criado por',repositoryMenu:'Repositório GitHub ↗',refreshGraph:'Atualizar'},
  en:{appMenu:'Menu',workspaceMenu:'Workspace',knowledgeMenu:'Knowledge',plansMenu:'Plans',localSkillsMenu:'Local skills',automationMenu:'Automations',toolsMenu:'Tools',timelineMenu:'Timeline',themeMenu:'Toggle theme',createdBy:'Created by',repositoryMenu:'GitHub repository ↗',refreshGraph:'Refresh'}
};
Object.assign(menuCopy.pt,{centerTitle:'Central de controle',appearanceMenu:'Aparência',privacyMenu:'Privacidade',aboutMenu:'Sobre o Scar',noMenuResults:'Nenhuma função encontrada.',centerWelcome:'Gerencie seu trabalho e personalize seu assistente.',privacyInfo:'Controle a memória contextual local. A auditoria independente, tarefas e notas são preservadas.',recordContext:'Registrar contexto',clearContext:'Limpar histórico contextual',clearContextAction:'Limpar',accentMenu:'Cor de destaque',accentRed:'Vermelho',accentBlue:'Azul',accentGreen:'Verde',accentPurple:'Roxo',compactMenu:'Menu compacto'});
Object.assign(menuCopy.en,{centerTitle:'Control center',appearanceMenu:'Appearance',privacyMenu:'Privacy',aboutMenu:'About Scar',noMenuResults:'No matching features.',centerWelcome:'Manage your work and customize your assistant.',privacyInfo:'Control local contextual memory. The independent audit, tasks and notes are preserved.',recordContext:'Record context',clearContext:'Clear contextual history',clearContextAction:'Clear',accentMenu:'Accent color',accentRed:'Red',accentBlue:'Blue',accentGreen:'Green',accentPurple:'Purple',compactMenu:'Compact menu'});
Object.assign(copy.pt,{clearHistory:'Limpar histórico',clearHistoryConfirm:'Apagar todas as conversas e mensagens? Essa ação não pode ser desfeita.',clearHistoryError:'Não foi possível limpar o histórico.'});
Object.assign(copy.en,{clearHistory:'Clear history',clearHistoryConfirm:'Delete every conversation and message? This cannot be undone.',clearHistoryError:'Could not clear history.'});
const t = key => copy[language][key] ?? settingsCopy[language][key] ?? projectCopy[language][key] ?? menuCopy[language][key] ?? key;

function setLanguage(value) {
  language = value === 'en' ? 'en' : 'pt';
  localStorage.setItem('scar-language', language);
  document.documentElement.lang = language === 'pt' ? 'pt-BR' : 'en';
  $('#language').value = language;
  document.querySelectorAll('[data-i18n]').forEach(node => node.textContent = t(node.dataset.i18n));
  commandInput.placeholder = t('placeholder');
  $('#settings-open').title = t('settings');
  $('#settings-open').setAttribute('aria-label', t('settings'));
  renderDesktopStatus();
  updateThemeButton();
  const welcome = $('#welcome-message'); if (welcome) welcome.textContent = t('welcome');
  document.querySelectorAll('.result-title[data-original]').forEach(node => node.textContent = localizeMessage(node.dataset.original));
  if (!$('#skills-panel').classList.contains('hidden')) openSkills();
  if (!$('#projects-panel').classList.contains('hidden')) refreshProjects();
  refreshConversationList();
  refresh();
}

function updateThemeButton() {
  const dark = document.documentElement.dataset.theme === 'dark';
  const label = language === 'pt' ? (dark ? 'Tema claro' : 'Tema escuro') : (dark ? 'Light theme' : 'Dark theme');
  const button = $('#theme');
  button.title = label;
  button.setAttribute('aria-label', label);
  $('#menu-theme-label').textContent = label;
  button.querySelector('use').setAttribute('href', dark ? '#i-sun' : '#i-moon');
}

function applyTheme(preference) {
  const theme = preference === 'system' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : preference;
  document.documentElement.dataset.theme = theme;
  localStorage.setItem('scar-theme', preference);
  $('#theme-preference').value = preference;
  updateThemeButton();
  document.dispatchEvent(new Event("scar-theme-changed"));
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

function mascotMotionEnabled() {
  return !document.hidden && document.documentElement.dataset.motion !== 'off' &&
    !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
function setMascot() {
  const enabled = mascotMotionEnabled();
  if (enabled === mascotAnimating) return;
  clearInterval(mascotTimer);
  mascotTimer = null;
  mascotAnimating = enabled;
  mascot.src = workingFrames[0];
  if (!enabled) return;
  let frame = 0;
  mascotTimer = setInterval(() => {
    frame = (frame + 1) % workingFrames.length;
    mascot.src = workingFrames[frame];
  }, 180);
}
function icon(name) { const svg = document.createElementNS('http://www.w3.org/2000/svg','svg'); svg.setAttribute('class','ico'); svg.setAttribute('aria-hidden','true'); const use = document.createElementNS('http://www.w3.org/2000/svg','use'); use.setAttribute('href', '#i-' + name); svg.append(use); return svg; }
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
  const bubble = element('div', '', 'chat-bubble');
  if (typeof content === 'string') bubble.textContent = content;
  else bubble.append(content);
  if (role === 'user') { const avatar = element('div', '', 'chat-avatar'); avatar.append(icon('user')); row.append(avatar); }
  row.append(bubble); conversation.append(row);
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
  if (data.wrapped) renderWrapped(resultBox, data.wrapped);
  if (data.panel?.type === 'skills') openSkills();
  else if (data.panel?.type === 'edit_explorer' && !restore) openEditExplorer();
  else if (data.panel) renderPanel(resultBox, data.panel);
  if (data.editor && !restore) openEditExplorer(data.editor);
  if (data.image) { const img = element('img'); img.src = data.image; img.alt = 'QR code'; resultBox.append(img); }
  if (data.output) resultBox.append(element('pre', data.output));
  if (data.live === 'sys') attachMonitor(resultBox, title, data, restore);
  else if (data.items || data.options) {
    const list = element('ul', '', `result-items${data.item_style === 'todo' ? ' todo-items' : ''}`);
    const values = data.options || (Array.isArray(data.items) ? data.items : Object.entries(data.items).map(([key,value]) => `${key}: ${value}`));
    values.forEach(value => {
      const item = element('li');
      const label = data.item_style === 'todo' ? value.text : typeof value === 'object' ? (value.port ? `${value.port} · ${value.process} (PID ${value.pid})` : value.text ? `${value.text} · ${value.at}` : value.path ? `${value.path}${value.bytes ? ` · ${(value.bytes / 1048576).toFixed(1)} MB` : ''}` : value.title && value.url ? `${value.title || value.url} · ${value.url}` : JSON.stringify(value)) : String(value);
      if (data.options) {
        const button = element('button', label);
        button.addEventListener('click', () => {
          const current = commandInput.value.trim();
          const prefix = /^(git\s+(?:init|status|pull|commit)|batch rename|convert|unzip|zip|backup|open|largest|watch)\b/i.exec(current);
          if (data.item_style === 'hotspot_folders') { const command = label === 'Informar caminho…' ? '/hotspots ' : `/hotspots ${label}`; setCommand(command); if (label !== 'Informar caminho…') execute(command); }
          else if (prefix) setCommand(`${prefix[0]} ${label}`);
          else setCommand(label);
        });
        item.append(button);
      } else if (data.item_style === 'todo') {
        const toggle = element('button', value.completed ? '✓' : '', 'todo-chat-toggle'); toggle.type = 'button';
        toggle.setAttribute('aria-label', value.completed ? 'Reabrir tarefa' : 'Concluir tarefa');
        toggle.setAttribute('aria-pressed', String(value.completed));
        toggle.addEventListener('click', async () => {
          toggle.disabled = true;
          try { const updated = await api(`/api/todos/${value.id}`, {completed:!value.completed}, 'PATCH');
            value.completed = updated.completed; toggle.textContent = value.completed ? '✓' : '';
            toggle.setAttribute('aria-label', value.completed ? 'Reabrir tarefa' : 'Concluir tarefa');
            toggle.setAttribute('aria-pressed', String(value.completed));
            item.classList.toggle('completed', value.completed);
            await refreshTodos();
          } catch (error) { showResult({ok:false, message:error.message}); } finally { toggle.disabled = false; }
        });
        item.classList.toggle('completed', value.completed); item.append(toggle, element('span', label));
      } else item.textContent = label;
      if (data.item_style === 'commands' && !label.startsWith('Português:')) { item.classList.add('with-help'); item.append(helpButton(label)); }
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
    cancel.addEventListener('click', () => { actions.remove(); setMascot(); });
    actions.append(yes, cancel); resultBox.append(actions);
  }
  appendMessage('assistant', resultBox);
  if (!restore) setMascot();
}
// Only one monitor polls at a time; stopping it clears its timer.
let activeMonitor = null;
function attachMonitor(box, title, data, startPaused) {
  const list = element('ul', '', 'result-items');
  const status = element('small', '', 'monitor-status');
  const controls = element('div', '', 'result-actions');
  const toggle = element('button', '', 'action');
  const stop = element('button', '', 'action secondary-action');
  toggle.type = stop.type = 'button';
  controls.append(toggle, stop, helpButton('sys'));
  box.append(list, status, controls);
  let timer = null, run = 0, running = false;
  const label = (pt, en) => language === 'pt' ? pt : en;
  const draw = sample => {
    title.textContent = title.dataset.original = sample.message;
    list.replaceChildren(...(sample.items || []).map(value => element('li', value)));
  };
  const setState = text => {
    status.textContent = text;
    toggle.textContent = running ? label('Pausar', 'Pause') : label('Retomar', 'Resume');
    stop.textContent = label('Parar', 'Stop');
  };
  const halt = text => { running = false; run++; clearTimeout(timer); timer = null; setState(text); };
  const tick = async current => {
    // A removed card (new or switched conversation) ends its own loop.
    if (current !== run) return;
    if (!box.isConnected) { halt(''); return; }
    if (!document.hidden) {
      try {
        const sample = await api(`/api/system?language=${language}`);
        if (current !== run) return;
        draw(sample);
        setState(`${label('Ao vivo, atualizado às', 'Live, updated at')} ${new Date().toLocaleTimeString()}`);
      } catch (error) {
        if (current !== run) return;
        setState(`${label('Sem resposta, tentando de novo', 'No response, retrying')}: ${error.message}`);
      }
    }
    timer = setTimeout(() => tick(current), 2000);
  };
  const start = () => {
    if (activeMonitor && activeMonitor !== monitor) activeMonitor.pause();
    activeMonitor = monitor;
    halt(label('Ao vivo', 'Live'));
    running = true; setState(label('Ao vivo', 'Live'));
    const current = run;
    timer = setTimeout(() => tick(current), 1000);
  };
  const monitor = {pause: () => halt(label('Pausado', 'Paused'))};
  toggle.addEventListener('click', () => running ? monitor.pause() : start());
  stop.addEventListener('click', () => { halt(label('Monitoramento encerrado', 'Monitoring stopped')); toggle.remove(); stop.remove(); });
  draw(data);
  if (startPaused) setState(label('Pausado', 'Paused')); else start();
}

function helpButton(command) {
  const button = element('button', '?', 'help-button');
  button.type = 'button';
  button.title = language === 'pt' ? `Ajuda: ${command}` : `Help: ${command}`;
  button.setAttribute('aria-label', button.title);
  button.addEventListener('click', event => { event.stopPropagation(); openHelp(command); });
  return button;
}

let helpRequest = 0;
let helpEntries = [];
function filterHelp() {
  const query = $('#help-search').value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  const body = $('#help-body'); body.replaceChildren();
  helpEntries.filter(item => `${item.name} ${item.description} ${item.category}`.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().includes(query)).forEach(item => {
    const button = element('button', '', 'help-index-item'); button.type = 'button';
    button.append(element('strong', item.name), element('small', item.category), element('span', item.description));
    button.addEventListener('click', () => openHelp(item.name)); body.append(button);
  });
  if (!body.childElementCount) body.append(element('p', 'Nenhum comando encontrado.'));
}
$('#help-search').addEventListener('input', filterHelp);
async function openHelp(command) {
  const request = ++helpRequest;
  const pt = language === 'pt';
  const body = $('#help-body');
  $('#help-search').value = '';
  $('#help-title').textContent = command === 'help' ? 'Ajuda' : command;
  $('#help-panel').classList.remove('hidden');
  if (command === 'help') {
    try { const index = await api(`/api/help-index?language=${language}`); if (request !== helpRequest) return; helpEntries = index.entries; filterHelp(); $('#help-search').focus(); }
    catch (error) { body.replaceChildren(element('p', error.message)); }
    return;
  }
  try {
    const info = await api(`/api/command-help?command=${encodeURIComponent(command)}&language=${language}`);
    if (request !== helpRequest) return;
    body.replaceChildren(
      element('h4', pt ? 'Pra que serve' : 'What it is for'), element('p', info.purpose),
      element('h4', pt ? 'Como usar' : 'How to use'), element('p', info.how));
    if (info.examples.length) {
      body.append(element('h4', pt ? 'Exemplos para digitar' : 'Examples to type'));
      info.examples.forEach(example => body.append(element('code', example.command, 'help-command'), element('p', example.text)));
    }
  } catch (error) {
    if (request !== helpRequest) return;
    body.replaceChildren(element('p', error.message));
  }
  $('#help-close').focus();
}
function closeHelp() { helpRequest++; $('#help-panel').classList.add('hidden'); }

async function api(path, payload, method = payload ? 'POST' : 'GET') {
  const response = await fetch(path, {method, ...(payload ? {headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)} : {})});
  if (!response.ok) {
    let detail;
    try { detail = (await response.json()).detail; } catch (_) { /* Use the status below. */ }
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status})`);
  }
  return response.json();
}

function addReminderField(value = '') {
  const row = element('div', '', 'reminder-row');
  const input = document.createElement('input'); input.type = 'datetime-local'; input.value = value;
  const remove = element('button', '×', 'reminder-remove'); remove.type = 'button';
  remove.setAttribute('aria-label', language === 'pt' ? 'Remover horário' : 'Remove time');
  remove.addEventListener('click', () => row.remove());
  row.append(input, remove); $('#reminder-fields').append(row);
}

function resetTodoForm() {
  $('#todo-id').value = ''; $('#todo-text').value = ''; $('#todo-project').checked = false; $('#todo-project').disabled = false; $('#reminder-fields').replaceChildren();
  $('#todo-cancel-edit').classList.add('hidden');
}

function localDateTime(iso) {
  const date = new Date(iso); if (Number.isNaN(date.getTime())) return '';
  const pad = value => String(value).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth()+1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function readableDate(iso) {
  return new Intl.DateTimeFormat(language === 'pt' ? 'pt-BR' : 'en', {dateStyle:'short', timeStyle:'short'}).format(new Date(iso));
}

async function refreshTodos() {
  const {todos} = await api('/api/todos');
  const pending = todos.filter(item => !item.completed).length;
  $('#todo-count').textContent = pending;
  $('#todo-summary').textContent = language === 'pt' ? `${pending} pendente(s) · ${todos.length} no total` : `${pending} pending · ${todos.length} total`;
  const list = $('#todo-list'); list.replaceChildren();
  if (!todos.length) { list.append(element('div', language === 'pt' ? 'Nenhuma tarefa. Adicione a primeira ao lado.' : 'No tasks. Add your first one.', 'todo-empty')); return; }
  todos.forEach(item => {
    const card = element('article', '', `todo-card${item.completed ? ' completed' : ''}`); card.tabIndex = 0;
    const check = element('button', item.completed ? '✓' : '', 'todo-check'); check.type = 'button';
    check.setAttribute('aria-label', item.completed ? 'Reabrir tarefa' : 'Concluir tarefa');
    const body = element('div'); body.append(element('div', item.text, 'todo-card-text'));
    if (item.reminders.length) body.append(element('div', item.reminders.map(value => readableDate(value.remind_at)).join(' · '), 'todo-card-times'));
    const actions = element('div', '', 'todo-card-actions');
    const edit = element('button', language === 'pt' ? 'Editar' : 'Edit'); edit.type = 'button';
    const remove = element('button', language === 'pt' ? 'Excluir' : 'Delete', 'todo-delete'); remove.type = 'button';
    const toggle = async () => { await api(`/api/todos/${item.id}`, {completed:!item.completed}, 'PATCH'); await refreshTodos(); };
    check.addEventListener('click', event => { event.stopPropagation(); toggle(); });
    card.addEventListener('click', event => { if (!event.target.closest('.todo-card-actions')) toggle(); });
    card.addEventListener('keydown', event => { if ((event.key === 'Enter' || event.key === ' ') && !event.target.closest('button')) { event.preventDefault(); toggle(); } });
    edit.addEventListener('click', event => { event.stopPropagation(); $('#todo-id').value = item.id; $('#todo-text').value = item.text; $('#todo-project').checked = !!item.project_id; $('#todo-project').disabled = true; $('#reminder-fields').replaceChildren(); item.reminders.forEach(value => addReminderField(localDateTime(value.remind_at))); $('#todo-cancel-edit').classList.remove('hidden'); $('#todo-text').focus(); });
    remove.addEventListener('click', async event => { event.stopPropagation(); if (!confirm(language === 'pt' ? 'Excluir esta tarefa?' : 'Delete this task?')) return; await api(`/api/todos/${item.id}`, undefined, 'DELETE'); await refreshTodos(); });
    actions.append(edit, remove); card.append(check, body, actions); list.append(card);
  });
}

async function openTodos() {
  $('#todo-panel').classList.remove('hidden'); $('#sidebar').classList.remove('open');
  await refreshTodos(); $('#todo-text').focus();
}

function urlBase64ToBytes(value) {
  const padding = '='.repeat((4 - value.length % 4) % 4);
  const raw = atob((value + padding).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from([...raw].map(char => char.charCodeAt(0)));
}

async function enablePushNotifications() {
  const status = $('#notification-status');
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) throw new Error(language === 'pt' ? 'Este navegador não suporta notificações em segundo plano.' : 'This browser does not support background notifications.');
  const permission = await Notification.requestPermission();
  if (permission !== 'granted') throw new Error(language === 'pt' ? 'Permissão de notificação não concedida.' : 'Notification permission was not granted.');
  const registration = await navigator.serviceWorker.register('/sw.js');
  const {public_key} = await api('/api/push/public-key');
  let subscription = await registration.pushManager.getSubscription();
  if (!subscription) subscription = await registration.pushManager.subscribe({userVisibleOnly:true, applicationServerKey:urlBase64ToBytes(public_key)});
  await api('/api/push/subscribe', subscription.toJSON());
  status.textContent = language === 'pt' ? 'Notificações ativadas. O Scar precisa continuar aberto no computador.' : 'Notifications enabled. Scar must keep running on your computer.';
}
async function refreshConversationList() {
  try {
    const data = await api('/api/conversations');
    const box = $('#conversation-list'); box.replaceChildren();
    $('#clear-conversations').disabled = !data.conversations.length;
    if (!data.conversations.length) { box.append(element('div', t('empty'), 'empty')); return; }
    data.conversations.forEach(item => {
      const row = element('div', '', 'conversation-entry');
      const button = element('button', item.title, 'conversation-link');
      button.title = item.title;
      if (item.id === currentConversationId) button.classList.add('active');
      button.addEventListener('click', () => loadConversation(item.id));
      const remove = element('button', '×', 'conversation-delete'); remove.type = 'button';
      remove.title = t('deleteChat'); remove.setAttribute('aria-label', `${t('deleteChat')}: ${item.title}`);
      remove.addEventListener('click', async () => {
        if (isSending || !window.confirm(t('deleteConfirm'))) return;
        remove.disabled = true;
        try {
          await api(`/api/conversations/${encodeURIComponent(item.id)}`, undefined, 'DELETE');
          if (currentConversationId === item.id) {
            currentConversationId = null;
            localStorage.removeItem('scar-current-conversation');
            $('.main').classList.remove('chat-open');
            showWelcome();
          }
          await refreshConversationList();
        } catch (_) { window.alert(t('deleteError')); remove.disabled = false; }
      });
      row.append(button, remove); box.append(row);
    });
  } catch (error) { console.error(error); }
}
function showWelcome() {
  disposeGraphs(conversation);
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
    localStorage.setItem('scar-current-conversation', item.id);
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
  localStorage.setItem('scar-current-conversation', id);
  disposeGraphs(conversation);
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
  localStorage.setItem('scar-current-conversation', item.id);
  return item.id;
}
async function execute(command) {
  command = command.trim(); if (!command || isSending) return;
  if (/^\/skills$/i.test(command)) { commandInput.value = ''; await openSkills(); return; }
  if (/^\/help$/i.test(command)) { commandInput.value = ''; await openHelp('help'); return; }
  if (/^\/edit$/i.test(command)) { commandInput.value = ''; await openEditExplorer(); return; }
  document.dispatchEvent(new Event('scar-center-command'));
  isSending = true;
  setMascot();
  openConversation();
  const form = $('#command-form'); form.classList.add('sending');
  let loading, progressTimer;
  let progressActive = true;
  try {
    const threadId = await ensureConversation();
    appendMessage('user', command);
    commandInput.value = '';
    const indicator = element('span', '...', 'thinking-text');
    indicator.setAttribute('aria-label', language === 'pt' ? 'Processando' : 'Working');
    loading = appendMessage('assistant', indicator);
    const progressId = crypto.randomUUID();
    const labels = {
      pt: {command:'Executando comando',memory:'Consultando a memória',web_search:'Pesquisando na web',reading_source:'Lendo fonte',translating:'Traduzindo resposta',saving_memory:'Salvando na memória',graph_research:'Pesquisando tema',scanning_folder:'Analisando pasta',exporting_graph:'Criando grafo',opening_page:'Abrindo página',reading_page:'Lendo página',screenshot:'Capturando tela'},
      en: {command:'Running command',memory:'Checking memory',web_search:'Searching the web',reading_source:'Reading source',translating:'Translating answer',saving_memory:'Saving to memory',graph_research:'Researching topic',scanning_folder:'Scanning folder',exporting_graph:'Creating graph',opening_page:'Opening page',reading_page:'Reading page',screenshot:'Taking screenshot'}
    };
    const pollProgress = async () => {
      if (!progressActive) return;
      try {
        const {progress} = await api(`/api/progress/${progressId}`);
        if (progress && progressActive && $('#setting-progress').checked) {
          const label = labels[language][progress.stage] || labels[language].command;
          indicator.textContent = progress.detail ? `${label}: ${progress.detail}` : label;
          indicator.className = 'thinking-status';
        }
      } catch (_) { /* The command result handles request errors. */ }
      if (progressActive) progressTimer = setTimeout(pollProgress, 450);
    };
    progressTimer = setTimeout(pollProgress, 1400);
    const response = await api('/api/command', {command, conversation_id: threadId, language, progress_id: progressId, mode:fnMode});
    loading.closest('.chat-row').remove();
    showResult(response);
    document.dispatchEvent(new Event('scar-context-changed'));
    await refreshConversationList();
    await refresh();
  } catch (error) {
    if (loading) loading.closest('.chat-row').remove();
    showResult({ok:false, message:error.message || t('error')});
  } finally {
    progressActive = false;
    clearTimeout(progressTimer);
    isSending = false;
    setMascot();
    form.classList.remove('sending');
    commandInput.focus();
  }
}
function renderEvents(events) {
  const box = $('#events'); box.replaceChildren();
  events.slice(0,3).forEach(event => {
    const card = element('div','','event');
    card.append(element('strong', event.kind === 'download' ? t('download') : event.kind === 'automation' ? 'Scar Automations' : t('reminder')), element('p',event.message));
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
}
async function refresh() {
  try {
    const data = await api('/api/state');
    history = data.history.map(item => item.command); renderEvents(data.events);
    const info = data.index;
    renderActiveProject(data.active_project);
    $('#background-status').textContent = info?.scanning ? `${t('indexing')} ${info.files.toLocaleString()} ${language === 'pt' ? 'itens' : 'items'}` : info?.ready ? `${info.files.toLocaleString()} ${t('indexed')}` : t('starting');
    setMascot();
  }
  catch (error) { console.error(error); }
}
commandInput.addEventListener('focus', openConversation);
$('#command-form').addEventListener('submit', event => { event.preventDefault(); historyIndex = -1; execute(commandInput.value); });
const fnLabels = {auto:'FN Auto', low:'FN Low', medium:'FN Medium', high:'FN High'};
if (!fnLabels[fnMode]) fnMode = 'auto';
$('#fn-mode-button').textContent = fnLabels[fnMode];
$('#fn-mode-button').addEventListener('click', () => { const menu = $('#fn-mode-menu'); menu.classList.toggle('hidden'); $('#fn-mode-button').setAttribute('aria-expanded', String(!menu.classList.contains('hidden'))); });
document.querySelectorAll('[data-fn-mode]').forEach(button => button.addEventListener('click', () => { fnMode = button.dataset.fnMode; localStorage.setItem('scar-fn-mode', fnMode); $('#fn-mode-button').textContent = fnLabels[fnMode]; $('#fn-mode-menu').classList.add('hidden'); $('#fn-mode-button').setAttribute('aria-expanded', 'false'); }));
document.querySelectorAll('[data-command]').forEach(button => button.addEventListener('click', () => { setCommand(button.dataset.command); execute(button.dataset.command); }));
commandInput.addEventListener('keydown', event => {
  if (event.key === 'ArrowUp' && history.length) { event.preventDefault(); historyIndex = Math.min(historyIndex + 1, history.length - 1); commandInput.value = history[historyIndex]; }
  if (event.key === 'ArrowDown' && historyIndex >= 0) { event.preventDefault(); historyIndex--; commandInput.value = historyIndex < 0 ? '' : history[historyIndex]; }
});
document.addEventListener('keydown', event => { if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); commandInput.focus(); commandInput.select(); } });
$('#new-conversation').addEventListener('click', () => newConversation().catch(error => showResult({ok:false,message:error.message})));
$('#clear-conversations').addEventListener('click', async () => {
  if (isSending || !window.confirm(t('clearHistoryConfirm'))) return;
  const button = $('#clear-conversations'); button.disabled = true;
  try {
    await api('/api/conversations', undefined, 'DELETE');
    currentConversationId = null; localStorage.removeItem('scar-current-conversation');
    history = []; historyIndex = -1; commandInput.value = '';
    $('.main').classList.remove('chat-open'); showWelcome();
    await refreshConversationList(); await refresh();
  } catch (error) { window.alert(t('clearHistoryError') + ' ' + error.message); button.disabled = false; }
});
$('#skills-open').addEventListener('click', openSkills);
$('#todo-open').addEventListener('click', () => openTodos().catch(error => window.alert(error.message)));
$('#todo-close').addEventListener('click', () => $('#todo-panel').classList.add('hidden'));
$('#todo-panel').addEventListener('click', event => { if (event.target.id === 'todo-panel') $('#todo-close').click(); });
$('#add-reminder').addEventListener('click', () => addReminderField());
$('#todo-cancel-edit').addEventListener('click', resetTodoForm);
$('#todo-form').addEventListener('submit', async event => {
  event.preventDefault();
  const id = $('#todo-id').value;
  const reminders = [...document.querySelectorAll('#reminder-fields input')].filter(input => input.value).map(input => new Date(input.value).toISOString());
  const payload = {text:$('#todo-text').value.trim(), reminders};
  if (!payload.text) return;
  if (!id) payload.active_project = $('#todo-project').checked;
  try { await api(id ? `/api/todos/${id}` : '/api/todos', payload, id ? 'PATCH' : 'POST'); } catch (error) { $('#notification-status').textContent = error.message; return; }
  resetTodoForm(); await refreshTodos();
});
$('#enable-notifications').addEventListener('click', () => enablePushNotifications().catch(error => { $('#notification-status').textContent = error.message; }));
$('#menu').addEventListener('click', () => $('#sidebar').classList.toggle('open'));
$('#theme').addEventListener('click', () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
$('#language').addEventListener('change', event => setLanguage(event.target.value));
$('#theme-preference').addEventListener('change', event => applyTheme(event.target.value));
applyTheme(localStorage.getItem('scar-theme') || 'system');
$('#setting-progress').checked = localStorage.getItem('scar-show-progress') !== 'false';
$('#setting-glow').checked = localStorage.getItem('scar-cursor-glow') !== 'false';
$('#setting-motion').checked = localStorage.getItem('scar-motion') !== 'false';
document.documentElement.dataset.glow = $('#setting-glow').checked ? 'on' : 'off';
document.documentElement.dataset.motion = $('#setting-motion').checked ? 'on' : 'off';
$('#setting-progress').addEventListener('change', event => localStorage.setItem('scar-show-progress', String(event.target.checked)));
$('#setting-glow').addEventListener('change', event => { const on = event.target.checked; localStorage.setItem('scar-cursor-glow', String(on)); document.documentElement.dataset.glow = on ? 'on' : 'off'; $('#cursor-glow').classList.toggle('on', on); });
$('#setting-motion').addEventListener('change', event => { const on = event.target.checked; localStorage.setItem('scar-motion', String(on)); document.documentElement.dataset.motion = on ? 'on' : 'off'; setMascot(); });
function renderDesktopStatus() {
  $('#desktop-status').textContent = desktopMessage || (desktopError ? t('desktopError') : desktopAvailable === false ? t('desktopUnavailable') : !quickbarAvailable ? t('quickbarUnavailable') : '');
}
function applyDesktopSettings(data) {
  desktopAvailable = data.windows_available;
  desktopError = false;
  desktopMessage = data.quickbar_error || '';
  quickbarAvailable = data.quickbar_available;
  $('#setting-alerts-paused').checked = data.alerts_paused;
  $('#setting-alerts-paused').disabled = false;
  $('#setting-startup').checked = data.start_with_windows;
  $('#setting-startup').disabled = !data.windows_available;
  $('#setting-hotkey').value = data.quickbar_hotkey;
  $('#setting-hotkey').disabled = !quickbarAvailable;
  $('#save-hotkey').disabled = !quickbarAvailable;
  renderDesktopStatus();
}
async function loadDesktopSettings() {
  try { applyDesktopSettings(await api('/api/desktop')); }
  catch (_) { desktopError = true; renderDesktopStatus(); }
}
async function saveDesktopSetting(input, key) {
  input.disabled = true;
  try { applyDesktopSettings(await api('/api/desktop', {[key]:input.checked}, 'PATCH')); }
  catch (_) { input.checked = !input.checked; desktopError = true; renderDesktopStatus(); input.disabled = key === 'start_with_windows' && desktopAvailable === false; }
}
async function saveHotkey() {
  const button = $('#save-hotkey');
  button.disabled = true;
  try { applyDesktopSettings(await api('/api/desktop', {quickbar_hotkey:$('#setting-hotkey').value}, 'PATCH')); }
  catch (error) { desktopMessage = error.message; renderDesktopStatus(); button.disabled = !quickbarAvailable; }
}
$('#setting-alerts-paused').addEventListener('change', event => saveDesktopSetting(event.target, 'alerts_paused'));
$('#setting-startup').addEventListener('change', event => saveDesktopSetting(event.target, 'start_with_windows'));
$('#save-hotkey').addEventListener('click', saveHotkey);
$('#setting-hotkey').addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); saveHotkey(); } });
$('#settings-open').addEventListener('click', () => { $('#settings-panel').classList.remove('hidden'); $('#sidebar').classList.remove('open'); $('#settings-close').focus(); loadDesktopSettings(); });
$('#settings-close').addEventListener('click', () => $('#settings-panel').classList.add('hidden'));
$('#settings-panel').addEventListener('click', event => { if (event.target.id === 'settings-panel') $('#settings-close').click(); });
document.addEventListener('keydown', event => { if (event.key === 'Escape' && !$('#settings-panel').classList.contains('hidden')) $('#settings-close').click(); });
showWelcome();
setLanguage(language);
loadDesktopSettings();
(async () => { try { await refreshTodos(); if ('serviceWorker' in navigator) await navigator.serviceWorker.register('/sw.js'); } catch (error) { console.error(error); } })();
(async () => { const saved = localStorage.getItem('scar-current-conversation'); if (saved) { try { await loadConversation(saved); } catch (_) { localStorage.removeItem('scar-current-conversation'); await refreshConversationList(); } } else await refreshConversationList(); })();
setInterval(refresh, 5000);
document.addEventListener('visibilitychange', setMascot);
setMascot();


function showSkill(skill, buttons) {
  buttons.forEach(button => button.classList.toggle('active', button.dataset.skill === skill.name));
  const detail = $('#skills-detail'); detail.replaceChildren();
  detail.append(element('small', `/${skill.name}`), element('h3', skill.title), element('p', skill.detail || skill.summary));
  if (skill.aliases.length) detail.append(element('p', `${language === 'pt' ? 'Também disponível como' : 'Also available as'}: ${skill.aliases.join(', ')}`, 'skill-aliases'));
  detail.append(element('h4', language === 'pt' ? 'Exemplos de uso' : 'Usage examples'));
  const examples = element('div', '', 'skill-examples');
  skill.examples.forEach(example => examples.append(element('code', example)));
  detail.append(examples);
}

async function openSkills() {
  $('#skills-panel').classList.remove('hidden');
  $('#sidebar').classList.remove('open');
  $('#skills-summary').textContent = language === 'pt' ? 'Carregando skills…' : 'Loading skills…';
  $('#skills-list').replaceChildren(); $('#skills-detail').replaceChildren();
  $('#skills-close').focus();
  try {
    const {skills} = await api(`/api/skills?language=${language}`);
    $('#skills-summary').textContent = language === 'pt' ? `${skills.length} skills disponíveis` : `${skills.length} available skills`;
    const buttons = [];
    skills.forEach(skill => {
      const button = element('button', '', 'skill-card'); button.type = 'button'; button.dataset.skill = skill.name;
      button.append(element('strong', skill.title), element('small', `/${skill.name}`), element('span', skill.summary));
      button.addEventListener('click', () => showSkill(skill, buttons));
      buttons.push(button);
      const row = element('div', '', 'skill-row');
      row.append(button, helpButton('/' + skill.name));
      $('#skills-list').append(row);
    });
    if (skills.length) showSkill(skills[0], buttons);
  } catch (error) { $('#skills-summary').textContent = error.message; }
}

$('#help-close').addEventListener('click', closeHelp);
$('#help-panel').addEventListener('click', event => { if (event.target.id === 'help-panel') closeHelp(); });
// Capture phase, so Escape closes only the help when it sits above another panel.
document.addEventListener('keydown', event => { if (event.key === 'Escape' && !$('#help-panel').classList.contains('hidden')) { event.stopImmediatePropagation(); closeHelp(); } }, true);

$('#skills-close').addEventListener('click', () => $('#skills-panel').classList.add('hidden'));
$('#skills-panel').addEventListener('click', event => { if (event.target.id === 'skills-panel') $('#skills-close').click(); });
document.addEventListener('keydown', event => { if (event.key === 'Escape' && !$('#skills-panel').classList.contains('hidden')) $('#skills-close').click(); });

function renderActiveProject(project) {
  const badge = $('#active-project');
  const leave = $('#project-deactivate-top');
  badge.textContent = project ? `${t('activeProject')}: ${project.name}${project.valid ? '' : ` · ${t('invalidRepo')}`}` : t('noActiveProject');
  badge.title = project ? `${project.path}${project.error ? ` · ${project.error}` : ''}` : '';
  badge.classList.toggle('invalid', !!project && !project.valid);
  leave.dataset.projectId = project?.id || '';
  leave.title = t('leaveProjectTitle');
  leave.setAttribute('aria-label', t('leaveProjectTitle'));
  leave.classList.toggle('hidden', !project);
}

async function leaveProject(projectId) {
  try {
    await api(`/api/projects/${encodeURIComponent(projectId)}/active`, undefined, 'DELETE');
    await refresh();
    if (!$('#projects-panel').classList.contains('hidden')) await refreshProjects();
  } catch (error) {
    if (!$('#projects-panel').classList.contains('hidden')) $('#project-error').textContent = error.message;
    else { $('#active-project').textContent = error.message; $('#active-project').classList.add('invalid'); }
  }
}

$('#project-deactivate-top').addEventListener('click', () => leaveProject($('#project-deactivate-top').dataset.projectId));

function resetProjectForm() {
  $('#project-form').reset();
  $('#project-id').value = '';
  $('#project-cancel-edit').classList.add('hidden');
  $('#project-error').textContent = '';
}

async function refreshProjects() {
  const list = $('#project-list');
  try {
    const data = await api('/api/projects');
    list.replaceChildren();
    $('#project-summary').textContent = `${data.projects.length} ${t('projects').toLowerCase()}`;
    if (!data.projects.length) list.append(element('p', t('noProjects'), 'todo-empty'));
    data.projects.forEach(project => {
      const card = element('article', '', `project-card${project.active ? ' active' : ''}`);
      const status = element('small', project.valid ? t('validRepo') : `${t('invalidRepo')}: ${project.error}`, project.valid ? 'project-valid' : 'project-invalid');
      const actions = element('div', '', 'project-card-actions');
      const select = element('button', project.active ? t('leaveProject') : t('selectProject'));
      select.type = 'button'; select.disabled = !project.active && !project.valid;
      select.addEventListener('click', async () => {
        if (project.active) { await leaveProject(project.id); return; }
        try { await api(`/api/projects/${encodeURIComponent(project.id)}/active`, undefined, 'PUT'); document.dispatchEvent(new Event('scar-context-changed')); await refreshProjects(); await refresh(); }
        catch (error) { $('#project-error').textContent = error.message; }
      });
      const edit = element('button', t('editProject')); edit.type = 'button';
      edit.addEventListener('click', () => {
        $('#project-id').value = project.id; $('#project-name').value = project.name; $('#project-path').value = project.path;
        $('#project-cancel-edit').classList.remove('hidden'); $('#project-error').textContent = ''; $('#project-name').focus();
      });
      const remove = element('button', t('deleteProject')); remove.type = 'button';
      remove.addEventListener('click', async () => {
        if (!confirm(t('deleteProjectConfirm'))) return;
        try { await api(`/api/projects/${encodeURIComponent(project.id)}`, undefined, 'DELETE'); resetProjectForm(); await refreshProjects(); await refresh(); }
        catch (error) { $('#project-error').textContent = error.message; }
      });
      actions.append(select, edit, remove);
      card.append(element('strong', project.name), element('small', project.path), status, actions);
      list.append(card);
    });
  } catch (error) { $('#project-summary').textContent = t('projectLoadError'); $('#project-error').textContent = error.message; }
}

$('#projects-open').addEventListener('click', () => {
  $('#projects-panel').classList.remove('hidden'); $('#sidebar').classList.remove('open');
  resetProjectForm(); refreshProjects(); $('#project-name').focus();
});
$('#projects-close').addEventListener('click', () => $('#projects-panel').classList.add('hidden'));
$('#projects-panel').addEventListener('click', event => { if (event.target.id === 'projects-panel') $('#projects-close').click(); });
document.addEventListener('keydown', event => { if (event.key === 'Escape' && !$('#projects-panel').classList.contains('hidden')) $('#projects-close').click(); });
$('#project-cancel-edit').addEventListener('click', resetProjectForm);
$('#project-form').addEventListener('submit', async event => {
  event.preventDefault();
  const id = $('#project-id').value;
  try {
    await api(id ? `/api/projects/${encodeURIComponent(id)}` : '/api/projects',
      {name:$('#project-name').value, path:$('#project-path').value}, id ? 'PUT' : 'POST');
    resetProjectForm(); await refreshProjects(); await refresh();
  } catch (error) { $('#project-error').textContent = error.message; }
});

(() => {
  const glow = document.getElementById('cursor-glow'); let frame = 0, x = 0, y = 0;
  document.addEventListener('pointermove', event => {
    x = event.clientX; y = event.clientY; glow.classList.add('on');
    if (!frame) frame = requestAnimationFrame(() => { glow.style.transform = `translate3d(${x}px,${y}px,0) translate(-50%,-50%)`; frame = 0; });
  }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => glow.classList.remove('on'));
})();

/* Scar Automations — persistent local job dashboard. */
(() => {
  const panel = $('#automation-panel');
  const form = $('#automation-form');
  const error = $('#automation-error');
  const trigger = $('#automation-trigger');
  const schedule = $('#automation-schedule');
  const reset = () => { form.reset(); $('#automation-id').value = ''; error.textContent = ''; configure(); };
  function configure() {
    const isScript = $('#automation-action').value === 'script';
    $('#script-approval-label').classList.toggle('hidden', !isScript);
    $('#script-approval').required = isScript;
    if (!isScript) $('#script-approval').checked = false;
    schedule.disabled = trigger.value === 'manual';
    schedule.required = !schedule.disabled;
    schedule.placeholder = ({interval:'60',daily:'08:00',file:'C:\\Users\\user\\Downloads'})[trigger.value] || '';
    $('#automation-enabled').disabled = trigger.value === 'manual';
    if (trigger.value === 'manual') $('#automation-enabled').checked = false;
  }
  function button(label, handler) {
    const btn = element('button', label, 'secondary');
    btn.type = 'button';
    btn.addEventListener('click', async () => {
      try { error.textContent = ''; await handler(); await refreshAutomations(); }
      catch (e) { error.textContent = e.message; }
    });
    return btn;
  }
  async function refreshAutomations() {
    const data = await api('/api/automations');
    const list = $('#automation-list'), runs = $('#automation-runs');
    list.replaceChildren(); runs.replaceChildren();
    if (!data.jobs.length) list.append(element('p', 'Nenhuma automação cadastrada.'));
    data.jobs.forEach(job => {
      const card = element('article', '', 'automation-card');
      card.append(element('strong', job.name), element('p', job.action + ' · ' + job.trigger + ' · ' + (job.enabled ? 'Ativa' : 'Inativa')));
      if (job.next_run) card.append(element('small', 'Próxima execução: ' + new Date(job.next_run * 1000).toLocaleString()));
      const controls = element('div', '', 'automation-controls');
      if (job.trigger !== 'once') controls.append(button('Editar', () => {
        $('#automation-id').value = job.id;
        $('#automation-name').value = job.name;
        $('#automation-action').value = job.action;
        trigger.value = job.trigger;
        $('#automation-argument').value = job.argument;
        schedule.value = job.schedule;
        $('#automation-enabled').checked = Boolean(job.enabled);
        $('#script-approval').checked = false;
        configure();
      }));
      if (job.trigger !== 'once' && !(job.action === 'unzip' && job.trigger === 'file')) controls.append(button('Executar agora', () => api('/api/automations/' + job.id + '/run', {})));
      controls.append(button('Excluir', async () => { if (confirm('Excluir esta automação?')) { await api('/api/automations/' + job.id, undefined, 'DELETE'); reset(); } }));
      card.append(controls); list.append(card);
    });
    if (!data.runs.length) runs.append(element('p', 'Nenhuma execução registrada.'));
    data.runs.forEach(run => {
      const card = element('article', '', 'automation-card');
      card.append(element('strong', run.name + ' · ' + ({ok:'Concluída',failed:'Falhou',queued:'Na fila',running:'Executando',cancelled:'Cancelada',interrupted:'Interrompida'}[run.status] || run.status)),
        element('small', new Date(run.created * 1000).toLocaleString()), element('p', run.detail || ''));
      runs.append(card);
    });
  }
  $('#automation-open').addEventListener('click', () => {
    panel.classList.remove('hidden'); $('#sidebar').classList.remove('open');
    refreshAutomations().catch(e => error.textContent = e.message);
    $('#automation-name').focus();
  });
  $('#automation-close').addEventListener('click', () => panel.classList.add('hidden'));
  panel.addEventListener('click', e => { if (e.target === panel) panel.classList.add('hidden'); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') panel.classList.add('hidden'); });
  trigger.addEventListener('change', configure);
  $('#automation-action').addEventListener('change', configure);
  $('#automation-reset').addEventListener('click', reset);
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const id = $('#automation-id').value;
    try {
      await api('/api/automations' + (id ? '/' + id : ''), {
        name:$('#automation-name').value, action:$('#automation-action').value,
        argument:$('#automation-argument').value, trigger:trigger.value,
        schedule:schedule.disabled ? '' : schedule.value, enabled:$('#automation-enabled').checked, approve_script:$('#script-approval').checked
      }, id ? 'PUT' : 'POST');
      reset(); await refreshAutomations();
    } catch (e) { error.textContent = e.message; }
  });
  setInterval(() => { if (!panel.classList.contains('hidden')) refreshAutomations().catch(e => error.textContent = e.message); }, 4000);
  configure();
})();

/* Manager for declarative local skills; installed manifests start disabled. */
(() => {
  const panel = $('#extensions-panel'), error = $('#extensions-error');
  const btn = (label, handler) => {
    const node = element('button', label, 'secondary'); node.type = 'button';
    node.addEventListener('click', async () => {
      try { error.textContent = ''; await handler(); await refreshExtensions(); }
      catch (e) { error.textContent = e.message; }
    });
    return node;
  };
  async function refreshExtensions() {
    const {extensions} = await api('/api/extensions');
    const list = $('#extensions-list'); list.replaceChildren();
    if (!extensions.length) list.append(element('p','Nenhuma skill local instalada.'));
    extensions.forEach(item => {
      const card = element('article','','automation-card');
      card.append(element('strong',item.name + (item.enabled ? ' · Ativa' : ' · Inativa')),
                  element('p',item.manifest.description),element('small',item.source));
      const steps = element('ul');
      item.manifest.steps.forEach(step => steps.append(element('li',step.action + (step.argument ? ' · '+step.argument : ''))));
      card.append(steps);
      const checks = [];
      item.required.forEach(permission => {
        const label = element('label','','extension-permission'), check=document.createElement('input');
        check.type='checkbox'; check.checked=item.permissions.includes(permission); check.value=permission;
        label.append(check,document.createTextNode(' '+permission)); checks.push(check); card.append(label);
      });
      const controls = element('div','','automation-controls');
      controls.append(btn('Autorizar e ativar',()=>api('/api/extensions/'+encodeURIComponent(item.name),{
        enabled:true,permissions:checks.filter(c=>c.checked).map(c=>c.value)
      },'PUT')));
      if(item.enabled){
        controls.append(btn('Desativar',()=>api('/api/extensions/'+encodeURIComponent(item.name),{enabled:false,permissions:[]},'PUT')));
        controls.append(btn('Executar',()=>{panel.classList.add('hidden'); setCommand('extension run '+item.name); return execute('extension run '+item.name);}));
      }
      controls.append(btn('Excluir',async()=>{if(confirm('Excluir esta skill?')) await api('/api/extensions/'+encodeURIComponent(item.name),undefined,'DELETE');}));
      card.append(controls); list.append(card);
    });
  }
  $('#extensions-open').addEventListener('click',()=>{panel.classList.remove('hidden'); $('#sidebar').classList.remove('open'); refreshExtensions().catch(e=>error.textContent=e.message);});
  $('#extensions-close').addEventListener('click',()=>panel.classList.add('hidden'));
  panel.addEventListener('click',e=>{if(e.target===panel)panel.classList.add('hidden');});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')panel.classList.add('hidden');});
  $('#extensions-form').addEventListener('submit',async e=>{
    e.preventDefault(); error.textContent='';
    const raw=$('#extensions-manifest').value.trim(),url=$('#extensions-url').value.trim();
    try{
      if(Boolean(raw)===Boolean(url))throw new Error('Informe um manifesto ou uma URL.');
      await api('/api/extensions',raw?{manifest:JSON.parse(raw)}:{github_url:url});
      e.target.reset(); await refreshExtensions();
    }catch(e){error.textContent=e.message;}
  });
})();

// Context is loaded on demand. No extra periodic polling or graph simulation when closed.
(() => {
  const panel = $('#context-panel');
  const label = (pt,en) => language === 'pt' ? pt : en;
  let selected = null, generation = 0, stopGraph = null;
  const close = () => {
    generation++; if (stopGraph) stopGraph(); stopGraph = null;
    $('#context-graph').replaceChildren();
    panel.classList.add('hidden'); $('#context-open').focus();
  };
  const localize = () => {
    for (const [id,pt,en] of [
      ['context-label','Contexto','Context'], ['context-tracking-label','Registrar contexto','Record context'],
      ['context-clear','Limpar contexto','Clear context'], ['context-refresh','Atualizar','Refresh'],
      ['context-projects-title','Projetos recentes','Recent projects'],['context-habits-title','Hábitos','Habits'],
      ['context-suggestions-title','Sugestões','Suggestions'],['context-focus-title','Retomar trabalho','Resume work'],
      ['context-recent-title','Atividades recentes','Recent activity'], ['todo-project-label','Vincular ao projeto ativo','Link to active project']
    ]) $('#'+id).textContent=label(pt,en);
  };
  const fill = (id,rows,render) => {
    const box = $(id); box.replaceChildren();
    if (!rows.length) box.append(element('p',label('Nenhum registro ainda.','No records yet.'),'context-empty'));
    else rows.forEach(row => box.append(render(row)));
  };
  const button = (text, callback) => {
    const b = element('button',text,'context-action'); b.type='button';
    b.addEventListener('click', async () => {
      b.disabled=true; try { await callback(); } catch(err) { $('#context-status').textContent=err.message; } finally { b.disabled=false; }
    }); return b;
  };
  const card = (title,meta) => {
    const node=element('article','','context-card'); node.append(element('strong',title));
    if (meta) node.append(element('small',meta)); return node;
  };
  const reload = async () => {
    localize(); const token=++generation;
    $('#context-status').textContent=label('Carregando contexto…','Loading context…');
    if (stopGraph) stopGraph(); stopGraph=null; $('#context-graph').replaceChildren();
    try {
      const data = await api('/api/context?language='+language+(selected?'&project_id='+encodeURIComponent(selected):''));
      if (token!==generation || panel.classList.contains('hidden')) return;
      $('#context-enabled').checked=data.enabled;
      $('#context-status').textContent=label('Histórico de 30 dias. Alterações de arquivos são observações, não prova de atividade humana.','30-day history. File changes are observations, not proof of human activity.')
        + (!data.enabled?label(' Registro pausado; a auditoria existente continua.',' Recording paused; the existing audit continues.'):'');
      fill('#context-projects',data.recent_projects,p=>{
        const node=card(p.name,readableDate(p.last_at)+' · '+p.events+label(' eventos',' events'));
        if (data.active_project?.id===p.id) node.append(element('small',label('Projeto ativo','Active project')));
        node.append(button(label('Ver contexto','View context'),async()=>{selected=p.id;await reload();}),
                    button(label('Retomar','Resume'),async()=>{await resume(p.id);}));
        return node;
      });
      fill('#context-habits',data.habits,h=>card(h.kind,h.count+'× · '+h.days+label(' dias',' days')+(h.project?' · '+h.project:'')));
      fill('#context-suggestions',data.suggestions,text=>card(text,''));
      fill('#context-recent',data.recent,row=>card(row.kind+(row.project?' · '+row.project:''),readableDate(row.at)+' · '+row.outcome+(row.detail?' · '+row.detail:'')));
      const focus=$('#context-focus');focus.replaceChildren();
      const f=data.focus;
      if (!f) focus.append(element('p',label('Selecione um projeto para ver seus vínculos.','Select a project to see its links.'),'context-empty'));
      else {
        focus.append(card(f.project.name,f.project.path),button(label('Retomar projeto','Resume project'),()=>resume(f.project.id)));
        if (f.last_activity) focus.append(card(label('Última ação','Last action')+': '+f.last_activity.kind,readableDate(f.last_activity.at)+' · '+f.last_activity.outcome));
        const group=(title,rows,draw)=>{
          focus.append(element('h4',title));
          if (!rows.length) focus.append(element('p',label('Nenhum registro.','No records.'),'context-empty'));
          else rows.forEach(item=>focus.append(draw(item)));
        };
        group(label('Tarefas','Tasks'),f.tasks,item=>card((item.completed?'✓ ':'○ ')+'#'+item.id+' · '+item.text,''));
        group(label('Anotações','Notes'),f.notes,item=>card(item.title,item.content));
        group(label('Arquivos recentes','Recent files'),f.files,item=>card(item.name,item.path));
        group(label('Planos que precisam de revisão','Plans to review'),f.plans,item=>{
          const node=card('#'+item.id+' · '+item.goal,item.status+' · '+item.cursor+label(' etapas concluídas',' steps completed'));
          node.append(button(label('Revisar plano','Review plan'),async()=>{close();await execute('plan show '+item.id);}));
          return node;
        });
        stopGraph=renderGraph($('#context-graph'),{graph:f.graph});
      }
    } catch (err) { if (token===generation) $('#context-status').textContent=err.message; }
  };
  const resume=async id=>{
    const data = await api('/api/context/resume/'+encodeURIComponent(id),{},'POST');
    selected=id; await reload(); await refresh(); await hint();
    if (data.summary) {
      const focus = $('#context-focus');
      const report = element('article', '', 'context-card');
      report.append(element('h4', 'Definição'), element('p', data.summary.definition), element('h4', 'Por quê'), element('p', data.summary.why), element('h4', 'Para quê'), element('p', data.summary.purpose));
      focus.prepend(report);
    }
  };
  const open=()=>{selected=null;panel.classList.remove('hidden');$('#sidebar').classList.remove('open');$('#context-close').focus();reload();};
  $('#context-open').addEventListener('click',open); $('#context-hint').addEventListener('click',open);
  $('#context-close').addEventListener('click',close);
  $('#context-refresh').addEventListener('click',reload);
  panel.addEventListener('click',e=>{if(e.target===panel)close();});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.classList.contains('hidden'))close();});
  $('#context-enabled').addEventListener('change',async e=>{
    const input=e.target;input.disabled=true;
    try { await api('/api/context',{enabled:input.checked},'PATCH'); await reload(); await hint(); }
    catch(err) {input.checked=!input.checked;$('#context-status').textContent=err.message;}
    finally {input.disabled=false;}
  });
  $('#context-clear').addEventListener('click',async()=>{
    if(!confirm(label('Limpar o histórico usado pelo Contexto? A linha do tempo, tarefas e notas serão preservadas.','Clear history used by Context? Timeline, tasks and notes will be preserved.')))return;
    try {await api('/api/context',undefined,'DELETE');selected=null;await reload();await hint();} catch(err){$('#context-status').textContent=err.message;}
  });
  async function hint(){
    try {
      const data=await api('/api/context/hint?language='+language);
      const node=$('#context-hint');node.textContent=data.message||'';node.classList.toggle('hidden',!data.message);
    } catch(_) { $('#context-hint').classList.add('hidden'); }
  }
  let lastHint=0;
  document.addEventListener('scar-context-changed',()=>{if(Date.now()-lastHint>15000){lastHint=Date.now();hint();}});
  localize(); hint();
  $('#language').addEventListener('change',()=>{localize();hint();if(!panel.classList.contains('hidden'))reload();});
})();

// Central control: the original feature panels become pages, retaining their handlers.
(() => {
  const menu=$('#app-menu-panel'),trigger=$('#app-menu-open'),content=$('#center-content'),knowledge=$('#knowledge-panel');
  const nav=$('.app-menu-body'),search=$('#center-search');
  const tr=(pt,en)=>language==='pt'?pt:en;
  const routes={'todo-open':'todo','projects-open':'projects','knowledge-open':'knowledge','context-open':'context','context-hint':'context','automation-open':'automation','skills-open':'skills','extensions-open':'extensions','settings-open':'settings'};
  const panels=Object.values(routes).filter((v,i,a)=>a.indexOf(v)===i).map(name=>$('#'+name+'-panel'));
  for(const panel of panels){
    panel.setAttribute('role','region');panel.removeAttribute('aria-modal');panel.classList.add('center-embedded');content.append(panel);
  }
  const pages=[...content.querySelectorAll(':scope > .center-page'),...panels];
  let current=null,revision=0,dispose=null,activeData=null,closingPage=false;
  const navButtons=[...nav.querySelectorAll('.app-menu-grid>button')];
  function closeKnowledge(){
    revision++;if(dispose)dispose();dispose=null;
    $('#knowledge-graph').replaceChildren();knowledge.classList.add('hidden');
  }
  function deactivate(){
    revision++;
    const previous=current;current=null;activeData=null;
    closingPage=true;
    try{
      if(previous===knowledge)closeKnowledge();
      else if(previous===$('#context-panel'))$('#context-close').click();
      else if(previous)previous.classList.add('hidden');
    }finally{closingPage=false;}
  }
  function select(page,button){
    if(current!==page)deactivate();
    for(const p of pages)if(p!==page)p.classList.add('hidden');
    current=page;page.classList.remove('hidden');
    navButtons.forEach(b=>{if(b===button)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});
    content.scrollTop=0;
  }
  function home(){select($('#center-home'),$('#about-open'));}
  function closeMenu(){
    deactivate();menu.classList.add('hidden');trigger.setAttribute('aria-expanded','false');trigger.focus();
  }
  function normalize(value){return value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();}
  function filter(){
    const query=normalize(search.value.trim());
    navButtons.forEach(button=>button.hidden=!normalize(button.textContent).includes(query));
    nav.querySelectorAll('.app-menu-section').forEach(group=>group.hidden=![...group.querySelectorAll('.app-menu-grid>button')].some(b=>!b.hidden));
    $('#center-no-results').classList.toggle('hidden',navButtons.some(b=>!b.hidden));
  }
  function openMenu(){
    $('#sidebar').classList.remove('open');
    menu.classList.remove('hidden');trigger.setAttribute('aria-expanded','true');
    search.value='';filter();home();$('#app-menu-close').focus();
  }
  trigger.addEventListener('click',openMenu);
  $('#app-menu-close').addEventListener('click',closeMenu);
  menu.addEventListener('click',e=>{if(e.target===menu)closeMenu();});
  search.addEventListener('input',filter);
  search.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();navButtons.find(b=>!b.hidden)?.click();}});
  // Existing button handlers load their original views after this capture handler selects the page.
  nav.addEventListener('click',e=>{
    const b=e.target.closest('button');if(!b)return;
    if(routes[b.id]){
      const page=$('#'+routes[b.id]+'-panel');
      select(page,b.id==='context-hint'?$('#context-open'):b);
      return;
    }
    if(b.id==='about-open')home();
    if(b.id==='appearance-open'){select($('#center-appearance'),b);syncAppearance();}
    if(b.id==='privacy-open'){select($('#center-privacy'),b);refreshPrivacy();}
    if(b.dataset.centerCommand){select($('#center-data'),b);activeData=b.dataset.centerCommand;refreshData();}
  },true);
  // A close within a feature returns to the overview, rather than stacking dialogs.
  content.addEventListener('click',e=>{
    if(!closingPage&&e.target.closest('.center-embedded button[id$="-close"]'))home();
  });
  document.addEventListener('scar-center-command',()=>{if(!menu.classList.contains('hidden'))closeMenu();});
  async function refreshKnowledge(){
    const token=++revision,status=$('#knowledge-status'),target=$('#knowledge-graph');
    if(dispose)dispose();dispose=null;target.replaceChildren();
    status.textContent=tr('Carregando grafo…','Loading graph…');$('#knowledge-refresh').disabled=true;
    try{
      const graph=await api('/api/knowledge');
      if(token!==revision||current!==knowledge)return;
      status.textContent='';dispose=renderGraph(target,{graph},{large:true});
    }catch(error){if(token===revision)status.textContent=error.message;}
    finally{if(token===revision)$('#knowledge-refresh').disabled=false;}
  }
  $('#knowledge-open').addEventListener('click',refreshKnowledge);
  $('#knowledge-close').addEventListener('click',closeKnowledge);
  $('#knowledge-refresh').addEventListener('click',refreshKnowledge);
  // Appearance settings reuse the same persisted theme, glow and motion controls.
  const accent=$('#center-accent'),compact=$('#center-compact');
  const accents=['red','blue','green','purple'];
  function syncAppearance(){
    const theme=$('#theme-preference').value;
    document.querySelectorAll('[data-theme-choice]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.themeChoice===theme)));
  }
  const savedAccent=localStorage.getItem('scar-accent');
  accent.value=accents.includes(savedAccent)?savedAccent:'red';
  document.documentElement.dataset.accent=accent.value;
  compact.checked=localStorage.getItem('scar-compact-menu')==='true';
  menu.dataset.compact=String(compact.checked);
  accent.addEventListener('change',()=>{document.documentElement.dataset.accent=accent.value;localStorage.setItem('scar-accent',accent.value);document.dispatchEvent(new Event('scar-theme-changed'));});
  compact.addEventListener('change',()=>{menu.dataset.compact=String(compact.checked);localStorage.setItem('scar-compact-menu',String(compact.checked));});
  document.querySelectorAll('[data-theme-choice]').forEach(b=>b.addEventListener('click',()=>applyTheme(b.dataset.themeChoice)));
  document.addEventListener('scar-theme-changed',syncAppearance);
  syncAppearance();
  async function refreshPrivacy(){
    const token=++revision,input=$('#center-context-enabled'),clear=$('#center-context-clear'),status=$('#center-privacy-status');
    input.disabled=clear.disabled=true;status.textContent=tr('Carregando…','Loading…');
    try{const data=await api('/api/center/privacy');if(token!==revision)return;input.checked=data.enabled;input.disabled=clear.disabled=false;status.textContent=data.enabled?tr('Registro ativo.','Recording enabled.'):tr('Registro pausado.','Recording paused.');}
    catch(err){if(token===revision)status.textContent=err.message;}
  }
  async function changePrivacy(clear=false){
    const input=$('#center-context-enabled'),button=$('#center-context-clear'),status=$('#center-privacy-status');
    if(clear&&!confirm(tr('Limpar o histórico usado pelo Contexto? Tarefas, notas e auditoria serão preservadas.','Clear contextual history? Tasks, notes and audit remain.')))return;
    const token=++revision;input.disabled=button.disabled=true;
    try{await api('/api/context',clear?undefined:{enabled:input.checked},clear?'DELETE':'PATCH');document.dispatchEvent(new Event('scar-context-changed'));if(token===revision)await refreshPrivacy();}
    catch(err){if(token===revision){status.textContent=err.message;if(!clear)input.checked=!input.checked;input.disabled=button.disabled=false;}}
  }
  $('#center-context-enabled').addEventListener('change',()=>changePrivacy());
  $('#center-context-clear').addEventListener('click',()=>changePrivacy(true));
  async function refreshData(){
    const kind=activeData;if(!kind)return;
    const token=++revision,body=$('#center-data-body'),title=$('#center-data-title');
    const labels={plans:t('plansMenu'),timeline:t('timelineMenu'),help:t('helpLabel'),sys:t('statusLabel')};
    title.textContent=labels[kind];body.replaceChildren(element('p',tr('Carregando…','Loading…')));
    const endpoints={plans:'/api/center/plans',timeline:'/api/center/timeline',help:'/api/center/commands',sys:'/api/system?language='+language};
    try{
      const data=await api(endpoints[kind]);if(token!==revision||current!==$('#center-data'))return;
      body.replaceChildren();
      if(kind==='sys')body.append(element('h3',data.message||''));
      const values=data.items||[];
      if(!values.length)body.append(element('p',tr('Nenhum registro.','No records.')));
      for(const item of values){
        const row=element('div','','center-data-row');
        if(kind==='plans'){
          row.append(element('strong','#'+item.id+' · '+item.goal),element('p',item.status+' · '+item.cursor+'/'+item.steps.length));
          const list=element('ul');item.steps.forEach(step=>list.append(element('li',typeof step==='string'?step:JSON.stringify(step))));row.append(list);
          const b=element('button',tr('Revisar no chat','Review in chat'));b.type='button';b.addEventListener('click',()=>execute('plan show '+item.id));row.append(b);
        }else if(kind==='timeline'){
          row.append(element('strong',item.kind+(item.project?' · '+item.project:'')),element('p',item.at+' · '+(item.detail||'')));
        }else if(kind==='help'){
          row.classList.add('center-command-row');
          row.append(element('code',String(item)));if(!String(item).startsWith('Português:'))row.append(helpButton(String(item)));
        }else row.append(element('p',String(item)));
        body.append(row);
      }
    }catch(err){if(token===revision)body.replaceChildren(element('p',err.message));}
  }
  $('#center-data-refresh').addEventListener('click',refreshData);
  $('#language').addEventListener('change',()=>{
    search.placeholder=tr('Pesquisar funções…','Search features…');search.setAttribute('aria-label',search.placeholder);filter();
  });
  search.placeholder=tr('Pesquisar funções…','Search features…');search.setAttribute('aria-label',search.placeholder);
  // Escape is handled before legacy panel listeners so active graphs are disposed exactly once.
  document.addEventListener('keydown',e=>{
    if(menu.classList.contains('hidden')||!$('#help-panel').classList.contains('hidden'))return;
    if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();closeMenu();}
    else if(e.key==='Tab'){
      const targets=[...menu.querySelectorAll('button:not([disabled]),a[href],input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),[tabindex="0"]')].filter(el=>el.getClientRects().length);
      if(!targets.length)return;
      if(e.shiftKey&&document.activeElement===targets[0]){e.preventDefault();targets.at(-1).focus();}
      else if(!e.shiftKey&&document.activeElement===targets.at(-1)){e.preventDefault();targets[0].focus();}
    }
  },true);
})();
