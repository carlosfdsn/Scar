# LUTIC 0.5 — assistente local e Builder

Evolução do LUTIC existente, sem LLM. Núcleo Python com SQLite; interface JavaScript, temas, chat e ações anteriores preservados. Go é usado quando solicitado para os projetos gerados.

## Iniciar

Requisitos: Node.js 22+, Python 3.11+ com sqlite3 e, para gerar APIs Go, Go 1.22+. Nenhuma dependência externa precisa ser instalada pelo LUTIC.

```powershell
npm start
```

Abra o endereço local impresso no terminal. No Windows, `LUTIC.vbs` continua abrindo a janela Edge. Se necessário, defina `LUTIC_PYTHON` com o caminho completo do interpretador. `LUTIC_DATA_DIR` escolhe o diretório de dados; `LUTIC_PORT` escolhe a porta.

## Primeiro uso

O Chat pergunta nome, idioma, objetivos, projetos e preferência de ajuda, uma pergunta por vez, com opção de pular. Em **Computer**, selecione a pasta e autorize leitura, criação e execução separadamente. Em **Memory**, consulte, corrija ou apague fatos pessoais, decisões e observações por projeto.

Em **Builder**, experimente:

- `Crie uma API em Go chamada tarefas com página HTML`
- Selecione o projeto criado e peça `Adicione prioridade:number e filtro por concluida`
- `Crie API Python de produtos chamada catalogo com filtro por preco`

O plano, critérios de aceitação e checkpoints ficam salvos. Marque “Salvar plano para retomar depois” para adiar. Após reiniciar, use “Retomar checkpoint”. As evoluções criam novas revisões, preservando os arquivos anteriores.

## Projetos entregues

Os exemplos finais estão em [examples/verified](examples/verified):

- `tarefas`: API Go + página HTML/CSS/JS consumidora.
- `tarefas-r2`: revisão com prioridade obrigatória e filtro por conclusão.
- `catalogo`: API Python de produtos com schema e filtro diferentes.

Para testar a revisão Go:

```powershell
cd examples/verified/tarefas-r2
go test ./...
go run .
```

Abra http://127.0.0.1:8080. O formulário envia JSON à API; a lista exibe a resposta real. Para Python: entre em `examples/verified/catalogo` e execute `python main.py`. Os dados das APIs de exemplo ficam em memória e são apagados ao encerrar seus processos.

## Testes e documentação

```powershell
npm run test:all
```

- [Auditoria do LUTIC e Topy](docs/AUDIT.md)
- [Arquitetura, permissões, pesquisa e extensões](docs/CORE.md)
- [Validação e comandos de reprodução](docs/VALIDATION.md)
- [Evidências executadas](docs/proof.json)
- [Documentação histórica 0.4](docs/LEGACY.md)

A pesquisa guarda fontes, versões, orçamento e cobertura; páginas nunca viram comandos. Habilidades só são registradas após testes do Builder. O Builder atual compõe APIs de coleções a partir de requisitos tipados; não gera aplicações arbitrárias nem instala ferramentas. O staging oferece isolamento de trabalho/processo, não uma VM para código desconhecido. Limitações restantes estão detalhadas na validação.
