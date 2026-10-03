# Reconciliação do plano consolidado com o código (02/10/2026, noite; revisada em 03/10/2026, com a esteira, a adaptação, as rodadas 3.1 e 3.2 e o retorno da geração externa entregues)

Plano: `entrega-claude/PLANO-CONSOLIDADO-ALTERLIFE-2026-10-02.md` (o arquivo é de 15:34; o código abaixo é posterior).
A coluna "Estado" vem do código e dos testes desta data, não do plano. "Testado" quer dizer teste automatizado ou
ensaio real registrado no STATUS.

## Rodada 0 e rodada 1 — material exportado fiel e perfil Omni

| Item do plano | Estado no código | Onde |
| --- | --- | --- |
| Limite por operação/modelo; não truncar em silêncio | **Feito e testado** (imagem 3; Omni 4 confirmadas; Veo 3; avisos) | `domain/flow_capabilities.py`, `production/flow.py`, `production/queue.py` |
| Escolha automática por importância narrativa; objeto indispensável não some | **Feito e testado** (essenciais primeiro, no começo do texto) | `prompts/flow_refs.py`, `prompts/template.py` |
| Texto exato da revisão + referências ordenadas + hashes + perfil no pacote | **Feito e testado** (byte a byte no `211a4b`) | `production/flow.py` (manifesto) |
| Eliminar arquivo paralelo | **Feito** (regra + `SUPERADO.md`) | entregas, STATUS |
| Escrita no cartaz × legendas | **Feito** (texto da cena em pt-BR; sem legenda) | fichas e prompts do ensaio |
| Duração gerada × trecho usado; fala além do trecho | **Feito e testado** (fim da fala por energia; `speech_cut`) | `production/flow.py`, `timeline/service.py` |
| Modo adaptação sem recorte do original | **Feito e testado** | `production/flow.py` |
| Prompt de asset → imagem → Biblioteca (rodada 3, item 42) | **Feito e testado com mídia real** (pacotes de imagem, edição de aparência, retrato) | `library/asset_prompts.py`, Biblioteca |

## Complemento da rodada 1 — revisão agrupada e autonomia

| Item | Estado |
| --- | --- |
| Três modos (manual / lote / delegado) | **Não feito** |
| Aprovação de conjunto com versões exatas | **Feito** por cena (2.4: revisão em conjunto; nada aprovado se algo mudou) |
| Delegação registrada por projeto, revogável | **Parcial**: só a instância com `ALTERLIFE_REVIEWER` (ator certo); sem registro de delegação |
| Ator agente × usuário | **Feito** desde a 0016 (decisões antigas: "não registrado") |

## Rodada 2 — entendimento do vídeo e Biblioteca assistida

Estado conferido na revisão integrada de 03/10/2026 (código, testes e percurso pela interface numa cópia dos dados).

