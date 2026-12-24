# Scar

**Documentação:** [English](README.md) | Português (Brasil)

O Scar é um assistente local e determinístico de comandos, com interface web. Ele usa FastAPI, um interpretador de regras e ferramentas locais, sem LLM ou API paga. Roda no seu computador e escuta em `127.0.0.1`.

## Instalar no Windows

Baixe `Scar.exe` e `SHA256SUMS.txt` no [release mais recente](https://github.com/carlosfdsn/scar/releases/latest). Confira o SHA-256 do executável e execute-o. O Scar abre `http://127.0.0.1:8765` no navegador padrão e fica na bandeja do Windows. O menu tem **Abrir**, **Pausar avisos** e **Sair**. Ao abrir o Scar novamente, ele mostra a interface já em execução, sem iniciar outra instância. Se outro programa usar a porta 8765, feche-o antes de iniciar o Scar.

O executável não exige Python. Em **Configurações**, você pode ativar **Iniciar com o Windows**; a opção vem desligada e pode ser desativada a qualquer momento. Ela inicia o Scar na bandeja sem abrir o navegador. Se mover o `Scar.exe`, desligue e ligue a opção novamente para atualizar o caminho. Pausar avisos oculta os avisos na página e mantém os lembretes pendentes até a retomada; a indexação continua. O comando `/browser` usa o Chrome instalado. Para usar o navegador do próprio Playwright, instale o Chromium conforme a seção abaixo. Dados e configurações ficam em `~/.scar/`.

### Barra rápida

Pressione **Ctrl+Alt+S** para mostrar a barra rápida ou escolha **Barra rápida** no menu da bandeja. Digite parte do nome de um arquivo para pesquisar no índice das pastas configuradas. Selecione um resultado e pressione Enter para abrir a pasta que o contém; a busca nunca executa o arquivo. Comece com `>` para executar um comando já existente, por exemplo `> estado` ou `> encontrar relatório`. Comandos que exigem autorização mostram um botão **Confirmar** separado. Use as setas para navegar pelos resultados e Ctrl+Shift+C para copiar o caminho selecionado. Escape oculta a barra.

Altere o atalho em **Configurações → Atalho da barra rápida** usando duas ou três teclas entre Ctrl, Alt e Shift mais Espaço, uma letra, um número ou F1-F12. Se outra aplicação já usar a combinação, o Scar mantém o atalho anterior. O atalho global usa o registro de teclas de atalho do Windows e não monitora outras teclas. A barra funciona quando o Scar inicia por `Scar.exe` ou `launcher.py` no Windows; executar Uvicorn diretamente oferece apenas a interface web.

## Executar pelo código-fonte

Requer Python 3.11 ou mais recente e [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
uv run python launcher.py
```

O Scar abre [http://127.0.0.1:8765](http://127.0.0.1:8765). Digite `ajuda` para ver os comandos comuns. No Windows, encerre pelo menu da bandeja. Você ainda pode usar `uv run uvicorn main:app --host 127.0.0.1 --port 8765` para executar apenas a API local, sem bandeja. Se o Chrome não estiver disponível e você quiser usar `/browser`, execute `uv run playwright install chromium`.

Ao atualizar o código, saia da instância anterior pelo ícone do Scar na bandeja antes de iniciar novamente. Se já houver uma instância aberta, `launcher.py` apenas abre a interface dela.

## Interface e comandos

O painel principal mostra comandos e respostas como uma conversa. Escolha **Português** ou **English** na barra superior; a preferência é salva no navegador. O Scar aceita nomes comuns de comandos em português, como `ajuda`, `estado`, `nota`, `lembrar`, `abrir`, `descompactar`, `compactar` e `buscar`.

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

Configurações, histórico de comandos e índice SQLite ficam em `~/.scar/`. Configure as pastas indexadas, os atalhos e o editor em `~/.scar/settings.json`. As pastas padrão são Downloads, Documents, Desktop, Projects e Backups. O Scar indexa essas pastas em segundo plano na inicialização, acompanha alterações e reconcilia o índice a cada cinco minutos. Use `watch <pasta>` para adicionar uma pasta com o Scar em execução. Temporizadores de `remind` duram somente enquanto o Scar está aberto.

## Pesquisa na web e leitura no navegador

`/web <pergunta>` consulta resultados públicos, abre as páginas de origem e seleciona trechos relevantes sem LLM. As respostas incluem fontes clicáveis. O Scar pede esclarecimento quando um local é ambíguo e informa quando as fontes não confirmam todos os detalhes. A busca pode levar alguns segundos. Ela combina consultas relacionadas, tenta outro buscador quando necessário e prioriza documentação oficial de temas conhecidos.

O idioma da interface também controla `/web`. Em português, trechos em inglês são traduzidos com um serviço gratuito; se a tradução falhar, o Scar informa isso e mantém os links das fontes. Uma pergunta `/web` idêntica no mesmo idioma reutiliza uma resposta local recente por 15 minutos para notícias ou condições atuais, ou por 6 horas para as demais perguntas. Depois desse prazo, o Scar pesquisa novamente.

Para automatizar leituras no navegador, use `/browser title <url>`, `/browser text <url>`, `/browser links <url>` ou `/browser screenshot <url>`. Para selecionar parte da página, use `/browser text <url> | <seletor CSS>`.

## Tarefas, notificações e conversas

O botão **Tarefas** abre um gerenciador para criar, editar, excluir e concluir tarefas, com vários horários por tarefa. Os comandos `/todo`, `/todo edit`, `/todo done`, `/todo undo` e `/todo rem` também estão disponíveis. As tarefas ficam em `~/.scar/todos.sqlite3`.

O botão de notificações registra o navegador para Web Push. Alertas podem aparecer com a página fechada se o Scar continuar em execução e o navegador permitir atividade em segundo plano.

Use **Nova conversa** para iniciar um chat separado. A lista **Conversas** recupera chats anteriores após reiniciar o Scar. Cada conversa pode ser excluída após confirmação. Os chats ficam em `~/.scar/conversations.sqlite3`. As configurações da barra lateral incluem idioma, tema do sistema/claro/escuro, etapas do comando, brilho do cursor e animações; essas preferências ficam no navegador.

## Memória local e grafos explicativos

Use `memoria <termo>` (`remember <term>`) para pesquisar notas salvas e respostas de `/web` que tenham fontes. A memória fica em `~/.scar/memory.sqlite3`; notas antigas do `state.json` são importadas na inicialização. Ela organiza informações explícitas, sem treinar um modelo nem inferir fatos novos.

`/create-graph javascript` pesquisa três aspectos de um tema e cria um ZIP de vault Obsidian com nota de entrada, notas de conceitos e fontes, tags e links internos. `/create-graph C:\caminho\da\pasta` analisa uma pasta configurada e cria notas para até 2.000 arquivos ou diretórios, incluindo funções inferidas e relações. Uma prévia interativa em D3 aparece na conversa. Baixe o ZIP, extraia-o e abra a pasta extraída como vault no Obsidian. Os ZIPs gerados ficam em `~/.scar/graphs/`.

## Projetos, Git e backups

Clique em **Projetos** na barra lateral para cadastrar um projeto com **Nome** e **Caminho**. A pasta informada já deve existir e conter `.git`; por exemplo, `C:\caminho\do\repositorio`. O Scar exige nomes únicos e mostra se cada caminho continua sendo um repositório Git válido. No mesmo painel, você pode editar ou remover o cadastro e escolher **Selecionar** para torná-lo ativo. Os cadastros e a seleção ficam em `~/.scar/projects.json` (ou na pasta definida por `SCAR_DATA_DIR`).

O projeto ativo aparece no topo da interface. Clique em **Sair** ao lado do nome ou no cartão do projeto dentro de **Projetos** para deixá-lo inativo sem excluir o cadastro. Para voltar a usá-lo, clique em **Selecionar**. Sem um projeto ativo válido, comandos Git mostram um erro e não são executados.

Depois de selecionar, digite comandos Git na caixa principal, como `git status`, `git diff`, `git log --oneline -5` e `git push`. Todos usam a pasta do projeto ativo como diretório de trabalho; não é preciso acrescentar o nome ou o caminho ao comando. `status` sozinho mostra o estado do computador, enquanto `git status` mostra o repositório. `git pull` sem argumentos pede confirmação e usa `--ff-only`.

`git commit` examina os arquivos alterados e novos símbolos Python, propõe uma mensagem Conventional Commits e mostra os arquivos que serão incluídos. Use `git commit --message "feat: melhorar busca"` para escolher a mensagem. Confirme a prévia para criar o commit local; o push é um comando separado. O Scar exclui nomes comuns de arquivos secretos, recusa conflitos e alterações já preparadas, e exige nova prévia se os arquivos mudarem antes da confirmação.

`backup <projeto>` continua criando um ZIP com data e hora na pasta Backups configurada. Esse comando procura a pasta pelo nome nas pastas configuradas; ele não usa a seleção de projeto ativo.

## Estender o Scar

Comandos com barra ficam em `skills/`. Adicione um arquivo Python com uma função que recebe `(query, engine)` e tem o decorador `@skill("name")`. Os arquivos dessa pasta são carregados na inicialização.

## Segurança e releases

Pull requests executam testes, revisão de dependências e CodeQL. O Dependabot propõe atualizações semanais de dependências e GitHub Actions. Publicar uma tag `v*` gera um release Windows após os testes e uma verificação de inicialização do executável. Cada release contém `Scar.exe` e `SHA256SUMS.txt`. Para publicar uma versão, atualize `version` em `pyproject.toml`, faça o commit e crie a tag correspondente, por exemplo `v0.1.1`.

## Licença

O Scar é distribuído sob a [Licença MIT](LICENSE). Ao redistribuir o software, mantenha o aviso de direitos autorais e a licença.

