# Reuso das imagens já no Flow e vídeo em Elementos como padrão (desenho, 04/10/2026)

> **Situação: DESENHO, aguardando a aprovação de Coletex.** Nada foi implementado. Nenhuma mídia foi gerada e nenhum
> crédito foi gasto. Só houve leitura do banco do estúdio e duas inspeções só de leitura no Flow real.
> A novela inteira fica **em pausa** por decisão de Coletex, que considera o potencial já demonstrado. Nenhum vídeo será
> gerado até nova decisão.

Cada item traz **[CONFIRMADO]** (com a evidência) ou **[PROPOSTO]**/**[A CONFERIR]** (ainda não verificado).

## 1. O problema, como Coletex viu

- **Imagens repetidas no projeto do Flow (aa.png, bb.png, cc.png).** O Flow gera uma imagem com título próprio, por
  exemplo “Figure leaves babies at doorstep”. Quando ela volta a ser usada (no quadro final, no vídeo), a fila sobe
  **outra cópia**, com o nome do estúdio, por exemplo `alterlife-quadro-fim-cena-01-0fc1cb7578.jpg`. Cada geração sobe
  de novo imagens que já existem.
- **Frames é lento e pior.** Exige quadro A e quadro B por cena. Coletex fez o mesmo vídeo final em **Elementos**, só
  com o quadro A e o mesmo texto. O resultado foi melhor: elementos certos, sem alucinação.

## 2. O que foi confirmado (04/10/2026)

### 2.1 Causa da duplicação — [CONFIRMADO]

- **Busca pelo nome errado.** Antes de anexar, a extensão procura no seletor “+” do Flow pelo **nome do arquivo do
  estúdio** (`anexar`/`anexarQuadro` em `extensao/alterlife-flow/direto.js`, nome de `_upload` em
  `production/queue_sources.py`).
  - Imagem que o Flow gerou tem o título do Flow, nunca esse nome. A busca falha e a fila sobe uma cópia.
  - Evidência no banco (somente leitura): quadro final da cena 01, sha256 `0fc1cb7578…`.
    - Gerado no Flow com id `7e18655f-…` (`asset_attempt_options`).
    - No vídeo da cena 01 entrou como **cópia nova**, id `097b141c-…`, método “soltar no espaço Fim” (`asset_attempts.attached_json`).
- **Tamanho do estrago, em 04/10.** **Toda** imagem gerada no Flow e usada depois virou cópia: 9 casos, entre quadros
  e imagens da Biblioteca (Alba bebê, Luna bebê, Figura encapuzada, porta da casa, sala na noite de chuva…).
- **Segunda causa: o nome muda e o conteúdo não.** A sala da casa (sha256 `1148bcad78…`) subiu **duas vezes**, ids
  `f4f7bf9e` e `99a5f63c`. A variante passou de “principal” a “dia”, o nome do arquivo mudou e o conteúdo era o mesmo.

### 2.2 Onde o Flow mostra o id da mídia — [CONFIRMADO]

- **No anexo da caixa: sim.** Depois que a imagem entra na caixa de comando, a miniatura do anexo traz
  `…/image/<id>`. É dali que a fila já lê o `file_id`.
  - **O id é estável:** as 21 imagens usadas mais de uma vez em 03–04/10 tiveram sempre o mesmo id, em até 10 usos
    cada (entre “soltar na caixa” e “já no projeto”).
- **Nas linhas do seletor “+”: não.** Inspeção `inspecao-20261004-132729-84429e.json`, seletor aberto com 15 linhas.
  - Cada linha (`button[role=option] > flow-add-menu-asset-item`) mostra só **título + tipo** (“Figure leaves babies
    at doorstep Imagem”).
  - A miniatura usa um **link opaco** (`flow.google.com/asb/…`), sem o id.
  - É o mesmo link opaco da miniatura daquela mídia na grade.
- **Na prévia do seletor: não.** Inspeção `inspecao-20261004-133206-56ae08.json`: a linha foi clicada sem incluir
  (ee.png). A prévia grande (`flow-add-menu-detail-pane > img`) usa o **mesmo link opaco**, sem id.
- **Títulos do Flow não identificam.** Vêm cortados (“Alba and Luna in living room…”) e se repetem (“Couple finds
  babies at door” aparece duas vezes na grade).
- **A grade mostra o título de cada mídia** no rodapé do bloco (`flow-tile-hover-footer`): o do Flow para as geradas e
  o nome do arquivo para as enviadas.

**Conclusão:** antes de incluir, nenhuma tela do seletor permite saber o id. A identidade só se confirma **depois de
incluir**, pelo anexo. O nome (ou título) serve para **achar candidatos**; a escolha é decidida pelo **id do anexo**.

## 3. Mudança A — reusar a imagem que já está no projeto do Flow

### 3.1 Vínculo imagem ↔ mídia do Flow — [PROPOSTO]

Tabela nova `flow_media_links`, uma linha por **(projeto do Flow, versão da imagem)**:

| campo | o que guarda |
|---|---|
| `flow_project` | id do projeto do Flow (o da URL `/project/<id>`) |
| `sha256` | **versão da imagem**: o conteúdo exato. Imagem corrigida = sha256 novo = vínculo novo; a versão antiga nunca é usada no lugar da nova |
| `asset_id` / `result_id` | de onde a imagem vem no estúdio (Biblioteca ou quadro da cena), para rastrear |
| `file_id` | id da mídia no Flow, lido no anexo ou no resultado |
| `edit_id` | id do editor da mídia (URL `/edit/<id>`), quando conhecido |
| `flow_title` | título que o Flow mostra (busca no seletor); nas enviadas, o nome do arquivo do estúdio |
| `origin` | `gerada` (resultado do Flow) ou `enviada` (subida pela fila) |
| `state` | `ok` ou `perdida` (id conhecido não encontrado no projeto; ver 3.3) |
| `confirmed_at` | última vez que o id foi conferido num anexo |

- **Chave única:** `(flow_project, sha256)`. Outro projeto do Flow não reaproveita nada (cada projeto tem as suas
  mídias).
- **Quem preenche:**
  - **resultado gerado e importado:** `file_id` e `edit_id` já vêm do resultado. O título é lido do rodapé do bloco
    ou do cabeçalho do editor quando a fila confere o histórico [A CONFERIR: em que ponto o título aparece para
    mídia gerada; em cc.png o cabeçalho mostra o nome de uma enviada];
  - **anexo enviado pela fila:** o `file_id` lido no anexo logo depois da subida, com o nome do arquivo como título.
- **Carga inicial dos dados de 03–04/10:** sai do que o banco já tem.
  - `asset_attempt_options`: as geradas.
  - `asset_attempts.attached_json`: as cópias enviadas.
  - Projeto do Flow `5a878cfb…`.
  - Quando há gerada e cópia do mesmo sha256, guarda as duas e prefere a que tem título conhecido.

### 3.2 Anexar conferindo pelo id — [PROPOSTO]

A fila passa à extensão, para cada imagem, o `file_id` esperado e o título (quando há vínculo no projeto aberto).

1. **Com vínculo:** busca no seletor “+” pelo título e lista as linhas candidatas (de imagem). Para cada uma, no máximo
   5:
   1. inclui na caixa (ou no espaço Início/Fim, em Frames);
   2. lê o id do anexo;
   3. **id igual** → fica, e marca `confirmed_at`;
   4. **id diferente** → remove esse anexo, confere que a caixa voltou ao que era e tenta a próxima candidata.
2. **Sem vínculo:** sobe o arquivo (como hoje) e grava o vínculo com o id lido no anexo.
3. **Nunca:** escolher pelo nome sem conferir o id, nem subir quando há id conhecido não encontrado (3.3).

Incluir e remover anexo não gasta crédito: nada aqui clica em “Iniciar geração”.

- [A CONFERIR] **remover um anexo da caixa.** A extensão ainda não faz isso. O botão do anexo (`flow-image-ingredient-chip`)
  precisa ser inspecionado. Se não houver remoção confiável, a alternativa é limpar a caixa inteira (“Apagar comando”,
  já usado) e refazer os anexos anteriores.
- [A CONFERIR] **o espaço Início/Fim de Frames** abre o mesmo seletor; o espaço preenchido também expõe o id.

### 3.3 Id conhecido, imagem não encontrada — [PROPOSTO]

Pedido de Coletex: avisar **antes** de subir outra cópia.

- O item **pausa sem enviar**, com a mensagem: “A imagem X (id …, no projeto do Flow …) não foi encontrada: pode ter
  sido apagada ou renomeada no Flow. Nada foi enviado.”
- O vínculo fica `perdida`. Duas saídas na Fila do Flow:
  - **“Subir uma cópia nova”**: registra quem autorizou e grava o vínculo novo;
  - **“Cancelar o item”**.

### 3.4 O que muda para o usuário

- O projeto do Flow deixa de acumular cópias: cada versão de imagem entra **uma vez**.
- Cada anexo, na Fila do Flow, mostra “reusada (id conferido)” ou “enviada (primeira vez)”.

## 4. Mudança B — vídeo em Elementos como padrão; Frames opcional

### 4.1 Decisões de Coletex (04/10/2026)

- **Elementos é o padrão.** Frames continua disponível para quando ele quiser controlar início e fim.
- **Quadro B só em Frames.** Em Elementos, o quadro final não é exigido nem sugerido como próximo passo.
- **Em Elementos, o quadro A aprovado é a referência principal** de composição, cenário, luz, roupas e identidade dos
  personagens, **com movimento natural conforme o roteiro**. **Não exigir** reprodução exata do primeiro quadro.
- **Imagens do elenco: escolhidas por cena.** Por padrão vai só o quadro A. Na tela da cena dá para marcar quais imagens
  do elenco também vão.

### 4.2 Como fica — [PROPOSTO]

- **Padrão do pacote de vídeo:** `FlowSettings.video_mode` passa de `Frames` para **`Elementos`**
  (`domain/asset_queue.py`). O modo continua escolhido ao criar a fila. Frames segue igual ao de hoje.
- **Imagens anexadas em Elementos** (`production/queue_sources.py`, `_scene_source`):
  1. o **quadro inicial aprovado** (obrigatório; sem ele o item fica bloqueado com “Sem quadro inicial aprovado”);
  2. as imagens do elenco **marcadas para o vídeo** na cena, na ordem do roteiro, até o limite confirmado do modelo
     (Omni 1.1 Flash: 4 no total, confirmado em 02/10). O que exceder fica de fora, com aviso no pacote, como já acontece
     com as referências.
- **Escolha por cena:** campo novo no roteiro de produção da cena (prompt), **“Imagens do elenco que vão no vídeo”**:
  - uma lista de imagens já selecionadas como referência da cena; vazia por padrão;
  - na tela da cena, uma caixa de marcar por imagem do elenco;
  - mudar a escolha cria revisão nova do prompt, e o pacote de vídeo antigo fica desatualizado, como qualquer mudança
    de roteiro.
- **Texto do vídeo em Elementos:** abertura nova no pacote, como já existe para o quadro final
  (`FRAME_END_FROM_START`). Texto proposto:
  > A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena: use-a como referência principal de composição,
  > cenário, luz, roupas e identidade dos personagens. O vídeo não precisa começar idêntico a ela; os personagens se
  > movem com naturalidade, conforme o roteiro abaixo. As outras imagens anexadas, se houver, são apoio de identidade.

  Fica gravada no pacote. A fila envia exatamente o texto do pacote, sem paráfrase.
  - Em Frames, o texto continua o de hoje.
  - [A CONFERIR com Coletex] o texto exato da abertura.
- **Tela da cena:**
  - o próximo passo depois do quadro inicial aprovado passa a ser **o vídeo**;
  - “Quadro final” vira passo **opcional**, com o rótulo “só para vídeo em Frames”;
  - a fila em Frames continua exigindo o quadro final aprovado de cada cena, e bloqueia o item se ele faltar, como hoje.
- **Extensão:** já sabe escolher Elementos no menu e anexar pela caixa (`ajustar`, `anexar`). Nada novo além da Mudança
  A. [A CONFERIR] em Elementos, os anexos entram como chips comuns, como nas imagens.

## 5. Testes previstos — [PROPOSTO]

- **Backend:**
  - vínculo por `(flow_project, sha256)`: versão nova não reaproveita a antiga; outro projeto não reaproveita;
  - carga inicial a partir do banco de 03–04/10, numa cópia de dados, conferindo os 9 casos gerada→cópia e a sala `1148bcad78`;
  - fonte de vídeo em Elementos: quadro A + escolhidas, limite do modelo, bloqueio sem quadro A;
  - Frames inalterado;
  - texto com a abertura nova só em Elementos;
  - campo novo do prompt: revisão nova e pacote desatualizado.
- **Extensão (DOM simulado):**
  - candidata certa na 1ª, na 2ª e em nenhuma (pausa sem subir);
  - remoção do anexo errado conferida;
  - subida sem vínculo grava o id;
  - Frames com espaço Início.
- **Flow real, sem vídeo:** imagem é grátis.
  - Uma fila de **um quadro** de cena que reutilize imagens já geradas no projeto `5a878cfb…`.
  - Conferir que nada sobe de novo: contagem de “Envios” antes e depois, e anexos “reusada (id conferido)”.
  - **Só com autorização de Coletex na hora.**
- **Interface:** a tela da cena com Elementos (sem quadro final obrigatório) e a escolha de imagens do elenco.

## 6. Fora deste desenho

- Gerar vídeos (a novela está em pausa).
- Apagar as cópias que já existem no projeto do Flow. Isso mexe no projeto do Coletex e fica para ele decidir.
- Os outros aprendizados A de 04/10 (exportação 720p no estúdio, fila concluída pausada, continuidade de cenário,
  política de menores, vídeo recusado como falha).
