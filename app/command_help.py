"""Per-command usage guide. Nothing is executed.

Examples use real names from this computer when there is a matching file,
folder or process.
"""

from __future__ import annotations

import getpass
import os
import platform
import tempfile
from pathlib import Path

import psutil

from skills import ROUTES
from .actions import ARCHIVES
from .locale import current_language

# topic: (purpose pt, how to use pt, purpose en, how to use en)
TOPICS = {
    'undo': ('Desfazer o último lote de movimentações de arquivos.', 'Digite undo, revise e confirme.', 'Undo the latest file move batch.', 'Type undo, review and confirm.'),
    'timeline': ('Consultar o histórico persistente de categorias de comandos.', 'Digite timeline.', 'Review the persistent command category history.', 'Type timeline.'),
    'context': ('Ver sugestões baseadas em tarefas e atividades recentes.', 'Digite context.', 'See suggestions from recent tasks and activity.', 'Type context.'),
    'knowledge': ('Visualizar relações entre arquivos, projetos, tarefas e memórias.', 'Digite knowledge.', 'View the local knowledge graph.', 'Type knowledge.'),
    'plan': ('Criar e executar planos determinísticos para preparar, revisar ou copiar projetos.', 'Digite plan backup | caminho; depois plan run ID e confirme.', 'Create and execute deterministic project plans.', 'Type plan backup | path; then plan run ID and confirm.'),
    'plans': ('Listar planos persistentes.', 'Digite plans.', 'List persistent plans.', 'Type plans.'),
    'extension': ('Executar uma skill declarativa habilitada.', 'Abra Skills locais, revise e habilite; digite extension run nome.', 'Execute an enabled declarative extension.', 'Review and enable a local skill; type extension run name.'),
    'dev': ('Consultar projetos, dependências, testes e servidores locais.', 'Use dev status, dev deps, dev test, dev servers ou dev server start static 8000.', 'Inspect projects, dependencies, tests and local servers.', 'Use dev status, dev deps, dev test, dev servers or dev server start static 8000.'),
    'find-content': ('Pesquisar palavras em arquivos locais.', 'Digite find content texto. Para índice completo, use index content caminho.', 'Search text in local files.', 'Type find content text. Use index content path for opt-in indexing.'),
    'index-content': ('Indexar o conteúdo de uma pasta local com FTS5.', 'Digite index content caminho absoluto.', 'Index content in an explicitly selected folder.', 'Type index content absolute path.'),
    'unindex-content': ('Excluir conteúdo indexado de uma pasta.', 'Digite unindex content caminho absoluto.', 'Remove indexed content for a folder.', 'Type unindex content absolute path.'),

    'sys': ('Acompanhar o desempenho do computador: CPU, RAM, disco e os 5 processos que mais usam memória. É o primeiro comando a usar quando o computador fica lento: mostra quanto está em uso e quem está consumindo.', 'Digite sys (ou sistema, ou pc) e aperte Enter. Os valores se atualizam sozinhos. Use Pausar para congelar, Retomar para continuar e Parar para encerrar.', 'Watching how the computer is doing: CPU, RAM, disk and the 5 processes using the most memory. Start here when the computer feels slow: it shows what is in use and who is using it.', 'Type sys and press Enter. Values refresh on their own. Use Pause to freeze, Resume to continue and Stop to end.'),
    'status': ('Ver rapidamente se o computador está sobrecarregado, em uma linha. É uma foto do momento: não lista processos e não se atualiza sozinho.', 'Digite status (ou estado) e aperte Enter. Para acompanhar ao vivo, use sys.', 'A one-line check of whether the computer is overloaded. A snapshot: it lists no processes and does not refresh.', 'Type status and press Enter. For a live view, use sys.'),
    'unzip-open': ('Extrair o último ZIP ou TAR baixado e já abrir a pasta. Junta duas etapas em uma, útil logo depois de um download.', 'Baixe o arquivo para Downloads, digite o comando e aperte Enter.', 'Extracting the last downloaded ZIP or TAR and opening the folder. Two steps in one, handy right after a download.', 'Download the file to Downloads, type the command and press Enter.'),
    'unzip': ('Extrair arquivos ZIP ou TAR para uma pasta ao lado. RAR não é aceito. O arquivo original continua no lugar.', 'Digite unzip seguido do nome do arquivo, ou unzip recent para o mais novo de Downloads. Se a pasta já existir, o Scar pede confirmação.', 'Extracting ZIP or TAR archives next to the file. RAR is not supported. The original archive stays where it is.', 'Type unzip and the file name, or unzip recent for the newest one in Downloads. Scar asks before replacing a folder.'),
    'zip': ('Juntar uma pasta em um único arquivo .zip para enviar ou guardar. A pasta original não é alterada.', 'Digite zip seguido do nome ou caminho da pasta. O .zip é criado ao lado dela.', 'Packing a folder into one .zip to send or store. The original folder is not changed.', 'Type zip and the folder name or path. The .zip is created next to it.'),
    'backup': ('Guardar uma cópia datada de um projeto antes de mexer nele. Como o nome leva data e hora, uma cópia não sobrescreve a outra.', 'Digite backup seguido do nome da pasta. O arquivo vai para a pasta de backups.', 'Keeping a dated copy of a project before changing it. Names carry date and time, so copies do not overwrite each other.', 'Type backup and the folder name. The file goes to the backups folder.'),
    'open': ('Abrir um arquivo, pasta ou programa sem procurar no computador. O Scar procura o nome nas pastas configuradas, então não precisa saber o caminho.', 'Digite open (ou abrir) seguido do nome. Também aceita code e terminal. Se houver vários resultados, escolha um.', 'Opening a file, folder or program without hunting for it. Scar searches configured folders, so the path is not needed.', 'Type open and the name. code and terminal also work. If several match, pick one.'),
    'organize': ('Arrumar a pasta Downloads em Images, Archives, Installers e Docs. Só mexe nos arquivos soltos; as subpastas ficam como estão.', 'Digite o comando, confira a quantidade de arquivos e clique em Confirmar.', 'Tidying Downloads into Images, Archives, Installers and Docs. Only loose files move; subfolders stay as they are.', 'Type the command, check the file count and click Confirm.'),
    'largest': ('Descobrir o que está ocupando espaço em uma pasta. Não apaga nada, apenas mostra, para você decidir o que remover.', 'Digite largest (ou maiores) seguido do nome da pasta.', 'Finding what takes up space in a folder. Nothing is deleted; you decide what to remove.', 'Type largest and the folder name.'),
    'clean-temp': ('Liberar espaço apagando arquivos temporários. Arquivos em uso por programas abertos são ignorados.', 'Feche outros programas, digite o comando e clique em Confirmar. A exclusão não passa pela Lixeira.', 'Freeing space by deleting temporary files. Files in use are skipped.', 'Close other programs, type the command and click Confirm. Deletion skips the Recycle Bin.'),
    'clean-cache': ('Liberar espaço apagando a pasta .cache do seu usuário. Os programas podem recriar o cache e ficar mais lentos na primeira abertura.', 'Digite o comando e clique em Confirmar. A exclusão não passa pela Lixeira.', "Freeing space by deleting your user's .cache folder. Programs may rebuild the cache and start slower once.", 'Type the command and click Confirm. Deletion skips the Recycle Bin.'),
    'empty-trash': ('Liberar o espaço ocupado pela Lixeira do Windows. Confira a Lixeira antes, caso tenha algo que ainda queira recuperar.', 'Digite o comando (ou esvaziar lixeira) e clique em Confirmar. Não dá para desfazer.', 'Freeing the space used by the Windows Recycle Bin. Check the bin first for anything you may still want.', 'Type the command and click Confirm. It cannot be undone.'),
    'watch': ('Fazer a busca do Scar enxergar uma pasta que ele ainda não conhece. A escolha fica salva para as próximas vezes.', 'Digite watch (ou assistir) seguido do caminho completo da pasta.', "Making Scar's search see a folder it does not know yet. The choice is saved for next time.", 'Type watch and the full folder path.'),
    'rename': ('Padronizar nomes de arquivos: minúsculas e hífens no lugar de espaços. Ajuda a evitar problemas em sites, scripts e terminais.', 'Digite batch rename e a pasta, confira a quantidade e clique em Confirmar.', 'Normalizing file names: lowercase, hyphens instead of spaces. Helps avoid trouble in sites, scripts and terminals.', 'Type batch rename and the folder, check the count and click Confirm.'),
    'ports': ('Saber qual programa está usando cada porta de rede. Útil quando um servidor avisa que a porta já está ocupada.', 'Digite ports (ou portas) e aperte Enter. O PID identifica o processo.', 'Seeing which program uses each network port. Useful when a server says a port is taken.', 'Type ports and press Enter. The PID identifies the process.'),
    'kill': ('Fechar um programa travado ou liberar uma porta ocupada. Se vários processos tiverem o mesmo nome, o Scar apenas lista, sem encerrar.', 'Digite kill seguido do nome do processo ou do número da porta e clique em Confirmar. Trabalho não salvo pode ser perdido.', 'Closing a stuck program or freeing a busy port. If several processes match, Scar only lists them.', 'Type kill and the process name or port number, then Confirm. Unsaved work may be lost.'),
    'git-init': ('Reinicializar o Git do projeto ativo.', 'Selecione um projeto Git válido em Projetos e digite git init.', 'Reinitialize Git in the active project.', 'Select a valid Git project in Projects and type git init.'),
    'git-status': ('Ver o que mudou no projeto ativo. É só leitura, pode usar à vontade.', 'Selecione o projeto em Projetos e digite git status.', 'See what changed in the active project. Read-only, safe to use any time.', 'Select the project in Projects and type git status.'),
    'git-pull': ('Trazer as novidades do repositório remoto para o projeto ativo.', 'Digite git pull e confirme. O Scar usa --ff-only.', 'Bring remote changes into the active project.', 'Type git pull and confirm. Scar uses --ff-only.'),
    'git-commit': ('Salvar as alterações no histórico local do projeto ativo.', 'Digite git commit. Para escolher a mensagem, acrescente --message e o texto entre aspas. Revise e confirme.', 'Save changes to the active project local history.', 'Type git commit. Add --message and quoted text to set the message. Review and confirm.'),
    'git-diff': ('Comparar alterações no projeto ativo.', 'Selecione um projeto em Projetos e digite git diff.', 'Compare changes in the active project.', 'Select a project in Projects and type git diff.'),
    'git-log': ('Consultar o histórico do projeto ativo.', 'Selecione um projeto em Projetos e digite git log.', 'View the active project history.', 'Select a project in Projects and type git log.'),
    'git-push': ('Enviar commits do projeto ativo ao remoto.', 'Selecione um projeto em Projetos e digite git push.', 'Push active project commits to its remote.', 'Select a project in Projects and type git push.'),
    'new': ('Criar um projeto Python, Go, Rust ou JavaScript com estrutura inicial.', 'Digite new python, new go, new rust ou new javascript e o nome. Python requer uv.', 'Create a starter project for Python, Go, Rust or JavaScript.', 'Type new python, new go, new rust or new javascript and a name. Python requires uv.'),
    'password': ('Criar uma senha forte e aleatória. A senha não aparece na tela nem fica no histórico do Scar.', 'Digite password (ou senha); opcionalmente informe de 12 a 128 caracteres. Depois é só colar.', 'Making a strong random password. The password is not shown or kept in history.', 'Type password, optionally with a length from 12 to 128. Then paste it.'),
    'clip': ('Trabalhar com o texto copiado: ver histórico, formatar JSON, juntar linhas ou converter Base64. O resultado transformado substitui o que estava copiado.', 'Copie o texto, digite clip e a operação (json, oneline, base64 encode ou base64 decode) e cole o resultado.', 'Working with copied text: history, JSON formatting, joining lines or Base64. The transformed result replaces the clipboard.', 'Copy the text, type clip and the operation (json, oneline, base64 encode or base64 decode), then paste.'),
    'qr': ('Passar um link ou texto para o celular. A imagem é gerada no próprio computador.', 'Digite qr seguido do texto e leia o código com a câmera.', 'Sending a link or text to your phone. The image is generated locally.', 'Type qr and the text, then scan the code.'),
    'convert': ('Trocar o formato de imagens e tabelas. Não precisa de sites de conversão, seu arquivo não sai do computador.', 'Digite convert, o arquivo, to e o formato. O original é mantido.', 'Changing the format of images and tables. No conversion sites: the file stays on this computer.', 'Type convert, the file, to and the format. The original is kept.'),
    'note': ('Guardar uma informação para consultar depois. As notas também entram na busca da memória.', 'Digite note (ou nota) seguido do texto. Veja com notes.', 'Keeping information for later. Notes are also searchable in memory.', 'Type note and the text. Read it back with notes.'),
    'remind': ('Receber um aviso daqui a algum tempo, até 24 horas. Os lembretes persistem se o Scar for fechado.', 'Digite remind (ou lembrar), o tempo (30s, 10m ou 1h) e o texto. O Scar precisa ficar aberto.', 'Getting an alert after a while, up to 24 hours. Reminders persist when Scar closes.', 'Type remind, the delay (30s, 10m or 1h) and the text. Scar must stay open.'),
    'search': ('Pesquisar no Google, YouTube ou GitHub direto pelo Scar. Economiza abrir o navegador, o site e digitar lá.', 'Digite google, yt ou gh seguido do que procura. O navegador abre com a busca.', 'Searching Google, YouTube or GitHub from Scar. Saves opening the browser and the site first.', 'Type google, yt or gh and your query. The browser opens.'),
    'docs': ('Abrir a documentação oficial de uma tecnologia. Leva direto à fonte oficial, sem anúncios ou tutoriais desatualizados.', 'Digite docs seguido de fastapi, go, javascript, mdn, playwright, python, react ou uv.', 'Opening official documentation. Goes straight to the official source.', 'Type docs and fastapi, go, javascript, mdn, playwright, python, react or uv.'),
    'ip': ('Saber o endereço do computador na rede local e na internet. O local serve para acessar dentro da sua rede; o público é como a internet vê você.', 'Digite ip e aperte Enter. O endereço público é consultado no api.ipify.org.', "Finding this computer's local and internet address. Local is for your network; public is how the internet sees you.", 'Type ip and press Enter. The public address comes from api.ipify.org.'),
    'ping': ('Testar se um endereço responde. Ajuda a separar problema no site de problema na sua conexão.', 'Digite ping seguido de um site ou IP.', 'Testing whether a host replies. Helps tell a site problem from a connection problem.', 'Type ping and a site or IP.'),
    'alias': ('Encurtar comandos que você usa muito. O atalho fica salvo e aceita argumentos depois dele.', 'Digite alias, o nome curto, = e o comando.', 'Shortening commands you use often. The alias is saved and accepts arguments after it.', 'Type alias, the short name, = and the command.'),
    'aliases': ('Consultar os atalhos já criados. Já vêm prontos: github e youtube.', 'Digite aliases e aperte Enter.', 'Checking saved aliases. github and youtube come built in.', 'Type aliases and press Enter.'),
    'notes': ('Reler suas últimas anotações. Mostra as 20 mais recentes.', 'Digite notes (ou notas) e aperte Enter.', 'Reading your latest notes. Shows the 20 newest.', 'Type notes and press Enter.'),
    'remember': ('Achar algo que você anotou ou pesquisou. Procura pelo conteúdo, não só pelo título.', 'Digite remember (ou memoria) seguido de uma palavra.', 'Finding something you noted or researched. Searches the content, not just titles.', 'Type remember and a word.'),
    'find': ('Localizar um arquivo ou pasta pelo nome. Aceita só um pedaço do nome.', 'Digite find (ou encontrar) seguido de parte do nome.', 'Locating a file or folder by name. A partial name is enough.', 'Type find and part of the name.'),
    'calc': ('Fazer contas sem abrir a calculadora. Entende apenas números e operadores, sem letras nem unidades.', 'Digite calc e a conta. Aceita + - * / // % ** e parênteses.', 'Doing math without opening a calculator. Numbers and operators only, no letters or units.', 'Type calc and the expression. Supports + - * / // % ** and parentheses.'),
    'hash': ('Conferir se um arquivo é idêntico ao original. Se uma única letra do arquivo mudar, o resultado muda por completo.', 'Digite hash (ou resumo) e o arquivo, depois compare o SHA-256 com o publicado.', 'Checking that a file matches the original. One changed byte gives a completely different result.', 'Type hash and the file, then compare the SHA-256 with the published one.'),
    'help': ('Descobrir o que o Scar sabe fazer. Cada item da lista tem seu próprio guia.', 'Digite help, ajuda ou menu. Toque no ? de cada item.', 'Finding out what Scar can do. Every listed item has its own guide.', 'Type help or menu. Tap the ? on any item.'),
    '/todo': ('Controlar suas tarefas locais. As tarefas ficam salvas no computador, mesmo depois de fechar.', 'Digite /todo para listar, /todo e um texto para criar; done, edit e rem com o número da tarefa para concluir, editar ou remover.', 'Managing local tasks. Tasks are saved locally, even after closing.', 'Type /todo to list, /todo and text to create; done, edit and rem with the task number to complete, edit or remove.'),
    '/inspect': ('Entender a estrutura de um arquivo sem executá-lo. Em Python mostra classes e funções; em Markdown, as seções; em JSON, as chaves.', 'Digite /inspect seguido do arquivo, que deve estar nas pastas configuradas.', "Understanding a file's structure without running it. Python shows classes and functions; Markdown, sections; JSON, keys.", 'Type /inspect and a file in a configured folder.'),
    '/web': ('Responder uma pergunta com fontes da internet. Não usa IA: seleciona trechos das próprias páginas.', 'Digite /web seguido da pergunta. Os links das fontes vêm junto.', 'Answering a question with web sources. No AI: it picks passages from the pages.', 'Type /web and your question. Source links are included.'),
    '/compare': ('Comparar dois temas lado a lado. Cada lado é pesquisado separadamente, sem misturar fontes.', 'Digite /compare, o primeiro tema, a barra vertical | e o segundo.', 'Comparing two topics side by side. Each side is researched separately.', 'Type /compare, the first topic, a | and the second.'),
    '/browser': ('Extrair informações ou capturar a tela de uma página. Apenas lê a página, não preenche nem clica em nada.', 'Digite /browser, a ação (title, text, links ou screenshot) e a URL.', 'Extracting information or a screenshot from a page. Read-only: it fills and clicks nothing.', 'Type /browser, the action (title, text, links or screenshot) and the URL.'),
    '/create-graph': ('Visualizar um tema ou projeto como um mapa. Com uma pasta, mostra como arquivos e imports se relacionam.', 'Digite /create-graph seguido de um tema ou pasta. Dá para baixar o vault do Obsidian.', 'Seeing a topic or project as a map. With a folder, it shows how files and imports connect.', 'Type /create-graph and a topic or folder. An Obsidian vault can be downloaded.'),
}

