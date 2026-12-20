# Evidências e limitações de validação

Resultado final: **8 testes JavaScript + 10 testes Python passaram**, além dos testes Go/HTTP/consumidor executados dentro da prova. Uma coleta real de `docs.python.org` retornou uma fonte, sem erros, e parou por cobertura atingida.

## Etapas

| Etapa | Arquivos principais | Verificação |
| --- | --- | --- |
| Auditoria | `AUDIT.md`, `LEGACY.md` | 8 testes originais antes das mudanças; Topy examinado sem instalar dependências |
| Núcleo/perfil | `lutic/core.py`, `storage.py`, `worker.py`, `src/python.js` | Perfil, pular/corrigir/apagar, escopos, permissões, protocolo HTTP |
| Contexto | `intent.py`, `context.py`, `specs.py` | Ambiguidade entre projetos, histórico, exclusão de segredos/dependências, filtros exatos |
| Builder | `generator.py`, `components/`, `runner.py` | Go test/build, API HTTP real, execução do JS servido, API Python alternativa |
| Recuperação | `tests/test_core.py`, `scripts/prove.py` | Processo Python realmente encerrado e reiniciado no checkpoint 2; geração não repetida |
| Pesquisa | `research.py` | Deduplicação, orçamento, critério de parada, rejeição de destinos fora da documentação oficial e nenhuma execução |
| Interface | `public/core-ui.js`, `app.js`, `style.css` | Navegador real: perfil avança uma pergunta, pular funciona, Builder/Memory renderizam; API Go recebe formulário e filtro |

## Prova reproduzível

`docs/proof.json` contém a prova final e os logs das ferramentas. `proof-initial.json` preserva a primeira execução. Os projetos corrigidos ficam em `examples/verified/`; os exemplos iniciais foram preservados em `examples/`.

1. Perfil fictício completo salvo em banco dedicado.
2. API Go de tarefas planejada e gerada; processo encerrado antes dos testes.
3. Novo processo recupera a tarefa pausada no checkpoint 2 e termina testes/publicação.
4. Segundo pedido adiciona `prioridade:number` e filtro somente por `concluida`, produzindo outra revisão sem alterar a primeira.
5. Terceiro projeto usa Python, entidade produtos, campos `nome/preco` e filtro por `preco`.

O teste automático do consumidor executa o JavaScript servido com adaptador DOM mínimo, faz POST na API real, verifica renderização e filtro. Isso é complementado pela verificação manual via automação de navegador da primeira revisão Go evoluída. Os testes não simulam todas as diferenças entre navegadores.

## Comandos

```powershell
npm test
npm run test:python
# Ou ambos:
npm run test:all
# Outra prova permanente, sem sobrescrever exemplos existentes:
python -m scripts.prove --output examples/minha-prova --state .lutic/minha-prova
```

Use `LUTIC_PYTHON` quando o alias `python` do Windows não apontar ao interpretador instalado. Os testes Python também localizam instalações do Python Install Manager.

## Ainda falta

Edição genérica de projetos externos; execução de código arbitrário em contêiner/VM; geração de novas implementações por pesquisa; descoberta automática ampla de fontes; tradução livre; APIs com banco persistente/autenticação e extensões além das fornecidas. A classificação local é finita e pede esclarecimento fora das capacidades suportadas. Resultados não são apresentados como inteligência geral.
