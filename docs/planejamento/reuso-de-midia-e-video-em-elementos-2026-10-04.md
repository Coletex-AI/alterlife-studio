# Reuso das imagens já no Flow e vídeo em Elementos como padrão (desenho, 04/10/2026)

> **Situação: desenho revisado (rev. 2), aguardando a aprovação final de Coletex.**
> - **Rev. 1 (commit `123dd2d`):** Coletex aprovou a direção (reuso pelo id, Elementos como padrão, abertura proposta).
> - **Ajustes pedidos para a rev. 2:**
>   - guardar original e cópias com origem e preferência;
>   - “não localizada nesta busca” sem concluir perda;
>   - excesso de referências decidido pelo usuário;
>   - reconstrução da caixa conferida por id, função e ordem;
>   - Elementos padrão só nos pacotes novos.
> - **Incorporada nesta revisão:** a direção de `entrega-claude/DIRECAO-ROTEIRO-LAYOUT-AUTOMACAO-2026-10-04.md`
>   (seção 3 e sequência, aqui na seção 7).
>
> Nada foi implementado. Nenhuma mídia foi gerada e nenhum crédito foi gasto. A novela continua **em pausa**, e esta
> aprovação **não** autoriza geração de mídia.

Cada item traz **[CONFIRMADO]** (com a evidência) ou **[PROPOSTO]**/**[A CONFERIR]** (ainda não verificado).

## 1. O problema, como Coletex viu

- **Imagens repetidas no projeto do Flow (aa.png, bb.png, cc.png).** O Flow gera uma imagem com título próprio, por
  exemplo “Figure leaves babies at doorstep”. Quando ela volta a ser usada (no quadro final, no vídeo), a fila sobe
  **outra cópia**, com o nome do estúdio, por exemplo `alterlife-quadro-fim-cena-01-0fc1cb7578.jpg`.
- **Frames é lento e pior.** Exige quadro A e quadro B por cena. Coletex fez o mesmo vídeo em **Elementos**, só com o
  quadro A e o mesmo texto. O resultado foi melhor, sem alucinação.

## 2. O que foi confirmado (04/10/2026)

### 2.1 Causa da duplicação — [CONFIRMADO]

- **Busca pelo nome errado.** Antes de anexar, a extensão procura no seletor “+” pelo **nome do arquivo do estúdio**
  (`anexar`/`anexarQuadro` em `extensao/alterlife-flow/direto.js`, nome de `_upload` em
  `production/queue_sources.py`).
  - Imagem gerada no Flow tem o título do Flow, nunca esse nome. A busca falha e a fila sobe uma cópia.
  - Exemplo: quadro final da cena 01, sha256 `0fc1cb7578…`.
    - Gerado com id `7e18655f-…` (`asset_attempt_options`).
    - Entrou no vídeo como **cópia nova**, `097b141c-…`, por “soltar no espaço Fim” (`asset_attempts.attached_json`).
- **Toda imagem gerada no Flow e reusada depois virou cópia:** 9 casos em 03–04/10, entre quadros e Biblioteca.
- **Segunda causa: o nome muda e o conteúdo não.** A sala da casa (`1148bcad78…`) subiu **duas vezes**, ids `f4f7bf9e`
  e `99a5f63c`. O nome da variante mudou de “principal” para “dia”, com o mesmo conteúdo.
- **O sha256 da imagem gerada é o mesmo nos dois lugares.** É igual no resultado importado e na imagem aprovada da
  Biblioteca ou do quadro (o cruzamento acima casou as 9 por sha256). Por isso o sha256 serve de **versão da imagem**
  para os dois caminhos.

### 2.2 Onde o Flow mostra o id da mídia — [CONFIRMADO]

- **No anexo da caixa: sim.** A miniatura do anexo traz `…/image/<id>`, e o id é **estável**: as 21 imagens usadas
  mais de uma vez em 03–04/10 tiveram sempre o mesmo id, em até 10 usos.
- **Linhas e prévia do seletor “+”: não.** Inspeções `inspecao-20261004-132729-84429e` (seletor aberto, 15 linhas) e
  `inspecao-20261004-133206-56ae08` (linha clicada sem incluir, ee.png).
  - Mostram só **título + tipo** e um **link opaco** (`flow.google.com/asb/…`), sem o id.
  - É o mesmo link opaco da miniatura daquela mídia na grade.
- **Títulos do Flow não identificam:** vêm cortados (“Alba and Luna in living room…”) e se repetem.
- **O título aparece no rodapé do bloco da grade:** o do Flow nas geradas e o nome do arquivo nas enviadas.

**Conclusão:** a identidade só se confirma **depois de incluir**, pelo anexo. O título serve para achar candidatas; a
escolha é decidida pelo id.

## 3. Mudança A — reusar a imagem que já está no projeto do Flow

### 3.1 Original e cópias do mesmo conteúdo — [PROPOSTO] (ajuste 1)

Tabela nova `flow_media`, **uma linha por mídia do Flow** (não por imagem do estúdio):

| campo | o que guarda |
|---|---|
| `flow_project` | projeto do Flow (o da URL `/project/<id>`) |
| `file_id` | id da mídia no Flow (lido no anexo ou no resultado). **Único por projeto** |
| `sha256` | **versão da imagem** no estúdio (conteúdo exato). Várias mídias podem ter o mesmo sha256: a original e as cópias |
| `origin` | `gerada` (resultado do Flow) ou `enviada` (subida pela fila ou por cópia autorizada) |
| `copy_of` | nas cópias, o `file_id` da mídia que já existia com o mesmo conteúdo, quando se sabe |
| `asset_id` / `result_id` | de onde a imagem vem no estúdio (Biblioteca ou quadro da cena) |
| `edit_id` | id do editor da mídia (`/edit/<id>`), quando conhecido |
| `flow_title` | último título visto no Flow; nas enviadas, o nome do arquivo |
| `preferred` | **a preferida** para aquele `(flow_project, sha256)`. Exatamente uma por grupo, garantida no banco |
| `preference_reason` | por que é a preferida (regra ou decisão de quem) |
| `last_found_at` / `last_search_json` | última vez que foi conferida num anexo; resultado da última busca (3.3) |
| `created_at`, `source` | quando e de onde o registro veio (resultado, anexo, carga inicial) |

- **Preferência explícita, nunca arbitrária:**
  1. a **original gerada** pelo Flow;
  2. sem gerada, a **primeira enviada** (a mais antiga);
  3. Coletex ou o agente podem trocar a preferida pela tela, com o registro de quem trocou.
- **Na busca, equivalentes valem.** Uma mídia do mesmo grupo tem o mesmo conteúdo, então incluir qualquer uma serve.
  A busca tenta **primeiro a preferida** e depois as equivalentes, e registra qual id entrou.
- **Versão nova não herda nada.** Imagem corrigida tem sha256 novo e começa sem mídias no Flow: a versão antiga nunca
  entra no lugar dela.
- **Outro projeto do Flow não reaproveita:** cada projeto tem as suas mídias.
- **Carga inicial de 03–04/10:** sai do banco, somente leitura nas fontes. Nada se perde nem se escolhe ao acaso.
  - Geradas: `asset_attempt_options`, com `edit_id`.
  - Enviadas: `asset_attempts.attached_json`; as do mesmo sha256 de uma gerada recebem `copy_of`.
  - Todas entram, com a preferida pela regra acima (exemplo: a sala `1148bcad78` fica com as duas enviadas, e a mais
    antiga é a preferida).
- **Quem preenche dali em diante:**
  - **resultado gerado e importado:** `file_id` e `edit_id` do resultado, mais o título do rodapé do bloco ou do
    cabeçalho do editor [A CONFERIR: em que momento o título de uma gerada fica legível];
  - **anexo enviado:** o id lido no anexo logo depois da subida.

### 3.2 Anexar conferindo pelo id — [PROPOSTO]

Para cada imagem, a fila passa à extensão a **lista de ids aceitos**: todas as mídias do grupo naquele projeto, na
ordem de preferência, com os títulos.

1. **Grupo com mídias:** busca no seletor “+” pelo título da preferida e depois pelos das equivalentes. As linhas de
   imagem que aparecem são as candidatas. Para cada candidata, **até 5 no total**:
   1. inclui na caixa (ou no espaço Início/Fim, em Frames);
   2. lê o id do anexo;
   3. **id na lista** → fica, e grava `last_found_at`;
   4. **fora da lista** → retira esse anexo (3.4) e passa à próxima.
2. **Grupo vazio** (nenhuma mídia daquele conteúdo no projeto): sobe o arquivo, como hoje, e grava a mídia nova, com o
   id lido no anexo.
3. **Nunca:** escolher sem conferir o id, nem subir cópia quando o grupo tem mídia conhecida e ela não foi localizada
   (3.3).

Incluir e retirar anexo não gasta crédito: nada aqui clica em “Iniciar geração”.

### 3.3 “Não localizada nesta busca” — [PROPOSTO] (ajuste 2)

Não localizar **não prova** que a mídia sumiu. O item **pausa sem enviar**, sem marcar a mídia como perdida, e diz o
motivo:

| motivo | quando |
|---|---|
| `limite` | 5 candidatas conferidas, nenhuma com id do grupo |
| `sem_titulo` | o grupo não tem título conhecido para buscar |
| `sem_candidata` | a busca pelo(s) título(s) não trouxe nenhuma linha de imagem |
| `falha_de_leitura` | o seletor não abriu, o anexo não carregou ou o id não foi lido |

Mensagem: “Não localizei *X* nesta busca (motivo…; candidatas conferidas: …). Nada foi enviado.” Quatro saídas na
Fila do Flow:

1. **“Procurar de novo”**:
   - repete a busca;
   - se o grupo tem `edit_id`, antes **relê o título atual no editor da mídia** (`/edit/<id>`). Assim uma mídia
     renomeada no Flow é achada sem duplicar [A CONFERIR: o título no cabeçalho do editor];
   - aceita também um **termo de busca digitado** por Coletex.
2. **“Escolher no Flow”**: Coletex inclui à mão a imagem na caixa; a extensão lê o id do anexo e só aceita se estiver
   na lista.
3. **“Subir uma cópia nova”**: decisão registrada, com quem autorizou. A cópia entra no grupo como `enviada`, com
   `copy_of`.
4. **“Cancelar o item”.**

O registro da busca (`last_search_json`) guarda o motivo, os termos e as candidatas conferidas. Uma mídia só deixa de
ser considerada quando alguém decide isso explicitamente (fora do escopo desta rodada).

### 3.4 Retirar a candidata errada e reconstruir a caixa — [PROPOSTO] (ajuste 4)

- **Primeira escolha: retirar só aquele anexo** pelo botão do anexo. [A CONFERIR: o botão de remoção de
  `flow-image-ingredient-chip`, numa inspeção só de leitura.]
- **Se não houver remoção confiável:** limpar a caixa (“Apagar comando”, já usado) e **reconstruir** os anexos
  anteriores pelo mesmo caminho de 3.2.
- **Antes de qualquer envio, sempre** (com ou sem reconstrução), a extensão lê os anexos da caixa, na ordem da tela, e
  o estúdio confere a **lista completa**:
  - quantidade igual à do pacote;
  - **id de cada posição** dentro da lista aceita daquela imagem;
  - **função de cada posição**: Início e Fim em Frames; em Elementos, “quadro A” primeiro e depois o elenco escolhido,
    na ordem do pacote;
  - **ordem** igual à do pacote.

  Qualquer diferença: não envia, limpa e informa o que diverge. A conferência atual (`_check_result` em
  `production/asset_queue.py`, que compara os ids do histórico do resultado) continua valendo depois do envio.

## 4. Mudança B — vídeo em Elementos como padrão; Frames opcional

### 4.1 Decisões de Coletex (04/10/2026)

- **Elementos é o padrão**; Frames continua disponível para controlar início e fim. **O quadro B só é exigido em
  Frames.**
- **Em Elementos, o quadro A aprovado é a referência principal** de composição, cenário, luz, roupas e identidade, com
  movimento natural conforme o roteiro, **sem exigir reprodução exata**.
- **Imagens do elenco escolhidas por cena.** Por padrão vai só o quadro A.
- **Abertura aprovada** (texto em 4.3).

### 4.2 O modo fica registrado no pacote — [PROPOSTO] (ajuste 5)

- **Situação hoje [CONFIRMADO no código]:**
  - o modo só existe na fila (`FlowSettings.video_mode`, padrão `Frames`);
  - o pacote de vídeo (`flow_exports`) não registra modo;
  - o texto do pacote é o mesmo nos dois modos.

  Com a abertura específica de Elementos, o texto depende do modo; por isso o modo passa a ser do **pacote**.
- **Coluna nova `flow_exports.video_mode`** (`Elementos` | `Frames`; nula nos pacotes de imagem):
  - **pacotes novos de vídeo:** `Elementos` por padrão; Frames escolhido ao montar o pacote;
  - **pacotes anteriores:** a migração registra o modo **das filas que os usaram** (origem `fila`). Sem fila ou com
    filas divergentes, ficam sem modo e sinalizados (`sem_registro`, `filas_divergentes`). O texto, as referências e
    o manifesto deles **não mudam**. *(Corrigido em 04/10 pelo cuidado 1 de Coletex: antes dizia “registra Frames,
    padrão da época”.)*
  - **filas anteriores:** mantêm o `video_mode` gravado no `expected_settings_json`.
- **Fila nova:** o modo vem do pacote e não se escolhe de novo. Fila em modo diferente do pacote é recusada com
  “monte um pacote novo em *modo*”. Trocar o modo de uma cena é montar um pacote novo, que é uma revisão identificada;
  o antigo fica no histórico como substituído.

### 4.3 Imagens e texto em Elementos — [PROPOSTO] (ajuste 3)

- **Anexos em Elementos** (`_scene_source` em `production/queue_sources.py`):
  1. o **quadro inicial aprovado**, obrigatório; sem ele o item fica bloqueado com “Sem quadro inicial aprovado”;
  2. as imagens do elenco **marcadas para o vídeo** na cena, na ordem do roteiro.
- **Escolha por cena:**
  - campo novo no roteiro de produção (prompt): **“Imagens do elenco que vão no vídeo”**. É uma lista das referências
    já selecionadas para a cena, vazia por padrão;
  - na tela da cena, uma caixa de marcar por imagem;
  - a escolha faz parte da revisão do prompt: mudar cria revisão nova e deixa o pacote antigo desatualizado.
- **Limite: decide o usuário, nada sai sozinho.**
  - O total conta o quadro A e é comparado com o **confirmado** do modelo (`confirmed_references` em
    `domain/flow_capabilities.py`; Omni 1.1 Flash: 4; Veo 3.1 Fast/Lite: 3).
  - Na tela da cena, a contagem aparece junto da escolha (“3 de 4 no Omni 1.1 Flash”).
  - Ao **montar o pacote** e ao **criar a fila** (quando o modelo é conhecido), um total acima do confirmado **bloqueia
    a preparação**: “A cena 12 tem 5 imagens (quadro A + 4); Omni 1.1 Flash tem 4 confirmadas. Escolha quais
    conservar.” A ação leva à escolha na cena.
  - Nenhuma referência escolhida é retirada automaticamente.
- **Abertura do texto em Elementos** (aprovada; gravada no pacote, só em Elementos):
  > A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena: use-a como referência principal de composição,
  > cenário, luz, roupas e identidade dos personagens. O vídeo não precisa começar idêntico a ela; os personagens se
  > movem com naturalidade, conforme o roteiro abaixo. As outras imagens anexadas, se houver, são apoio de identidade.

  - **Visível na revisão do texto efetivamente enviado:** no pacote, na Fila do Flow e no recibo do item.
  - A fila envia exatamente o texto do pacote. Em Frames, o texto continua o de hoje.
- **Tela da cena:**
  - em Elementos, o próximo passo depois do quadro A aprovado é **o vídeo**;
  - “Quadro final” vira passo **opcional**, “só para vídeo em Frames”;
  - pacote em Frames sem quadro final aprovado continua bloqueado, como hoje.
- **Extensão:** já escolhe Elementos e anexa pela caixa. Nada novo além da Mudança A. [A CONFERIR: em Elementos, os
  anexos entram como chips comuns, na ordem de inclusão.]

## 5. Testes previstos — [PROPOSTO]

- **Backend:**
  - `flow_media`:
    - um grupo com original e cópias;
    - uma única preferida, garantida no banco;
    - troca de preferida registrada;
    - versão nova sem herança;
    - outro projeto sem reuso.
  - Carga inicial numa **cópia de dados**:
    - os 9 casos gerada→cópia com `copy_of`;
    - a sala `1148bcad78` com duas enviadas e a mais antiga preferida;
    - nada descartado.
  - Busca: “não localizada nesta busca” com cada motivo; nenhuma mídia marcada como perdida; “procurar de novo” com
    termo digitado; “escolher no Flow” aceitando só id da lista; cópia autorizada entrando no grupo.
  - Conferência antes do envio: id, função e ordem; reconstrução divergente não envia.
  - `video_mode` no pacote:
    - migração marca os pacotes antigos como Frames sem alterar texto, referências nem manifesto;
    - pacote novo em Elementos;
    - fila em modo diferente do pacote recusada.
  - Elementos: quadro A obrigatório, escolha da cena, excesso bloqueando a montagem e a fila sem retirar nada,
    abertura só em Elementos. Frames sem mudanças.
- **Extensão (DOM simulado):**
  - candidata certa na 1ª, na 2ª e em nenhuma, com o motivo `limite`;
  - sem candidata;
  - retirada do anexo errado;
  - reconstrução conferida;
  - subida em grupo vazio gravando o id;
  - espaço Início em Frames.
- **Interface:**
  - escolha das imagens do vídeo na cena, com contagem;
  - quadro final opcional em Elementos;
  - ações da pausa “não localizada”;
  - abertura visível no texto enviado.
- **Flow real:** **nenhum envio nesta rodada.** Uma inspeção só de leitura do anexo (botão de remoção, título no
  editor) pode ser pedida a Coletex. O teste com uma fila de imagem, que é grátis, depende de autorização específica
  dele na hora.

## 6. Fora deste desenho

- Gerar vídeos; a novela está em pausa.
- Apagar as cópias que já existem no projeto do Flow. É decisão de Coletex.
- Marcar uma mídia como definitivamente perdida.
- Os outros aprendizados de prioridade A, tratados na sequência abaixo:
  - exportação 720p no estúdio;
  - fila concluída que fica pausada;
  - continuidade de cenário;
  - política de menores;
  - vídeo recusado como falha.

## 7. Sequência do plano (direção de 04/10/2026)

Fonte: `entrega-claude/DIRECAO-ROTEIRO-LAYOUT-AUTOMACAO-2026-10-04.md`. É direção expressa por Coletex mais proposta do
Codex; não é funcionalidade entregue. **Simplificar é apresentar melhor sem perder conteúdo, detalhe nem qualidade dos
dados.** Tudo continua armazenado e acessível pelos serviços, pelo MCP e pelas exportações, e recolher na tela não tira
contexto do agente.

1. **Reuso e Elementos (este desenho).** Resolve uma dor comprovada e não depende da reforma da interface. Plano de
   implementação próprio depois da aprovação.
2. **Mapear o roteiro e a jornada atuais com as cenas existentes.**
   - Onde se procura informação, escolhe versão, decide referências, aprova e recupera falhas.
   - Matriz **campo atual → lugar na interface → acesso pelo agente**.
   - Lacunas do roteiro em relação à direção:
     - função da cena;
     - situação inicial, ação e situação final;
     - por personagem: objetivo, emoção, subtexto, expressão, olhar, gesto, postura, reação;
     - continuidade;
     - falas e política de áudio;
     - câmera;
     - dúvidas e evidências.
   - Dados novos só para lacunas reais, sem segundo cadastro do roteiro.
3. **Desenhar a visão geral do roteiro e a área de trabalho da cena.**
   - Lista lateral, área central conforme a tarefa, detalhes em seções nomeadas, próxima ação com o bloqueio junto.
   - Protótipo revisável com conteúdo real: uma cena pronta, uma com referências pendentes e uma com erro ou recusa.
   - Mostra a tentativa selecionada com miniatura, versão, estado e autoria, para evitar aprovação errada.
4. **Implementar a fatia revisada de roteiro e organização da cena**, reusando contratos e serviços e preservando o
   histórico e as decisões. Depois, ampliar ao restante do estúdio.
5. **Políticas e retomada da automação, com ou sem agente.**
   - As mesmas regras para o manual, a automação sem agente e o agente.
   - Permissão de executar separada de permissão de aprovar.
   - Exceções explicáveis: falta de dados, referência incompatível, resultado incerto, recusa do provedor, orçamento.
   - Retomada sem reenviar o que pode ter sido cobrado.
   - Pendências da fila: reconhecer recusa de vídeo, concluir fila terminada, conexão e escuta visíveis, exceção de um
     item sem confundir os outros.
   - Testes primeiro sem envio real. Geração real é etapa separada, por decisão de Coletex.

**Como este desenho já serve à sequência:**
- A conferência por id, a pausa “não localizada”, o modo registrado no pacote e o excesso decidido pelo usuário ficam
  no **caminho comum** da fila (API e serviços).
- Valem igualmente para Coletex, para a automação e para o agente, e cada decisão (cópia autorizada, troca de
  preferida, escolha de imagens) é registrada com autoria.
