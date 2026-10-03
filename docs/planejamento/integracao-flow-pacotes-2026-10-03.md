# Integração com o Flow a partir dos pacotes (proposta, 03/10/2026 — revista; não implementada)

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

**Decisão do usuário (03/10/2026): as peças ficam como estão; não retirar.** A fila de pacotes (seção 7) não usa
nenhuma delas.

## 7. Fila de pacotes na tela de conversa — implementada (03/10/2026; testada só com o Flow simulado)

Esta seção substitui as seções 2 e 5 no que divergir. Base: a inspeção real
(`pesquisa\inspecao-flow\inspecao-20261003-174802-e165fd.json`) e os prints 1–13 do usuário na conta de teste
(projeto `5a878cfb…`).

### O que se sabe da tela
- **Editor e conversa:**
  - a caixa “O que você quer criar?” é ProseMirror (`flow-creative-agent-prompt-box` … `.ProseMirror`);
  - enviar é “Iniciar geração” (`flow-generate-icon-button`);
  - anexar é “Adicionar elementos à caixa de comando” (`flow-add-menu`);
  - a mensagem da pessoa é `flow-chat-bubble` com `flow-structured-prompt-text`;
  - as opções são `flow-a2ui-image-option img` (prévia `…=s512-rw`, alt “Option N”);
  - a resposta terminou quando aparece a barra `flow-chat-message-action-bar`.
- **Texto preservado:** “Reutilizar comando” devolve exatamente o nosso texto (num parágrafo corrido) e o anexo; o
  comando guardado com a mídia é o nosso. **A regra “só o texto do pacote” se mantém.** A instrução fixa para o
  agente fica como reforço.
- **Sem confirmação:** mesmo com “Confirmar antes de gerar: Sempre”, clicar em enviar gerou direto. **Clicar em
  enviar = gastar.** A conferência final do estúdio (“vou enviar”) acontece imediatamente antes desse clique. A fila
  nunca clica em confirmar.
- **Configurações do agente** (fixas, não por envio): confirmar antes de gerar; para imagem, formato (16:9 a 9:16),
  quantidade (x1 a x4) e modelo (Nano Banana Pro / 2 / 2 Lite); para vídeo, os equivalentes. Ficam num painel (ícone
  tune) com “Salvar”.
- **Página da mídia** (`/project/<id>/edit/<mídia>`):
  - o histórico mostra o texto de cada versão, **cortado com “…”**;
  - o download oferece 1K (tamanho original), 2K (aprimorada) e 4K (exige upgrade).

### Como a fila funciona (extensão `1.5.3-alterlife.3`, `agent.js`; estúdio `production/asset_queue.py`)
1. **Origem:** na Biblioteca, “Fila no Flow a partir de um pacote”. Escolha o pacote, os itens (os desatualizados
   não entram), o esperado no Flow (formato, quantidade, modelo) e os envios por item (padrão 1). **Criar não envia.**
   **Iniciar** pede a confirmação de gasto e o projeto do Flow visto pela extensão.
2. **Configurações:**
   - a extensão abre o painel, **lê** formato, quantidade, modelo e confirmação, e fecha **sem salvar** (nunca clica
     em “Salvar”);
   - o estúdio confere; se diferir, **pausa sem enviar** e diz o que difere.
3. **Anexos:**
   - **nome com o hash:** cada imagem de apoio vai com o nome `alterlife-<quem>-<hash de 10>.jpg`;
   - **reaproveitamento:** a extensão procura **esse nome exato** no seletor de recursos e só reaproveita se achar.
     Senão, entrega o arquivo à entrada de arquivo do seletor, sem clicar em “Enviar mídia”;
   - **sem confusão de personagens:** o mesmo nome só existe para o mesmo conteúdo, então personagens não se
     confundem e o projeto não acumula cópias;
   - **conferência:** depois de “Incluir no comando”, confere a contagem de anexos na caixa.
4. **Texto:** colado inteiro na caixa (sem tocar em nada mais) e conferido, com os espaços normalizados.
5. **“Vou enviar”:** o estúdio confere tudo de novo (item atual, imagens, projeto do Flow, fila em andamento). Só com o
   aceite a extensão clica em “Iniciar geração”, **uma vez**. Daí em diante nada é reenviado sozinho.
6. **Pertencimento:** as opções da **bolha de resposta logo depois da nossa mensagem** (a extensão anota quantas
   mensagens da pessoa havia antes do envio). Não depende do título que o agente dá às mídias.