# (command, pt, en). An example is skipped when this computer has nothing for a {token}.
EXAMPLES = {
    'undo': [],
    'timeline': [],
    'context': [],
    'knowledge': [],
    'plan': [],
    'plans': [],
    'extension': [],
    'dev': [],
    'find-content': [],
    'index-content': [],
    'unindex-content': [],

    'sys': [
        ('sys', 'Abre o monitor ao vivo.', 'Opens the live monitor.'),
        ('sistema', 'Mesma coisa, em português.', 'Same thing, Portuguese name.'),
        ('pc', 'A forma mais curta.', 'The shortest form.'),
    ],
    'status': [
        ('status', 'CPU, RAM e disco em uma linha.', 'CPU, RAM and disk in one line.'),
        ('estado', 'Mesma coisa, em português.', 'Same thing, Portuguese name.'),
    ],
    'unzip-open': [
        ('unzip recent && open', 'Extrai o mais novo de Downloads e abre a pasta.', 'Extracts the newest download and opens it.'),
        ('descompactar recente && open', 'Mesma ação, em português.', 'Same, in Portuguese.'),
    ],
    'unzip': [
        ('unzip recent', 'Extrai o compactado mais novo de Downloads.', 'Extracts the newest archive in Downloads.'),
        ('unzip {archive}', 'Extrai este arquivo, que está no seu computador.', 'Extracts this file from your computer.'),
        ('descompactar recente', 'O primeiro exemplo em português.', 'The first example in Portuguese.'),
    ],
    'zip': [
        ('zip {folder}', 'Cria o .zip desta pasta ao lado dela.', 'Creates a .zip next to this folder.'),
        ('compactar {folder}', 'Mesma ação, em português.', 'Same, in Portuguese.'),
        ('zip {downloads}', 'Compacta a pasta Downloads inteira; pode demorar.', 'Zips all of Downloads; may take a while.'),
    ],
    'backup': [
        ('backup {folder}', 'Guarda uma cópia datada desta pasta.', 'Saves a dated copy of this folder.'),
        ('copia {folder}', 'Mesma ação, em português.', 'Same, in Portuguese.'),
    ],
    'open': [
        ('open {folder}', 'Abre esta pasta no explorador.', 'Opens this folder.'),
        ('open code', 'Abre o VS Code, se estiver instalado.', 'Opens VS Code if installed.'),
        ('open terminal', 'Abre um terminal novo.', 'Opens a new terminal.'),
        ('abrir {file}', 'Abre este arquivo no programa padrão.', 'Opens this file in its default program.'),
    ],
    'organize': [
        ('organize downloads', 'Mostra quantos arquivos serão movidos e pede confirmação.', 'Shows how many files will move and asks.'),
        ('organizar downloads', 'Mesma ação, em português.', 'Same, in Portuguese.'),
    ],
    'largest': [
        ('largest {downloads}', 'Os maiores arquivos dos seus Downloads.', 'Biggest files in Downloads.'),
        ('largest {folder}', 'Os maiores arquivos desta pasta.', 'Biggest files in this folder.'),
        ('maiores {downloads}', 'O primeiro exemplo em português.', 'The first example in Portuguese.'),
    ],
    'clean-temp': [
        ('clean temp', 'Pede confirmação e apaga os temporários.', 'Asks, then deletes temp files.'),
    ],
    'clean-cache': [
        ('clean cache', 'Pede confirmação e apaga o .cache do usuário.', 'Asks, then deletes your .cache.'),
    ],
    'empty-trash': [
        ('empty trash', 'Pede confirmação e esvazia a Lixeira.', 'Asks, then empties the bin.'),
        ('esvaziar lixeira', 'Mesma ação, em português.', 'Same, in Portuguese.'),
        ('limpar lixeira', 'Outra forma aceita.', 'Another accepted form.'),
    ],
    'watch': [
        ('watch {folder}', 'Passa a indexar esta pasta.', 'Starts indexing this folder.'),
        ('assistir {folder}', 'Mesma ação, em português.', 'Same, in Portuguese.'),
    ],
    'rename': [
        ('batch rename {folder}', 'Renomeia os arquivos desta pasta após confirmar.', "Renames this folder's files after you confirm."),
        ('batch rename {downloads}', 'Padroniza os nomes em Downloads.', 'Normalizes names in Downloads.'),
    ],
    'ports': [
        ('ports', 'Lista portas, programas e PIDs.', 'Lists ports, programs and PIDs.'),
        ('portas', 'Mesma coisa, em português.', 'Same, in Portuguese.'),
    ],
    'kill': [
        ('ports', 'Antes de encerrar, descubra o que está usando a porta.', 'First find what uses the port.'),
        ('kill 3000', 'Encerra quem usa a porta 3000, comum em servidores de teste.', 'Ends whatever uses port 3000.'),
        ('kill notepad', 'Encerra o Bloco de Notas, se estiver aberto.', 'Ends Notepad if open.'),
    ],
    'git-init': [
        ('git init', 'Reinicializa o Git do projeto ativo.', 'Reinitializes Git in the active project.'),
    ],
    'git-status': [
        ('git status', 'Mostra branch e alterações do projeto ativo.', 'Shows branch and changes in the active project.'),
    ],
    'git-pull': [
        ('git status', 'Antes, confira se há alterações suas.', 'First check your own changes.'),
        ('git pull', 'Depois traga as novidades do remoto.', 'Then pull from the remote.'),
    ],
    'git-commit': [
        ('git commit', 'O Scar sugere a mensagem e pede confirmação.', 'Scar suggests a message and asks.'),
        ('git commit --message "fix: corrige erro"', 'Você escolhe a mensagem; fix indica correção.', 'You set the message; fix marks a bug fix.'),
        ('git commit --message "docs: atualiza README"', 'docs indica mudança na documentação.', 'docs marks a documentation change.'),
    ],
    'git-diff': [
        ('git diff', 'Mostra mudanças ainda não preparadas.', 'Shows unstaged changes.'),
    ],
    'git-log': [
        ('git log --oneline -5', 'Mostra os últimos cinco commits.', 'Shows the last five commits.'),
    ],
    'git-push': [
        ('git push', 'Envia commits ao remoto configurado.', 'Pushes commits to the configured remote.'),
    ],
    'new': [
        ('new python projeto-{user}', 'Cria um projeto com seu nome de usuário.', 'Creates a project named after your user.'),
        ('new python estudos', 'Cria um projeto chamado estudos.', 'Creates a project called estudos.'),
    ],
    'password': [
        ('password', 'Senha com 24 caracteres, o padrão.', '24 characters, the default.'),
        ('password 16', 'Mais curta, para sites com limite.', 'Shorter, for sites with limits.'),
        ('senha 64', 'Bem longa, em português.', 'Very long, Portuguese name.'),
    ],
    'clip': [
        ('clip', 'Mostra o histórico de textos copiados.', 'Shows clipboard history.'),
        ('clip json', 'Organiza um JSON copiado, com recuos.', 'Indents copied JSON.'),
        ('clip oneline', 'Junta várias linhas em uma.', 'Joins lines into one.'),
        ('clip base64 encode', 'Codifica o texto em Base64.', 'Encodes to Base64.'),
        ('clip base64 decode', 'Volta do Base64 para texto.', 'Decodes Base64.'),
    ],
    'qr': [
        ('qr {host}', 'QR com o nome deste computador.', "QR with this computer's name."),
        ('qr https://docs.python.org/3/', 'Abre um site no celular ao escanear.', 'Opens a site on your phone.'),
        ('qr Volto em 10 minutos', 'Qualquer texto funciona.', 'Any text works.'),
    ],
    'convert': [
        ('convert {image} to {image_to}', 'Converte esta imagem.', 'Converts this image.'),
        ('convert {csv} to xlsx', 'Transforma este CSV em planilha do Excel.', 'Turns this CSV into Excel.'),
        ('convert {csv} to json', 'Transforma este CSV em JSON.', 'Turns this CSV into JSON.'),
        ('convert {table} to csv', 'Gera um CSV a partir deste arquivo.', 'Makes a CSV from this file.'),
    ],
    'note': [
        ('note {host}: {system}', 'Anota o nome e o sistema deste computador.', "Notes this computer's name and system."),
        ('nota revisar o backup na sexta', 'Um lembrete escrito, sem horário.', 'A written reminder with no time.'),
    ],
    'remind': [
        ('remind 30s testar o aviso', 'Aviso em 30 segundos, bom para testar.', 'Alert in 30 seconds, good for testing.'),
        ('remind 10m fazer uma pausa', 'Aviso em 10 minutos.', 'Alert in 10 minutes.'),
        ('lembrar 1h beber água', 'Aviso em 1 hora, em português.', 'Alert in 1 hour.'),
    ],
    'search': [
        ('google {system}', 'Pesquisa seu sistema no Google.', 'Googles your system.'),
        ('yt tutorial de git', 'Procura vídeos no YouTube.', 'Searches YouTube.'),
        ('gh fastapi', 'Procura repositórios no GitHub.', 'Searches GitHub.'),
    ],
    'docs': [
        ('docs python', 'Documentação do Python.', 'Python docs.'),
        ('docs fastapi', 'Documentação do FastAPI.', 'FastAPI docs.'),
        ('docs javascript', 'Referência de JavaScript no MDN.', 'JavaScript reference on MDN.'),
    ],
    'ip': [
        ('ip', 'Mostra IP local e público.', 'Shows local and public IP.'),
    ],
    'ping': [
        ('ping 127.0.0.1', 'Testa o próprio computador.', 'Tests this computer itself.'),
        ('ping google.com', 'Testa se a internet responde.', 'Tests the internet connection.'),
        ('ping github.com', 'Testa o acesso ao GitHub.', 'Tests access to GitHub.'),
    ],
    'alias': [
        ('alias pc2 = sys', 'Passa a aceitar pc2 como sys.', 'pc2 now runs sys.'),
        ('alias portas2 = ports', 'Atalho para ver as portas.', 'Shortcut for ports.'),
        ('alias d = docs', 'Depois, d python abre a documentação.', 'Then d python opens the docs.'),
    ],
    'aliases': [
        ('aliases', 'Lista cada atalho e o que ele executa.', 'Lists each alias and its command.'),
    ],
    'notes': [
        ('notes', 'Lista as notas com data.', 'Lists notes with dates.'),
        ('notas', 'Mesma coisa, em português.', 'Same, in Portuguese.'),
    ],
    'remember': [
        ('remember backup', 'Busca o que você salvou sobre backup.', 'Finds saved items about backup.'),
        ('remember {os}', 'Busca o que cita seu sistema.', 'Finds items about your system.'),
        ('memoria git', 'Busca sobre git, em português.', 'Searches git.'),
    ],
    'find': [
        ('find {name}', 'Localiza este arquivo do seu computador.', 'Finds this file of yours.'),
        ('find .pdf', 'Lista arquivos com .pdf no nome.', 'Lists names containing .pdf.'),
        ('encontrar projeto', 'Procura nomes com a palavra projeto.', 'Finds names containing projeto.'),
    ],
    'calc': [
        ('calc 150 * 0.10', '10% de 150.', '10% of 150.'),
        ('calc (8 + 7 + 9) / 3', 'Média de três notas.', 'Average of three grades.'),
        ('calc {ram} / 1024**3', 'A RAM deste computador convertida de bytes para GiB.', "This computer's RAM in GiB."),
        ('calcular 2 ** 10', '2 elevado a 10.', '2 to the power of 10.'),
    ],
    'hash': [
        ('hash {file}', 'SHA-256 deste arquivo.', 'SHA-256 of this file.'),
        ('resumo {file}', 'Mesma ação, em português.', 'Same, in Portuguese.'),
    ],
    'help': [
        ('help', 'Lista os comandos.', 'Lists commands.'),
        ('ajuda', 'Mesma coisa, em português.', 'Same, in Portuguese.'),
        ('skills', 'Lista as funções que começam com /.', 'Lists the / commands.'),
    ],
    '/todo': [
        ('/todo', 'Lista as tarefas com seus números.', 'Lists tasks with numbers.'),
        ('/todo estudar para a prova', 'Cria uma tarefa.', 'Creates a task.'),
        ('/todo done 1', 'Conclui a tarefa 1.', 'Completes task 1.'),
        ('/todo edit 1 estudar Python', 'Troca o texto da tarefa 1.', 'Rewrites task 1.'),
        ('/todo rem 1', 'Apaga a tarefa 1.', 'Removes task 1.'),
    ],
    '/inspect': [
        ('/inspect {code}', 'Mostra a estrutura deste arquivo seu.', "Shows this file's structure."),
    ],
    '/web': [
        ('/web o que é FastAPI?', 'Uma definição, com fontes.', 'A sourced definition.'),
        ('/web novidades do {system}', 'Novidades do seu sistema.', 'News about your system.'),
        ('/web como criar ambiente virtual em Python?', 'Um passo a passo, com fontes.', 'A sourced how-to.'),
    ],
    '/compare': [
        ('/compare SQLite | PostgreSQL', 'Dois bancos de dados lado a lado.', 'Two databases side by side.'),
        ('/compare Python | Go', 'Duas linguagens.', 'Two languages.'),
    ],
    '/browser': [
        ('/browser title https://docs.python.org/3/', 'Só o título da página.', 'The page title.'),
        ('/browser text https://docs.python.org/3/', 'O texto da página.', 'The page text.'),
        ('/browser links https://docs.python.org/3/', 'Até 25 links.', 'Up to 25 links.'),
        ('/browser screenshot https://docs.python.org/3/', 'Uma captura de tela.', 'A screenshot.'),
    ],
    '/create-graph': [
        ('/create-graph javascript', 'Mapa de um assunto, com fontes.', 'A sourced topic map.'),
        ('/create-graph {folder}', 'Mapa dos arquivos desta pasta.', 'A map of this folder.'),
    ],
}

