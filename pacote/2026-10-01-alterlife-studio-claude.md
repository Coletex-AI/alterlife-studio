# AlterLife Studio — plano de construção para o Claude

> **Para quem construir:** trabalhar uma etapa por vez e manter os checkboxes atualizados. Se houver ferramentas de implementação e as skills superpowers disponíveis, usar executing-plans; não instalar skills nem abrir equipes de agentes apenas por causa deste documento. A prioridade é a intenção do usuário, os critérios de aceite e uma entrega verificável.

**Objetivo:** construir um estúdio pessoal que analisa referências, permite direção humana, organiza personagens/prompts e prepara geração no Flow e montagem no CapCut com falas preservadas.

**Arquitetura proposta:** núcleo de domínio independente, API local, interface de edição, banco de dados e mídia em disco. MCP e executores de geração são adaptadores. Construir primeiro a experiência de revisão com o piloto real.

**Stack proposta:** Python + FastAPI + SQLite no backend; React + TypeScript + Vite no frontend; PyAV/FFmpeg para mídia; SDK oficial MCP quando chegar à sua etapa. Confirmar versões atuais, usar lockfiles e não acrescentar infraestrutura de nuvem por padrão.

**Especificação:** 2026-10-01-alterlife-studio-design.md, entregue junto deste plano. No workspace original: docs/superpowers/specs/2026-10-01-alterlife-studio-design.md.

## Como conduzir no Claude normal

O usuário entrega o pacote e cola o comando inicial. O Claude identifica se consegue editar arquivos, executar testes e manter uma pasta/repositório. Se só houver conversa, deve preparar arquivos completos e instruções executáveis para cada etapa, deixando explícito o que não pôde executar. Nunca afirmar que testes passaram sem execução.

O usuário escolhe onde e como usar seus créditos. Não configurar automaticamente API Anthropic, contratar serviços ou transformar assinatura/saldo de conversa em suposto crédito de API. Não estimar que US$100 bastam para todo o projeto. Cada etapa termina com algo revisável; o usuário decide continuar.

A entrega seguinte depende da anterior estar utilizável. Não reconstruir etapas concluídas a cada conversa. Manter docs/STATUS.md com etapa, arquivos, testes executados, limitações e próxima ação. Uma pausa de crédito deve permitir retomar desse arquivo e dos artefatos salvos.

## Regras globais

- Aplicativo pessoal, interface em português brasileiro, curadoria humana.
- Construir um produto próprio; Huobao serve de referência conceitual. Não copiar seu código ou incorporar sua licença sem decisão expressa.
- Primeiro operar com o pacote piloto, sem APIs pagas, chamadas ao Flow ou publicação.
- Geração futura no Google Flow pela extensão ELTON-FLOW-v1.5.3; edição futura no CapCut preservando falas.
- O pacote usa caminhos relativos. Caminhos Windows nos relatórios registram o ambiente original, não provam acesso do Claude a ele.
- Distinguir rascunhos, observações, interpretações e aprovações. Agentes podem propor, mas aprovação humana é vinculada a uma revisão exata.
- Não apresentar ações simuladas como download, transcrição ou geração reais.
- Não modificar vTower, TVideo, extensão, projetos CapCut ou mídia original durante a construção do estúdio.

## Cinco riscos que precisam de verificação

1. Pacote importado com caminho malicioso ou mídia ausente: recusar caminho externo e mostrar erro acionável sem perder o projeto.
2. Fala atravessando dois blocos: armazenar um segmento único e ligar por ID, sem duplicar áudio/SRT.
3. Edição após aprovação: invalidar aprovação dependente e impedir uso de prompt/asset obsoleto em geração.
4. Reinício durante tarefa: registrar interrupção e retomar etapas locais idempotentes; nunca repetir chamada paga automaticamente.
5. Clip gerado mais curto que a fala: sinalizar conflito e exigir ajuste; nunca cortar ou acelerar fala silenciosamente.

## Estrutura proposta dos arquivos de produto

