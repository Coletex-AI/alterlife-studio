# Tarefa prioritária para Claude: uma saída real de 1–2 blocos

Coletex definiu o objetivo em 02/10/2026: **usar o agente com o MCP do Studio e fechar um ciclo curto de
produção, em português, antes de expandir a análise narrativa e a Biblioteca para todos os vídeos.**
Codex coordena e revisa; Claude implementa e executa o ensaio. Reutilizar o que existe e economizar contexto.
Este documento estabelece a prioridade sobre o plano maior LEITURA-NARRATIVA-E-BIBLIOTECA-2026-10-02.md.
Não exige implementar todo esse plano para obter o primeiro resultado.

## Resultado esperado

Um pacote utilizável de **um ou dois blocos do piloto**, com:

- resumo do contexto da história e descrição visual/narrativa dos blocos escolhidos;
- elenco, aparências, cenário, objetos e ações coerentes com os frames e com a sequência;
- arquivos reais de referência, com legenda de qual personagem/ambiente cada imagem representa;
- um prompt de imagem e um prompt de vídeo por cena/corte necessário, escritos em português;
- falas da adaptação em português brasileiro, com indicação de locutor confirmada ou dúvida explícita;
- instruções simples para inserir referências e prompts no Flow manualmente;
- caminho para importar os resultados no Studio e conferir a prévia do trecho;
- registro de uso real do MCP e estado de validação, sem substituir o ensaio por testes simulados.

Pacote de prompts não equivale a vídeo pronto. O ciclo só fecha quando houver mídia real gerada/importada
e um trecho reproduzível. A geração manual por Coletex é aceita para essa primeira entrega.
Claude prepara tudo até esse ponto; não usa créditos de geração por conta própria.

## Atualização antes de enviar a tarefa — 02/10/2026

Claude concluiu a primeira rodada: commits locais 37f5bf7 (correções) e e362cd3 (STATUS), sobre bf35a4a,
na branch claude/brave-fermat-zuqffm. Codex conferiu os commits e o checkout limpo; não repetiu a suíte.
Os testes e ensaios de instalação/migração relatados por Claude constam do STATUS. Banco real preservado;
o alinhamento banco/código para usar o MCP continua sendo um pré-requisito antes do ensaio.

Há um novo defeito reproduzido pelo Claude no accept do Proactor/Windows, separado do _detach corrigido:
reset durante accept pode deixar o processo vivo sem responder. Está registrado no STATUS. Recomendação
do coordenador para este ensaio curto: manter o registro e monitorar responsividade, sem outro patch
interno do asyncio nesta rodada e sem troca de laço que comprometa CDP. Se ocorrer no uso normal, parar
o ensaio e registrar os dados antes de abrir a correção específica. Não reenviar gerações incertas.
Essa recomendação precisa ser passada pelo usuário ao Claude como decisão; Codex não fez push nem
alterou o servidor ou o banco nesta conferência.

## Estado anterior conferido por Codex (contexto histórico)

- HEAD local: bf35a4a, com correções ainda NÃO commitadas em vários arquivos e migrações 0010/0011 novas.
  Não resetar, sobrescrever ou fazer checkout descartando o trabalho em andamento.
- Banco habitual: schema 9; código atual de trabalho espera schema 11. check_database do MCP recusa iniciar,
  como previsto. Ainda não foi feito handshake MCP nem uso real das ferramentas nesta sessão.
- API do Studio ainda rodando respondeu ao projeto piloto: ID 68186c8f-dc1c-4e2d-aaf4-eb89be924991.
- Bloco 1: Cartaz e semelhança, intervalo atual 0–6 s. Bloco 2: A ideia do 7, intervalo atual 6–16,8 s.
  **Ambos aparecem stale:** há decisões humanas anteriores, mas as revisões atuais não estão aprovadas.
  Não usar limites antigos de 5,5/16,5 s do pacote como se fossem os atuais, nem alegar aprovação atual.
- Piloto original em inglês. O exportador FFmpeg atual conserva a trilha original e pode misturá-la com
  áudio gerado; isso precisa de tratamento explícito para a adaptação final sair em português.
- A extensão automática atual é de imagens; não presumir que ela já faça a geração de vídeo.

## Sequência da tarefa

### 1. Concluir as correções e preparar o MCP

Ler CLAUDE.md, STATUS e os documentos de continuidade; conferir a branch e alterações existentes.
Concluir/testar as correções sem apagar o trabalho. Preparar backup e alinhar código/banco pelo caminho
normal de inicialização, depois de verificar as migrações em uma cópia. MCP não deve migrar banco sozinho.
Não fazer downgrade do banco para acomodar código antigo.

Usar scripts/mcp-config.ps1 para obter caminhos da instalação. Conectar o cliente e executar handshake,
listagem de ferramentas e chamadas reais: list_projects, get_project, get_storyboard, get_transcript,
list_references, list_prompts e get_frame nos blocos escolhidos. Registrar chamadas bem-sucedidas e IDs.
Ler frames do início/meio/fim ou transições, não só um frame e a transcrição.

O MCP é stdio: roda onde o cliente/agent tiver acesso aos arquivos e ao banco. Uma sessão Claude cloud
não acessa localhost deste computador automaticamente. Se estiver na nuvem, preparar no ambiente dela
um Studio de teste com mídia/dados de revisão do piloto, usando o MCP ali e preservando a procedência;
não expor o Studio local à internet. Se a conexão real não for viável nesse cliente, explicar exatamente
o bloqueio e fornecer configuração para Claude Code local. Não chamar leitura de arquivo comum de teste MCP.