# Longest prefixes first, so "unzip recent && open" wins over "unzip".
PREFIXES = [
('find content', 'find-content'), ('index content', 'index-content'), ('unindex content', 'unindex-content'), ('undo', 'undo'), ('timeline', 'timeline'), ('context', 'context'), ('knowledge', 'knowledge'), ('plans', 'plans'), ('plan', 'plan'), ('extension', 'extension'), ('dev', 'dev'), ('new go', 'new'), ('new rust', 'new'), ('new javascript', 'new'),

    ("unzip recent && open", "unzip-open"), ("unzip", "unzip"), ("zip", "zip"), ("backup", "backup"),
    ("open", "open"), ("organize downloads", "organize"), ("status", "status"), ("largest", "largest"),
    ("clean temp", "clean-temp"), ("clean cache", "clean-cache"), ("sys", "sys"), ("empty trash", "empty-trash"),
    ("watch", "watch"), ("batch rename", "rename"), ("ports", "ports"), ("kill", "kill"),
    ("git init", "git-init"), ("git status", "git-status"), ("git diff", "git-diff"),
    ("git log", "git-log"), ("git pull", "git-pull"), ("git commit", "git-commit"), ("git push", "git-push"),
    ("new python", "new"), ("password", "password"), ("clip", "clip"), ("qr", "qr"), ("convert", "convert"),
    ("note", "note"), ("remind", "remind"), ("google/search/yt/gh", "search"), ("docs", "docs"), ("ip", "ip"),
    ("ping", "ping"), ("aliases", "aliases"), ("alias", "alias"), ("notes", "notes"), ("remember", "remember"),
    ("find", "find"), ("calc", "calc"), ("hash", "hash"), ("help", "help"),
]


