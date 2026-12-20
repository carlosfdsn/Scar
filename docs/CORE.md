# Núcleo Python 0.5

## Como funciona

`src/main.js` continua servindo a interface JavaScript e as ações anteriores. `src/python.js` localiza Python 3.11+, inicia `python -m lutic.worker` e troca mensagens JSON por pipes locais. O núcleo Python é responsável por perfil, permissões, memória contextual, requisitos, execução durável, pesquisa e habilidades. Nenhum LLM ou serviço de inferência está conectado.

O banco novo é `LUTIC_DATA_DIR/python/core.sqlite3`. O JSON anterior permanece em `LUTIC_DATA_DIR/state.json`; não é sobrescrito nem convertido silenciosamente. Sem variável, os dados ficam em `~/.lutic`. O perfil visual de demonstração e as provas usam diretórios próprios no repositório e não alteram seu perfil pessoal.

## Perfil e memória

O Chat pergunta uma coisa por vez: nome, idioma, objetivos, projetos e forma de ajuda. Todas as perguntas podem ser puladas. Settings permite voltar a qualquer campo. Memory permite consultar, corrigir e apagar fatos pessoais e decisões por projeto. Uma correção explícita de “prefiro…” substitui a preferência anterior, em vez de acumular afirmações conflitantes.

- `provenance=user`: declaração/correção da pessoa, confiança 1 na origem (não na veracidade).
- `provenance=observation`: metadados e símbolos observados; confiança 0,7, não uma declaração pessoal.
- Observações corrigidas viram decisões declaradas. Exclusões de observações deixam uma supressão por caminho, sem guardar o texto removido; uma nova varredura não as recria.
- Buscas sem projeto consultam apenas memória pessoal. Com projeto, combinam memória pessoal, decisões daquele projeto, arquivos e relações. Memórias de outro projeto não entram na busca.
- A preferência de idioma é registrada; a interface e os textos internos desta versão continuam em PT-BR, com os rótulos legados de navegação. Não há tradução livre automática.

## Contexto e referências

`intent.py` contém um classificador PT-BR local por exemplos e similaridade lexical. `context.py` combina relevância, seis interações recentes do mesmo thread e relações do grafo. A pontuação é evidência para recuperação, não prova de entendimento geral.

“Ao anterior” usa o projeto explícito, nome mencionado ou projetos associados ao histórico do thread. Com duas opções relevantes, a tarefa fica `needs_clarification` e a interface oferece a escolha; não escreve arquivos enquanto a referência está ambígua. A gramática suporta campos tipados, linguagem, endpoint e filtros. Pedidos de login, banco persistente, pagamentos ou capacidades não disponíveis retornam a lacuna e pedem reformulação.

## Permissões e limites de execução

Em Computer, selecione a pasta de trabalho e autorize cada pasta separadamente:

- `read`: inventariar e consultar o projeto;
- `build`: criar novos artefatos nessa pasta;
- `execute`: compilar/testar os componentes gerados pelo Builder.

Revogar bloqueia a próxima etapa que exige a permissão. A instalação não é mais observada automaticamente. Os comandos legados explícitos de arquivos/npm continuam disponíveis e não devem ser confundidos com a execução restrita do novo Builder.

O Builder gera em staging próprio, usa ambiente sem credenciais herdadas, desativa downloads de módulos Go, limita duração de subprocessos e inicia servidores somente em loopback para testes. Código de pesquisa nunca passa ao executor. Apenas arquivos produzidos por componentes locais revisados são executados; arquivos extras em staging bloqueiam o teste.

**Este isolamento de diretório/processo não é um sandbox de segurança do sistema operacional.** Código arbitrário e extensões externas não são executados. Isolamento por contêiner/VM é uma etapa futura. O Builder não instala ferramentas: Python, Node e Go precisam estar disponíveis.

## Builder e recuperação

Plano: `inspect → generate → test → publish`. SQLite salva plano, critérios, progresso, erros e evidências após cada etapa. Reiniciar marca tarefas pendentes/em execução como pausadas. Retomar continua no checkpoint. Compilação pode ser repetida quando a interrupção acontece durante o teste; publicação tem recibo idempotente. Pausar durante uma etapa respeita o checkpoint assim que ela termina. A interface continua consultável durante compilação.

O gerador compõe componentes a partir de um schema, em vez de escolher sempre uma aplicação inteira pronta. Suporta API Go ou Python e página HTML/CSS/JS com GET, POST, validação de campos, armazenamento em memória e filtros exatos. A evolução cria outra pasta (`nome-r2`) com vínculo à anterior. O Builder verifica o manifesto do projeto de origem; se houver modificações externas, informa que falta uma extensão de edição em vez de ignorar alterações.

`gofmt` é o reparo automático implementado. Falhas de testes permanecem registradas para correção e retomada; não há promessa de consertar código arbitrário. Requisitos, testes nativos Go, compilação, HTTP real e consumidor JavaScript real precisam passar antes de publicar e registrar uma habilidade.

## Pesquisa e habilidades

Research aceita URLs de `go.dev`, `pkg.go.dev`, `docs.python.org` e `developer.mozilla.org`. Versão e termos de cobertura são obrigatórios. Os limites são 1–1.000 URLs, até 45 segundos por rodada, 500 KB por página e 3 MB por rodada; mais de dez fontes exige justificativa. URLs e conteúdo são deduplicados. A coleta para ao atingir cobertura, tempo, bytes, orçamento ou esgotar fontes.

O relatório guarda fonte, versão solicitada, indicação separada de versão encontrada no texto, hash, trecho, cobertura, erros e condições de uso. Um texto de página não pode emitir ações. Não há instalação, execução de exemplos ou conversão automática de texto em código. O coletor parte de URLs oficiais fornecidas; descoberta automática ampla de URLs ainda não está implementada.

Habilidades guardam schema validado, evidências reais, versão da ferramenta, referências e restrições. Receitas compatíveis são apontadas em novos planos e seus componentes são revalidados. Isso é reaproveitamento de procedimentos verificados, não síntese irrestrita de novos algoritmos a partir da web.

## Extensões

`lutic/generator.py:EXTENSIONS` é o registro local revisável. Uma nova linguagem precisa implementar renderização a partir de requisitos validados, declarar arquivos gerados, adicionar ferramentas permitidas em `runner.py` e testes comportamentais. Não há carregamento automático de plugins de diretórios, páginas ou pacotes baixados.

Exemplo de contrato estruturado (`POST /api/core/submit`, com token da sessão):

```json
{
  "input": "API de livros",
  "workspace": "C:\\Projetos",
  "defer": true,
  "spec": {
    "name": "biblioteca",
    "language": "go",
    "endpoint": "/api/livros",
    "title": "Biblioteca",
    "fields": [
      {"name": "titulo", "type": "string", "required": true},
      {"name": "paginas", "type": "number", "required": true}
    ],
    "filters": ["titulo"]
  }
}
```

A API expõe `profile`, `memory`, `forget`, `permission`, `search`, `inspect`, `submit`, `clarify`, `resume`, `pause` e `research`. O endpoint interno `step` não é exposto ao navegador. O servidor mantém o token de sessão do LUTIC e escuta apenas em `127.0.0.1`.

## Referências oficiais consultadas

- [net/http](https://pkg.go.dev/net/http) e [testing](https://pkg.go.dev/testing), complementadas pelos testes executados com Go 1.27.3 instalado.
- [sqlite3 do Python](https://docs.python.org/3/library/sqlite3.html), com Python 3.15.2 instalado.
- [http.server](https://docs.python.org/3/library/http.server.html): referência da extensão Python local.