```text
backend/
  pyproject.toml
  src/alterlife/
    domain/models.py           # contratos e intervalos
    domain/revisions.py        # revisões/aprovações
    storage/database.py        # SQLite e migrações
    storage/media.py           # arquivos e caminhos seguros
    projects/service.py        # casos de uso de projeto
    imports/pilot.py            # pacote piloto e normalização
    storyboard/service.py      # edição de blocos/falas
    library/service.py         # personagens/cenários/objetos
    prompts/service.py         # rascunho e revisão de prompts
    jobs/service.py            # jobs duráveis
    jobs/worker.py             # executor local
    integrations/local_tools.py# adaptadores vTower/TVideo
    integrations/flow.py       # exportação e importação assistida
    timeline/service.py        # timeline canônica
    exports/ffmpeg.py           # prévia com áudio preservado
    exports/capcut.py           # pacote/draft validado
    api/app.py                 # endpoints HTTP
    mcp/server.py              # interface de agente
frontend/
  src/api/client.ts
  src/pages/Projects.tsx
  src/pages/Workbench.tsx
  src/pages/Library.tsx
  src/pages/Prompts.tsx
  src/pages/Production.tsx
  src/components/VideoReview.tsx
  src/components/StoryboardEditor.tsx
  src/components/TranscriptEditor.tsx
  src/components/ReviewStatus.tsx
  src/components/JobProgress.tsx
  src/styles/tokens.css
  src/styles/workbench.css
backend/tests/
frontend/tests/
scripts/start.ps1
scripts/start.sh
docs/STATUS.md
docs/OPERACAO.md
data/alterlife/                 # dados de execução, fora do Git
```

Criar cada arquivo quando a etapa correspondente começar. Não criar dezenas de arquivos vazios para parecer avançado. Se já houver código no ambiente, preservar o que funciona e adaptar os nomes com justificativa no STATUS.

## Etapa 0 — confirmar entrada e ambiente

**Resultado:** o Claude sabe o que está construindo e tem uma entrada verificável.

- [ ] Ler a especificação, este plano, o relatório do piloto e a análise Huobao.
- [ ] Inspecionar o pacote: mídia, storyboard, transcrição e frames; registrar capacidades reais de edição/execução do ambiente.
- [ ] Confirmar que o código gerado poderá ser executado localmente no Windows; em ambiente Linux, isolar caminhos de configuração.
- [ ] Criar docs/STATUS.md com decisões e escopo da primeira entrega.
- [ ] Registrar que os 12 blocos são aproximados, os 31 segmentos são automáticos e os 35 frames são observados.

**Aceite:** resumo fiel ao briefing e lista de capacidades disponíveis, sem exigir credenciais do usuário.

## Etapa 1 — primeiro estúdio utilizável: revisar o piloto

**Arquivos principais:** domain/models.py, storage/database.py, storage/media.py, projects/service.py, imports/pilot.py, storyboard/service.py, api/app.py; páginas Projects/Workbench e componentes de vídeo/storyboard/transcrição.

**Interfaces:** import_pilot(package_root) produz project_id e diagnóstico; get_project(project_id) retorna revisão e mídia; update_block(block_id, expected_revision, patch) produz nova revisão; approve_subject(subject_id, subject_revision, human_actor) registra decisão humana. API deve documentar estes contratos em OpenAPI.

- [ ] Configurar backend, frontend, banco, diretório de dados e scripts de início; registrar versões e comandos.
- [ ] Criar modelos validados em microssegundos e migração inicial.
- [ ] Escrever verificações de importação antes de implementar: caminho relativo válido aceito; ../ fora da raiz rejeitado; mídia faltante diagnosticada; importação repetida não duplica projeto automaticamente.
- [ ] Importar o pacote piloto sem duplicar segmentos entre blocos. Preservar método e incertezas.
- [ ] Implementar player, lista de blocos, frame candidato, editor de falas e painel de detalhes. Clique na cena busca o tempo correspondente.
- [ ] Permitir edição, divisão/união de blocos, salvamento, histórico e aprovação de revisão. Conflito de expected_revision retorna erro de conflito, sem sobrescrita silenciosa.
- [ ] Preparar cópia H.264/AAC de compatibilidade apenas se o navegador não reproduzir HEVC; original preservado, cópia registrada com proveniência.
- [ ] Exportar JSON/Markdown/SRT mantendo IDs e tempos; fechar/reabrir o app sem perder alterações.
- [ ] Verificar visualmente desktop/notebook, navegação por teclado e estados vazio/erro/carregando. Não adicionar testes que apenas repetem CSS.

**Testes de aceite concretos:** importar piloto mostra duração 69,4 s, 12 blocos e 31 segmentos; segmento que cruza fronteira continua único no SRT; editar um bloco aprovado o torna stale; busca do player chega ao intervalo selecionado; reiniciar preserva texto editado; pacote com caminho externo é recusado.

**Entrega:** primeira versão funcional, instruções de execução e capturas reais. Parar aqui para o usuário testar. Esta é a primeira solicitação de construção a enviar ao Claude.

## Etapa 2 — biblioteca de personagens e prompts revisáveis

