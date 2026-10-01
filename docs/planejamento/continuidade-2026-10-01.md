# Continuidade depois das correções — AlterLife Studio

Documento complementar aprovado pelo usuário em 01/10/2026. Leia CLAUDE.md e docs/STATUS.md antes de trabalhar. A sequência continua 0 → 1 → 2 → 3 → 4 → 5 → 6. Não reconstruir o aplicativo, não abrir equipes de agentes e não alterar pacote/ ou seu manifesto.

## Estado confirmado

Correções recebidas na branch claude/brave-fermat-zuqffm, commit f501e94. No Windows/Python 3.14.4, a revisão independente executou 165 testes de backend (1 ignorado por privilégio de link simbólico), Ruff e 51 testes da interface, tipos/build: passaram. Reproduções pela API do piloto em banco temporário confirmaram 422 partition_edge nos dois extremos e 422 validation_error em source_start_us=null e text=null, preservando os dados. A revisão desta versão não repetiu o E2E no Windows; não confundir com o E2E executado anteriormente nem com o E2E da nuvem.

## Trabalho autorizado nesta rodada

1. Concluir o atualizador Windows solicitado abaixo: ele não consta da entrega f501e94.
2. Registrar o conteúdo deste complemento em docs/planejamento/continuidade-2026-10-01.md e referenciá-lo em docs/STATUS.md como atualização de requisitos futuros. O plano em pacote/ continua preservado; usar este adendo quando chegar à etapa 3.
3. Executar os testes pertinentes ao atualizador, documentar uso e limitações, enviar os commits à mesma branch e parar para validação. Não iniciar agora a biblioteca da etapa 2 nem a extração da etapa 3.

## Atualizador Windows pendente

3. Crie um `baixar-ou-atualizar.bat` na raiz do repositório para eu baixar/atualizar o projeto com dois cliques, sem depender de agentes. Ele pode chamar um script PowerShell de apoio; use caminhos relativos ao próprio .bat, com suporte a pastas com espaços, e instruções em português.

   - Primeira utilização: o .bat deve funcionar também quando baixado separadamente do GitHub. Se não estiver dentro da cópia Git correta, permita escolher uma pasta de destino e clone https://github.com/Coletex-AI/alterlife-studio.git na branch de entrega. Se houver script de apoio, o .bat separado precisa obtê-lo ou conter a lógica mínima de clone; não depender de um arquivo que ainda não foi baixado.
   - Atualizações: se estiver dentro da cópia correta, atualize essa cópia, sem criar outra pasta. Confira o remoto, a branch e se há arquivos rastreados modificados, conflitos ou commits locais divergentes antes de atualizar. Use fetch e atualização apenas por fast-forward; nunca reset --hard, clean, stash automático, troca silenciosa de branch ou sobrescrita de alterações locais. Se houver pendências, pare e explique o que fazer. Arquivos não rastreados que colidam com a atualização devem ser preservados.
   - A branch inicial é `claude/brave-fermat-zuqffm`, onde está a entrega atual, e não main. Deixe a configuração da branch clara e fácil de mudar quando uma entrega futura estiver em outra branch. Se ela não existir, pare com uma mensagem, sem buscar outra silenciosamente.
   - Preserve `data/alterlife`, os projetos, aprovações e `alterlife.toml`; não excluir dados nem copiar configurações por cima das existentes. Não baixar uma segunda cópia se a pasta de destino já contiver o projeto: reconheça a cópia correta ou pare explicando o conflito.
   - O repositório é privado. Use a autenticação GitHub já configurada no computador ou o fluxo normal de login, sem colocar tokens, senhas ou credenciais no .bat/URL/log. Se Git ou acesso ao repositório estiverem ausentes, explique como resolver; não instalar ferramentas sem avisar.
   - Ao terminar com sucesso, mostre pasta, branch e versão recebida e ofereça abrir `scripts/iniciar.cmd`, que prepara dependências e recompila. Se o app estiver aberto, peça para fechá-lo antes da atualização e abri-lo novamente ao final. Mantenha a janela aberta para eu ler o resultado, inclusive em falhas; não declarar sucesso após erro ou retornar sucesso quando houve falha.
   - Documente no README e em docs/OPERACAO.md como obter o .bat na primeira vez, atualizar, autenticar no repositório privado e escolher a branch. Teste clone inicial e atualização em pasta com espaços, atualização sem novidades, falha de rede/acesso e preservação de alterações locais/dados. Use repositório temporário para testes destrutivos/simulados, nunca meus dados reais. Informe separadamente o que foi executado no Linux/PowerShell e o que ainda depende de validação no Windows.


## Entrega e retomada

Informe arquivos/commits, testes executados e limitações Windows. O usuário valida o atualizador; depois autoriza a implementação da etapa 2, usando os requisitos abaixo. A etapa 3 permanece para depois da etapa 2 e de nova autorização. Não configurar APIs pagas, credenciais ou geração no Flow nesta rodada.

