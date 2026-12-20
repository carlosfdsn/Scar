const spec = {"name": "tarefas", "language": "go", "endpoint": "/api/tarefas", "title": "Minhas tarefas", "fields": [{"name": "titulo", "type": "string", "required": true}, {"name": "concluida", "type": "boolean", "required": false}, {"name": "prioridade", "type": "number", "required": true}], "filters": ["concluida", "prioridade"], "storage": "memory"};
const form = document.querySelector('#create');
const list = document.querySelector('#items');
const status = document.querySelector('#status');
const filters = document.querySelector('#filters');
async function request(url, options) {
 const response = await fetch(url, options);
 if (!response.ok) throw Error(await response.text());
 return response.json();
}
async function refresh() {
 try {
  const query = new URLSearchParams();
  for (const name of spec.filters) { const v = filters.elements[name].value; if (v !== '') query.set(name, v); }
  const rows = await request(spec.endpoint + (query.size ? '?' + query : ''));
  list.replaceChildren();
  for (const row of rows) {
   const item = document.createElement('li');
   item.textContent = spec.fields.map(f => f.name + ': ' + (row[f.name] ?? '—')).join(' · ');
   list.append(item);
  }
  status.textContent = rows.length + ' registro(s) recebidos da API';
 } catch (error) { status.textContent = error.message; }
}
form.onsubmit = async event => {
 event.preventDefault();
 try {
  const row = {};
  for (const f of spec.fields) {
   const input = form.elements[f.name];
   if (!f.required && f.type !== 'boolean' && input.value === '') continue;
   row[f.name] = f.type === 'boolean' ? input.checked : f.type === 'number' ? Number(input.value) : input.value;
  }
  await request(spec.endpoint, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(row)});
  form.reset(); await refresh();
 } catch (error) { status.textContent = error.message; }
};
filters.onsubmit = event => { event.preventDefault(); return refresh(); };
globalThis.luticReady = refresh();
