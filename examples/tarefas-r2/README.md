# Minhas tarefas

API local com página consumidora.

Iniciar: `go run .`. Abra http://127.0.0.1:8080. Configure PORT para outra porta.

Dados ficam em memória; sem autenticação, destinado a uso local. Dependências: somente bibliotecas padrão.

## Aceitação

- GET /api/tarefas retorna coleção JSON vazia inicialmente
- POST valida tipos/campos obrigatórios, retorna 201 e id; GET inclui o registro
- Campos desconhecidos e JSON inválido retornam 400
- Métodos não suportados retornam 405
- HTML usa app.js; formulário envia JSON à API e renderiza os dados retornados
- GET aceita filtro exato por concluida
- GET aceita filtro exato por prioridade