7. **Segunda prova, só lendo:**
   - para cada opção, a extensão abre a página da mídia **pelo bloco da grade** com a mesma prévia. Ela não clica na
     opção dentro da conversa, que é uma “múltipla escolha” do agente;
   - lê o histórico (cortado) e volta;
   - o começo visível precisa coincidir com o nosso texto (40 caracteres ou mais);
   - “difere” → a opção não é importada (e, se todas diferirem, a tentativa fica incerta); “indisponível” → segue com
     a primeira prova, e o estúdio registra.
8. **Arquivo inteiro:**
   - para cada opção, a extensão busca o arquivo original a partir da prévia (`…=s0`; equivale ao **1K, tamanho
     original**) e, como reserva, a imagem principal da página da mídia;
   - só aceita se o lado maior passar de 512 px (o estúdio recusa a prévia).
   - **2K não é oferecido** até sabermos se gasta crédito: no envio real de teste, olhe o saldo antes e depois de um
     download 2K feito à mão.
9. **Importação:**
   - cada opção vira uma tentativa do item: `AL-<código>-R<nn>_tentativa<k>`, numerada depois das que já existem;
   - ela segue pela importação normal (verificação técnica e “revisão audiovisual pendente”);
   - **escolher e revisar ficam com você, na tela da cena**, e nada é aprovado sozinho.

**Instrução fixa para o agente** (você cadastra à mão em “Instruções para o agente”; também está na Biblioteca, com
botão Copiar):
> Quando eu enviar um texto que começa com “Imagem de referência —” ou “Edição de imagem —”, use esse texto exatamente
> como está como o comando de geração de imagem: não reescreva, não resuma, não traduza e não acrescente nada. Use as
> imagens anexadas só como o texto disser. Gere direto, no formato, na quantidade e com o modelo das configurações, sem
> perguntar nada antes e sem criar personagens, cenas, coleções ou storyboards.

### Testado (sem envio real; nada gerado)
- **Estúdio:** `tests/test_fila_pacotes.py`, com 4 testes. Cobrem o caminho completo, configurações diferentes, a
  prévia recusada, o “procurar de novo”, o item desatualizado bloqueado e a segunda prova (“difere” não entra; todas
  diferentes → incerto).
- **Interface:**
  - `tests/fila-pacote.test.tsx`: criar e iniciar;
  - `tests/extensao-agente.test.ts`: um único ponto de clique; configurações lidas sem salvar; enviar recusado fora do
    passo.
- **Microsoft Edge 154 real com o Flow simulado da tela de conversa** (`pesquisa\fila-pacotes-edge\`), cópia dos
  dados, pacote `2ba76e` R02 e R03:
  - com o modelo errado (“Nano Banana 2”), a fila **pausou com zero envios** e zero cliques em “Salvar”;
  - corrigido, foram **2 envios**: R02 **subiu** a imagem de apoio e R03 **reaproveitou** a mesma;
  - o texto enviado é **idêntico** ao do pacote;
  - 2 opções por envio chegaram em arquivo inteiro (768×1376), com a segunda prova “confere” nas 4;
  - 4 tentativas novas, “a revisar”;
  - zero cliques nas opções da conversa e em “Enviar mídia”.

### Não conferido no Flow real (o que o envio de teste vai mostrar)
- **Configurações e anexos:** os seletores do painel de configurações e do seletor de recursos vieram dos prints, não
  do DOM.
- **Texto e envio:**
  - se o texto colado (evento de colar no ProseMirror) entra igual;
  - se o clique da extensão em “Iniciar geração” é aceito.
- **Prova e download:**
  - se o bloco da grade abre a página da mídia;
  - se `…=s0` devolve o original (o 1K).

Qualquer falha **antes** do envio para sem gastar. Depois do envio, a fila só procura e deixa a decisão com você.

## 8. Próxima etapa registrada: “corrigir uma imagem aprovada”
Na página da mídia, a caixa “O que você quer mudar?” já mostra “Nano Banana Pro · 9:16”, e cada pedido vira uma
**versão nova da mesma imagem** (prints 9–12).

**Proposta para depois:** corrigir uma imagem aprovada a partir do estúdio. O texto da correção fica guardado no
estúdio (com quem pediu e por quê), e a versão nova volta como tentativa do mesmo item, a revisar. **Não entra nesta
etapa.**
