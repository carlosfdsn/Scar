# Auditoria antes da implementação — LUTIC 0.4

Auditoria local em 20/12/2026. Nenhum cache, dependência instalada ou arquivo de credenciais foi usado como referência.

| Área | Arquivos/pastas | Situação inicial |
| --- | --- | --- |
| Núcleo | `src/core.js`, `planner.js` | Regras PT-BR, ações reais, JSON persistente; sequências perdem checkpoints ao repetir. Não existe núcleo Python. |
| Builder | `src/builder.js` | Site, portfólio e tarefas estáticas; sem compilação ou API. |
| Contexto | `src/cognition.js` | Recuperação TF-IDF/trigramas, relações e feedback; não separa memória pessoal/projeto. |
| Observação | `src/observer.js` | Inventário limitado, símbolos e imports; observa instalação/workspace automaticamente. |
| Servidor | `src/main.js` | HTTP local, sessão, agendamentos, arquivos e ciclo de vida. Reaproveitável como host de compatibilidade. |
| Interface | `public/index.html`, `app.js`, `style.css`, `orb.js` | Chat, navegação, temas e Canvas funcionais. Preservar. |
| Testes | `test/core.test.js`, `cognition.test.js`, `observer.test.js`, `server.test.js` | **8/8 passaram antes das alterações**, incluindo integração HTTP e ZIP Windows. |
| Configuração | `package.json`, `LUTIC.vbs` | Node sem dependências externas, inicializador Edge. Sem lockfile ou configuração Python. |
| Documentação | `README.md` | Explica corretamente limites da versão 0.4. |

## Topy consultado

Referência principal: `C:/Users/carlo/Downloads/Topy/topy`; inventário também comparado com `topy-ajustado/topy`. Não foram alterados.

- `topy/userprofile.py`: fatos declarados/observados, preferências; aproveitar distinção de origem, sem copiar inferência indiscriminada de dados pessoais.
- `memory.py`, `db.py`, `history.py`: SQLite, contexto recente, recuperação e relações. Aproveitar desenho, implementando escopos explícitos e exclusão.
- `orchestrator.py`, `pending.py`, `oplog.py`: plano, pendências e evidências. Aproveitar checkpoints duráveis, sem adicionar agentes fictícios.
- `lab.py`, `sandbox.py`, `skills.py`: testar antes de promover soluções; limites e histórico. O laboratório tem modelos e correções limitadas, não programação geral. Audit hooks/processos separados não equivalem a VM isolada.
- `research.py`, `study.py`: coleta/ranking. A implementação começa também por enciclopédia/busca geral; LUTIC priorizará documentação oficial com orçamento e deduplicação.
- `classifier.py`, `understanding.py`, `text.py`, `brain.py`: regras e classificação local; não comprovam entendimento irrestrito.
- `main.py`, `static/`: API/interface próprias; não há benefício em substituir a interface LUTIC existente.
- `tests/`: testes de memória, laboratório, ferramentas, API e orquestração; examinados como referência, não executados nem declarados aprovados nesta auditoria.
- `pyproject.toml`: FastAPI, uvicorn, scikit-learn, httpx, APScheduler e utilitários. O novo núcleo pode começar só com biblioteca padrão Python, sem importar essas dependências.

## Etapas decididas

1. Preservar host/interface e testes existentes; adicionar núcleo Python por protocolo JSON local e SQLite.
2. Perfil conversado, memória por escopo/origem, permissões, inventário, busca e grafo.
3. Builder por requisitos, extensões locais revisadas e checkpoints. Go quando solicitado, Python para núcleo e API alternativa. Recusar requisitos fora das capacidades declaradas.
4. Pesquisa como dados, fontes/versionamento/orçamento; habilidades somente após testes executados pelo próprio Builder.
5. Prova reproduzível: perfil, reinício real do núcleo, API Go + HTML/JS consumidor e mudança de requisitos com testes comportamentais.

## Limites deliberados

Não há LLM, instalação automática de pacotes, execução de código de páginas nem promessa de síntese arbitrária. Diretório de staging e ambiente limpo isolam artefatos, mas não são uma barreira de segurança do sistema operacional. Execução restringe-se a componentes internos revisados; projetos externos modificados não são executados pelo Builder.
