const EN = {"Ir para o conteúdo": "Skip to content", "O problema": "The problem", "Recursos": "Features", "Como funciona": "How it works", "Ver no GitHub": "View on GitHub", "O ASSISTENTE QUE FICA COM VOCÊ": "THE ASSISTANT THAT STAYS WITH YOU", "Menos cliques.": "Fewer clicks.", "Mais fluxo.": "More flow.", "Encontre arquivos, organize tarefas e avance nos seus projetos em um só lugar. Scar roda no seu computador e guarda suas conversas e preferências por lá.": "Find files, organize tasks and move your projects forward in one place. Scar runs on your computer and keeps your chats and preferences there.", "Baixar o Scar": "Download Scar", "Entender o Scar": "Understand Scar", "Seus dados no seu computador": "Your data on your computer", "Sem conta obrigatória": "No account required", "scar / conversa local": "scar / local chat", "pronto": "ready", "OLÁ, EU SOU O SCAR": "HI, I AM SCAR", "Por onde começamos?": "Where do we start?", "RESULTADO": "RESULT", "Escolha um arquivo no explorador do Scar.": "Pick a file in Scar's explorer.", "▸ projeto/": "▸ project/", "PARA DEVS": "FOR DEVS", "Consulte o estado do repositório selecionado sem sair do Scar.": "Check the selected repository's status without leaving Scar.", "Feito para o seu fluxo": "Made for your flow", "Rodando localmente": "Running locally", "Um lugar para seus comandos": "One place for your commands", "Seu histórico no seu computador": "Your history on your computer", "Windows e Linux": "Windows and Linux", "POR QUE O SCAR EXISTE": "WHY SCAR EXISTS", "O problema.": "The problem.", "E a solução.": "And the solution.", "Pequenas tarefas quebram o foco o tempo todo. O Scar reúne essas operações em uma interface de comandos local.": "Small tasks keep breaking your focus. Scar brings them into one local command interface.", "Arquivos perdidos entre pastas": "Files lost across folders", "Índice local de nomes e busca opcional no conteúdo.": "A local filename index, plus optional content search.", "Terminal, explorador e navegador o tempo todo": "Constant terminal, file manager and browser hopping", "Projetos, comandos Git e ferramentas em uma só interface.": "Projects, Git commands and tools in one interface.", "Tarefas repetidas à mão": "Chores repeated by hand", "Automações por horário, intervalo ou evento de arquivo.": "Automations triggered by time, interval or file events.", "Pendências esquecidas": "Forgotten to-dos", "Tarefas, lembretes, histórico e grafo de conhecimento local.": "Tasks, reminders, history and a local knowledge graph.", "IA paga para comandos previsíveis": "Paid AI for predictable commands", "Regras determinísticas, sem LLM nem API paga obrigatória.": "Deterministic rules, with no LLM or required paid API.", "TUDO NO SEU RITMO": "ALL AT YOUR PACE", "Seu espaço de trabalho,": "Your workspace,", "sem atrito.": "without friction.", "Uma interface simples para as tarefas que interrompem o seu dia.": "A simple interface for the tasks that interrupt your day.", "01 / ENCONTRE": "01 / FIND", "Arquivos à mão": "Files at hand", "Busque nos diretórios que você escolhe e abra o que precisa sem vasculhar pastas.": "Search the directories you choose and open what you need without digging.", "02 / ORGANIZE": "02 / ORGANIZE", "Tarefas e conversas": "Tasks and chats", "Guarde lembretes, retome conversas e mantenha seus próximos passos visíveis.": "Save reminders, resume chats and keep your next steps visible.", "03 / CONTINUE": "03 / CONTINUE", "Projetos em foco": "Projects in focus", "Use comandos Git, edite arquivos de texto e consulte o contexto do seu projeto.": "Run Git commands, edit text files and check your project's context.", "POR DENTRO": "UNDER THE HOOD", "Como funciona.": "How it works.", "Sem caixa-preta.": "No black box.", "Um interpretador determinístico, ferramentas locais e automações explícitas.": "A deterministic parser, local tools and explicit automations.", "Você digita um comando": "You type a command", "Como": "Such as", "ou": "or", "Regras decidem a ação": "Rules pick the action", "O mesmo comando leva sempre à mesma ação. Operações sensíveis pedem confirmação.": "The same command always maps to the same action. Sensitive operations ask for confirmation.", "Tudo parte da sua máquina": "It starts on your machine", "SQLite guarda os dados e o servidor escuta só em": "SQLite stores your data and the server listens only on", ". Web, tradução, Git remoto e Push usam serviços externos quando acionados.": ". Web, translation, remote Git and Push use external services when triggered.", "SEU SCAR COMEÇA AQUI": "YOUR SCAR STARTS HERE", "Escolha seu sistema.": "Choose your system.", "O espaço é seu.": "The space is yours.", "Sem cadastro. Cada pessoa instala o Scar e mantém suas conversas e configurações no próprio computador.": "No sign-up. Everyone installs Scar and keeps chats and settings on their own computer.", "Scar para Windows": "Scar for Windows", "Aplicativo executável, com bandeja e barra rápida.": "An executable app with tray icon and quick bar.", "Baixar Scar.exe": "Download Scar.exe", "Windows 10/11 · versão mais recente": "Windows 10/11 · latest version", "Scar para Linux": "Scar for Linux", "Aplicativo local com interface no navegador. Abra o terminal na pasta extraída e execute": "A local app with a browser interface. Open a terminal in the extracted folder and run", "Baixar para Linux": "Download for Linux", "Linux x86_64 · versão mais recente": "Linux x86_64 · latest version", "Quer conferir o arquivo?": "Want to verify the file?", "Baixe os hashes SHA-256": "Download the SHA-256 hashes", "ou veja": "or see", "todas as versões": "all versions", ". No Linux, extraia com": ". On Linux, extract with", "e execute": "and run", "FEITO PARA FICAR PERTO": "MADE TO STAY CLOSE", "Seu trabalho tem ritmo.": "Your work has a rhythm.", "Scar acompanha.": "Scar keeps up.", "Encontrar meu download": "Find my download", "Um assistente local para o seu dia.": "A local assistant for your day."};
const root = document.documentElement;
const nodes = [];
const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
while (walker.nextNode()) {
  const node = walker.currentNode, key = node.nodeValue.trim();
  if (EN[key]) nodes.push({node, pt: node.nodeValue, en: node.nodeValue.replace(key, () => EN[key])});
}
const read = k => { try { return localStorage.getItem(k); } catch (_) { return null; } };
const save = (k, v) => { try { localStorage.setItem(k, v); } catch (_) { /* Private mode. */ } };
let lang = read('scar-lang') || (navigator.language.startsWith('pt') ? 'pt' : 'en');
let theme = read('scar-theme') || 'dark';
const langButton = document.querySelector('#lang'), themeButton = document.querySelector('#theme');
function render() {
  nodes.forEach(n => { n.node.nodeValue = lang === 'pt' ? n.pt : n.en; });
  root.lang = lang === 'pt' ? 'pt-BR' : 'en';
  root.dataset.theme = theme;
  langButton.textContent = lang === 'pt' ? 'EN' : 'PT';
  langButton.setAttribute('aria-label', lang === 'pt' ? 'Switch to English' : 'Mudar para português');
  themeButton.textContent = theme === 'dark' ? '☀' : '☾';
  themeButton.setAttribute('aria-label', lang === 'pt' ? 'Alternar modo claro/escuro' : 'Toggle light/dark mode');
}
langButton.addEventListener('click', () => { lang = lang === 'pt' ? 'en' : 'pt'; save('scar-lang', lang); render(); });
themeButton.addEventListener('click', () => { theme = theme === 'dark' ? 'light' : 'dark'; save('scar-theme', theme); render(); });
render();

// Animate the original Scar sprite only while this page is visible.
const mascot = document.querySelector('.scar-mascot');
const frames = ['scar-idle.png','scar-working-01.png','scar-working-02.png','scar-working-03.png','scar-working-04.png'];
frames.slice(1).forEach(name => { const image = new Image(); image.src = `assets/${name}`; });
let frameIndex = 0;
setInterval(() => {
  if (document.hidden || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  frameIndex = (frameIndex + 1) % frames.length;
  mascot.src = `assets/${frames[frameIndex]}`;
}, 900);

// Reveal sections once as they enter the viewport.
if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const targets = document.querySelectorAll('.section-heading,.feature-card,.workflow-layout,.download-card,.closing');
  const observer = new IntersectionObserver(entries => entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    entry.target.classList.add('reveal-visible');
    observer.unobserve(entry.target);
  }), {threshold:.12});
  targets.forEach(target => { target.classList.add('reveal-ready'); observer.observe(target); });
}
