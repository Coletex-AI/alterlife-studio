# huobao-drama — o que ajuda o AlterLife Studio

Análise em 01/10/2026. Repositório: https://github.com/chatfire-AI/huobao-drama  
Revisão examinada: f0f69ef5bedd312eb1f75f06941f0383c3b6656c.  
Método: leitura do README e inspeção do código de agentes, storyboard, geração, adaptadores, banco de dados e montagem. Cópia local para consulta em fonte/. Não foram instaladas dependências, iniciado o aplicativo ou chamados serviços de geração. As observações abaixo são de análise estática, sem comprovação operacional do Huobao.

## Avaliação

Ajuda bastante como referência de organização da produção. O maior valor para nós é o relacionamento entre roteiro, biblioteca de personagens/cenários/objetos, blocos do storyboard, referências e tarefas de geração. Adoção integral ainda não foi justificada: o fluxo do AlterLife começa pela análise de um vídeo real e prevê curadoria humana, Flow pela extensão ELTON-FLOW-v1.5.3 e CapCut com falas preservadas. As integrações específicas desse caminho não foram encontradas no código examinado.

## Como o pipeline funciona

1. **Projeto e episódio.** O usuário define proporção de tela e estilo visual; o projeto contém episódios, roteiro e recursos reutilizáveis.
2. **Reescrita do roteiro.** O agente script_rewriter lê o conteúdo de origem e salva um roteiro formatado. A entrada documentada é texto/novela, não um link de TikTok a ser transcrito e analisado visualmente.
3. **Extração de recursos.** O agente extractor identifica personagens, locais e objetos relevantes. Compara com os registros existentes, reutiliza ou atualiza recursos e os vincula ao episódio. Isso evita recriar o elenco a cada trecho.
4. **Referências visuais.** O serviço final-prompt prepara prompts persistidos para personagens, cenários e objetos. O código prevê personagens em três vistas, cenários sem personagens e objetos isolados em fundo branco. O estilo do projeto e as referências alimentam a geração. Referências ajudam a consistência; não constituem garantia automática de identidade entre todos os resultados.
5. **Divisão do storyboard.** storyboard_breaker consulta roteiro e biblioteca e salva blocos estruturados. Um detalhe importante: suas instruções definem um bloco de geração com 8–15 segundos e 2–4 subplanos internos. Portanto, a quantidade de registros não corresponde necessariamente à quantidade de cortes, imagens-base ou imagens-âncora.
6. **Prompts por bloco.** prompt_generator produz prompts vinculados ao storyboard. O lote de prompts percorre blocos, salva o resultado e verifica se o campo realmente foi preenchido. Personagens, cenários e objetos podem ser referenciados nominalmente; a estrutura guarda suas relações por identificadores.
7. **Geração.** generation.ts registra uma tarefa com provedor, modelo, prompt e parâmetros. O adaptador monta a chamada ao serviço; a resposta pode ser imediata ou exigir consultas de andamento. Ao concluir, o resultado é baixado e o storyboard/recurso recebe o caminho local. Imagem inicial/final e referências de imagem, vídeo ou áudio aparecem no contrato, sujeitos ao suporte de cada provedor.
8. **Revisão dos clipes.** A interface documenta edição do prompt, seleção de modelo, geração em lote e nova tentativa de tarefas que falharam. Isso demonstra um fluxo com ações do usuário, além da descrição promocional de automação total.
9. **Montagem e exportação.** ffmpeg-merge.ts ordena os blocos pelo número, filtra os selecionados e concatena os vídeos disponíveis. Confere arquivos e executáveis, cria uma tarefa de montagem e exporta MP4 com H.264/AAC. Registra duração, caminho do resultado e imagem de capa.

## O que aproveitar como referência

| Parte | Aplicação no nosso estúdio | Ajuste necessário |
|---|---|---|
| Biblioteca por projeto | Identidade de personagens, cenários e objetos reaproveitada em todas as cenas | Aprovação humana e versões da identidade visual |
| Relações por identificador | Cada cena sabe quem aparece e quais referências usar | Separar referência original de assets aprovados da adaptação |
| Prompts persistidos | Revisar e aprimorar antes de enviar ao Flow | Usar nossos agentes CLI/MCP conforme a direção já discutida |
| Bloco com subplanos | Planejar ações e câmera dentro de um trecho | Ajustar duração ao modo efetivamente disponível no Flow; não copiar 8–15 s como regra universal |
| Tarefa por geração | Mostrar estado, resultado, falha e qual cena está ligada a cada arquivo | Adaptador específico para o fluxo da extensão; vínculo confiável entre tarefa e download |
| Provedores separados da produção | Trocar o executor sem refazer biblioteca e storyboard | O contrato atual é HTTP/API; automação pelo navegador exige outro tipo de executor |
| Seleção de clipes para montagem | Revisar quais resultados entram na versão final | Montagem no CapCut com trilha de falas e sincronização explícitas |

