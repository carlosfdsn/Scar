/* Interactive dashboard for /wrapped. Uses element(), language and execute() from app.js. */
function renderWrapped(box, data) {
  const pt = language === 'pt';
  const say = (a, b) => (pt ? a : b);
  const locale = pt ? 'pt-BR' : 'en-US';
  const root = element('div', undefined, 'wrapped');
  const filter = { day: null, weekday: null, file: null };
  let shown = 30;

  const key = date => date.toISOString().slice(0, 10);
  const utc = day => new Date(`${day}T00:00:00Z`);
  const pretty = day => utc(day).toLocaleDateString(locale, { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const weekdayOf = commit => (utc(commit.at.slice(0, 10)).getUTCDay() + 6) % 7; // Monday = 0
  const weekdays = pt ? ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'] : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const matches = (commit, skip) =>
    (skip === 'day' || !filter.day || commit.at.startsWith(filter.day)) &&
    (skip === 'weekday' || filter.weekday === null || weekdayOf(commit) === filter.weekday) &&
    (skip === 'file' || !filter.file || commit.files.includes(filter.file));

  const button = (text, className, onClick) => {
    const node = element('button', text, className);
    node.type = 'button';
    node.addEventListener('click', onClick);
    return node;
  };
  const toggle = (name, value) => { filter[name] = filter[name] === value ? null : value; shown = 30; draw(); };

  const periods = element('div', undefined, 'wr-periods');
  [[30, say('30 dias', '30 days')], [90, say('90 dias', '90 days')], [365, say('1 ano', '1 year')]].forEach(([days, label]) => {
    const node = button(label, 'wr-period', () => execute(`/wrapped ${days}`));
    node.setAttribute('aria-pressed', String(data.period === days));
    periods.append(node);
  });

  const stats = element('dl', undefined, 'wr-stats');
  [['commits', data.total], [say('dias ativos', 'active days'), data.active_days],
   [say('maior sequência', 'longest streak'), data.streak], [say('linhas +', 'lines added'), data.added],
   [say('linhas −', 'lines removed'), data.removed]].forEach(([label, value]) => {
    const item = element('div');
    item.append(element('dt', label), element('dd', value.toLocaleString(locale)));
    stats.append(item);
  });

  const body = element('div');
  root.append(periods, stats, body);
  box.append(root);

  function heatmap() {
    const counts = {};
    data.commits.filter(c => matches(c, 'day')).forEach(c => { const d = c.at.slice(0, 10); counts[d] = (counts[d] || 0) + 1; });
    const max = Math.max(1, ...Object.values(counts));
    const now = new Date();
    let end = utc(`${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`);
    // An author in a later timezone can already be on "tomorrow".
    data.commits.forEach(c => { const d = utc(c.at.slice(0, 10)); if (d > end) end = d; });
    const start = new Date(end);
    start.setUTCDate(start.getUTCDate() - Math.min(data.period, 370));
    start.setUTCDate(start.getUTCDate() - (start.getUTCDay() + 6) % 7);

    const scroll = element('div', undefined, 'wr-scroll');
    const grid = element('div', undefined, 'wr-grid');
    let month = -1;
    let column = 1;
    for (const date = new Date(start); date <= end; date.setUTCDate(date.getUTCDate() + 1)) {
      const row = (date.getUTCDay() + 6) % 7;
      if (row === 0 && date.getUTCMonth() !== month) {
        month = date.getUTCMonth();
        const label = element('span', date.toLocaleDateString(locale, { month: 'short', timeZone: 'UTC' }), 'wr-month');
        label.style.gridArea = `1 / ${column}`;
        if (date.getUTCDate() <= 7) grid.append(label); // skip partial months, they overlap
      }
      const day = key(date);
      const count = counts[day] || 0;
      const cell = button('', 'wr-day', () => toggle('day', day));
      cell.style.gridArea = `${row + 2} / ${column}`;
      cell.dataset.level = count ? Math.ceil((count / max) * 4) : 0;
      cell.title = `${pretty(day)}: ${count} commit${count === 1 ? '' : 's'}`;
      cell.setAttribute('aria-label', cell.title);
      cell.setAttribute('aria-pressed', String(filter.day === day));
      cell.disabled = !count && filter.day !== day;
      grid.append(cell);
      if (row === 6) column += 1;
    }
    scroll.append(grid);
    return scroll;
  }

  function weekdayBars() {
    const counts = weekdays.map((_, i) => data.commits.filter(c => matches(c, 'weekday') && weekdayOf(c) === i).length);
    const max = Math.max(1, ...counts);
    const chart = element('div', undefined, 'wr-bars');
    counts.forEach((count, i) => {
      const bar = button('', 'wr-bar', () => toggle('weekday', i));
      const fill = element('i');
      fill.style.height = `${(count / max) * 46}px`;
      bar.setAttribute('aria-pressed', String(filter.weekday === i));
      bar.setAttribute('aria-label', `${weekdays[i]}: ${count} commits`);
      bar.append(element('b', String(count)), fill, element('span', weekdays[i]));
      chart.append(bar);
    });
    return chart;
  }

  function fileChips() {
    const counts = new Map();
    data.commits.filter(c => matches(c, 'file')).forEach(c => c.files.forEach(f => counts.set(f, (counts.get(f) || 0) + 1)));
    const list = element('div', undefined, 'wr-files');
    [...counts].sort((a, b) => b[1] - a[1]).slice(0, 6).forEach(([file, count]) => {
      const chip = button(`${file}  ${count}×`, 'wr-chip', () => toggle('file', file));
      chip.setAttribute('aria-pressed', String(filter.file === file));
      list.append(chip);
    });
    return list;
  }

  function commitList() {
    const found = data.commits.filter(c => matches(c));
    const wrap = element('div');
    const head = element('div', undefined, 'wr-listhead');
    head.append(element('strong', `${found.length} commit${found.length === 1 ? '' : 's'}`));
    if (filter.day || filter.weekday !== null || filter.file) {
      head.append(button(say('Limpar filtros', 'Clear filters'), 'wr-chip', () => {
        Object.assign(filter, { day: null, weekday: null, file: null }); shown = 30; draw();
      }));
    }
    const list = element('div', undefined, 'wr-commits');
    let current = '';
    found.slice(0, shown).forEach(commit => {
      const day = commit.at.slice(0, 10);
      if (day !== current) { current = day; list.append(element('h4', pretty(day))); }
      const details = element('details');
      const summary = element('summary');
      const text = element('span', undefined, 'wr-subject');
      text.append(element('b', commit.subject), element('small', `${commit.author}, ${commit.at.slice(11, 16)}`));
      const hash = button(commit.hash, 'wr-hash', async event => {
        event.preventDefault();
        try {
          await navigator.clipboard.writeText(commit.hash);
          hash.textContent = say('copiado', 'copied');
        } catch (_) { hash.textContent = commit.hash; }
        setTimeout(() => { hash.textContent = commit.hash; }, 1200);
      });
      hash.title = say('Copiar hash', 'Copy hash');
      summary.append(text, element('span', `+${commit.added}`, 'wr-add'), element('span', `−${commit.removed}`, 'wr-del'), hash);
      const files = element('ul');
      commit.files.forEach(file => files.append(element('li', file)));
      details.append(summary, files);
      list.append(details);
    });
    if (!found.length) list.append(element('p', say('Nenhum commit com esses filtros.', 'No commits match these filters.')));
    if (found.length > shown) list.append(button(say('Mostrar mais', 'Show more'), 'wr-chip', () => { shown += 30; draw(); }));
    wrap.append(head, list);
    return wrap;
  }

  function draw() {
    const left = body.querySelector('.wr-scroll')?.scrollLeft;
    body.replaceChildren(heatmap(), weekdayBars(), fileChips(), commitList());
    if (data.total > data.commits.length) {
      body.append(element('small', say('Gráficos e lista usam os 500 commits mais recentes.', 'Charts and list use the latest 500 commits.')));
    }
    const scroll = body.querySelector('.wr-scroll');
    requestAnimationFrame(() => { scroll.scrollLeft = left ?? scroll.scrollWidth; });
  }
  draw();
  // The chat scrolls to the end of new replies; a dashboard should start at its top.
  setTimeout(() => {
    const row = root.closest('.chat-row');
    if (row) row.parentElement.scrollTop += row.getBoundingClientRect().top - row.parentElement.getBoundingClientRect().top;
  }, 60);
}