### 2. Entender o piloto e preparar só os blocos selecionados

Usar o piloto inteiro para compreender contexto; concentrar a produção nos blocos 1 e 2, ou em um deles
se isso permitir fechar o primeiro ciclo mais rapidamente. Informar a escolha e os motivos.
Separar descrição observada, interpretação narrativa e proposta criativa. Não inventar cena não vista,
identidade, locutor ou movimento sem evidência. Preservar o roteiro/ação original, sem criar outra trama.

Montar uma ficha curta de personagens/cenário/objetos e vincular esses itens às cenas. Reaproveitar a
Biblioteca já existente quando compatível, evitando duplicatas. Frames do vídeo são referências de origem,
não imagens-âncora originais recuperadas nem material gerado novo.

Para preencher o Studio, usar propostas MCP e os serviços existentes. O MCP atual não oferece criação
de entidades da Biblioteca: se isso impedir o ensaio, acrescentar apenas uma operação de proposta em
rascunho com validação/proveniência, ou entregar um pacote de proposta revisável. Não criar ferramenta
de aprovação nem contornar validações diretamente no banco.

### 3. Preparar a adaptação em português

Manter inglês e transcrição original como referência. Criar a tradução/adaptação em camada separada,
editável, preservando sentido e ação. Toda entrega de uso — títulos, descrições, instruções, prompts e
diálogos — deve estar em português brasileiro. Nome técnico de arquivo/ID pode manter formato existente.

Cada prompt precisa declarar elenco, referências correspondentes, cenário, enquadramento, ação ordenada,
continuidade, estado inicial/final e duração, com diálogo em português quando aplicável. Personagem que
não fala não deve ganhar fala nova. Quando não souber quem fala, pedir revisão em vez de fixar um locutor.

Verificar a duração que o modo/modelo escolhido do Flow aceita. Se um bloco longo exigir vários clips,
dividir em cortes de produção dentro do intervalo aprovado, mantendo o bloco editorial e seu sentido;
não mudar silenciosamente o storyboard nem prometer um clip único de duração não suportada.

### 4. Preparar imagens e um pacote que possa ser usado

Incluir referências REAIS, legíveis e com identificação. Se houver recortes, manter fonte, tempo e região
de origem. Uma imagem com elenco/cenário misturados precisa explicar o que ela orienta; não afirmar que
é uma ficha limpa ou uma vista de corpo inteiro quando isso não aparece nela.

Se faltarem imagens novas de personagem/cenário, entregar primeiro os prompts e referências para criá-las
no Flow, depois a composição da cena e o vídeo. Explicitar essa ordem e onde Coletex devolve cada resultado.
Não usar arquivos vazios, placeholders ou imagens de teste como material pronto para geração real.

Organizar a pasta por bloco/corte: descrição, prompt-imagem.txt, prompt-video.txt, falas-pt-BR e referencias/.
Acrescentar LEIA-ME com passos curtos, identificação do projeto/blocos/revisões e manifesto de fontes.
Usar a exportação oficial após as aprovações humanas exigidas. Enquanto pendentes, mostrar material como
rascunho de revisão, sem apresentá-lo como pacote aprovado. Coletex revisará os itens concretos no Studio.

### 5. Fechar o ciclo com a mídia gerada

Coletex pode gerar manualmente no Flow e devolver os arquivos. Claude importa usando o vínculo correto,
apresenta para revisão e prepara a prévia dos blocos. Arquivos reais devem corresponder aos prompts,
referências e revisões utilizadas; nada é aprovado automaticamente.

Para uma saída falada em português, não manter a fala original inglesa sob a fala gerada nem misturar
as duas. Reutilizar uma opção existente se ela permitir isso de verdade; caso contrário, implementar
a menor opção explícita de áudio da adaptação. Preservar o modo original e a mídia-fonte. Se houver
silêncio, áudio indisponível ou sincronização pendente, informar em vez de dizer que o vídeo português está pronto.

Não esperar concluir a novela inteira: um trecho real reproduzível já valida o ciclo. Depois testar
um bloco de outro projeto, preferencialmente exemplo-novela.mp4, para provar que a solução não depende
de nomes/descrições fixos do piloto. O arquivo está na pasta superior ao repositório, com 259,1 segundos.

## Critérios de aceite e resposta final do Claude

1. MCP realmente conectado e ferramentas usadas; fornecer resultado e evidências, não apenas configuração.
2. Uma ou duas cenas descritas e coerentes, com referências reais e prompts em português utilizáveis no Flow.
3. Revisões/aprovações identificadas; indicar exatamente o que Coletex precisa revisar antes de exportar.
4. Após retorno do Flow: trecho reproduzível importado e conferido, com fala em português se a cena for falada.
5. Relatar falhas/ajustes humanos e testar outra fonte antes de generalizar a análise automática.

Entregar: commit/branch (se houver código), arquivos e caminhos, chamadas MCP verificadas, testes realizados,
itens para Coletex revisar, próximo clique no Flow e pendências do ciclo. Não encerrar só com um plano amplo.

## Próxima evolução depois do primeiro ciclo

Usar o plano LEITURA-NARRATIVA-E-BIBLIOTECA-2026-10-02.md para generalizar o que funcionar:
análise global do vídeo, ações/elenco por bloco, Biblioteca automática em rascunho, roteiro enriquecido,
reutilização de assets e acervo de aprendizagem/Notion. Essas melhorias não devem bloquear o ensaio curto.
