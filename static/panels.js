/* Panels for /health, /hotspots and /ports. Uses element(), language and execute() from app.js. */
function renderPanel(box, panel) {
  const say = (pt, en) => (language === 'pt' ? pt : en);
  const root = element('div', undefined, 'wrapped panel');
  box.append(root);
  const button = (text, className, onClick) => {
    const node = element('button', text, className);
    node.type = 'button';
    node.addEventListener('click', onClick);
    return node;
  };

  if (panel.type === 'health') {
    const ring = element('div', undefined, 'pn-ring');
    ring.style.setProperty('--score', panel.score);
    ring.append(element('b', String(panel.score)));
    ring.setAttribute('role', 'img');
    ring.setAttribute('aria-label', `${panel.score}/100`);
    const list = element('div');
    [...panel.checks].sort((a, b) => a.ok - b.ok || b.points - a.points).forEach(check => {
      const row = element('div', undefined, `pn-check ${check.ok ? 'ok' : 'fail'}`);
      row.append(element('i', check.ok ? '✓' : '✕'), element('span', check.label));
      if (check.ok) row.append(element('small', `${check.points} pts`));
      else {
        const add = button(say(`Virar tarefa (+${check.points})`, `Make a task (+${check.points})`), 'wr-chip', async () => {
          add.disabled = true;
          add.textContent = say('Enviado', 'Sent');
          await execute(`/todo project ${check.tip}`);
        });
        add.title = check.tip;
        row.append(add);
      }
      list.append(row);
    });
    root.append(ring, list);
  }

  if (panel.type === 'hotspots') {
    const periods = element('div', undefined, 'wr-periods');
    [30, 180, 365].forEach(days => {
      const node = button(say(`${days} dias`, `${days} days`), 'wr-period', () => execute(`/hotspots ${days}`));
      node.setAttribute('aria-pressed', String(panel.period === days));
      periods.append(node);
    });
    const maxChanges = Math.max(...panel.files.map(f => f.changes));
    const maxLines = Math.max(1, ...panel.files.map(f => f.lines));
    const maxScore = Math.max(1, panel.files[0].score);
    const map = element('div', undefined, 'pn-map');
    map.append(element('span', say('mais linhas ↑', 'more lines ↑'), 'pn-y'), element('span', say('muda mais →', 'changes more →'), 'pn-x'));
    const detail = element('p', undefined, 'pn-detail');
    const list = element('div', undefined, 'pn-list');
    const dots = [], rows = [];
    const select = index => {
      const file = panel.files[index];
      detail.textContent = say(`${file.path}: ${file.lines} linhas, ${file.changes} mudanças`, `${file.path}: ${file.lines} lines, ${file.changes} changes`);
      [dots, rows].forEach(group => group.forEach((node, i) => node.setAttribute('aria-pressed', String(i === index))));
    };
    panel.files.forEach((file, index) => {
      const dot = button('', 'pn-dot', () => select(index));
      dot.style.left = `${4 + (file.changes / maxChanges) * 92}%`;
      dot.style.bottom = `${6 + (file.lines / maxLines) * 86}%`;
      dot.style.setProperty('--heat', `${25 + Math.round((file.score / maxScore) * 75)}%`);
      dot.title = file.path;
      dot.setAttribute('aria-label', file.path);
      dots.push(dot);
      map.append(dot);
      const row = button('', 'pn-row', () => select(index));
      const bar = element('i');
      bar.style.width = `${(file.score / maxScore) * 100}%`;
      row.append(element('span', file.path), element('small', `${file.changes}× · ${file.lines}`), bar);
      rows.push(row);
      list.append(row);
    });
    root.append(periods, map, detail, list);
    select(0);
  }

  if (panel.type === 'ports') {
    let onlyExposed = false;
    const search = element('input', undefined, 'pn-search');
    search.placeholder = say('Filtrar por porta ou processo', 'Filter by port or process');
    search.setAttribute('aria-label', search.placeholder);
    const exposed = button(say('Só visíveis na rede', 'Network-visible only'), 'wr-chip', () => {
      onlyExposed = !onlyExposed;
      draw();
    });
    const tools = element('div', undefined, 'pn-tools');
    tools.append(search, exposed, button(say('Atualizar', 'Refresh'), 'wr-chip', () => execute('/ports')));
    const grid = element('div', undefined, 'pn-ports');
    const draw = () => {
      exposed.setAttribute('aria-pressed', String(onlyExposed));
      const query = search.value.trim().toLowerCase();
      const found = panel.ports.filter(p => (!onlyExposed || p.exposed) && `${p.port} ${p.process}`.toLowerCase().includes(query));
      grid.replaceChildren(...found.map(p => {
        const card = element('div', undefined, `pn-port${p.exposed ? ' exposed' : ''}`);
        card.append(element('b', String(p.port)), element('span', p.self ? `${p.process} (Scar)` : p.process),
          element('small', [p.pid ? `PID ${p.pid}` : '', p.memory === null ? '' : `${p.memory} MB`].filter(Boolean).join(', ')),
          element('small', p.exposed ? say('Visível na rede', 'Network-visible') : say('Só neste PC', 'This PC only')));
        const actions = element('div');
        const open = element('a', say('Abrir', 'Open'), 'wr-chip');
        open.href = `http://localhost:${p.port}`;
        open.target = '_blank';
        open.rel = 'noopener noreferrer';
        actions.append(open);
        if (p.pid && !p.self) actions.append(button(say('Encerrar', 'Stop'), 'wr-chip', () => execute(`kill ${p.port}`)));
        card.append(actions);
        return card;
      }));
      if (!found.length) grid.append(element('p', say('Nenhuma porta com esse filtro.', 'No port matches.')));
    };
    search.addEventListener('input', draw);
    root.append(tools, grid);
    draw();
  }

  setTimeout(() => {
    const row = root.closest('.chat-row');
    if (row) row.parentElement.scrollTop += row.getBoundingClientRect().top - row.parentElement.getBoundingClientRect().top;
  }, 60);
}