## Próxima etapa prevista, ainda sem execução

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


## Plano futuro atualizado

## Etapa 3 — importação e análise novas com ferramentas locais

**Arquivos:** jobs/service.py, jobs/worker.py, integrations/local_tools.py; módulos de análise separados para transcrição/alinhamento, seleção de frames, limites editoriais e OCR; diagnósticos e revisão na interface; testes de jobs, adaptadores e comparação com o piloto. Seguir a estrutura real do backend/frontend já entregue, sem reconstruir etapas anteriores.

**Interfaces:** enqueue_job(kind, project_id, input_revision, idempotency_key); get_job(job_id); cancel_job(job_id); probe_local_tools(config); analyze_local_media(source_id); import_public_url(project_id, url). Subprocessos recebem argumentos separados e timeouts.

- [ ] Jobs SQLite com tentativa, progresso, lease, outputs e erro; worker único no primeiro MVP.
- [ ] Criar diagnóstico configurável dos caminhos/ambientes de vTower/TVideo, sem copiar ambientes virtuais.
- [ ] Executar wrapper vTower e transcribe_audio TVideo por subprocessos isolados. Falta de cv2 não deve bloquear extração alternativa com PyAV/FFmpeg.
- [ ] Importação de arquivo local e URL pública. Bloqueio de login ou download é mostrado; sem contornar restrições ou extrair cookies indiscriminadamente.
- [ ] Implementar o fluxo visível: link público ou arquivo → obtenção da mídia → análise do áudio → frames e candidatos de blocos → revisão humana. Mostrar progresso por etapa, cancelamento, indisponibilidade e falhas com próxima ação; não apresentar rascunho como aprovado.
- [ ] Executar os incrementos de qualidade e a comparação descritos abaixo. Extração por amostragem continua disponível mesmo se um detector falhar; falha de detecção não significa zero cenas comprovadas.
- [ ] Interrupção: na partida, reconciliar jobs running com lease expirado; só repetir etapas locais idempotentes. Guardar hash/resultado concluído.
- [ ] Criar testes com adaptadores simulados para indisponibilidade, timeout, arquivo ausente, cancelamento e retomada.
- [ ] No computador original, testar um arquivo local primeiro; só depois uma nova URL autorizada. Em nuvem, informar que integração Windows não foi validada.

**Aceite:** job sobrevive ao reinício; transcrição real preserva método; ausência de ferramenta retorna unavailable; tentativa repetida com a mesma chave reaproveita resultado; nenhuma ferramenta existente é modificada.

### Incrementos de qualidade da extração — incorporados em 01/10/2026

Executar na ordem abaixo, depois dos jobs e adaptadores básicos. Para cada incremento: escrever primeiro a regressão do comportamento, executar para confirmar a falha, implementar o mínimo, repetir a verificação e registrar a entrega. Nenhum modelo/biblioteca é escolhido só por reputação: confirmar compatibilidade e medir no ambiente disponível. Não começar a etapa 3 antes da etapa 2 e da autorização de continuidade.

#### 3A — áudio, idioma, transcrição e alinhamento

- [ ] Preservar a mídia e a trilha de áudio obtidas, com hash, origem e metadados. Se houver múltiplas trilhas, expor as opções e a escolhida; não presumir que a plataforma oferece ou aplicou dublagem. Informar idioma detectado e permitir correção. Distinguir idioma da fala, idioma do projeto e idioma de eventual tradução.
- [ ] Usar o Whisper base do piloto como linha de base. Comparar um perfil local de maior precisão compatível com o computador, registrando modelo/versão/parâmetros, tempo, memória e resultado. Modelos existentes primeiro; comunicar tamanho/espaço e oferecer a alternativa disponível antes de baixar novos modelos. Ausência de GPU deve resultar em alternativa CPU mais lenta ou diagnóstico explícito.
- [ ] Avaliar alinhamento por palavra com método local compatível com o idioma. Tempos devem ser monotônicos, contidos na duração e preservar segmentos únicos quando atravessam blocos; manter resultado por segmento se palavras não puderem ser alinhadas. Não inventar precisão nem confiança numérica indisponível.
- [ ] Marcar risos, pausas, sons ou fala duvidosa para revisão quando houver evidência; não acrescentar palavras a partir de suposição. Permitir incluir anotações de sons sem convertê-las automaticamente em fala exportada.
- [ ] Tradução é uma opção acionada pelo usuário, com idioma-alvo, método, origem e revisão próprios; não substitui texto/tempos do original nem gera dublagem. Sem tradutor local configurado, oferecer diagnóstico/exportação para proposta revisável, sem chamar API paga. Texto na imagem nunca é inserido automaticamente na transcrição.

**Verificação:** amostras com idiomas diferentes, áudio ausente, múltiplas trilhas, idioma incerto e alinhamento indisponível; texto original preservado após proposta de tradução; nenhuma palavra ou segmento fora da duração; uma fala que cruza blocos aparece uma vez no SRT.