## Diferenças que importam

**Entrada por referência audiovisual.** Não encontrei importação de TikTok, Whisper ou recuperação de storyboard a partir do vídeo no código examinado. Essa etapa já foi exercitada no nosso piloto com vTower/TVideo e permanece um módulo próprio.

**Falas preservadas.** A montagem examinada concatena os vídeos gerados com recodificação de áudio. Não recebe uma trilha mestre da referência nem usa nossos intervalos de transcrição para alinhar os clipes. O adaptador de geração aceita opções de áudio, mas isso não demonstra preservação exata das falas do original. O repositório também contém testes destinados à remoção de TTS separado. Não devemos inferir um pipeline completo de dublagem/alinhamento a partir de versões antigas ou material promocional.

**Exportação parcial.** A montagem pula blocos sem vídeo disponível. Isso pode ser útil para uma prévia, mas no AlterLife um resultado final precisaria indicar explicitamente as cenas ausentes; caso contrário, uma exportação aparentemente concluída poderia omitir parte da narrativa.

**Persistência incompleta de execução.** Há registros de tarefas no banco, mas o estado do lote de prompts fica em uma Map em memória e se perde ao reiniciar, conforme o próprio código. Persistir registros não prova retomada segura de toda execução. Antes de automação real no nosso estúdio, seria necessário definir recuperação, prevenção de geração duplicada e tratamento de resultado já baixado.

**Flow, CapCut e agentes externos.** A busca no backend/frontend examinado não encontrou essas integrações específicas nem um servidor MCP para nossos CLIs. Seus agentes internos usam Mastra e modelos configurados por serviços. Um modelo de texto acessado por API não equivale automaticamente ao uso da assinatura de um agente CLI.

**Custo.** Executar o app localmente não torna a geração gratuita: ele depende de serviços de modelos configurados. Nenhuma geração ou consulta paga foi realizada nesta análise. Não é necessário adicionar esses serviços para aprender com sua organização.

**Licença registrada.** O arquivo LICENSE desta revisão declara CC BY-NC-SA 4.0. Nesta etapa o código foi apenas consultado como referência. Qualquer reutilização de código deve considerar essa licença antes de decidir a distribuição de uma adaptação.

## Aplicação ao piloto CARTAZ DISFARCE

O piloto já oferece vídeo original, 31 segmentos de fala, 35 frames e 12 blocos editoriais aproximados. A contribuição mais imediata do Huobao é mostrar como organizar a etapa seguinte, depois da revisão humana:

- **Personagens:** 6 verde antes/depois da transformação e 7 dourado com mudanças de figurino; manter o mesmo identificador de personagem e registrar variantes aprovadas.
- **Cenários:** rua do cartaz, loja de frascos, interior do carro, mesa/interior de madeira, espelho e ambiente da revelação; confirmar se alguns pertencem ao mesmo local.
- **Objetos de continuidade:** cartaz da recompensa, frascos e copo. Precisam de referências consistentes porque participam da cadeia causal.
- **Por bloco:** participantes, cenário, objeto, frame candidato observado, fala original, tempo da fala, duração planejada, prompt revisado e aprovação humana.

Esses campos são uma proposta para o planejamento; não foram implementados nem enviados a um gerador.

## Direção recomendada

Manter o piloto como base factual e usar o Huobao como referência para biblioteca, storyboard e acompanhamento de tarefas. Para o nosso objetivo, a sequência seria:

Referência → análise local → revisão do storyboard/falas → decisão de adaptação → elenco e referências aprovados → prompts revisados → geração futura no Flow → seleção de resultados → CapCut com áudio/falas sincronizados → revisão final.

A geração precisa respeitar a duração e os recursos realmente disponíveis no Flow. A revisão humana deve ocorrer antes de gastar créditos, antes de aceitar resultados e antes da montagem final. Não há necessidade de adotar agora o frontend Nuxt, backend Hono, Electron ou Mastra para aproveitar essas ideias.

## Fontes examinadas

Todos os links abaixo apontam para a revisão fixada da análise:

- [README e fluxo de uso](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/README.md)
- [Agentes e regras de decomposição](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/src/agents/index.ts)
- [Vínculos e ferramentas do storyboard](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/src/agents/tools/storyboard-tools.ts)
- [Prompts finais de referências](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/src/services/final-prompt.ts)
- [Lote de prompts e estado em memória](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/src/services/video-prompts.ts)
- [Ciclo das tarefas de geração](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/src/services/generation.ts)
- [Contrato dos adaptadores](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/src/services/adapters/types.ts)
- [Montagem efetiva com FFmpeg](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/src/services/ffmpeg-merge.ts)
- [Teste sobre remoção de áudio/TTS separado](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/backend/tests/remove-audio-tts-structure.test.mjs)
- [Licença](https://github.com/chatfire-AI/huobao-drama/blob/f0f69ef5bedd312eb1f75f06941f0383c3b6656c/LICENSE)