| Item do plano | Estado no código |
| --- | --- |
| Leitura narrativa pelo MCP ou por pacote | **Feito e testado**: `propose_narrative_reading` (MCP) e pacote de análise sem MCP (2.3) |
| Contexto do vídeo (sinopse, premissa, conflito…) | **Feito**; desde 03/10 aceito **por mudança** (não informado ≠ remover; substituição desmarcada) |
| Por bloco: personagens, cenário, objetos, ação, estados, falas, função, evidências | **Feito** (2.1) |
| Emoção, intenção, comportamento e mudança por personagem; atmosfera × público | **Feito** (2.1) |
| Separar observado / dito / inferido / proposto | **Feito**, com evidência exigida para visto/dito |
| Propor Biblioteca em lote, sem duplicar | **Feito** (2.2); desde 03/10, vínculo confirmado sem escolha repetida, único candidato pré-selecionado (D1); grafias da mesma ficha numa linha só; ficha que traz no nome o que a leitura não cita pede decisão (teste às cegas) |
| Reimportação sem duplicata; evidência alheia recusada | **Feito** (MCP, arquivo e pacote) |
| Cobertura (blocos vistos/não vistos) | **Feito** (projeto e pacote; puladas com motivo) |
| Roteiro estruturado alimentando Biblioteca e prompts | **Feito** (2.2 e 2.4); texto de geração só com direção, dúvidas decididas antes de aprovar (D3) |
| Resposta baseada em versão antiga | **Feito**: aviso na importação **e** no aceite, com o campo que mudou; aceitar pede confirmação |
| Limite × corte de imagem | **Feito como evidência** (Estúdio e pacote); nenhum limite é movido sozinho; 14 de 41 cenas da novela têm limite deslocado do corte; frame provavelmente de outro plano avisado pelo corte visual em qualquer leitura (pacote, MCP, arquivo e aceita; aviso, não recusa) |
| Contador da História | **Corrigido** (teste às cegas): conta as leituras aguardando decisão, inclusive de cenas já lidas |
| Descartar leitura com motivo | **Feito** (conclusão da rodada): motivo na proposta, no histórico e em "Leituras descartadas" |
| Leitura das cenas da novela | **01–08 aceitas** (revisão 01–05 + `029c261c`); 33 de 41 sem leitura |
| Esteira por cena (História → Biblioteca → Prompts → Produção) | **Entregue; percurso validado pela interface** (06–08 até “pacote pronto para gerar”); **geração e qualidade audiovisual não validadas**: bloqueio e próxima ação por cena, escolhas no percurso, lote com resumo pelos mecanismos existentes, sem aprovação repetida, ator registrado; “pacote pronto” ≠ “vídeo validado” |


## Estado por rodada do plano consolidado (03/10/2026, depois da esteira)

| Rodada / bloco | Estado |
| --- | --- |
| 0 e 1: material exportado fiel, limites por modelo, essenciais, perfil Omni | Feito e testado (tabela acima) |
| Complemento da 1: revisão agrupada e autonomia | Revisão em conjunto e esteira feitas; os **três modos (manual/lote/delegado)** com delegação registrada e revogável **não feitos** |
| 2: entendimento do vídeo e Biblioteca assistida | **Feita**, incluindo o pacote sem MCP, o teste às cegas e a esteira |
| 3: assets novos e adaptação de um bloco | **Feita para um trecho (03/10/2026), sem imagens nem vídeo reais.** Projeto derivado, decisões por papel com aparências e traços, cópia de item de outro projeto com origem, glossário e detector de traços do original, propagação para elenco, ação, falas e objetos, etapa de imagens e pacote único do trecho, percorridos pela Esteira nas cenas 06–08 (ver seção abaixo e o STATUS). Rodada 3.1 (03/10/2026): referência por aparência (imagem da aparência × apoio de identidade, decisão registrada no pacote), imagens principais dependentes pela Esteira e título de produção na tela. Rodada 3.2 (03/10/2026): idade da aparência separada da identidade (contradição apontada, ficha da Luna corrigida pela Biblioteca, Estilo principal fora de quem está noutra aparência, Identidade e Estilo das fichas seguidos ao atualizar), decisão sobre a imagem principal revista pela Esteira e pacote de imagens substituído. **Fica:** gerar as imagens e o vídeo |
| 4: teste real curto (gerar, importar, revisar, montar) | **Não iniciada para a novela**: nenhum vídeo gerado nem validado; o piloto teve gerações reais em 02/10 (sem aprovação). **Preparado em 03/10/2026 (retorno da geração externa):** importar pela Esteira (imagens, vídeos, recibos; sem prefixo → escolher o item), recibo da execução real separado do pedido, verificação técnica contra a tarefa (obrigatória × recomendação), revisão audiovisual com critérios e tipo do ator (agente aprova no projeto delegado), tentativas de imagem sem sobrescrever, imagem de item desatualizado não aprova, áudio aprovado preservado por padrão em resultado novo (montagens existentes não mudam). **Validado pela interface só em cópia de ensaio com arquivos sintéticos**; ajustado em seguida: aprovar exige a revisão audiovisual concluída (uso provisório com nota não conta como validado) e exigências da tarefa gravadas no pacote (ex.: 720×1280, até 10 s) tornam o arquivo fora delas não conforme; **fica:** os arquivos reais do Antigravity (transferência manual) e a qualidade audiovisual |
| Ensaio reforçado (projeto novo só pelo frontend) | Não iniciado; fonte a escolher pelo usuário |
| Gate das 17 rules | Não iniciado |
| Validação no Windows acumulada (atualizador com cópia real, CapCut real, Flow real) | Pendente, no final |

