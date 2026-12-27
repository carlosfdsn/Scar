/* In-app file explorer and confirmed editor. Existing path permissions remain on the server. */
let editCurrent = null;
let editListing = null;
let editToken = null;

function editStatus(message, error = false) {
  const node = $('#edit-status');
  node.textContent = message;
  node.classList.toggle('error', error);
}

function editHasChanges() {
  return editCurrent && $('#edit-content').value !== editCurrent.content;
}

function editCanLeave() {
  return !editHasChanges() || window.confirm('Descartar as alterações não salvas?');
}

function editClose() {
  if (!editCanLeave()) return;
  $('#edit-panel').classList.add('hidden');
  editToken = null;
  $('#edit-preview').classList.add('hidden');
}

function editRenderListing() {
  if (!editListing) return;
  const filter = $('#edit-filter').value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  $('#edit-path').textContent = editListing.path;
  $('#edit-up').disabled = !editListing.parent;
  const roots = $('#edit-roots'); roots.replaceChildren();
  editListing.roots.forEach(root => {
    const button = element('button', root.name, 'edit-root'); button.type = 'button';
    button.title = root.path;
    button.classList.toggle('active', editListing.path === root.path);
    button.addEventListener('click', () => editBrowse(root.path));
    roots.append(button);
  });
  const list = $('#edit-files'); list.replaceChildren();
  const entries = [
    ...editListing.directories.map(item => ({...item, folder:true})),
    ...editListing.files.map(item => ({...item, folder:false})),
  ].filter(item => item.name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().includes(filter));
  if (!entries.length) list.append(element('p', 'Nenhum arquivo ou pasta encontrado.', 'edit-empty'));
  entries.forEach(item => {
    const button = element('button', `${item.folder ? '▸' : '□'}  ${item.name}`, 'edit-entry');
    button.type = 'button'; button.title = item.path;
    button.classList.toggle('selected', !!editCurrent && editCurrent.path === item.path);
    button.addEventListener('click', () => item.folder ? editBrowse(item.path) : editOpenFile(item.path));
    list.append(button);
  });
}

async function editBrowse(path = '') {
  if (!editCanLeave()) return;
  try {
    editStatus('Carregando arquivos…');
    const listing = await api('/api/edit/browse' + (path ? `?path=${encodeURIComponent(path)}` : ''));
    editListing = listing;
    editCurrent = null; editToken = null;
    $('#edit-file-name').textContent = 'Escolha um arquivo';
    $('#edit-file-path').textContent = '';
    $('#edit-content').value = '';
    $('#edit-content').disabled = true;
    $('#edit-review').disabled = true;
    $('#edit-preview').classList.add('hidden');
    editRenderListing(); editStatus('Selecione um arquivo de código ou texto.');
  } catch (error) { editStatus(error.message, true); }
}

async function editOpenFile(path, provided = null) {
  if (!editCanLeave()) return;
  try {
    editStatus('Abrindo arquivo…');
    const file = provided || await api(`/api/edit/file?path=${encodeURIComponent(path)}`);
    editCurrent = file; editToken = null;
    $('#edit-file-name').textContent = file.path.split(/[\\/]/).at(-1);
    $('#edit-file-path').textContent = file.path;
    $('#edit-content').value = file.content;
    $('#edit-content').disabled = false;
    $('#edit-review').disabled = false;
    $('#edit-preview').classList.add('hidden');
    editRenderListing(); editStatus('Edite o texto e revise as alterações antes de salvar.');
    $('#edit-content').focus();
  } catch (error) { editStatus(error.message, true); }
}

async function openEditExplorer(initial = null) {
  $('#edit-panel').classList.remove('hidden');
  $('#edit-filter').value = '';
  const folder = initial ? initial.path.replace(/[\\/][^\\/]+$/, '') : '';
  await editBrowse(folder);
  if (initial) await editOpenFile(initial.path, initial);
  else $('#edit-filter').focus();
}

$('#edit-open').addEventListener('click', () => openEditExplorer());
$('#edit-close').addEventListener('click', editClose);
$('#edit-panel').addEventListener('click', event => { if (event.target.id === 'edit-panel') editClose(); });
$('#edit-filter').addEventListener('input', editRenderListing);
$('#edit-content').addEventListener('input', () => {
  editToken = null;
  $('#edit-preview').classList.add('hidden');
});
$('#edit-up').addEventListener('click', () => { if (editListing?.parent) editBrowse(editListing.parent); });
$('#edit-review').addEventListener('click', async () => {
  if (!editCurrent) return;
  try {
    const response = await api('/api/edit/preview', {
      path:editCurrent.path, content:$('#edit-content').value, sha256:editCurrent.sha256,
    });
    editToken = response.confirm;
    $('#edit-diff').textContent = response.output;
    $('#edit-preview').classList.remove('hidden');
    editStatus('Revise o diff e confirme para salvar.');
  } catch (error) { editStatus(error.message, true); }
});
$('#edit-apply').addEventListener('click', async () => {
  if (!editToken) return;
  const token = editToken; editToken = null;
  $('#edit-apply').disabled = true;
  try {
    const result = await api('/api/confirm', {token});
    if (!result.ok) throw new Error(result.message);
    const path = editCurrent.path;
    editCurrent = null;
    await editOpenFile(path);
    editStatus('Arquivo salvo. Use /edit undo para desfazer.');
  } catch (error) { editStatus(error.message, true); }
  finally { $('#edit-apply').disabled = false; }
});
$('#edit-cancel-preview').addEventListener('click', () => {
  editToken = null;
  $('#edit-preview').classList.add('hidden');
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !$('#edit-panel').classList.contains('hidden')) {
    event.stopImmediatePropagation(); editClose();
  }
}, true);
