# Scar

**Site e tutorial inicial:** [https://carlosfdsn.github.io/Scar/](https://carlosfdsn.github.io/Scar/)

**Idioma:** Português (Brasil) | [English](README.md)

> Um assistente local de comandos para reduzir o trabalho repetitivo de quem desenvolve e usa o computador diariamente — sem depender de um modelo de linguagem.

## O problema

A rotina de desenvolvimento envolve pequenas tarefas que interrompem o foco: encontrar um arquivo perdido entre pastas, abrir um projeto, consultar o Git, extrair um ZIP, lembrar de uma tarefa ou verificar o estado do computador. Muitas dessas operações exigem alternar entre o terminal, o explorador de arquivos, o navegador e várias ferramentas.

Assistentes que dependem de modelos de linguagem também podem introduzir custos de API, latência e dependência de serviços externos, mesmo para tarefas que poderiam ser resolvidas por regras simples e previsíveis.

## A solução

O Scar reúne essas operações em uma interface de comandos local, com uma barra rápida global no Windows. Em vez de um LLM, utiliza um interpretador determinístico, SQLite, ferramentas locais e automações explícitas. Os dados ficam no computador; operações sensíveis exigem confirmação.

| Problema | Como o Scar resolve |
| --- | --- |
| Perder tempo procurando arquivos | Índice local de nomes e busca de conteúdo opcional com FTS5. |
| Alternar entre terminal e vários projetos | Cadastro de projetos, comandos Git e ferramentas de desenvolvimento. |
| Repetir tarefas manuais | Automações por horário, intervalo, evento de arquivo ou execução manual. |
| Esquecer tarefas e perder contexto | Tarefas, lembretes, histórico, memória e grafo de conhecimento local. |
| Depender de IA para comandos previsíveis | Regras determinísticas, sem LLM nem API paga obrigatória. |

O Scar foi pensado para continuar disponível no segundo plano. A bandeja e o atalho global permanecem ativos, enquanto a barra rápida, bibliotecas de pesquisa, tradução e automação de navegador carregam apenas quando necessárias. Pesquisa web, tradução, Git remoto e notificações Push podem usar serviços externos quando acionados. O servidor escuta somente em `127.0.0.1`.

**Versão 0.2.0:** [veja as novidades completas](docs/0.2.0-local.md).

## Sumário

- [Instalação no Windows](#instalação-no-windows)
- [Execução pelo código-fonte](#execução-pelo-código-fonte)
- [Primeiros passos](#primeiros-passos)
- [Projetos e Git](#projetos-e-git)
- [Comandos disponíveis](#comandos-disponíveis)
- [Skills com barra](#skills-com-barra)
- [Tarefas, lembretes e notificações](#tarefas-lembretes-e-notificações)
- [Barra rápida e configurações](#barra-rápida-e-configurações)
- [Scar Context](#scar-context)
- [Desempenho e memória](#desempenho-e-memória)
- [Dados locais e arquitetura](#dados-locais-e-arquitetura)
- [Segurança e limites](#segurança-e-limites)
- [Testes e releases](#testes-e-releases)
- [Solução de problemas](#solução-de-problemas)

## Instalação no Windows

Esta é a forma mais simples de usar o Scar. O executável não precisa de Python ou `uv` instalado.

1. Abra a página do [release mais recente](https://github.com/carlosfdsn/Scar/releases/latest).
2. Baixe `Scar.exe` e `SHA256SUMS.txt` para a mesma pasta.
3. No PowerShell, entre nessa pasta e compare o hash calculado com o valor no arquivo de checksums:

   ```powershell
   Get-FileHash .\Scar.exe -Algorithm SHA256
   Get-Content .\SHA256SUMS.txt
   ```

4. Execute `Scar.exe`. O navegador abrirá [http://127.0.0.1:8765](http://127.0.0.1:8765), e o Scar permanecerá na bandeja do Windows, perto do relógio.
5. Para abrir a página novamente, use **Abrir** no menu do ícone da bandeja. Para encerrar o servidor, use **Sair** nesse mesmo menu. Fechar apenas a aba do navegador não encerra o Scar.

Ao instalar uma versão mais nova, saia da instância anterior pela bandeja antes de abrir o novo executável. Se o Scar já estiver em execução, uma segunda inicialização apenas abre a interface da instância existente. A opção **Configurações → Iniciar com o Windows** é desativada por padrão; se você mover o executável depois de ativá-la, desligue e ligue a opção para atualizar o caminho salvo.

## Execução pelo código-fonte

### Requisitos

- [Python 3.11 ou mais recente](https://www.python.org/downloads/).
- [uv](https://docs.astral.sh/uv/) para instalar as dependências registradas em `pyproject.toml` e `uv.lock`.
- [Git](https://git-scm.com/downloads) para clonar o repositório e usar os comandos Git do Scar.
- Windows para a bandeja, o atalho global, a Lixeira e a opção de iniciar com o sistema. A interface web pode ser iniciada sem a bandeja em outros sistemas.

### Instalar no Linux

Baixe `Scar-linux-x86_64.tar.gz` e `SHA256SUMS.txt` da [última versão](https://github.com/carlosfdsn/Scar/releases/latest). Extraia e inicie:

```bash
tar -xzf Scar-linux-x86_64.tar.gz
./Scar
```

Abra [http://127.0.0.1:8765](http://127.0.0.1:8765). No Linux, use a interface no navegador; a bandeja e a barra rápida global são recursos do Windows. Os dados de cada instalação ficam em `~/.scar/`. O download Linux é para x86_64 e é criado no Ubuntu 22.04.

### Instalar e iniciar

No PowerShell:

```powershell
git clone https://github.com/carlosfdsn/Scar.git
cd Scar
uv sync
uv run python launcher.py
```

O `launcher.py` abre a interface em [http://127.0.0.1:8765](http://127.0.0.1:8765). No Windows, encerre pelo menu da bandeja. Para iniciar apenas o servidor e a interface web, sem bandeja nem barra rápida:

```powershell
uv run uvicorn main:app --host 127.0.0.1 --port 8765
```

Para atualizar uma cópia já clonada, encerre o Scar, execute `git pull --ff-only origin main` e `uv sync` dentro da pasta do repositório e inicie novamente. A tag de um release identifica o código usado para gerar aquele executável; alterações posteriores na `main` exigem execução pelo código-fonte até o próximo release.

## Primeiros passos

1. Abra a interface. A barra lateral contém **Nova conversa**, conversas anteriores e **Limpar histórico**. Em uma janela estreita, use o botão de conversas no canto superior esquerdo para mostrar a barra. A central de controle com pesquisa, aberta pelo **Menu** no canto superior direito concentra Tarefas, Projetos, Contexto, Conhecimento, Planos, Skills, Automações, ferramentas, Configurações e os links do autor e do repositório.
2. Digite `ajuda` na caixa principal para listar os comandos. Clique em `?` ao lado de um comando para ver sua finalidade e exemplos. **Skills** mostra os recursos iniciados por `/`.
3. Experimente `estado` para ver um resumo do computador ou `nota comprar leite` para salvar uma nota. `status` e `estado` são equivalentes.
4. Para trabalhar com Git, cadastre e selecione uma pasta pelo botão **Projetos**. Os comandos Git não aparecem como uma lista de projetos: eles são digitados na mesma caixa principal depois da seleção.

As respostas aparecem na conversa atual. **Nova conversa** começa outra conversa; a lista lateral recupera conversas salvas. **Limpar histórico** apaga todas as conversas e mensagens após confirmação. É possível encadear comandos com `&&`, por exemplo `nota revisar código && notas`. Se uma etapa exigir confirmação ou falhar, a sequência para nesse ponto.

## Pesquisa, conversa e edição local

- `/skills` abre o painel de skills na interface web. `/help` abre a ajuda com busca por nome, descrição e categoria.
- `/todo` mostra as tarefas sem IDs visíveis; o botão redondo ao lado de cada item conclui ou reabre a tarefa e salva a mudança no SQLite.
- `/hotspots` pode analisar um projeto ativo ou uma pasta permitida. Sem projeto, oferece Documents, Downloads, Desktop e entrada de caminho completo. Use `/hotspots <pasta> | <dias>` para mudar o período.
- `/resume` lê o README do projeto e apresenta Definição, Por quê e Para quê, além do contexto de tarefas, arquivos e notas.
- `/web` responde perguntas de calendário pelo relógio local. Para conceitos e fatos, pesquisa fontes, apresenta respostas completas com links e mantém respostas verificadas na memória SQLite. Perguntas sobre parentesco exigem uma relação explícita na fonte; respostas antigas imprecisas não são reutilizadas.
- O seletor FN ao lado de Enviar define Auto, Low, Medium ou High. Auto usa Low para conversa leve e amplia a pesquisa para perguntas mais complexas. Uma seleção manual permanece fixa até ser trocada.
- `/edit` abre um explorador de arquivos na própria interface, com pastas permitidas, busca e seleção do arquivo. `/edit <arquivo>` abre diretamente um arquivo de texto UTF-8 do projeto ativo ou de pastas configuradas, incluindo `.gitignore`. Revise o diff, confirme para salvar e use `/edit undo` para restaurar o último backup. Backups ficam em `~/.scar/edit-backups/`.

## Projetos e Git

### Cadastrar e selecionar

1. Prepare uma pasta que já seja um repositório Git. Ela precisa existir e conter `.git`; para uma pasta nova, entre nela pelo terminal e execute `git init` antes de cadastrá-la.
2. Clique em **Menu → Projetos**.
3. Preencha somente **Nome** e **Caminho** absoluto da pasta, por exemplo `C:\caminho\do\repositorio`, e clique em **Salvar projeto**. O nome deve ser único, sem distinção entre maiúsculas e minúsculas.
4. Confira o indicador **Git válido** e clique em **Selecionar**. O nome do projeto ativo aparece no topo da interface.

No modal, **Editar** altera nome ou caminho; **Remover** exclui apenas o cadastro do Scar, após confirmação. Nenhuma dessas ações apaga a pasta do projeto. **Sair**, no cartão do projeto ou ao lado do nome no topo, limpa a seleção ativa sem remover o cadastro. Você pode selecionar o mesmo projeto novamente. Se a pasta ou o `.git` desaparecer, o cadastro continua visível como inválido, mas não pode ser selecionado até que o caminho seja corrigido.

Os projetos cadastrados e a seleção ativa ficam em `~/.scar/projects.json`, ou na pasta indicada por `SCAR_DATA_DIR`.

### Executar comandos Git

Depois de selecionar um projeto, digite os comandos na caixa principal, sem acrescentar o nome ou o caminho do projeto:

```text
git status
git diff
git log --oneline -5
git push
```

O Scar executa comandos Git usando o caminho do projeto ativo como diretório de trabalho. Sem projeto ativo válido, o comando retorna um erro. `status` sozinho informa o estado do computador; `git status` informa o estado do repositório. Opções Git que alteram o diretório de trabalho, como `-C`, `--git-dir` e `--work-tree`, são rejeitadas para evitar que o comando saia do projeto selecionado.

`git pull` sem argumentos pede confirmação e executa `git pull --ff-only`. `git commit` sem argumentos propõe uma mensagem Conventional Commits, lista os arquivos incluídos e pede confirmação. Use `git commit --message "feat: melhorar busca"` para informar a mensagem e manter a prévia. Esse fluxo ignora nomes comuns de arquivos secretos, recusa conflitos e alterações já preparadas, e exige nova prévia caso os arquivos mudem antes da confirmação. Mutações Git e envio ao remoto passam por confirmação no Scar.

O comando `new python <nome>` cria uma pasta de projeto com `uv init` dentro do diretório `projects` configurado. O cadastro no modal e a seleção ativa são etapas separadas. `backup <pasta>` também é separado: cria um ZIP com data e hora na pasta Backups configurada e procura a pasta nas raízes indexadas.

## Comandos disponíveis

Use `ajuda`, `help` ou `menu` para ver a lista mantida pelo aplicativo. Nos exemplos abaixo, `<valor>` indica um argumento obrigatório e `[valor]` um argumento opcional; não digite os sinais de `< >` ou `[ ]`. Alguns comandos têm aliases em português.

| Área | Exemplos | Resultado |
| --- | --- | --- |
| Computador | `status`, `sys`, `ports`, `ip`, `ping example.com` | Resumo, monitoramento, portas e rede. `sys` mostra CPU, RAM, disco e processos com atualização ao vivo. |
| Arquivos | `find relatório`, `open pasta`, `open code`, `open terminal`, `largest Downloads`, `hash arquivo.txt` | Localiza, abre ou inspeciona arquivos e pastas das raízes configuradas. |
| Arquivos compactados | `unzip recent`, `unzip arquivo.zip`, `zip pasta`, `backup pasta` | Extrai ZIP/TAR ou cria ZIP. `unzip recent && open` também abre o destino. |
| Organização | `organize downloads`, `batch rename pasta`, `watch C:\Projetos`, `clean temp`, `clean cache`, `empty trash` | Organiza Downloads, renomeia arquivos, adiciona uma raiz ao índice ou pede confirmação para limpar dados. |
| Projetos e Git | `new python exemplo`, `git status`, `git diff`, `git log`, `git pull`, `git commit`, `git push` | Cria uma pasta de projeto ou executa Git no projeto ativo. |
| Notas e tempo | `note texto`, `notes`, `remember termo`, `remind 10m texto` | Salva notas, consulta a memória e agenda um lembrete temporário. |
| Área de transferência | `clip`, `clip json`, `clip oneline`, `clip base64 encode`, `clip base64 decode` | Mostra o histórico recente ou transforma o conteúdo atual da área de transferência. |
| Utilitários | `calc 2 + 3 * 4`, `password 24`, `qr texto`, `convert dados.csv to json` | Calcula, copia uma senha, gera QR ou converte arquivos. |
| Navegação | `search assunto`, `google assunto`, `yt assunto`, `gh assunto`, `docs python` | Abre buscas ou documentação no navegador. |
| Personalização | `alias nome = comando`, `aliases` | Salva e lista atalhos de comandos. |

`kill <porta|processo>` procura um processo para encerramento com confirmação. Comandos que removem, substituem, movem ou renomeiam arquivos em lote também apresentam uma confirmação quando indicado pelo fluxo. `open` pode iniciar programas instalados; use nomes e caminhos que você reconheça.

O Scar reconhece aliases como `estado` para `status`, `sistema` ou `pc` para `sys`, `abrir` para `open`, `descompactar` para `unzip`, `compactar` para `zip`, `encontrar` para `find`, `calcular` para `calc` e `memoria` para `remember`. Consulte `ajuda` para a lista atual.

## Skills com barra

Os comandos iniciados por `/` ficam em `skills/` e também aparecem no painel **Skills**:

| Skill | Exemplo | Função |
| --- | --- | --- |
| `/todo` | `/todo comprar leite`, `/todo done 3`, `/todo rem 3` | Criar, listar, editar, concluir ou remover tarefas por comando. |
| `/web` | `/web o que é FastAPI?` | Pesquisar páginas públicas e apresentar uma resposta com fontes. |
| `/browser` | `/browser text https://example.com \| main` | Ler título, texto, até 25 links ou capturar a tela de uma página. |
| `/inspect` | `/inspect main.py` | Ler estrutura e metadados de um arquivo permitido sem executá-lo. |
| `/compare` | `/compare SQLite \| PostgreSQL` | Mostrar pesquisas com fontes lado a lado. |
| `/create-graph` | `/create-graph javascript` | Gerar uma prévia visual e um ZIP de vault Obsidian para um tema ou uma pasta configurada. |

`/browser` exige uma URL HTTP ou HTTPS completa. Ele tenta usar o Chrome instalado; se precisar do Chromium do Playwright, execute `uv run playwright install chromium` na instalação pelo código-fonte. `/web` e `/compare` dependem de acesso à internet e de páginas públicas. A pesquisa não usa LLM; respostas anteriores com fontes podem ser reutilizadas temporariamente pela memória local. `/create-graph` limita a análise de uma pasta a 2.000 itens. Os arquivos gerados ficam em `~/.scar/graphs/`.

## Tarefas, lembretes e notificações

O botão **Tarefas** abre o gerenciador para criar, editar, concluir e remover tarefas. Cada tarefa pode ter vários horários de lembrete. O comando `/todo` oferece as mesmas operações básicas em texto. Tarefas e horários ficam em `~/.scar/todos.sqlite3` e sobrevivem à reinicialização.

Para receber notificações do navegador, clique em **Ativar notificações do navegador** no painel de tarefas e conceda a permissão solicitada. O navegador precisa oferecer suporte a Push, e o Scar precisa continuar em execução para enviar os avisos. Se o navegador ou o serviço de Push estiver indisponível, os eventos ainda podem aparecer na página. **Pausar avisos**, na bandeja ou em Configurações, suspende a entrega de lembretes até a retomada.

`remind 10m texto` agenda um lembrete persistente local.

## Barra rápida e configurações

No Windows, pressione **Ctrl+Alt+S** ou escolha **Barra rápida** no menu da bandeja. Digite parte do nome de um arquivo para pesquisar o índice. Selecione um resultado e pressione Enter para abrir a pasta que o contém; a pesquisa não executa o arquivo. Comece com `>` para executar um comando do Scar, por exemplo `> git status`. Comandos que exigem confirmação mostram uma ação separada. Use as setas para navegar, **Ctrl+Shift+C** para copiar o caminho selecionado e **Escape** para ocultar a barra.

Em **Configurações**, você pode alterar idioma, tema, etapas do comando, animações, brilho do cursor, pausa de avisos, inicialização com o Windows e atalho da barra rápida. O atalho aceita duas ou três teclas entre Ctrl, Alt e Shift combinadas com Espaço, uma letra, um número ou F1–F12. Algumas opções só aparecem quando o Scar é iniciado por `Scar.exe` ou `launcher.py` no Windows. Preferências visuais ficam no navegador; opções do sistema ficam em `settings.json`.

Para alterar as pastas de busca, aliases ou o editor, edite `~/.scar/settings.json` com o Scar encerrado. O arquivo é criado quando uma configuração é salva. As chaves principais são `directories` (`downloads`, `documents`, `desktop`, `projects`, `backups`), `watched`, `aliases` e `editor`. As pastas padrão usam os diretórios correspondentes dentro da pasta pessoal do usuário. `watch <caminho>` adiciona uma pasta à lista `watched` com o Scar aberto. As operações locais que procuram arquivos só aceitam caminhos nas raízes configuradas; o cadastro de projetos Git possui validação própria e pode apontar para outra pasta.

## Scar Context

O Scar Context usa a linha do tempo SQLite existente, IDs persistentes de projetos e regras de inferência locais. Não utiliza LLM, não captura teclas, janelas ou conteúdo de outros aplicativos e não cria um serviço de monitoramento adicional. Usa categorias de comandos (sem seus argumentos), seleções de projeto e eventos de arquivos das pastas monitoradas.

- **Projetos recentes:** mostra projetos cadastrados com atividade observada nos últimos 30 dias, mesmo após renomeá-los.
- **Vínculos:** reúne arquivos recentes permitidos, tarefas e anotações explicitamente vinculadas ao projeto e planos pendentes. O grafo também relaciona tarefas/anotações a arquivos quando o nome completo do arquivo aparece no texto.
- **Hábitos:** identifica comandos bem-sucedidos usados pelo menos três vezes em dois dias diferentes, num período de 30 dias; sugere atalhos e ações de revisão, sem executá-las automaticamente.
- **Retomada:** recupera a última ação registrada, tarefas, notas, arquivos e planos a revisar. Retomar seleciona o projeto Git, sem reabrir arquivos, repetir comandos ou executar planos. Para um plano existente, revise `plan show ID` antes de autorizar a execução.
- **Privacidade:** o painel permite pausar novos registros contextuais ou limpar o histórico usado pelo Context. A linha do tempo de auditoria independente, tarefas, notas e planos são preservados. Arquivos ocultos, gerados e nomes comuns de segredos são excluídos do contexto; alterações de arquivos são observações, não prova de uso humano.

Abra **Menu → Contexto** ou use os comandos:

| Comando | Ação |
| --- | --- |
| `/context` | Mostrar contexto, vínculos e grafo. |
| `/recent` | Mostrar atividades recentes. |
| `/habits` | Mostrar hábitos sustentados por evidências. |
| `/suggest` | Mostrar sugestões por regras. |
| `/resume` | Selecionar o projeto recente e recuperar seu contexto. |
| `/resume Nome do projeto` | Retomar um projeto cadastrado específico. |

Para criar vínculos explícitos, selecione um projeto e digite `/todo project Revisar main.py` ou `note project main.py precisa de testes`. O formulário de tarefas também permite marcar **Vincular ao projeto ativo**. Registre a pasta com `watch <pasta>` para observar alterações nos arquivos permitidos. O grafo é gerado sob demanda com limites de resultados, sem manter tudo na RAM. Em **Menu → Conhecimento**, explore o grafo em Canvas com pesquisa, filtros, zoom, arraste, pausa da física, enquadramento e inspeção das relações reais. Os arquivos dos projetos são agrupados por pastas; a simulação é encerrada ao fechar. Sugestões aparecem no painel e no atalho contextual do menu.

## Desempenho e memória

- A interface nativa Qt é criada apenas ao abrir a barra rápida pela primeira vez. O atalho e a bandeja já funcionam antes disso.
- Pesquisa web, tradução, detecção de idioma, Playwright e chaves criptográficas Push são carregados sob demanda.
- A indexação grava lotes de até 500 arquivos, mesmo em pastas extensas, e o grafo limita a consulta de tarefas antes de carregá-las.
- Os sprites nativos são armazenados no tamanho da tela; a consulta de eventos da barra é desacelerada quando ela está oculta.

Medição de inicialização em Linux, Python 3.12, Qt offscreen, em processo novo e com diretório de dados temporário (RSS, sem navegador nem serviços em execução):

| Cenário | Antes | Depois |
| --- | ---: | ---: |
| API carregada | 71,1 MiB | 44,3 MiB |
| API + bandeja, como entregue ao usuário em repouso inicial | 149,1 MiB (Qt criado) | 47,5 MiB (Qt adiado) |
| API + bandeja + barra rápida criada | 149,1 MiB | 118,0 MiB |

Esses valores são uma referência de componentes, não a medição do processo completo no Windows. Depois do primeiro uso, o Qt permanece carregado até o Scar sair; pesquisas, PDFs, navegador e o volume dos dados podem aumentar a memória. Para repetir a medição no seu PC:

```powershell
uv run python scripts/measure_memory.py --quickbar
```

Para executar sem a interface nativa e bandeja, use o modo web por Uvicorn descrito acima. Compare o consumo do processo no Gerenciador de Tarefas antes e depois de abrir a barra rápida, com as mesmas pastas e sem contar o navegador.

## Dados locais e arquitetura

Por padrão, os dados ficam em `~/.scar/` (`C:\Users\<usuário>\.scar` no Windows). Defina `SCAR_DATA_DIR` antes da inicialização para usar outra pasta. `SCAR_PORT` altera a porta local, cujo padrão é `8765`.

| Caminho | Conteúdo |
| --- | --- |
| `settings.json` | Pastas configuradas, aliases, editor e opções do sistema. |
| `projects.json` | Projetos cadastrados e identificador do projeto ativo. |
| `state.json` | Histórico recente, notas e histórico da área de transferência. |
| `files.sqlite3` | Índice local de arquivos. |
| `todos.sqlite3` | Tarefas, lembretes e inscrições Push. |
| `conversations.sqlite3` | Conversas e mensagens. |
| `memory.sqlite3` | Notas e respostas de pesquisa com fontes. |
| `graphs/` | Grafos e ZIPs de vault Obsidian gerados. |
| `web-push-private.pem` | Chave privada usada para notificações Push. |

O índice percorre as pastas configuradas ao iniciar, acompanha alterações e faz uma reconciliação periódica. `main.py` fornece a API local FastAPI e os arquivos da interface em `static/`. `app/engine.py` interpreta os comandos, `app/actions.py` executa ações, `app/projects.py` gerencia os projetos e `skills/` registra os comandos com barra. `launcher.py` coordena o servidor, a bandeja e a barra rápida. Os testes ficam em `tests/`.

O armazenamento da versão 0.2.0 também inclui bancos SQLite de automações, planos, extensões, grafo de conhecimento, conteúdo indexado, linha do tempo e diário de movimentos; veja [os detalhes](docs/0.2.0-local.md).

## Segurança e limites

- O servidor aceita apenas acessos locais e verifica o cabeçalho de origem. Ele não deve ser publicado na rede.
- Operações de arquivo procuram caminhos dentro das pastas configuradas; selecione conscientemente os diretórios adicionados com `watch`.
- Confirmações aparecem nas operações que o Scar identifica como sensíveis. Comandos Git digitados livremente, como `git push` ou formas avançadas de `git commit`, são executados pelo Git; revise o comando antes de enviá-lo.
- A prévia especial de `git commit` não substitui a revisão do repositório. Confira alterações com `git status` e `git diff`.
- Pesquisas e traduções podem enviar consultas ou conteúdo a serviços externos. `/browser` abre URLs informadas pelo usuário; notificações Push dependem da infraestrutura do navegador.

## Testes e releases

Para executar a suíte pelo código-fonte no PowerShell:

```powershell
uv sync --group dev
New-Item .tmp -ItemType Directory -Force | Out-Null
uv run python -m pytest -q
```

O CI executa os testes em Windows, revisão de dependências em pull requests e CodeQL. Uma tag `v*` inicia o workflow que testa, gera `Scar.exe`, faz uma verificação de inicialização, calcula `SHA256SUMS.txt` e publica o release. Ao preparar uma versão, atualize `version` em `pyproject.toml`, atualize `uv.lock`, execute os testes e crie a tag correspondente no commit desejado.

## Solução de problemas

| Situação | Verificação |
| --- | --- |
| O botão novo não aparece após atualizar | Saia do Scar antigo pela bandeja, inicie novamente e recarregue a página com **Ctrl+F5**. Uma segunda execução de `launcher.py` pode apenas abrir a instância antiga. |
| A página local não abre | Confirme que o Scar está em execução e que a porta `8765` não está ocupada por outro programa. |
| Um projeto aparece como Git inválido | Confira se o caminho aponta para uma pasta existente cuja raiz contém `.git`; edite o cadastro se a pasta mudou. |
| `git status` informa que não há projeto ativo | Abra **Projetos** e clique em **Selecionar** em um repositório válido. |
| Um comando de arquivo não encontra a pasta | Verifique `settings.json` ou adicione a pasta com `watch <caminho>`. O cadastro de projetos não adiciona a pasta ao índice de arquivos. |
| `open code` não funciona | Verifique se o comando `code` do VS Code está no `PATH` ou altere `editor` em `settings.json`. |
| `/browser` não inicia | Instale o Chrome ou, na instalação pelo código-fonte, execute `uv run playwright install chromium`. |
| Um lembrete não aparece | Verifique se o Scar continua aberto, se os avisos não estão pausados e se o navegador concedeu permissão para notificações. |

## Licença

O Scar é distribuído sob a [Licença MIT](LICENSE). Ao redistribuir o software, mantenha o aviso de direitos autorais e a licença.