**Arquivos:** library/service.py, prompts/service.py, domain/revisions.py; Library.tsx, Prompts.tsx, ReviewStatus.tsx; testes de biblioteca/aprovação/prompt.

**Interfaces:** create_entity(project_id, kind, spec); add_entity_variant(entity_id, variant_spec); attach_reference(entity_id, asset_id); create_prompt(block_id, entity_version_ids, structured_fields); import_prompt_proposal(project_id, proposal_json). Todos retornam IDs/revisões e estado draft.

- [ ] Criar personagens, variantes, cenários e objetos com upload de referências, especificação visual e versões.
- [ ] Vincular recursos aos blocos; preservar a diferença entre frame original e asset da adaptação.
- [ ] Implementar rascunhos determinísticos com identidade, estilo, composição, ação, câmera, continuidade, negativos e duração planejada.
- [ ] Exportar pacote de aprimoramento para o Claude/agente e importar proposta estruturada para comparação. Não iniciar CLIs por comandos livres fornecidos pelo modelo.
- [ ] Aprovação humana do elenco, de referências e dos prompts; edição de identidade invalida dependências.
- [ ] Registrar sugestões para 6/7/cartaz/frascos/copo como rascunhos; o usuário pode adaptar nomes e aparência.

**Aceite:** mesmo personagem tem variantes; prompt referencia versões exatas; alterar referência torna prompt dependente stale; importar proposta não aprova nem substitui silenciosamente o texto existente.

**Entrega:** storyboard, biblioteca e prompts revisáveis. Ainda sem geração externa.

## Etapa 3 — importação e análise novas com ferramentas locais

**Arquivos:** jobs/service.py, jobs/worker.py, integrations/local_tools.py; diagnósticos na interface; testes de jobs e adaptadores.

**Interfaces:** enqueue_job(kind, project_id, input_revision, idempotency_key); get_job(job_id); cancel_job(job_id); probe_local_tools(config); analyze_local_media(source_id); import_public_url(project_id, url). Subprocessos recebem argumentos separados e timeouts.

- [ ] Jobs SQLite com tentativa, progresso, lease, outputs e erro; worker único no primeiro MVP.
- [ ] Criar diagnóstico configurável dos caminhos/ambientes de vTower/TVideo, sem copiar ambientes virtuais.
- [ ] Executar wrapper vTower e transcribe_audio TVideo por subprocessos isolados. Falta de cv2 não deve bloquear extração alternativa com PyAV/FFmpeg.
- [ ] Importação de arquivo local e URL pública. Bloqueio de login ou download é mostrado; sem contornar restrições ou extrair cookies indiscriminadamente.
- [ ] Extração por amostragem e candidatos de transição; sempre permitir ajuste manual. Sem chamar um detector malsucedido de resultado validado.
- [ ] Interrupção: na partida, reconciliar jobs running com lease expirado; só repetir etapas locais idempotentes. Guardar hash/resultado concluído.
- [ ] Criar testes com adaptadores simulados para indisponibilidade, timeout, arquivo ausente, cancelamento e retomada.
- [ ] No computador original, testar um arquivo local primeiro; só depois uma nova URL autorizada. Em nuvem, informar que integração Windows não foi validada.

**Aceite:** job sobrevive ao reinício; transcrição real preserva método; ausência de ferramenta retorna unavailable; tentativa repetida com a mesma chave reaproveita resultado; nenhuma ferramenta existente é modificada.

## Etapa 4 — MCP e direção assistida

**Arquivos:** mcp/server.py; exports de pacote de revisão; docs de conexão; teste dos contratos das ferramentas. Entrada por voz em módulo dedicado somente depois do MCP básico.

**Ferramentas:** list_projects; get_project; get_storyboard; get_transcript; list_references; propose_storyboard_patch; propose_prompt_revision; get_job; export_review_package.

- [ ] Expor serviços existentes pelo SDK MCP oficial. Não reimplementar regras de domínio no MCP.
- [ ] Operações longas devolvem job_id. Usar stderr para logs em stdio.
- [ ] Propostas do agente ficam draft; não expor ferramenta approve_subject ao agente.
- [ ] Configuração documentada para os clientes realmente disponíveis: Claude, Codex e outros CLIs conforme seus formatos suportados. Não prometer compatibilidade testada sem conexão real.
- [ ] Agente lê frames/transcrição e devolve interpretação/proposta com proveniência, sem fabricar observação de mídia que não recebeu.
- [ ] Depois, permitir gravação curta e transcrição local de direção; mostrar texto antes de executá-lo como instrução.