def topic_for(command: str) -> str | None:
    text = command.strip().casefold()
    if text.startswith("/"):
        handler = ROUTES.get(text[1:].split(" ")[0])
        return next((f"/{name}" for name, value in ROUTES.items()
                     if value is handler and f"/{name}" in TOPICS), None)
    return next((topic for prefix, topic in PREFIXES
                 if text == prefix or text.startswith(prefix + " ")), None)


def _scan(roots: list[Path], limit: int = 1500) -> tuple[list[Path], list[Path]]:
    """Bounded, two-level look at the configured folders."""
    files, folders, seen = [], [], 0
    queue = [(root, 0) for root in roots if root.is_dir()]
    while queue and seen < limit:
        folder, depth = queue.pop(0)
        try:
            entries = list(folder.iterdir())
        except OSError:
            continue
        for entry in entries:
            seen += 1
            if seen > limit:
                break
            if entry.name.startswith(".") or entry.is_symlink():
                continue
            if entry.is_dir():
                folders.append(entry)
                if depth < 1:
                    queue.append((entry, depth + 1))
            else:
                files.append(entry)
    return files, folders


def _values(engine) -> dict[str, str]:
    """Real names from this computer that fill the example tokens."""
    settings = engine.settings
    values = {"system": f"{platform.system()} {platform.release()}", "os": platform.system(),
              "host": platform.node(), "ram": str(psutil.virtual_memory().total),
              "user": "".join(c for c in getpass.getuser() if c.isalnum())}
    downloads = Path(settings.data["directories"]["downloads"]).expanduser()
    if downloads.is_dir():
        values["downloads"] = str(downloads)
    files, folders = _scan(settings.roots)

    def pick(token: str, candidates: list[Path], test=lambda path: True) -> None:
        found = next((path for path in candidates if test(path)), None)
        if found is not None:
            values[token] = str(found)

    def suffix(*endings: str):
        return lambda path: path.name.lower().endswith(endings)

    pick("file", files)
    pick("folder", folders)
    pick("archive", files, suffix(*ARCHIVES))
    pick("code", files, suffix(".py", ".md", ".json", ".toml", ".txt"))
    pick("csv", files, suffix(".csv"))
    pick("table", files, suffix(".json", ".xlsx"))
    pick("image", files, suffix(".png", ".jpg", ".jpeg"))
    pick("repo", [*settings.roots, *folders], lambda path: (path / ".git").exists())
    pick("plain", folders, lambda path: not (path / ".git").exists())
    if "file" in values:
        values["name"] = Path(values["file"]).name
    if "image" in values:
        values["image_to"] = "jpg" if values["image"].lower().endswith(".png") else "png"
    return {key: value for key, value in values.items() if value}


def _examples(topic: str, engine, pt: bool) -> list[dict]:
    values = _values(engine)
    examples = []
    for command, text_pt, text_en in EXAMPLES[topic]:
        try:
            command = command.format_map(values)
        except KeyError:
            continue
        examples.append({"command": command, "text": text_pt if pt else text_en})
    return examples


def command_help(command: str, engine) -> dict | None:
    topic = topic_for(command)
    if topic is None:
        return None
    pt = current_language() == "pt"
    purpose_pt, how_pt, purpose_en, how_en = TOPICS[topic]
    try:
        examples = _examples(topic, engine, pt)
    except (OSError, psutil.Error):
        examples = []
    return {"command": command, "purpose": purpose_pt if pt else purpose_en,
            "how": how_pt if pt else how_en, "examples": examples}
