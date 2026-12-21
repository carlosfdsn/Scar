# Cater

Cater is a deterministic local command companion. It uses FastAPI, a rule parser, and ordinary local tools. There is no LLM or paid API.

## Instalar no Windows

Baixe `Cater.exe` no [release mais recente](https://github.com/carlosfdsn/cater/releases/latest), confira o SHA-256 com `SHA256SUMS.txt` e execute. O Cater abre `http://127.0.0.1:8765` no navegador padrão. Mantenha a janela do programa aberta enquanto usa o app; pressione Ctrl+C nela para encerrar. Se a porta 8765 já estiver ocupada, feche a outra instância antes de abrir o Cater.

O executável não exige Python. O comando `/browser` usa o Chrome instalado; para usar o navegador próprio do Playwright, instale o Chromium pelo Playwright na instalação por código abaixo. Dados e configurações ficam em `~/.cater/`.

## Segurança e releases

Pull requests executam testes, revisão de dependências e CodeQL. O Dependabot propõe atualizações semanais de dependências e GitHub Actions. Um release Windows é gerado automaticamente ao publicar uma tag `v*`, depois de testes e um teste de inicialização do executável. Cada release inclui `Cater.exe` e `SHA256SUMS.txt`. Para publicar uma versão, atualize `version` em `pyproject.toml`, faça o commit e crie a tag correspondente, por exemplo `v0.1.0`.

## Run

```powershell
uv sync
uv run python scripts/build_sprites.py
uv run uvicorn main:app --host 127.0.0.1 --port 8765
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Run `help` for all commands.

The center panel presents commands and replies as a conversation. Choose **Português** or **English** in the top bar; the preference is saved in your browser. Common Portuguese command names are supported (`ajuda`, `estado`, `nota`, `lembrar`, `abrir`, `descompactar`, `compactar`, `buscar`). Cater's eyes follow the pointer while awake.

Settings, command history, and the SQLite file index are stored in `~/.cater/`. Configure folder roots, aliases, and editor in `~/.cater/settings.json`. Defaults are Downloads, Documents, Desktop, Projects, and Backups. Cater indexes these folders in the background at startup, tracks changes with watchdog, and reconciles the index every five minutes. Use `watch <folder>` to add a root while Cater is running. `remind` timers last only while Cater is running.

Slash commands live in `skills/`. Add a Python file with `@skill("name")` on a function taking `(query, engine)`; files in that folder load automatically at startup. `/web <query>` uses free web search results to show a short answer with clickable sources. Slash commands also work in `&&` chains.

Commands that delete, replace, rename in bulk, move downloads, stop processes, or pull Git changes prompt for confirmation. Archive extraction supports ZIP and TAR variants; RAR downloads are detected but require an external extractor. Cater is intended for use on your own machine and binds to loopback.

## Novos comandos

`notas`, `encontrar <nome>`, `calcular <expressão>`, `hash <arquivo>`. Automações de leitura com Playwright: `/browser title <url>`, `/browser text <url>`, `/browser links <url>`, `/browser screenshot <url>`. Para selecionar parte da página: `/browser text <url> | <seletor CSS>`. Use `uv run playwright install chromium` se o Chrome e o navegador do Playwright não estiverem disponíveis.

`sys` (`sistema` ou `pc`) mostra CPU, RAM, espaço livre e total do disco principal e os cinco processos com maior uso de memória. `empty trash` (`esvaziar lixeira` ou `limpar lixeira`) pede confirmação antes de esvaziar a Lixeira do Windows. O botão **Tarefas** abre um CRUD completo: crie, edite, exclua, conclua com um clique e cadastre vários horários por tarefa. O botão de notificações registra o navegador para Web Push; os alertas podem aparecer mesmo com a página fechada, desde que o Cater continue em execução e o navegador permita atividade em segundo plano. Os comandos `/todo`, `/todo edit`, `/todo done`, `/todo undo` e `/todo rem` continuam disponíveis. As tarefas ficam em `~/.cater/todos.sqlite3`.

`help`, `ajuda` e `menu` mostram os comandos comuns. O botão **Skills** abre um painel separado da conversa com descrição e exemplos de cada skill. `/compare <tema A> | <tema B>` coloca duas pesquisas com fontes lado a lado; `/inspect <arquivo>` mostra a estrutura de um arquivo local sem executá-lo. Durante comandos demorados, o chat mostra a etapa que o Cater realmente está executando após um breve `...`.

## Mascote e busca

O rosto transparente em `static/sprites/cater-logo.png` aparece na marca, no centro da interface e no favicon. Ao focar na barra de comando, a interface abre o modo conversa.

`/web <pergunta>` consulta resultados públicos, abre páginas de origem e seleciona trechos relevantes sem LLM. Perguntas com local ambíguo pedem especificação; quando nenhum resultado confirma todos os detalhes, Cater informa a limitação em vez de afirmar um fato. A busca pode levar alguns segundos.

A pesquisa combina consultas relacionadas e um buscador alternativo quando os primeiros resultados falham. Ela prioriza documentação oficial de temas conhecidos, evita repositórios como resposta a perguntas de definição, filtra fontes problemáticas e seleciona trechos que atendem às partes específicas da pergunta. Cada afirmação exibida aponta para sua fonte. Respostas antigas da busca deixam de ser usadas no cache após esta atualização.

## Grafos explicativos

`/create-graph javascript` pesquisa três aspectos do tema e gera um vault Obsidian em `.zip`: uma nota de entrada (MOC), notas separadas para conceitos e fontes, propriedades `tags` e links internos `[[...]]`. `/create-graph C:\caminho\da\pasta` analisa uma pasta configurada e gera uma nota para cada arquivo ou diretório encontrado (até 2.000 itens), incluindo função inferida, como usar e relações. A conversa também mostra uma prévia interativa com D3. Clique em **Baixar vault .zip**, extraia o arquivo e abra a pasta extraída como vault no Obsidian. Os ZIPs ficam em `~/.cater/graphs/`. A análise usa regras e fontes, sem LLM.

## Conversas

Use **Nova conversa** na barra lateral para abrir um chat separado. A lista **Conversas** retoma mensagens anteriores, inclusive após reiniciar o Cater. Os chats são salvos em `~/.cater/conversations.sqlite3`. Ao focar no campo, a introdução se recolhe com uma transição; as mensagens e o indicador de espera têm animações discretas.

Cada conversa pode ser excluída pelo botão ao lado do título, com confirmação. O botão de configurações na parte inferior da barra lateral reúne idioma, tema (sistema, claro ou escuro), etapas do comando, brilho do cursor e animações. Essas preferências ficam no navegador.

A opção de idioma da interface também controla `/web`. Em português, trechos em inglês passam por tradução automática gratuita; se o serviço de tradução falhar, o Cater informa isso e mantém os links das fontes.

## Memória local

Clique em **Grafo de memórias** na barra lateral para ver notas e respostas de `/web` que tenham fontes. Os nós são ligados por assuntos compartilhados nos títulos, com palavras genéricas ignoradas; clique neles para ler o conteúdo e abrir as fontes. A busca do painel e `memoria <termo>` (ou `remember <term>`) consultam o índice SQLite em `~/.cater/memory.sqlite3`. Notas antigas do `state.json` são importadas na inicialização.

Uma pergunta `/web` idêntica no mesmo idioma usa a resposta local enquanto ela for recente: 15 minutos para consultas sobre notícias ou condições atuais e 6 horas para as demais. Depois desse prazo, Cater pesquisa novamente. Essa memória organiza informações explícitas; ela não infere fatos novos nem treina um modelo.

A janela principal não rola. Em conversas longas, apenas a área de mensagens rola; o grafo e a lista de memórias têm seus próprios painéis.

## Projetos e commits

`backup <projeto>` salva um ZIP com data e hora na pasta Backups configurada. Para versionar um projeto, use `git init <projeto>` uma vez e depois `git commit <projeto>`. O Cater inspeciona os arquivos alterados e símbolos Python novos, propõe uma mensagem Conventional Commits e mostra a lista que será incluída. Clique em **Confirmar** para criar o commit local. Ele exclui arquivos com nomes típicos de segredos (como `.env` e chaves), recusa conflitos e alterações já preparadas, e exige nova prévia se o conteúdo mudar antes da confirmação. Não faz push.

Para escolher a mensagem: `git commit <projeto> --message "feat: melhorar busca"`. Confira as alterações com `git status <projeto>`. Projetos devem estar em uma pasta configurada ou adicionada com `watch <pasta>`.