**Aceite:** cliente real lê um projeto; proposta gera nova revisão draft; agente não consegue aprovar; ferramenta de job não bloqueia toda sessão; voz tem transcrição editável e não dispara geração automaticamente.

## Etapa 5 — Flow assistido, com contrato real

**Arquivos:** integrations/flow.py, Production.tsx; manifesto de exportação/importação; testes de associação de assets.

- [ ] Inspecionar extensão ELTON-FLOW-v1.5.3 e documentar capacidades reais para imagem/vídeo, formato de prompt, referências, duração e saída. Não inferir recursos a partir de README desatualizado.
- [ ] Exportar prompts aprovados em formato suportado e manifesto JSON com project_id, block_id, prompt_revision, reference_versions, tipo e duração planejada.
- [ ] Usuário gera no Flow com sua extensão e importa os resultados. Se múltiplos arquivos puderem corresponder ao mesmo bloco, apresentar escolha.
- [ ] Revisar mídia antes de aprovar; resultado rejeitado não desaparece do histórico.
- [ ] Só considerar automação direta após modo simulado e confirmação explícita de um lote real com limite de créditos. Não criar API interna do Flow por suposição.
- [ ] Impedir repetição automática de geração cara após timeout; reconciliar resultado externo antes de qualquer nova tentativa.

**Aceite:** exportação de prompt não gasta créditos; manifesto liga retorno à revisão exata; arquivo ambíguo aguarda usuário; asset stale não segue como aprovado; prévia nunca se apresenta como geração executada.

## Etapa 6 — timeline, áudio e CapCut

**Arquivos:** timeline/service.py, exports/ffmpeg.py, exports/capcut.py; Production.tsx; testes de intervalos, áudio e exportação.

- [ ] Timeline canônica com fonte de áudio original, intervalos de fala e clipes aprovados; duração e sobreposição validadas.
- [ ] Áudio gerado silenciado por padrão; permitir decisão humana diferente por trecho, com indicação clara.
- [ ] Se vídeo for curto, mostrar déficit e opções editoriais; não esticar fala automaticamente.
- [ ] Prévia MP4 por FFmpeg para comprovar sequência e sincronização antes de exportação CapCut.
- [ ] Pacote CapCut inicial: mídia ordenada, SRT e manifesto com tempos; documentação de importação manual. Isso não é chamado de draft nativo automático.
- [ ] Após validar instalação e projeto descartável, estudar exportador nativo com ferramentas disponíveis. Nunca sobrescrever drafts existentes.
- [ ] Revisão de todas as falas, ausência de dupla voz, continuidade e clipes faltantes. Exportação parcial deve se chamar prévia incompleta.

**Aceite:** testar fonte de 69,4 s mantém duração do áudio; um clip menor que uma fala gera conflito; ausência de cena impede concluir como final; pacote reimportável preserva IDs/tempos; draft nativo só é marcado validado após abrir na versão real do CapCut.

## Verificação e entrega por etapa

Para backend, testes de comportamento com pytest; frontend, testes das edições e estados com ferramenta compatível; fluxo crítico com Playwright quando ambiente suportar. Claude deve escrever e executar os comandos concretos no README conforme as versões instaladas. Resultado deve incluir exit code, testes/falhas, capturas reais e diferenças de validação entre nuvem e Windows. Não inventar execução.

Cada entrega deve conter código, lockfiles, instruções Windows, exemplo de configuração sem segredos, migrations, backup/exportação e STATUS atualizado. Registrar commit local quando houver Git; abrir PR somente se o usuário tiver autorizado e houver repositório apropriado. Não iniciar publicação.

## O que enviar em cada conversa

1. Primeira conversa: pacote completo e comando inicial; executar somente etapas 0–1.
2. Segunda conversa: versão entregue + STATUS; pedir etapa 2.
3. Terceira: pedir etapa 3 e validar localmente.
4. Quarta: pedir etapa 4, testar MCP e só depois voz.
5. Quinta: pedir etapa 5 inicialmente assistida.
6. Sexta: pedir etapa 6 e revisar audiovisual.

Não usar seis conversas como estimativa de custo ou prazo. Uma etapa pode precisar de várias rodadas; continuar do estado salvo.

## Prompt de continuidade

Leia docs/STATUS.md, a especificação e o plano. Confira os arquivos e a execução da etapa anterior. Continue somente a próxima etapa autorizada, preservando o que já funciona. Entregue alterações verificadas e atualize STATUS. Não acrescentar serviços pagos, gerar no Flow ou avançar para outra etapa sem meu direcionamento.
