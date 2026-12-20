# LUTIC

Base desktop local para Windows, sem LLM. O planejamento usa regras determinísticas e executa ações reais dentro da pasta de trabalho selecionada.

## Iniciar

Requisitos: Windows, Node.js 22 ou superior e Microsoft Edge.

Abra `LUTIC.vbs` para iniciar a janela em modo aplicativo. O processo permanece ativo quando a janela é fechada. Reabra o arquivo para voltar ao workspace. Em Settings, **Encerrar LUTIC** encerra o processo e os agendamentos.

Para desenvolvimento, execute `npm start` e abra o endereço local exibido no terminal. Não há dependências externas para instalar. Use `npm test` para executar os testes.

## Primeiros passos

O LUTIC cria automaticamente uma pasta de trabalho em `%USERPROFILE%\.lutic\workspace` quando nenhuma foi escolhida. Em Computer, você pode selecionar outra pasta existente. Exemplos de solicitações no chat

- `Analise os arquivos`
- `Diagnostique o projeto`
- `Crie um site chamado exemplo`
- `Crie um site de lista de tarefas chamado tarefas e depois verifique o site`
- `Crie um site chamado portfolio e depois compacte o site`
- `Leia o arquivo "README.md"`
- `Verifique "README.md"`
- `Compacte "exemplo"`
- `Extraia "exemplo.zip"`
- `Execute testes` ou `Execute build` para os scripts npm correspondentes
- `Lembre que prefiro português`
- `Mostre memórias`
- `Redija: Primeiro ponto; Segundo ponto` para formatar trechos fornecidos

Anexos são copiados para a pasta selecionada, até 10 MB, sem substituir arquivos existentes. A leitura textual aceita arquivos de até 2 MB. CSV é tratado como texto. O leitor ainda não extrai conteúdo de PDF, DOCX ou XLSX.

## Arquitetura

- `src/core.js` reúne planejamento por regras, execução, inspeção e persistência. Sequências de até cinco etapas reutilizam o caminho criado na etapa anterior. Solicitações idênticas em execução são reutilizadas.
- `src/builder.js` gera sites estáticos, portfólios e listas de tarefas com armazenamento no navegador.
- `src/planner.js` define o contrato de planos aceitos. O construtor de `Engine` aceita um planejador assíncrono alternativo que recebe a solicitação e o contexto local. Adaptadores de modelos podem implementar esse contrato. Nenhum provedor de IA externo está conectado nesta versão.
- `src/main.js` serve a interface local, mantém agendamentos e coordena as ações.
- `public/` contém a interface responsiva e os temas. O núcleo visual usa projeção 3D em Canvas 2D, com resposta ao ponteiro. As animações respeitam movimento reduzido.
- O estado é salvo em `%USERPROFILE%\.lutic\state.json`. A variável `LUTIC_DATA_DIR` permite escolher outra pasta de dados.

## Agendamentos e recuperação

Automations permite intervalos em minutos e uma condição opcional de existência de arquivo ou pasta. Os agendamentos funcionam enquanto o processo estiver ativo. Background mostra resultados e permite interromper ou tentar novamente tarefas. Ao reiniciar, tarefas anteriormente em execução ficam pausadas. A nova tentativa reinicia a ação desde o começo.

## Limites da base

O Builder utiliza modelos locais de site, portfólio e lista de tarefas. A interpretação usa regras e aceita os comandos descritos acima. A análise de projetos examina a pasta imediata e o `package.json`, quando presente. Não há geração livre de aplicações, integração nativa com a bandeja do Windows, serviço de inicialização automática ou notificações do sistema operacional. Os avisos aparecem dentro do LUTIC. A interface usa JavaScript e CSS locais, com janela do Edge em modo aplicativo.
