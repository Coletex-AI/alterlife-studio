# Integração com o Flow a partir dos pacotes (proposta, 03/10/2026 — revista; fila de imagens implementada no modo direto, seção 7)

**Objetivo:** tirar o trabalho braçal da geração no Flow. O estúdio manda um item de pacote por vez, o Flow gera e as
imagens voltam sozinhas como tentativas do item certo. Escolher e revisar continua com o usuário, na tela da cena.
Nada é enviado sem o usuário iniciar a fila, e nenhum crédito é gasto sem a confirmação dele.

**Revisão de 03/10/2026:**
- **O caminho por CDP saiu.** O Google recusa o login no perfil separado do Chrome (`C:\AlterLife\chrome-flow`), com ou
  sem a depuração ligada.
- **O único caminho, por enquanto, é a extensão AlterLife Flow no Microsoft Edge do usuário**, onde a conta do Flow já
  está logada. O worker CDP (`playwright_bridge.py`, `playwright_worker.py`) fica fora desta proposta.

## 1. O que já existe e é reaproveitado

| Peça | Onde | O que já faz |
| --- | --- | --- |
| Extensão **AlterLife Flow** | `extensao/alterlife-flow/` | Usa a sessão do Flow aberta no navegador. Anexa referências e confere as miniaturas antes de enviar; avisa o estúdio antes de clicar em Criar; procura o resultado e traz os bytes sem passar por Downloads |
| **Vínculo local** | `production/bridge.py`, `domain/flow_queue.py` | Pareamento com código de conferência e autorização no estúdio. Token só na extensão (o estúdio guarda o hash); origem `chrome-extension://<id>` conferida |
| **Fila** | `production/queue.py`, migrações `0009`, `0011` | Fila → itens → tentativas, com estados (antes do envio / em voo / final). `max_attempts` por item, um item por vez, Iniciar com `confirm_spend`, Pausar e Parar. Nunca reenvia sozinho (“incerto”, “Procurar de novo (não gasta)”). Projeto do Flow escolhido ao iniciar; envio em outro projeto é recusado |
| **Decisão de pertencimento** | `queue.py` (`proven` / `ambiguous`) | A mídia pertence à tentativa se for nova, tiver o mesmo texto, for posterior ao envio e vier do mesmo pedido. Senão vira “escolha o item” |
| **Pacotes de imagens** | `library/asset_prompts.py` | Cada item tem texto inteiro, anexos de apoio em ordem (`apoio/AL-…-Rnn/1-…`) e prefixo `AL-<código>-R<nn>`. A importação liga pelo prefixo e cria a tentativa, com verificação técnica e revisão |
| **Tela da cena** | `pages/scene/ScenePage.tsx` | Mostra as tentativas de cada item do elenco, a verificação técnica e a revisão (concluída × uso provisório) |
| ~~Worker CDP~~ | `production/playwright_*.py` | **Fora desta proposta** (ver acima) |

Hoje a fila trabalha com **cenas** (o prompt aprovado da cena, resultado `AL-<código>-B<nn>`) e só com imagem. Os
seletores da tela nova do Flow **não foram conferidos**: o modo de inspeção (seção 3) serve para isso.

### A extensão no Edge (testada em 03/10/2026, sem o Flow real)
Teste no Edge 154 desta máquina, num perfil temporário, com um **Flow simulado** (o endereço `flow.google.com` foi
respondido localmente; nada chegou ao Google) e uma cópia do estúdio
(`pesquisa\extensao-edge\02-testar-no-edge.cjs` e `.log`). Resultado:
- **Carrega sem ajuste:** Manifest V3, painel lateral (`sidePanel`), `scripting` no MAIN world e content scripts.
- **O estúdio aceita a origem do Edge** (`chrome-extension://<id>`). O código de conferência do vínculo é o mesmo nos
  dois lados.
- **Com a escuta da fila ligada,** o batimento chega e o estúdio vê a extensão disponível, o Flow aberto e o projeto.
- **Captura da aba:** o Edge exige `activeTab`, que vale quando o painel é aberto pelo **clique no ícone da extensão
  com a aba do Flow à frente**. No teste automatizado o painel foi aberto de outro jeito, então a captura foi recusada.
  Isso não foi conferido com o clique real.
- **Não testado:** o Flow real, porque os seletores da tela de conversa não são conhecidos.