## Adaptação com elenco próprio ou reutilizado — entregue e encerrada (03/10/2026)

As decisões do usuário foram: projeto derivado; cópia com origem; ensaio nas cenas 06–08 com o mundo de frutas (Alba
→ lichia, Luna → jabuticaba, Mãe → goiaba, Pai → caju). As evidências estão no STATUS
([seção da adaptação](../STATUS.md#adaptação-com-elenco-próprio-ou-reutilizado-rodada-3-03102026--rodada-encerrada))
e em `pesquisa\adaptacao\04-evidencias.json`.

| Critério de conclusão (abaixo) | Estado |
| --- | --- |
| 1. Decisões por papel pela Esteira, uma vez por papel, com ator; leitura original idêntica | **Atendido pela interface**: 11 papéis (agente); origem igual ao instantâneo de antes (leitura, Biblioteca, exportações, projeto e 189 arquivos), sem evento no histórico |
| 2. Item de outro projeto com origem; editar aqui não muda a origem | **Atendido**: 4 cópias com projeto, item e revisão de origem (revisão registrada = atual); imagens na pasta do derivado como link físico. “Editar a cópia não muda a origem” **só por teste** |
| 3. Prompts: elenco, aparências, nomes e locutores trocados; ação, emoção e função iguais; nenhum traço do original sem decisão | **Atendido**: 12 de 12 aparências mapeadas; ação, comportamentos e emoções da leitura no texto; função preservada na leitura (não é campo do texto); o detector passa, depois da correção do título pelo glossário |
| 4. Imagens ausentes: prompt de imagem na ordem de dependência, pacote de imagens, importação testada | **Atendido na rodada 3.1** (antes: parcial): a Esteira mostra o que pode gerar agora e o que aguarda referência aprovada, e exporta as principais de que as aparências dependem (pacote `f27150`: Alba e Mãe principais, Luna “Menina”). Importação → aprovação → 2ª leva **só por teste**; nenhuma imagem real gerada |
| 5. Pacote de vídeo único do trecho, referências aprovadas, texto byte a byte, nada do original | **Atendido** (ressalva da rodada 3 corrigida na 3.1): `d68a9f` (B07, B08) com a revisão 5 aprovada byte a byte; a imagem principal da Luna vai como **apoio de identidade**, com a decisão no manifesto; a cena 06 fica registrada fora do pacote, esperando a imagem certa; consistência visual não validada |
| 6. Testes novos falhando antes; suítes verdes; STATUS separando validado × não validado | **Atendido**: backend 608, interface 179; o teste do título falhou antes da correção |

A proposta original, mantida como histórico:

Corresponde à **Rodada 3** e aos itens **38** e **41** do plano. Objetivo: trocar personagens, cenários e objetos da
história original por itens da nossa Biblioteca (novos ou já existentes), sem perder trama, ações, emoções e função
narrativa. Tudo sai pela Esteira, com decisões e aprovações agrupadas.

**Já existe e será reaproveitado:**
- **Leitura narrativa por cena** (quem, onde, ação, emoção, função, falas), preservada e versionada: é a "história
  original".
- **Biblioteca do projeto:** identidade, aparências, imagens por aparência, vínculo cena→item com aparência e mapa
  "nome na leitura → item".
- **Texto do prompt:** o mapa da Biblioteca já renomeia quem age e quem fala no texto (`_names` da proposta pela
  leitura).
- **Prompt de imagem por item** (`asset_prompts.py`):
  - parte da ficha aprovada;
  - a aparência só sai depois da imagem aprovada da aparência principal;
  - imagens de apoio, pacote para gerar fora e importação da imagem gerada como referência.
- **Prompt de vídeo:** identidade e continuidade por aparência do elenco vinculado; escolha das imagens que vão ao
  Flow; essenciais; modo adaptação sem material do original.
- **Esteira, revisão em conjunto, aprovação por revisão exata e exportação fiel.**

**Falta construir:**
1. **Camada de adaptação por papel**, separada da reconstrução. Para cada personagem, cenário ou objeto da leitura, uma
   decisão única que vale para todas as cenas:
   - manter;
   - substituir por item da Biblioteca;
   - trazer de outro projeto;
   - criar novo;
   - tirar da cena (com aviso de impacto na trama).
   Para cada aparência original, a aparência correspondente no item escolhido. Fica gravado quem decidiu (usuário ou
   agente), com revisão. A leitura e o mapa da reconstrução **não mudam**.
2. **Reutilização entre projetos.** Recomendação: **cópia com origem** (a mudança aqui não altera o outro projeto em
   silêncio), com a ficha, as aparências e as imagens aprovadas. Decisão do usuário: cópia ou vínculo.
3. **Propagação da troca:**
   - elenco das cenas, com a aparência mapeada;
   - nomes na Ação e nas Falas (locutor);
   - objetos que representam o personagem;
   - identidade e continuidade.
   Os prompts afetados ficam desatualizados e a esteira propõe de novo pela leitura. Cenário novo não herda a geometria
   do original.
4. **Preservar a história e barrar o original:**
   - ação, emoção, intenção e função vêm da leitura;
   - um **detector de traços do original** aponta, para decidir, termos da identidade original que sobram no texto
     (ex.: "rosa negra" depois de trocar a Luna).
5. **Assets ausentes na esteira:**
   - etapa "Imagens" por item e aparência: o prompt de imagem fica pronto, na ordem das dependências (aparência
     principal antes das variantes, apoio aprovado);
   - pacote de imagens em lote, "gerar fora do estúdio", importação e aprovação agrupada;
   - o prompt de vídeo da cena passa a usar as imagens novas.
6. **Esteira:**
   - etapa **"Elenco da adaptação"** entre Título e Biblioteca, com as decisões por papel agrupadas (uma vez para o
     trecho, não cena a cena);
   - etapa **"Imagens"** antes da Aprovação;
   - exportação em modo adaptação por padrão nas cenas adaptadas;
   - opção de **pacote único do trecho**.

**Critérios de conclusão:**
1. **Decisões por papel:** num projeto de ensaio delegado, as decisões são feitas e aprovadas **pela Esteira**, uma
   vez por papel, com o ator registrado. A leitura original fica idêntica (comparação dos JSON).
2. **Item de outro projeto:** um item reutilizado chega com origem registrada; editar aqui não muda o projeto de
   origem (teste).
3. **Prompts das cenas adaptadas:**
   - elenco, aparências, nomes e locutores trocados;
   - ação, emoção e função iguais às da leitura;
   - nenhum traço do original sem decisão (o detector passa, ou cada ocorrência foi decidida).
4. **Imagens ausentes:**
   - a esteira mostra o prompt de imagem de cada uma, na ordem certa de dependência, e exporta o pacote de imagens;
   - a importação da imagem gerada é testada com teste automatizado.
   - A geração real fica com o usuário (não validada).
5. **Pacote de vídeo:**
   - em modo adaptação, **único para o trecho**;
   - referências = imagens aprovadas do elenco escolhido;
   - texto byte a byte igual à revisão aprovada;
   - nenhum material do original.
6. **Testes e registro:**
   - testes novos falhando antes da implementação; suítes completas verdes;
   - STATUS separando "validado pela interface" de "geração e qualidade audiovisual não validadas".

**Decisões do usuário antes de construir:**
1. **Onde vive a adaptação:**
   - recomendado: **projeto derivado**, com a mesma fonte, leitura e blocos copiados; a reconstrução da novela continua
     intacta;
   - alternativa: no mesmo projeto, trocando o rumo dele.
2. **Reutilização entre projetos:** cópia com origem (recomendado) ou vínculo compartilhado.
3. **Ensaio da validação:** quais cenas (recomendado: 06–08, já lidas) e **quais trocas**. É intenção criativa: quais
   personagens, cenários e objetos entram no lugar de quais.

### O que realmente falta (03/10/2026, depois da esteira por cena)

1. **Teste às cegas — feito e achados corrigidos** (03/10/2026).
   - A resposta ao pacote `L-b9aa53` foi recebida (3 de 3 cenas, `029c261c`, pendente), sem aviso de versão antiga.
   - Corrigidos:
     - grafias da mesma ficha numa linha;
     - aviso de frame de outro plano;
     - contador de leituras aguardando;
     - "vassoura" × "Vassoura e balde" com decisão.
   - **Concluído depois:**
     - `029c261c` aceita;
     - L-d0db5b descartada com motivo, e o que trazia de verificado entrou na revisão das cenas 01–05;
     - aviso de outro plano unificado (pacote, MCP e leitura aceita);
     - ambiente de testes regularizado.
0. **Esteira do projeto por cena — entregue e validada nas cenas 06–08** (03/10/2026; detalhes no STATUS). Falta:
   - decisões de direção (duração acima de 8 s nas três cenas);
   - imagens de referência das aparências sem imagem;
   - gerar no Flow;
   - ~~a próxima entrega de desenvolvimento passou a ser a **adaptação com elenco próprio ou reutilizado**~~ —
     **entregue e encerrada em 03/10/2026** (seção acima); a leitura em lote das cenas sem leitura fica para depois, a
     pedido do usuário.
00. **Depois da adaptação (03/10/2026)** — nenhuma implementação iniciada; próxima entrega a decidir pelo usuário:
   - **com o usuário, no Flow:** gerar R01–R03 do `c8db81`, importar e aprovar; gerar as imagens principais da Alba e
     da Mãe pela Biblioteca e depois as aparências delas; gerar o vídeo das cenas 06–08 pelo pacote que substituir o
     `daf801`; decidir a duração acima de 8 s; validar identidade, atuação, fala em português e sincronia;
   - ~~**lacuna da Esteira:** a etapa de imagens não oferece a imagem principal de que uma aparência da cena depende~~ —
     **feito na rodada 3.1**;
   - ~~**ressalvas de clareza:** títulos originais nas telas; aparência sem imagem própria com a imagem principal sob o
     rótulo da aparência~~ — **feito na rodada 3.1** (título de produção e original na Esteira; apoio de identidade
     com decisão registrada);
   - ~~**depois da rodada 3.1 (com o usuário, no Flow):** gerar pelo `f27150`, `c8db81` e `d68a9f`~~ — substituídos
     na rodada 3.2; **agora:** gerar R01–R04 do `47c94d` (Luna “Menina” pela ficha, Alba, Mãe, sala), importar e
     aprovar; depois, a 2ª leva (aparências de Alba e Mãe); o vídeo da cena 06 espera a imagem “Menina”; B07/B08
     podem sair do `73e425`;
   - ~~**ficha da Luna:** “Quem é” diz “Mulher adulta”, em conflito com a aparência “Menina”~~ — **feito na rodada
     3.2** (a idade foi para a aparência principal; a contradição agora bloqueia o prompt de imagem e o de vídeo e
     aparece na Esteira);
   - ~~**rever uma decisão de imagem pela tela:** só pela API~~ — **feito na rodada 3.2** (seção “Imagem principal
     por aparência” na Esteira, com escolha atual, cenas, prévia do que desatualiza e histórico; validado na cópia
     de ensaio: preparar → apoio, apoio → retirar, de volta a preparar);
   - **situação no fim de 03/10/2026:**
     - retorno externo implementado e validado só com arquivos sintéticos;
     - validação audiovisual real **pendente**;
     - **atuação do Antigravity encerrada** pelo usuário (resultado audiovisual não atendeu; arquivos não importados
       como entrega aprovada; experimento não retomado);
     - **nenhuma geração nova nem integração com o Colab** nesta etapa;
     - próxima etapa: simplificação do Estúdio (tela por cena), em `docs/planejamento/tela-da-cena-2026-10-03.md`;
   - **acabamento da tela da cena (03/10/2026) — entregue:** textos da Esteira apontam a tela da cena; uso
     provisório com critérios recolhidos e “Concluir a revisão”; exigências de imagem na Biblioteca e conjunto em
     Prompts percorridos pela interface na cópia de ensaio; cena 07 levantada para o Flow (`47c94d` R02/R03/R04 cobre
     a 1ª leva; Alba “Moça” e Mãe “Vestido rosado” na 2ª; penteadeira e vassoura sem pacote);
   - **tela da cena (03/10/2026) — entregue:** uma cena por vez (próximo passo; roteiro de produção que vai para a
     geração, separado da leitura do original; elenco com aparência, imagem e decisão; importar e revisar ali; vídeo
     e áudio); conjunto com imagem gerada pede nota e grava uso provisório; exigências de imagem na Biblioteca.
     Validada pela interface numa cópia de ensaio, nas cenas 06–08, com arquivos sintéticos: procuras 10 → 1,
     áreas abertas 5 → 2; rever decisão e levar 06–08 ao pacote custa mais cliques que o lote da Esteira (que
     continua o caminho para várias cenas). Qualidade audiovisual **não validada**; sem geração nem Colab;
   - **retorno da geração externa (03/10/2026):** ver `docs/planejamento/retorno-externo-2026-10-03.md` e o STATUS.
     Implementado e validado pela interface numa cópia de ensaio, com arquivos sintéticos (importação, ligação manual,
     recibo, bloqueios, aprovação do agente, política de áudio); qualidade audiovisual **não validada** — espera os
     resultados reais do Antigravity; Colab não conectado;
   - **implementação × validação × qualidade (rodada 3.2):** implementado e validado pela interface (idade da Luna
     nos dados reais; rever decisão na cópia de ensaio); coberto só por testes: o bloqueio de idade no prompt de vídeo
     e a classificação por palavras; qualidade audiovisual, consistência visual e idade aparente **não validadas**
     (nada gerado);
   - **sem teste nem percurso:** a decisão “tirar da cena”;
   - **resto inerte:** dois registros de imagem `linked` sem uso no derivado, das cópias que falharam antes da correção.
   A recomendação anterior, mantida como histórico:
   - Uma vista única com o estado de cada cena em História → Biblioteca → Prompts → Produção e o passo que a trava.
   - Ações em lote seguras sobre o que já está decidido: aplicar a prévia da Biblioteca às cenas lidas, propor prompts
     às cenas com elenco vinculado, abrir a revisão em conjunto.
   - Reaproveita a revisão em conjunto, a prévia da Biblioteca, as propostas de prompt e a desatualização por
     dependência.
   - É o que mais destrava porque hoje cada etapa funciona sozinha, mas a passagem entre elas é manual e invisível: as
     cenas 06–08 estão lidas, e a Biblioteca, os prompts e os títulos ainda esperam.
2. **Decisões de direção da novela real** (não são código):
   - limite 06/07: manter 37,60 s ou levar ao corte em 38,00 s pelo Estúdio, que agora mostra a evidência e o bloco dono
     da fala;
   - as 7 propostas atuais por cena;
   - o prompt 07: o texto antigo tem marcas da análise; propor de novo pela leitura, decidir as dúvidas e tirar a
     origem do frame;
   - imagens "Moça", prompts 04/05, leitura `L-d0db5b`.
3. **Aberto, sem decisão de produto:** a antecipação de áudio (ex.: 0,22 s em “Anda logo.”, corte em J 06/07) é
   conservada como informação no prompt, mas **não é reproduzida no vídeo** no modo adaptação: a montagem põe o áudio
   gerado no começo do clipe dono. Conservar a informação não equivale a reproduzi-la.
4. **Complemento da rodada 1:** delegação registrada e revogável; os três modos (manual/lote/delegado).
5. **Windows:** a lista acumulada do STATUS (atualizador com a cópia real, CapCut real, Flow real).

Resolvidos em 03/10/2026 (bloqueios D1–D5):
- **D1:** vínculo confirmado sem escolha repetida; único candidato pré-selecionado; ambiguidade explícita.
- **D2:** duração planejada × cena só com estratégia explícita; a exportação exige.
- **D3:** só direção no texto de geração; dúvidas decididas antes de aprovar; notas técnicas e origem do frame fora do
  Flow.
- **D4:** propostas superadas no histórico.
- **D5:** fala que atravessa o limite inteira no bloco dono, sem perder os 0,22 s nem repetir; prévia isolada explica.

## Entregas pequenas da rodada 2 (ordem)

1. **2.1 — Leitura narrativa — entregue.**
   - Contexto da história e leitura estruturada por bloco, com evidência e base (observado/dito/inferido/proposto).
   - Vem do Claude pelo MCP (`propose_narrative_reading`) ou por arquivo JSON importado na interface.
   - Página **História**: cobertura, leitura por bloco e aceite agrupado (tudo ou blocos escolhidos), com autoria
     do agente separada da decisão do usuário.
   - Ensaio real: o Claude lê blocos da novela pelo MCP.
2. **2.2 — Da leitura para a Biblioteca — entregue** (títulos do storyboard ficam para a 2.4). A partir da leitura aceita, "criar rascunhos" em lote
   (personagens, aparências, cenários, objetos, vínculos às cenas) e títulos/descrições dos blocos, sem duplicar e
   sem aprovar.
3. **2.3 — Pacote de leitura para o Claude sem MCP — entregue** (02/10/2026). Zip com instruções, falas, blocos, frames,
   Biblioteca relevante e leituras existentes; foto das versões no estúdio; a resposta JSON (com `package_id` e
   `skipped_blocks`) volta pela importação da 2.1, recusada se for de outro projeto ou citar algo fora do pacote, e
   marcada quando baseada em versão antiga.
   - **Corrigido junto:** quem aprovou e o tipo de ator na Biblioteca e em Prompts; duração confirmada (8 s) separada
     da máxima (não conhecida).
   - **Testado:** suítes (571 e 150); percurso pela interface na novela (pacote `L-d0db5b`, resposta escrita só com
     o zip, reimportação, recusa).
   - **Pendente:** teste às cegas numa conversa nova do Claude; revisão da leitura `L-d0db5b` pelo usuário.
4. **2.4 — Prompts alimentados pela leitura — entregue** (com revisão em conjunto e tipo de ator). Ação, emoção e locutor por bloco no "Preparar prompt"; em adaptação,
   não copiar a observação do original.
   - **Pendências da 2.4 — corrigidas antes da 2.3** (02/10/2026):
     - **Corrigido:** continuidade por aparência (modelo v2); duração do clipe por perfil, com opções "dividir" ou
       "adaptar o ritmo" e sem corte ou aceleração silenciosos; modo de referência no pacote (completo, parcial,
       só texto) com "Consistência visual NÃO validada"; aparência do cenário por cena; títulos pela leitura com
       prévia; pacote antigo desatualizado por dependência; decisões sem registro de ator → "não registrado".
     - **Testado:** suítes do backend (566) e da interface (148); percurso pela interface na cena 07 da novela;
       fidelidade byte a byte do pacote `68927f`.
     - **Pendente:** imagens "Moça"; divisão da cena 07 (decisão de direção); prompts 04/05 desatualizados; cenas
       com título novo para aprovar. Detalhes no STATUS.
5. **Revisão integrada 2.1–2.4 — feita** (03/10/2026).
   - **Corrigido:**
     - contexto aceito por mudança (uma leitura parcial não estreita nem apaga o contexto);
     - versão antiga conferida no aceite, com confirmação;
     - corte de imagem × limite no Estúdio e no pacote;
     - duração planejada × cena;
     - Continuidade da proposta do modelo refeita;
     - aviso de proposta pendente.
   - **Testado:** backend 578; interface 155; percurso pela interface numa cópia (pacote `L-ae80bf`, limite movido,
     resposta antiga importada, confirmação cancelada e aceita, prompt → conjunto → pacote `cfbc0e`).
   - **Pendente:** teste às cegas e as decisões D1–D5 (acima).
6. **Bloqueios D1–D5 — resolvidos** (03/10/2026).
   - Feito: Biblioteca sem escolha repetida, estratégia de duração na exportação, texto de geração só com direção,
     propostas superadas e fala que atravessa o limite (detalhes no STATUS).
   - **Testado:** backend 583; interface 162; percurso pela interface na cópia (limite em 38,00 s com "Anda logo."
     atravessando; pacotes `b51c73` e `7fd281`, este byte a byte a revisão aprovada; prévia isolada do bloco 07).
   - **Pendente:** teste às cegas; decisões de direção da novela real.
7. **Teste às cegas da 2.3 — feito; achados corrigidos** (03/10/2026).
   - Feito: prévia da Biblioteca com uma linha por ficha (grafias com aparências, cenas e evidências); aviso explícito
     de frame provavelmente de outro plano (provável, não certeza; aceitar continua possível); contador "N leituras
     aguardando decisão"; diferença "vassoura" × "Vassoura e balde" para decidir, sem mudar a ficha aprovada.
   - **Testado:** backend 588 (6 novos), com 1 falha de ambiente; interface 168 (6 novos). Percurso pela interface com
     o código antigo (reprodução) e o novo, em cópias dos dados; prévia aplicada só na cópia.
   - **Pendente:** decidir `029c261c` e `L-d0db5b`; aviso de outro plano para leituras pelo MCP.
8. **Conclusão da rodada de leitura narrativa — feita** (03/10/2026).
   - Feito:
     - `029c261c` aceita;
     - revisão das cenas 01–05 aceita;
     - L-d0db5b descartada com motivo registrado (migração 0020);
     - aviso de outro plano unificado pelo corte visual;
     - `requirements-dev.lock` instalado como documentado.
   - **Testado:** backend 594 com 0 falhas; interface 171. Percurso pela interface na cópia (leitura pelo servidor MCP
     real, aviso na leitura aceita, descarte com motivo) e no projeto real (aceites e descarte).
   - **Pendente:** Biblioteca das cenas 06–08 por aplicar; decisões de direção; 33 cenas sem leitura.
9. **Esteira por cena — feita** (03/10/2026).
   - Feito:
     - página Esteira;
     - lote com resumo e conferência da ação vista;
     - Biblioteca aplicada por cena;
     - escolhas no percurso (inclusive Estilo com mais de uma opção aprovada);
     - "Rever decisão" de dúvida com nota;
     - registro `pipeline_runs` (migração 0021).
   - **Validado pela interface** no projeto real, cenas 06–08: leitura aceita → títulos → Biblioteca (vassoura como item
     novo) → prompts pela leitura → decisões → aprovação em conjunto → pacotes `797ed4` + `815b43`.
   - **Pendente:** duração acima de 8 s (direção); imagens das aparências sem referência; geração no Flow; cenas 01–05
     e as 33 sem leitura.
10. **Depois (complemento da rodada 1):** revisão agrupada/delegada com registro de delegação. O `actor_kind` de agente
   já é gravado desde a 0016.

Fora desta rodada: Colab (investigado à parte, no Antigravity), automação do Flow, Notion, reutilização entre
projetos. Nenhuma geração no Flow.