#### 3B — frames representativos

- [ ] Combinar amostragem regular com candidatos próximos a mudanças visuais. Selecionar frames por nitidez, exposição e redundância usando medidas registradas e parâmetros configuráveis; não remover automaticamente um detalhe narrativo por ser visualmente parecido com outro.
- [ ] Manter candidatos e seus tempos/proveniência para comparação e troca manual. Buscar amostras antes/depois de transições quando possível, evitando frame de mistura/fade como única referência. Esses frames continuam sendo observações do vídeo, não imagens-âncora originais recuperadas.
- [ ] Limitar processamento e quantidade de frames por duração; deduplicar sem perder acesso aos instantes originais. Falta de candidato nítido deve aparecer como limitação, sem bloquear o editor.

**Verificação:** vídeo estático, cortes rápidos, movimento/desfoque, fade e imagem escura; seleção determinística com os mesmos parâmetros; frames dentro da mídia e opção de substituir o escolhido.

#### 3C — blocos editoriais e revisão orientada

- [ ] Combinar pistas de mudanças visuais, pausas e limites de fala. Guardar evidências e método de cada limite; corte visual e bloco narrativo não são a mesma coisa. Sem análise semântica validada, apresentar candidatos editoriais aproximados.
- [ ] Nunca cortar silenciosamente uma fala para fazê-la caber num bloco. Favorecer um limite próximo fora da fala quando adequado, mas permitir que uma fala única atravesse blocos e destacar essa condição.
- [ ] Garantir cobertura contínua de zero até a duração, sem lacunas/sobreposição. Dividir, unir e ajustar manualmente deve manter revisões e invalidar aprovações dependentes. Uma nova análise cria proposta/revisão comparável; não sobrescreve correções humanas ou aprovações.
- [ ] Criar uma lista de pontos que merecem atenção: transcrição duvidosa, palavra sem alinhamento, fala atravessando limite, transição ambígua e frame pouco representativo. Mostrar a razão e um botão para ir ao intervalo, com revisão humana; usar categorias qualitativas quando não houver confiança calibrada.

**Verificação:** fala durante corte, silêncio longo, detector sem candidatos e corte em transição; limites externos fixos e continuidade; repetição da análise preserva a versão humana; nenhum candidato é aprovado automaticamente.

#### 3D — texto na imagem, opcional

- [ ] Oferecer OCR local opcional para legendas queimadas, cartazes e objetos com texto. Guardar texto, intervalo aproximado, localização na imagem, método e incerteza numa camada separada, mantendo acesso ao frame que sustenta o resultado.
- [ ] Agrupar texto repetido em frames próximos; apontar possíveis diferenças entre legenda e áudio para revisão. OCR falho/indisponível não bloqueia download, transcrição ou storyboard. Não assumir que todo texto visível foi falado.

**Verificação:** legenda persistente em vários frames, cartaz, texto ilegível e divergência com áudio; nenhuma duplicação de falas no SRT; nenhuma alteração na transcrição original por OCR.

### Comparação de qualidade e aceite da etapa 3

- [ ] Criar uma referência humana de comparação sobre o mesmo arquivo do piloto (hash preservado): revisar auditivamente as falas e conferir eventos/limites visuais. Os 31 segmentos e 12 blocos automáticos anteriores não são verdade de referência nem contagens obrigatórias para a nova análise.
- [ ] Comparar linha de base e nova análise usando essa mesma referência: erros de palavras em fala inteligível, omissões, desvios de tempos, eventos relevantes cobertos pelos frames, frames redundantes/desfocados e esforço de correção dos blocos. Anotações não verbais têm avaliação separada. Registrar amostra, método de medição e limitações, sem fabricar métricas.
- [ ] Incluir o riso não transcrito e o limite aproximado 02/03 do piloto como pontos de inspeção conhecidos; confirmar com áudio/imagem antes de declarar correção. Quantidade maior de frames ou blocos não é evidência de qualidade maior.
- [ ] Testar também pelo menos três referências distintas: fala clara, música/ruído com pouca fala e edição rápida com legendas. Arquivos públicos/autorizados ou amostras locais; validar primeiro o piloto local no Windows, depois uma nova URL autorizada.
- [ ] Entregar relatório comparativo com precisão, cobertura visual, tempo de execução, recursos usados, ajustes humanos e falhas. Se a amostra não permitir demonstrar melhora, registrar isso; não anunciar qualidade superior. Tornar o perfil padrão aquele que mantém a integridade e apresenta o melhor equilíbrio medido, conservando o perfil básico como alternativa.

**Aceite adicional:** mídia original intacta; origem/idioma/método visíveis; transcrição e tradução separadas; sugestões revisáveis; limites contínuos; repetição/retomada sem perda de trabalho humano; falhas opcionais não bloqueiam o fluxo básico. Desempenho na nuvem não substitui validação das ferramentas no Windows. Não prometer resultado igual ou superior para todo vídeo.

