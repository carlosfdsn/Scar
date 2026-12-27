const tutorial = document.querySelector('#tutorial');
const slides = [
  {symbol:'✦', kicker:'BEM-VINDO', title:'Seu Scar começa aqui.', description:'Este site apresenta e distribui o Scar. O aplicativo será seu, no seu computador, com conversas e configurações locais.', tags:['Sem conta obrigatória','Dados locais']},
  {symbol:'↓', kicker:'PASSO 01', title:'Baixe para seu sistema.', description:'Escolha o download para Windows ou Linux. No Windows, abra Scar.exe. No Linux, extraia o arquivo e execute ./Scar.', tags:['Windows','Linux x86_64']},
  {symbol:'⌘', kicker:'PASSO 02', title:'Abra sua interface.', description:'O Scar inicia um servidor apenas no seu computador e abre a interface em 127.0.0.1:8765. Você pode fechar e voltar quando quiser.', tags:['127.0.0.1:8765','Só no seu computador']},
  {symbol:'↗', kicker:'PASSO 03', title:'Dê o primeiro comando.', description:'Digite ajuda para conhecer os comandos. Experimente /todo para tarefas, /edit para escolher um arquivo ou /web para pesquisar fontes.', tags:['ajuda','/todo','/edit','/web']},
];
let currentSlide = 0;
let previousFocus = null;
function renderSlide() {
  const slide = slides[currentSlide];
  document.querySelector('#tutorial-count').textContent = `${String(currentSlide + 1).padStart(2,'0')} / 04`;
  document.querySelector('#tutorial-progress').style.width = `${(currentSlide + 1) * 25}%`;
  document.querySelector('#tutorial-symbol').textContent = slide.symbol;
  document.querySelector('#tutorial-kicker').textContent = slide.kicker;
  document.querySelector('#tutorial-title').textContent = slide.title;
  document.querySelector('#tutorial-description').textContent = slide.description;
  document.querySelector('#tutorial-extra').replaceChildren(...slide.tags.map(label => {
    const tag = document.createElement('span'); tag.textContent = label; return tag;
  }));
  document.querySelector('#tutorial-back').disabled = currentSlide === 0;
  document.querySelector('#tutorial-next').innerHTML = currentSlide === slides.length - 1 ? 'Ver downloads <span aria-hidden="true">→</span>' : 'Próximo <span aria-hidden="true">→</span>';
}
function openTutorial() {
  previousFocus = document.activeElement;
  currentSlide = 0;
  renderSlide();
  tutorial.hidden = false;
  document.body.classList.add('tutorial-open');
  document.querySelector('.tutorial-close').focus();
  try { localStorage.setItem('scar-site-tutorial-seen', '1'); } catch (_) { /* Private mode. */ }
}
function closeTutorial() {
  tutorial.hidden = true;
  document.body.classList.remove('tutorial-open');
  if (previousFocus && typeof previousFocus.focus === 'function') previousFocus.focus();
}
document.querySelectorAll('[data-open-tutorial]').forEach(button => button.addEventListener('click', openTutorial));
document.querySelectorAll('[data-close-tutorial]').forEach(button => button.addEventListener('click', closeTutorial));
document.querySelector('#tutorial-back').addEventListener('click', () => { if (currentSlide > 0) { currentSlide--; renderSlide(); } });
document.querySelector('#tutorial-next').addEventListener('click', () => {
  if (currentSlide < slides.length - 1) { currentSlide++; renderSlide(); }
  else { closeTutorial(); document.querySelector('#downloads').scrollIntoView({behavior:'smooth'}); }
});
document.addEventListener('keydown', event => {
  if (tutorial.hidden) return;
  if (event.key === 'Escape') closeTutorial();
  if (event.key === 'Tab') {
    const focusable = [...tutorial.querySelectorAll('button:not([disabled])')];
    const first = focusable[0], last = focusable.at(-1);
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
  }
});
let seen = false;
try { seen = localStorage.getItem('scar-site-tutorial-seen') === '1'; } catch (_) { /* Private mode. */ }
if (!seen) window.addEventListener('load', () => setTimeout(openTutorial, 700), {once:true});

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