## 2. Proposta para imagens: fila de itens de pacote

### Origem das tarefas
- **Na Biblioteca**, no cartão de um pacote de imagens (ex.: `2ba76e`), um novo botão: **“Criar fila deste pacote
  (não envia)”**. O usuário marca os itens; cada item vira um item da fila.
- **A tarefa (`BridgeTask`) ganha `source = "asset_item"`**, com:
  - `text`: o texto inteiro do item (o mesmo do `prompts/AL-…-Rnn.txt`; nada é reescrito);
  - `references`: os anexos de apoio do item, **na ordem do pacote**, com os bytes servidos pelo estúdio como hoje;
  - `file_stem`: `AL-<código>-R<nn>`;
  - `settings`: `{modo: "imagem", proporção: "9:16", modelo: "Nano Banana Pro"}`, mais variações por envio, se o Flow
    deixar escolher.
- **Item desatualizado ou bloqueado não entra:** se ficar “não gere por este item” antes do envio, é pulado com o
  motivo.

### No Flow, pela extensão no Edge, um item por vez
1. Confere que o projeto aberto é o escolhido ao iniciar.
2. Limpa a caixa e os anexos da tarefa anterior.
3. Cola o texto inteiro e anexa as referências na ordem, conferindo cada miniatura. Se a contagem não bater, não
   envia.
4. Escolhe **modo imagem, 9:16 e Nano Banana Pro** e **lê de volta** o que ficou selecionado. Se não conseguir
   confirmar algum dos três, para com “não confirmei o modelo/formato” e não envia.
5. Avisa o estúdio (“vou enviar”). O estúdio pode responder `abort` se algo mudou.
6. Clica em enviar **pela própria tela, uma única vez**, como a pessoa faria. Daí em diante nunca reenvia sozinho.
7. Espera o resultado (com tempo máximo). O Flow pede verificação ou mostra erro → a fila pausa e mostra o que
   aconteceu.
8. **Baixa todas as variações daquele envio** (o Flow entrega JPG). Cada uma vira
   `AL-<código>-R<nn>_tentativa<k>.jpg`, numerada em sequência depois das tentativas que já existem do item.
9. **Importa pelo mesmo caminho da importação manual** (`import_asset_result`): ligação pelo prefixo, verificação
   técnica e “revisão audiovisual pendente”. **Nada é aprovado.**

### Escolha e revisão: com o usuário, na tela da cena
As variações aparecem em “Imagens importadas” do item, na tela da cena. O usuário compara, aprova uma (revisão
concluída ou uso provisório) e rejeita as outras. Elas continuam no histórico. A fila não escolhe nada.

### Limites e travas
- **Fila sequencial:** um item por vez (como hoje).
- **Limite de tentativas por item**, padrão 1 envio. Cada envio pode trazer várias variações; isso não conta como
  tentativa extra.
- **Nenhum envio sem “Iniciar”** com a confirmação de gasto, como hoje. Criar a fila não envia.
- **Pausar e Parar** a qualquer momento. O que pode ter sido enviado nunca é reenviado sozinho.
- **Referências:** a imagem continua limitada a 3, como em `flow_capabilities.py`. Os itens de pacote levam no máximo
  1 imagem de apoio hoje.
- **Só pela tela, como a pessoa faria:** a integração **não usa** as peças da seção 6, que contornam proteções do
  Google.

### O que muda no código (estimativa)
- **Backend:**
  - `queue.py` e `domain/flow_queue.py`: a origem do item passa a ser `asset_item` (pacote + item), com `settings`;
  - migração: colunas de origem na tabela de itens;
  - a entrega do arquivo chama `import_asset_result` em vez de criar o resultado da etapa 5;
  - a numeração das tentativas passa a contar as variações.
- **Extensão:**
  - escolher e conferir modo, proporção e modelo;
  - baixar todas as mídias do envio;
  - seletores da tela nova, vindos da inspeção.
- **Interface:**
  - na Biblioteca, “Criar fila deste pacote (não envia)” e o andamento da fila;
  - na tela da cena, um aviso “a fila trouxe N variações para revisar”.
- **Testes:**
  - com o Flow simulado (`frontend/e2e/flow-simulado.ts` e o teste no Edge), ampliados para a tela de conversa;
  - teste real só depois da inspeção e com o usuário presente: **um item, 1 tentativa**, iniciado por ele.

