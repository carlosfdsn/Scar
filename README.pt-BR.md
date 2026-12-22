# Cater

**Documentação:** [English](README.md) | Português (Brasil)

O Cater é um assistente local e determinístico de comandos, com interface web. Ele usa FastAPI, um interpretador de regras e ferramentas locais, sem LLM ou API paga. Roda no seu computador e escuta em `127.0.0.1`.

## Instalar no Windows

Baixe `Cater.exe` e `SHA256SUMS.txt` no [release mais recente](https://github.com/carlosfdsn/cater/releases/latest). Confira o SHA-256 do executável e execute-o. O Cater abre `http://127.0.0.1:8765` no navegador padrão. Mantenha a janela do programa aberta durante o uso; pressione Ctrl+C nela para encerrar. Se a porta 8765 estiver ocupada, feche a outra instância do Cater.

O executável não exige Python. O comando `/browser` usa o Chrome instalado. Para usar o navegador do próprio Playwright, instale o Chromium conforme a seção abaixo. Dados e configurações ficam em `~/.cater/`.

## Executar pelo código-fonte

Requer Python 3.11 ou mais recente e [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run python scripts/build_sprites.py
uv run uvicorn main:app --host 127.0.0.1 --port 8765
```

Abra [http://127.0.0.1:8765](http://127.0.0.1:8765). Digite `ajuda` para ver os comandos comuns. Se o Chrome não estiver disponível e você quiser usar `/browser`, execute `uv run playwright install chromium`.

## Interface e comandos

O painel principal mostra comandos e respostas como uma conversa. Escolha **Português** ou **English** na barra superior; a preferência é salva no navegador. O Cater aceita nomes comuns de comandos em português, como `ajuda`, `estado`, `nota`, `lembrar`, `abrir`, `descompactar`, `compactar` e `buscar`. Os olhos do Cater acompanham o ponteiro enquanto ele está acordado.

`help`, `ajuda` e `menu` mostram os comandos comuns. O botão **Skills** abre um painel com descrições e exemplos. Comandos com barra também funcionam em sequências com `&&`. Use `sys` (`sistema` ou `pc`) para ver CPU, memória, disco e os cinco processos com maior uso de memória.

Alguns exemplos:

| Comando | Função |
| --- | --- |
| `notas` | Listar notas |
| `encontrar <nome>` | Encontrar um arquivo |
| `calcular <expressão>` | Calcular uma expressão |
| `hash <arquivo>` | Calcular o hash de um arquivo |
| `/inspect <arquivo>` | Mostrar a estrutura de um arquivo local sem executá-lo |
| `/compare <tema A> \| <tema B>` | Pesquisar dois temas lado a lado com fontes |

Comandos que excluem, substituem, renomeiam em lote, movem downloads, encerram processos ou baixam mudanças do Git pedem confirmação. `empty trash` (`esvaziar lixeira` ou `limpar lixeira`) pede confirmação antes de esvaziar a Lixeira do Windows. A extração de arquivos aceita variantes de ZIP e TAR. Arquivos RAR exigem um extrator externo.

## Indexação de arquivos e configuração

Configurações, histórico de comandos e índice SQLite ficam em `~/.cater/`. Configure as pastas indexadas, os atalhos e o editor em `~/.cater/settings.json`. As pastas padrão são Downloads, Documents, Desktop, Projects e Backups. O Cater indexa essas pastas em segundo plano na inicialização, acompanha alterações e reconcilia o índice a cada cinco minutos. Use `watch <pasta>` para adicionar uma pasta com o Cater em execução. Temporizadores de `remind` duram somente enquanto o Cater está aberto.

## Pesquisa na web e leitura no navegador

`/web <pergunta>` consulta resultados públicos, abre as páginas de origem e seleciona trechos relevantes sem LLM. As respostas incluem fontes clicáveis. O Cater pede esclarecimento quando um local é ambíguo e informa quando as fontes não confirmam todos os detalhes. A busca pode levar alguns segundos. Ela combina consultas relacionadas, tenta outro buscador quando necessário e prioriza documentação oficial de temas conhecidos.

O idioma da interface também controla `/web`. Em português, trechos em inglês são traduzidos com um serviço gratuito; se a tradução falhar, o Cater informa isso e mantém os links das fontes. Uma pergunta `/web` idêntica no mesmo idioma reutiliza uma resposta local recente por 15 minutos para notícias ou condições atuais, ou por 6 horas para as demais perguntas. Depois desse prazo, o Cater pesquisa novamente.

Para automatizar leituras no navegador, use `/browser title <url>`, `/browser text <url>`, `/browser links <url>` ou `/browser screenshot <url>`. Para selecionar parte da página, use `/browser text <url> | <seletor CSS>`.

## Tarefas, notificações e conversas

O botão **Tarefas** abre um gerenciador para criar, editar, excluir e concluir tarefas, com vários horários por tarefa. Os comandos `/todo`, `/todo edit`, `/todo done`, `/todo undo` e `/todo rem` também estão disponíveis. As tarefas ficam em `~/.cater/todos.sqlite3`.

O botão de notificações registra o navegador para Web Push. Alertas podem aparecer com a página fechada se o Cater continuar em execução e o navegador permitir atividade em segundo plano.

Use **Nova conversa** para iniciar um chat separado. A lista **Conversas** recupera chats anteriores após reiniciar o Cater. Cada conversa pode ser excluída após confirmação. Os chats ficam em `~/.cater/conversations.sqlite3`. As configurações da barra lateral incluem idioma, tema do sistema/claro/escuro, etapas do comando, brilho do cursor e animações; essas preferências ficam no navegador.

## Memória local e grafos explicativos

O **Grafo de memórias** mostra notas e respostas de `/web` que tenham fontes. Os nós se conectam por temas compartilhados nos títulos; selecione um nó para ler o conteúdo e abrir as fontes. Pesquise no painel ou use `memoria <termo>` (`remember <term>`). A memória fica em `~/.cater/memory.sqlite3`; notas antigas do `state.json` são importadas na inicialização. Ela organiza informações explícitas, sem treinar um modelo nem inferir fatos novos.

`/create-graph javascript` pesquisa três aspectos de um tema e cria um ZIP de vault Obsidian com nota de entrada, notas de conceitos e fontes, tags e links internos. `/create-graph C:\caminho\da\pasta` analisa uma pasta configurada e cria notas para até 2.000 arquivos ou diretórios, incluindo funções inferidas e relações. Uma prévia interativa em D3 aparece na conversa. Baixe o ZIP, extraia-o e abra a pasta extraída como vault no Obsidian. Os ZIPs gerados ficam em `~/.cater/graphs/`.

## Backups e commits de projetos

`backup <projeto>` cria um ZIP com data e hora na pasta Backups configurada. Execute `git init <projeto>` uma vez e depois `git commit <projeto>` para versionar um projeto. O Cater examina os arquivos alterados e novos símbolos Python, propõe uma mensagem Conventional Commits e mostra os arquivos que serão incluídos. Confirme para criar um commit local. Ele não faz push. O Cater exclui nomes comuns de arquivos secretos, recusa conflitos e alterações já preparadas, e exige nova prévia se os arquivos mudarem antes da confirmação.

Use `git commit <projeto> --message "feat: melhorar busca"` para escolher a mensagem e `git status <projeto>` para conferir as alterações. Os projetos precisam estar em uma pasta configurada ou adicionada com `watch <pasta>`.

## Estender o Cater

Comandos com barra ficam em `skills/`. Adicione um arquivo Python com uma função que recebe `(query, engine)` e tem o decorador `@skill("name")`. Os arquivos dessa pasta são carregados na inicialização.

## Segurança e releases

Pull requests executam testes, revisão de dependências e CodeQL. O Dependabot propõe atualizações semanais de dependências e GitHub Actions. Publicar uma tag `v*` gera um release Windows após os testes e uma verificação de inicialização do executável. Cada release contém `Cater.exe` e `SHA256SUMS.txt`. Para publicar uma versão, atualize `version` em `pyproject.toml`, faça o commit e crie a tag correspondente, por exemplo `v0.1.1`.

## Licença

O Cater é distribuído sob a [Licença MIT](LICENSE). Ao redistribuir o software, mantenha o aviso de direitos autorais e a licença.

