const root = document.documentElement;
const langButton = document.querySelector('#lang');
const themeButton = document.querySelector('#theme');
const texts = [...document.querySelectorAll('[data-en]')].map(el => ({ el, pt: el.innerHTML, en: el.dataset.en }));
const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
const save = (key, value) => { try { localStorage.setItem(key, value); } catch { /* modo privado */ } };
const systemDark = matchMedia('(prefers-color-scheme: dark)');
let lang = read('scar-lang') || (navigator.language.startsWith('pt') ? 'pt' : 'en');

const isDark = () => root.dataset.theme ? root.dataset.theme === 'dark' : systemDark.matches;

function render() {
  texts.forEach(({ el, pt, en }) => { el.innerHTML = lang === 'pt' ? pt : en; });
  root.lang = lang === 'pt' ? 'pt-BR' : 'en';
  // Cada botão mostra a opção para a qual ele muda.
  langButton.textContent = lang === 'pt' ? 'EN' : 'PT';
  langButton.setAttribute('aria-label', lang === 'pt' ? 'Switch to English' : 'Mudar para português');
  themeButton.textContent = isDark() ? '☀' : '☾';
  themeButton.setAttribute('aria-label', lang === 'pt'
    ? (isDark() ? 'Ativar modo claro' : 'Ativar modo escuro')
    : (isDark() ? 'Switch to light mode' : 'Switch to dark mode'));
}

langButton.addEventListener('click', () => { lang = lang === 'pt' ? 'en' : 'pt'; save('scar-lang', lang); render(); });
themeButton.addEventListener('click', () => { root.dataset.theme = isDark() ? 'light' : 'dark'; save('scar-theme', root.dataset.theme); render(); });
systemDark.addEventListener('change', render);
render();