## 3. Inspecionar a tela nova do Flow sem gerar (implementado na extensão, 03/10/2026)

Botão **“Inspecionar a tela do Flow (não envia)”** no painel da extensão (cartão “Inspeção da tela”, versão
`1.5.3-alterlife.2`). Ele:
- **lê os elementos da página** (`extensao/alterlife-flow/inspect.js`):
  - candidatos a campo do prompt (só o tipo e o tamanho do texto, nunca o conteúdo);
  - entradas de arquivo;
  - botões, com a marca “parece enviar” para Criar, Gerar, Enviar e afins;
  - menus e seletores, com as opções visíveis;
  - imagens e vídeos da conversa, com os botões que ficam perto deles;
  - títulos, regiões e as chamadas de rede já carregadas;
- **escuta por 10 s só o método e o caminho** das chamadas fetch/XHR que a própria página fizer, sem query string,
  cabeçalhos ou corpo. Depois devolve `fetch` e `XMLHttpRequest.open` como estavam;
- **tira a captura da aba**, quando o navegador deixa (ver a seção 1);
- **manda tudo ao estúdio** pelas rotas da ponte. O estúdio limpa de novo (query string, chaves de credencial, data
  URL, textos longos) e grava em **`pesquisa\inspecao-flow\`**: `inspecao-<data>-<hora>-<id>.json` e `.png`. A
  Produção lista as inspeções recebidas.

**Travas:**
- **Na página, nada de ação:** o script de leitura não tem nenhuma chamada de clique, foco, digitação, `execCommand`,
  atribuição de valor ou anexo (um teste automatizado confere isso).
- **Não toca no campo do prompt.**
- **Botões de enviar, criar ou gerar** são só marcados, nunca acionados.
- **Sem credenciais:** nada de cookies, tokens ou valores de atributos `data-*`.
- **Fila parada:** a inspeção recusa rodar com a fila trabalhando.

**Conferido no Edge com o Flow simulado:**
- na página, zero cliques, focos ou digitação;
- o campo do prompt ficou intacto e nenhum arquivo foi anexado;
- o “Criar” foi marcado como “parece enviar”;
- `POST /fx/api/trpc/media.list` e `GET /v1/projects/…/status` foram anotados sem a query (o “SEGREDO” da URL não
  foi gravado);
- a conversa simulada (título “Sessão sem título”, uma mensagem enviada e a resposta) chegou inteira ao estúdio, sem o
  rascunho do campo de digitação.

### O que já se sabe da tela nova (capturas do usuário, `f1.png` e `f2.png`, 03/10/2026)
- **Entrada:** `flow.google.com`, com o botão **“Novo projeto”** (`button.new-project-button`). Os projetos ficam em
  `flow.google.com/project/<uuid>`.
- **Tela do projeto:**
  - à esquerda, um menu: Todas as mídias, Personagens, Cenas, Ferramentas e Lixeira;
  - no centro, a grade de mídias;
  - à direita, o **painel de conversa** (“Sessão sem título”). Ele tem sugestões do assistente (“Crie um painel de
    inspiração visual”, “Desenvolva um storyboard”, “Organize minha grade em coleções”), o campo **“O que você quer
    criar?”**, o botão **+** (anexar), dois ícones (um de ajustes, provavelmente modelo e formato) e a **seta de
    enviar**;
  - no topo, um **+** separado. A inspeção vai marcar se ele “parece enviar”.
- **Consequência decisiva: o Flow pode reescrever o texto.** O envio passa por um assistente de conversa, não mais por
  uma caixa de prompt. Pode ser que o assistente reescreva o texto antes de gerar. Se reescrever:
  - a regra “**só o texto do pacote**” deixa de valer na prática, porque o que gera é o texto do assistente;
  - a prova de pertencimento pelo “mesmo texto” falha, e as variações viriam como “escolha o item”.
- **Como a inspeção ajuda:** no projeto onde as imagens de hoje foram geradas, ela grava:
  - o **texto visível da conversa** (suas mensagens e as respostas do assistente);
  - os textos das mídias da grade (`alt`, `title`, `aria-label`).

  O agente compara isso com o texto exato dos pacotes `be9fc9`, `2ba76e` e `97c45e`. Se a conversa de hoje não estiver
  à vista, ou se as mídias não mostrarem o texto usado, a resposta fica pendente. Os próximos passos possíveis seriam
  abrir o detalhe de uma mídia (um clique de leitura, na fase 2, com o usuário olhando) ou ver se o assistente tem um
  modo “gerar com este texto, sem reescrever”. Até isso ser resolvido, **a fila automática não deve enviar**.

### O que o usuário faz para a inspeção real
1. Atualiza a extensão no Edge e reinicia o estúdio (instruções em `extensao/LEIA-ME.md`).
2. Abre o projeto do Flow onde gerou as imagens da cena 07; as imagens que já estão lá mostram onde os resultados
   aparecem.
3. Clica no ícone da AlterLife Flow **com a aba do Flow à frente**; isso abre o painel e libera a captura.
4. Clica em **“Inspecionar a tela do Flow (não envia)”** e não mexe na aba por uns 15 segundos.
5. Avisa o agente. Ele lê o relatório em `pesquisa\inspecao-flow\` e propõe os seletores, **sem gerar nada**.

Uma segunda fase (abrir só os menus de modelo e de formato para ler as opções, e fechar com Esc) fica para depois, se
o usuário autorizar e estiver olhando.

## 4. A mesma ideia para os pacotes de vídeo

- **Origem:** os pacotes de vídeo (`AL-<código>-B<nn>`, exportados pela Esteira), com o texto inteiro do item e as
  referências na ordem do pacote (hoje até 4 na escolha automática).
- **No Flow:** colar o texto e anexar as referências como “ingredientes”.
  - Escolher **modo vídeo, 9:16 e o modelo** (Veo Fast, Veo Lite ou Omni, conforme a tarefa) e conferir.
  - Esperar bem mais e baixar **todas as variações** (MP4).
  - Importar pelo caminho que já existe (`importResult`, ligação pelo prefixo `B<nn>`, verificação técnica com duração
    e áudio, revisão na tela da cena).
- **Diferenças:**
  - Vídeo gasta muito mais crédito: o padrão é 1 tentativa por item, com confirmação de gasto mostrando a estimativa.
  - O limite de referências do vídeo não está confirmado acima de 4 (Omni) e de 3 (Veo); o estúdio avisa e não corta
    sem dizer.
  - A política de áudio da montagem continua: preservar o áudio aprovado.
  - **Inspeção própria** dos controles de vídeo (modelo, duração, ingredientes), também sem gerar.
- **Ordem sugerida:** primeiro imagens, depois vídeo, quando o fluxo de imagem estiver validado com um envio real.

## 5. Pontos em aberto
- **Decisivo:** o assistente de conversa usa o texto enviado como está ou o reescreve? Isso decide se a regra “só o
  texto do pacote” se mantém (seção 3).
- Se o Flow guarda o texto enviado igual ao colado e o id do pedido por mídia (a prova de pertencimento usa os dois).
  Se não guardar, as variações viram “escolha o item” em vez de importar sozinhas.
- Quantas variações o Flow devolve por envio e se dá para escolher esse número.
- O nome exato do modelo na tela (“Nano Banana Pro”) e onde fica o formato (9:16) na tela de conversa.
- Se a captura da aba funciona quando o painel é aberto pelo ícone.

## 6. Riscos que pedem decisão do usuário (peças herdadas que contornam proteções do Google)
O repositório já traz peças, vindas da ELTON FLOW e de rodadas anteriores, que **contornam a proteção do Flow contra
automação**:
- `extensao/alterlife-flow/hijack_bypass.js` (injetado em toda página do Flow): captura o `grecaptcha.enterprise.execute`
  original antes da trava do Flow que marca extensões (`extension_hijack_detected`);
- `AL_MINT_RECAPTCHA` gera tokens com isso;
- `AL_BATCH_RPC` gera mídia por chamada direta ao `batchexecute`, sem a tela;
- `AL_AT_TOKEN`: o painel manda o token CSRF do Flow ao estúdio em cada batimento, para o worker CDP;
- `production/transports/experimental/bearer.py` e `fingerprint.py` imitam o navegador para falar direto com o Google.

**Esta proposta não usa nenhuma delas,** e a inspeção não depende delas. Elas podem violar os termos do Google e pôr
a conta em risco, e o envio do token CSRF contradiz a promessa da extensão de não copiar credenciais.

**Recomendação:** retirar essas peças antes de qualquer envio real pela fila. É uma mudança pequena, que pede a
aprovação do usuário. Com o CDP fora, o token CSRF no batimento não tem mais uso.

**Decisão do usuário (03/10/2026): as peças ficam como estão; não retirar.** A fila de pacotes (seção 7, modo direto)
não usa nenhuma delas.

## 7. Fila de pacotes no MODO DIRETO do Flow — implementada (03/10/2026; testada só com o Flow simulado)

Esta seção substitui as seções 2 e 5 no que divergir. **Decisão do usuário (03/10/2026, depois da investigação de
outro agente no Flow real, `entrega-claude-flow\investigacao-flow-alterlife.md`):** a fila usa o **modo direto**
(Agente desligado): a caixa da grade, o “Gatilho de configurações” e o botão “Iniciar geração”. O texto vai direto ao
gerador, e o histórico da mídia guarda o comando. **Um caminho só:** o modo Agente (versão `1.5.3-alterlife.3`,
`agent.js`) saiu da extensão; a instrução fixa para o agente não é mais usada.

### O que a investigação mostrou no Flow real (DOM e ensaios na conta de teste)
- **Caixa da grade:**
  - componentes: `flow-base-prompt-box` (fora de `flow-creative-agent-prompt-box` e de `flow-edit-image-prompt-box`),
    com o campo `flow-rich-text-editor [contenteditable]`, o botão `Gatilho de configurações` e
    `flow-generate-icon-button button[aria-label="Iniciar geração"]`;
  - clicar uma vez gera direto; o campo esvaziar confirma só a aceitação, não a conclusão.
- **Seletor de recursos:**
  - componentes: `flow-add-menu-popover-content`, a busca “Pesquisar recursos”, as linhas `button[role="option"]` e
    “Incluir no comando” em `flow-add-menu-detail-pane`;
  - às vezes o primeiro clique já anexa, às vezes precisa de “Incluir no comando”;
  - o anexo é `flow-image-ingredient-chip`.
- **Grade e página da mídia:**
  - na grade, `flow-image-tile` com prévia opaca `…/asb/…=s512-rw`;
  - a página da mídia é `/project/<id>/edit/<id>` (`flow-editor-page`). O histórico (`flow-editor-history-panel`,
    `flow-expandable-prompt`) traz o comando e os anexos;
  - a imagem exibida vem de `flow-content.google/image/<uuid>` (endereço assinado);
  - “Baixar mídia” → “1K Tamanho original” deu 768×1376 JPEG;
  - o id do editor não identifica a versão (uma correção troca o arquivo e mantém a rota). Quem identifica a versão é
    o uuid do arquivo. O título automático não serve.
- **Custo:** a interface indica o custo antes do envio. Nano Banana 2 indicou 0 crédito; o vídeo Omni Flash, 4 por
  envio. **O custo do Nano Banana Pro não foi medido.**

### Como a fila funciona (extensão `1.5.3-alterlife.4`, `direto.js`; estúdio `production/asset_queue.py`)
1. **Origem:**
   - na página **Fila do Flow** do projeto (desde 03/10/2026; antes ficava no fim da Biblioteca), aberta também por “Gerar no Flow” no cartão do pacote ou na tela da cena. Escolha o pacote, os itens (os desatualizados não entram), o
     esperado (modelo — padrão **Nano Banana Pro**, o mesmo das imagens já aprovadas —, formato 9:16 e quantidade) e
     os envios por item;
   - **criar não envia**.
2. **Leitura antes de iniciar (sem enviar):**
   - com a escuta da fila ligada e o projeto do Flow aberto, a extensão lê a caixa da grade a cada ~20 s: modo, modelo,
     formato, quantidade, se o Agente está ligado e o **custo indicado**;
   - se o gatilho não mostrar tudo, abre o menu do gatilho **só para ler** e fecha com Esc. Nunca escolhe opção nem
     salva;
   - a Biblioteca mostra essa leitura. **Iniciar** exige uma leitura recente (até 2 min), do mesmo projeto escolhido,
     conferindo com o esperado, mais a confirmação de gasto.
3. **Por item, antes do clique (nada gasto):**
   - **Configurações:** a extensão lê a caixa de novo. Agente ligado, modo, modelo, formato ou quantidade diferentes,
     ou custo diferente do mostrado ao iniciar → **para, pausa a fila e diz o que difere**.
   - **Caixa vazia:** se a caixa tiver texto ou anexos de antes, para sem mexer (limpe à mão).
   - **Anexos, cada passo conferido:**
     - abre o seletor e procura o **nome exato** `alterlife-<quem>-<hash de 10>.jpg`;
     - se não achar, sobe o arquivo (versão `1.5.3-alterlife.5`, depois do primeiro envio real parar aqui: no Flow
       real o seletor não tem entrada de arquivo pronta). Tenta, nesta ordem:
       1. soltar o arquivo na caixa (área “Adicionar referência”);
       2. colar o arquivo no campo;
       3. “Enviar mídia” com a escolha de arquivo capturada no mundo da página, sem abrir a janela do Windows.
     - cada método é conferido (+1 anexo, ou a linha com o nome exato, ou exatamente uma linha nova) antes do
       seguinte; o método que funcionou fica registrado no item. Nenhum funcionou → para antes do envio, nada gasto;
     - seleciona; se o clique não anexou, clica em “Incluir no comando”;
     - exige **exatamente +1 anexo** e a imagem do anexo carregada;
     - guarda o id do arquivo do anexo (`/image/<uuid>`).
   - **Texto:** colado inteiro e conferido (espaços normalizados).
   - **Antes do aviso:** relê o custo com os anexos na caixa e guarda a **linha de base da grade**: os blocos
     carregados e quantos blocos com falha já havia. Se houver geração em andamento na grade, para.
4. **“Vou enviar”:**
   - o estúdio confere item, imagens, projeto, linha de base, fila em andamento e custo;
   - só com o aceite a extensão envia, por **entrada confiável** (`chrome.debugger`, `1.5.3-alterlife.7`): o Flow
     ignora eventos criados pela página (o clique e o Enter sintéticos não foram aceitos no 3º envio real; o Enter
     manual do usuário foi). O caminho principal é Enter no campo do comando (keyDown e keyUp). O depurador é anexado
     só no momento e solto logo depois; o Edge mostra a faixa de depuração;
   - aceito = a caixa esvaziou, ou bloco novo, progresso ou falha nova na grade;
   - em 8 s sem sinal e com **nada mudado**, **um** clique confiável no centro de “Iniciar geração”;
   - continuando nada mudado (texto e anexos na caixa, grade igual, sem progresso), a tentativa fica **“não aceito
     pelo Flow (nada enviado)”**: sem gasto possível, a fila pausa, a extensão apaga o que colocou na caixa
     (“Apagar comando”) e o item pode tentar de novo;
   - **antes de enviar de novo**, a fila confere a grade e o histórico desde a tentativa “não aceito”. Se o pedido
     aparece (enviado à mão), nada é reenviado e o resultado é importado; com bloco gerando ou a grade fora de vista,
     ela espera;
   - daí em diante nada é reenviado sozinho.
   - **Texto:** além da tela, a extensão confere o estado do editor (ProseMirror, lido no mundo da página) e o botão
     habilitado pelo texto.
5. **Conclusão, sem espera fixa:**
   - só os **blocos novos** da grade contam;
   - concluído = blocos novos na quantidade pedida, carregados, sem progresso nem falha, e “Baixar mídia” disponível no
     editor de cada um;
   - o limite de observação (6 min) não é sucesso nem motivo de reenvio: vira **incerto**.
6. **Pertencimento:** cada bloco novo é aberto em `/edit/<id>`. No histórico, a extensão expande e lê o texto
   **completo**: precisa ser igual ao do pacote, sem aceitar prefixo. Os anexos precisam vir na mesma quantidade e na
   mesma ordem dos anexados. O que não confere fica de fora; se nada conferir, a tentativa fica incerta.
7. **Download:**
   - pelo **endereço assinado efetivamente exibido** no editor (`flow-content.google/image/<uuid>…`), buscado pelo
     service worker da extensão (permissão só para esse endereço), sem derivar nada da prévia `=s512-rw`;
   - o estúdio confere que o id do arquivo baixado é o mesmo conferido no histórico, além do tipo (JPEG/PNG/WebP) e
     das dimensões (lado maior > 512).
   - **“Baixar mídia” (o menu 1K) não é clicado pela fila**: ele salva na pasta Downloads. No piloto, compare as
     dimensões do arquivo da fila com as do 1K baixado à mão.
8. **Registro:** cada resultado vira uma tentativa do item (`AL-<código>-R<nn>_tentativa<k>`, a revisar na tela da
   cena), com projeto do Flow, id do editor, id do arquivo, SHA-256 dos bytes, tipo e dimensões. Os tempos de cada
   tentativa ficam registrados: clique, aceitação, primeiro bloco novo, conferência e download.
9. **Erros:** recusa, cota, falha no bloco novo ou alerta → **pausa a fila e mostra o motivo**, sem reenviar e sem
   clicar em “Tentar novamente”. A trava de clique da extensão recusa “Salvar”, “Enviar mídia”, “Tentar novamente”,
   “Agente” e “Apagar”, e o botão de enviar fora do passo “enviar”.

### `content.js` e a fila de cenas (pergunta 9)
- **O `content.js` não atrapalha o modo direto.** Ele só age quando recebe uma mensagem e ao carregar só registra no
  console. A fila de pacotes não manda nenhuma mensagem a ele.
- **O risco era a fila de CENAS:** ela mandava preparar e enviar pelo caminho antigo (editor Slate, API antiga), que
  não confere com a tela atual. **A fila de cenas está desligada no painel da extensão nesta versão**: o painel não
  pede mais `/api/ponte/proxima`, só a fila de pacotes.
- O `content.js` continua carregado pelo batimento e pelas peças que o usuário decidiu manter (seção 6). Para os
  pacotes, ele já está fora do caminho.

### Vídeo
Fica para depois, com contrato próprio: MP4 baixado e validado, duração, áudio e custo por envio. Uma miniatura sozinha
não prova que o MP4 é recuperável.

### Testado (sem envio real; nada gerado)
- **Estúdio:** `tests/test_fila_pacotes.py`, 7 testes. Cobrem:
  - leitura prévia e início só com ela conferindo;
  - Agente ligado → pausa;
  - “vou enviar” sem linha de base → recusado;
  - custo diferente do mostrado ou leitura de outro projeto → recusado;
  - verificação após reinício;
  - texto com só o começo (prefixo) → fora;
  - id do arquivo diferente → recusado;
  - SHA-256, dimensões e tempos registrados;
  - falha → pausa sem reenviar; tempo esgotado → incerto; item desatualizado → bloqueado.
- **Interface:**
  - `tests/fila-pacote.test.tsx`: criar com Nano Banana Pro; leitura (modelo, custo, Agente) antes de iniciar;
    iniciar travado sem leitura ou com ela diferente; resultados e tempos;
  - `tests/extensao-direto.test.ts`: só o ponto de clique com travas; leitura sem escolher nada; Agente ligado recusa;
    linha de base com falha antiga.
- **Microsoft Edge 154 real com o Flow simulado do modo direto** (`pesquisa\fila-pacotes-edge\flow-direto-simulado.html`
  e `03-testar-modo-direto-no-edge.cjs`; cópia dos dados na 8797; pacote `2ba76e`):
  - **início travado:** modelo “Nano Banana 2” → recusado; Agente ligado → recusado; certo → iniciou, com a leitura
    “2 créditos”;
  - **anexos:**
    - R02 **subiu** a imagem de apoio e precisou de “Incluir no comando”;
    - R03 **reaproveitou** a imagem pelo nome, e o primeiro clique anexou;
    - R04 subiu com título automático (linha nova sem o nome);
  - **resultados:**
    - 2 resultados por envio, histórico “confere” com o texto completo, depois de “Mostrar mais”;
    - baixados pelo endereço assinado: 768×1376, SHA-256, editor e arquivo registrados;
    - os tempos ficaram registrados;
    - um bloco de falha antigo na grade não contou;
  - **R04 com falha do Flow:** a fila pausou com o motivo, nada foi reenviado e houve zero cliques em “Tentar
    novamente”;
  - **contadores:**
    - zero cliques em “Salvar”, “Enviar mídia”, “Agente”, “Baixar mídia” e “Apagar”;
    - zero mudanças de configuração;
    - zero pedidos de rede fora dos simulados (o resto foi bloqueado de propósito, e nada foi bloqueado).

### Não conferido no Flow real (o que o envio de teste vai mostrar)
- **Entrada e configurações:**
  - se o clique sintético da extensão é aceito pelos botões (gatilho, +, opção, “Incluir no comando”, “Iniciar
    geração”);
  - se o colar entra no campo;
  - o texto do “Gatilho de configurações”;
  - a estrutura do menu dele (como ler formato, quantidade e o custo marcados) e onde o custo aparece.
- **Agente:** como o Agente ligado aparece na caixa (a extensão considera ligado quando a caixa do Agente está à
  vista).
- **Anexos:**
  - **a subida:** o 1º envio real mostrou que o seletor não tem entrada de arquivo pronta. Os três métodos novos
    (soltar, colar, “Enviar mídia” capturado) passaram no Flow simulado, mas **nenhum foi validado no Flow real**;
  - se o recurso subido fica com o nome do arquivo (para o reaproveitamento pelo nome);
  - se o anexo continua na caixa depois do envio (a fila exige caixa vazia no item seguinte).
- **Resultados:**
  - o progresso e a falha dentro do bloco novo;
  - o botão de expandir o comando no histórico;
  - quais miniaturas do histórico são os anexos.
- **Download:** se o service worker consegue buscar o endereço assinado (sem cookies) e se o arquivo é o mesmo do 1K.

Qualquer falha **antes** do clique para sem gastar. Depois do clique, a fila só procura e deixa a decisão com você.

## 8. Próxima etapa registrada: “corrigir uma imagem aprovada”
Na página da mídia, a caixa “O que você quer mudar?” já mostra “Nano Banana Pro · 9:16”, e cada pedido vira uma
**versão nova da mesma imagem** (prints 9–12).

**Proposta para depois:** corrigir uma imagem aprovada a partir do estúdio. O texto da correção fica guardado no
estúdio (com quem pediu e por quê), e a versão nova volta como tentativa do mesmo item, a revisar. **Não entra nesta
etapa.**

## 9. Primeiro envio 100% automático no Flow real (03/10/2026) — fila `7253b692`

Conta de teste no Edge, projeto do Flow `5a878cfb…`, pacote `2ba76e`, item **R02** (Alba, aparência “Moça”), extensão
`1.5.3-alterlife.7`. **Nenhum passo manual** entre “Iniciar” e a importação.

| Etapa | O que aconteceu |
|---|---|
| Leitura da caixa | Imagem, **Nano Banana Pro**, 9:16, x1, Agente desligado; custo indicado **“0 créditos”** (saldo não auditado) |
| Anexo | **já no projeto (nome exato)** `alterlife-alba-lichia-principal-fcfb71875b.jpg`, arquivo `c57a68f4…` |
| Texto | colado e conferido no estado do editor (ProseMirror); “Iniciar geração” habilitado |
| Envio | **Enter pela entrada confiável** (`chrome.debugger`) |
| Pertencimento | 1 bloco novo; histórico “confere” (texto completo e anexo); editor `d9d8c381…`, arquivo `296467ee…` |
| Download | pelo endereço exibido no editor: JPEG **768×1376**, SHA-256 `30a01123…` |
| Importação | **`AL-2ba76e-R02_tentativa2.jpg`**, “a revisar” na tela da cena |

**Tempos** (horário de Brasília):
| Momento | Hora | Desde o clique |
|---|---|---|
| Clique (Enter) | 18:28:31,085 | — |
| Aceito (caixa esvaziou) | 18:28:31,197 | **0,1 s** |
| 1º bloco novo | 18:28:31,233 | 0,15 s |
| Conferido no histórico | 18:28:57,382 | **26,3 s** |
| Baixado e importado | 18:28:57,515 | 26,4 s |

**O que este envio confirma no Flow real:**
- a leitura do “Gatilho de configurações”;
- o reaproveitamento do anexo pelo nome;
- o texto no ProseMirror;
- o Enter confiável (o clique e o Enter sintéticos tinham sido ignorados);
- a conclusão pelos blocos novos;
- o histórico com o texto completo;
- o download pelo endereço assinado, pelo service worker.

**Ainda não visto no real:**
- a subida de arquivo pelos três métodos: só “soltar na caixa” rodou, numa tentativa anterior;
- o clique confiável no botão (reserva);
- a limpeza por “Apagar comando”;
- a conferência antes de reenviar;
- falha ou recusa do Flow;
- mais de um item;
- x2 ou mais.

**Fila anterior `8f2009fd`:** encerrada. O R02 ficou “incerto” por causa do envio à mão depois do “não aceito”, foi
pulado e recebeu a nota de que o resultado manual não foi localizado. Nada foi reenviado.
