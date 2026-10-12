# Extensões do Estúdio

| Pasta | O que é |
| --- | --- |
| [`original/ELTON-FLOW-v1.5.3/`](original/ELTON-FLOW-v1.5.3/) | Cópia **intacta** da ELTON FLOW 1.5.3, de [Elton Machado](https://www.youtube.com/@eltonmachadoIA), como veio no pacote do usuário (`integracao-flow-1.5.3-para-claude.zip`). Os SHA-256 de cada arquivo estão em [`original/ELTON-FLOW-v1.5.3.sha256`](original/ELTON-FLOW-v1.5.3.sha256) e o `.gitattributes` guarda os bytes como estão. Não é a pasta "v2" do usuário (aquela é a versão 1.3.4). |
| [`alterlife-flow/`](alterlife-flow/) | **AlterLife Flow 1.5.3-alterlife.51**: colheita só da resposta do pedido, dono da ficha preservado, clique recusado sem alvo (R04), sobre a .50 (um painel por navegador, vídeo com cópias de mesmo nome, duração arredondada do Flow). |
| [`dramatika-tiktok/`](dramatika-tiktok/) | **Assistente TikTok Studio 0.1.1**: extensão MV3 separada, para **Chrome e Edge**, para inspecionar e preencher o envio. Coletex faz o clique final. Não altera nem substitui a AlterLife Flow. |

## .51 — R04: colheita, reinjeção, clique e navegador dono (INT18)

- Colher depois de F5 exige o **prompt inteiro**, normalizado, na última `user-query`, e uma resposta posterior
  a ela. Prompt vazio, mesmo prefixo com final diferente, resposta anterior ou conversa alterada durante
  estabilização/download não entregam a imagem ao Estúdio.
- A reinjeção de `content.js` no mesmo documento não duplica comandos do Flow.
- A ficha fica com o navegador da **última imagem entregue**. Outro pode assumir após 3 minutos sem batimento,
  revogação ou mudança do dono para papel somente Flow. Quando o navegador antigo volta, não retoma a ficha
  de quem já assumiu e entregou uma imagem. A recuperação de identidade existente não foi alterada.
- Clique sem retângulo depois de rolar não usa a antiga exceção “sem layout”: recusa sem emitir entrada confiável.
- Testes de recuperação incluem “gerando” e resposta textual → recarregar → colher sem reenviar; clique fora
  do alvo ou alvo ocultado; aviso Flow uma vez por problema e novo aviso após recuperação ou mudança do erro.
- Verificado no DOM local e no Edge headless/mudo com rede interceptada; não no Gemini/Flow logado.
- Na integração (INT18) o dono vale para a **conversa** do personagem (ficha e refações de vista da X03), não só
  para a ficha. O falso aceite de três corpos como quatro vistas em `vistas.py` foi corrigido na origem: cada
  parte da divisão pela sombra precisa de um corpo com metade da altura das figuras.

## .46–.48 — espera e recuperação da conversa

- Clique por coordenada confere o ponto no alvo; o botão ⋯ pertence à última resposta.
- Resposta textual sem imagem por 90 segundos, ou imagem presa após 120 segundos desde o envio com nova resposta:
  o painel recarrega a conversa e tenta colher por até 60 segundos, sem enviar outro prompt.
- “Refazer com o Pro” espera seu próprio resultado; não passa pelo limite de imagem presa do Flash enquanto
  esse refazer está em andamento. Fechar/recarregar manualmente a aba continua podendo interromper a comunicação.
- Atualização da extensão reinjeta scripts isolados nas abas Flow/Gemini abertas; o mundo MAIN não é reinjetado.
  O mesmo aviso de comunicação do Flow não é repetido em cada batimento.

## .45 — Gemini: conversa do personagem e revisão do prompt (X02)

- A ficha guarda `/u/N/app/<id>`. As próximas vistas são mensagens nessa conversa, sem reanexar a frente.
  Outro personagem, conversa que falhou ou 12 imagens exigem contexto novo; a frente recupera a identidade.
- Referência externa na primeira vista define somente render, materiais e luz. Sem referência, o prompt não
  menciona anexo. Notas internas de elenco/ficha/lote são retiradas do estilo; qualificadores visuais são mantidos.
- Personagens novos mostra o texto final antes de pôr na fila, em cada pedido e em cada vista do candidato.
  **Pedir variação** de Gemini web envia o ajuste na conversa; cria um candidato novo ligado ao original.
  A frente é anexada se não for o último resultado da conversa, identificando qual imagem editar.
- Recusa por política guarda a resposta e para o lote: **recusado: revisar o texto**. Sem repetição automática.
  A pessoa edita o texto e escolhe **Reenviar texto revisado**. O texto recusado permanece no histórico.
  **Reanexar a frente para recuperar a identidade** pode ser marcado explicitamente.
- Banco **0059**, extensão **.45**. Exercitado com Gemini simulado e Estúdio em dados temporários,
  navegador headless e mudo. Não é prova no Gemini logado; essa conferência fica com Claude e Coletex.

## Recarregar automaticamente a AlterLife Flow — F2-42

- Depois da integração, faça **uma recarga inicial** da extensão para carregar este mecanismo. A extensão antiga
  não possui o verificador. O integrador continua responsável por aumentar `manifest.json.version`; arquivos
  alterados sem uma versão numérica maior não disparam atualização automática.
- Com o painel aberto e vinculado, ele consulta o Estúdio ao conectar e a cada **3 minutos**. Com atualização
  pendente, verifica a liberação a cada **3 segundos** e ao terminar uma operação local.
- `POST /api/ponte/extensao/versao` exige o token e a mesma origem do vínculo. É **somente leitura**:
  relê `extensao/alterlife-flow/manifest.json` em cada chamada, sem cache, e informa `version` e `fila_ativa`.
  O método segue as demais rotas da ponte: no Chrome exercitado, GET da extensão omitiu Origin e foi recusado;
  POST preserva a autenticação existente, sem relaxar a conferência da origem.
- Versões são comparadas por componentes numéricos, não por texto nem por `version_name`. Não faz downgrade.
  Fila em curso (inclusive entre itens), envio sem resultado confirmado, inspeção e leitura impedem o reload.
  A escuta ociosa não impede. O painel mostra **“Nova versão X pronta; recarrega ao terminar”**.
- Antes de chamar `chrome.runtime.reload()`, salva `atualizacaoExtensao` em `chrome.storage.local`. O Chrome relê
  os arquivos da pasta **carregada sem compactação**. Ao reabrir o painel, mostra **“Atualizada para X”** uma vez
  e consome o aviso. O vínculo e a preferência de escuta são preservados.
- Se o reload não carregar exatamente a versão esperada, mostra erro e mantém o bloqueio automático mesmo após
  reabrir o painel. Confira se Chrome e Estúdio usam a mesma pasta. **Recarregar extensão** permite uma tentativa
  manual explícita, com as mesmas travas de trabalho; uma solicitação durante trabalho espera a liberação.
- O verificador está no painel, não no service worker: **fechar o painel suspende a consulta**. A partir da .46,
  atualização reinjeta os scripts isolados nas abas abertas, sem recarregar o Flow nem reenviar tarefas.
  Se a reinjeção falhar, o aviso de erro de comunicação continua orientando F5.


## Trocar a pessoa (Omni): subida esperada, mídia reaproveitada e passo no erro — T44 (11/10/2026)

**Situação:** testado só com o Flow simulado (DOM). **Não observado no Flow real.** Integrador aumenta a versão.

- **Causa do envio real que falhou (11/10, pedido `4ad545e2`):** a subida do MP4 vira uma linha “source” girando no
  seletor; a extensão pegava essa linha antes de terminar, clicava em “Incluir no comando” ainda desligado e desistia.
  Nada foi enviado nem gasto.
- **Agora:** a linha só é incluída com a miniatura carregada e sem o círculo de progresso; “Incluir no comando” só é
  clicado ligado. Espera até **5 min** por arquivo; passou disso, para e diz o motivo.
- **Reaproveitamento:** o arquivo sobe com o começo do sha256 no nome (`source-caa313b6b0cc.mp4`). Antes de subir, a
  extensão procura esse nome no projeto do Flow (o vídeo aparece sem `.mp4`) e, se achar, inclui a mídia que já está lá.
  Mídias subidas antes desta versão (ex.: “source”, “1-video-danca-10s”) não têm o hash no nome e não são reaproveitadas.
- **Erro com passo:** “Passo N de M (…)”: conferir a grade vazia, anexar o vídeo-fonte, anexar cada referência,
  ajustar Omni 1.1 Flash/720p/duração/×1, colar o comando. O Estúdio guarda a frase, libera a reserva de créditos e
  oferece **Tentar de novo** (mesmo pedido, um clique, só pessoa) quando a falha foi antes do clique de envio.
- **Monitor (correção 1):** cada passo da troca aparece no “Console do Monitor” com horário (“Trocar a pessoa · trecho N:
  …”): pedido recebido, pacote conferido, cada passo na aba do Flow e cada etapa da subida, caixa pronta, autorização,
  clique único, falha/recusa e download. O erro sai no Monitor e no Estúdio com o mesmo texto.

## Assistente TikTok Studio — F2-36

**Situação:** inspeção real 2 recebida no Chrome após upload. `selectors.js` **`real-1`** usa os contêineres
reais `caption_container`, `aigc_container`, `schedule_container`, `upload_status_container` e `post_video_button`.
PT-BR e EN suportados no simulado. Chrome e Edge (116 ou mais novos) suportados. **Preenchimento no site real
ainda não exercitado**: o retrato não expôs editor interno, input MP4 pós-upload nem data/hora após Programar.
Não há API TikTok, parceiro pago, login pela extensão, acesso a cookies, debugger, robô de feed ou publicação automática.

### Instalar/atualizar e repetir inspeção — Chrome ou Edge

1. Depois da revisão de Claude, abra **`chrome://extensions` no Chrome** ou **`edge://extensions` no Edge**.
   Ligue **Modo de desenvolvedor** → **Carregar sem compactação/descompactada** → `extensao\dramatika-tiktok` da
   cópia disponibilizada. Se já instalada, atualize essa cópia e clique **Recarregar** no cartão da extensão.
   Não escolha `alterlife-flow`; ela fica intacta. Confira **0.1.2**.
2. **Coletex**, à mão, abre o envio do TikTok Studio na conta correta, escolhe o MP4 exato da ficha e espera
   **Enviado**. Abra **Exibir mais/See more** para expor IA e escolha apenas o **radio Programar/Schedule**
   para expor data/hora. **Não clique em Publicar nem em Programar-confirmar.** A inspeção não abre o site,
   não escolhe arquivo, não altera campos nem expande configurações.
3. Clique no ícone **Dramatika · Assistente TikTok Studio** para abrir o painel lateral.
4. **Atualizar abas** → escolha **Aba de envio** pelo número da aba (sem mostrar nome/conta).
5. Clique **Inspecionar e baixar JSON numerado**. Depois dos retratos 1 e 2, a próxima inspeção será 3
   se o contador da instalação foi preservado. Pode repetir; cada JSON tem seu número.
   O contador persiste ao fechar/reabrir o painel. Só o número é salvo, não retratos nem dados de conta.
   Uma reinstalação/remoção dos dados reinicia em 2; preserve o histórico ao entregar o arquivo.
6. Revise e envie o JSON ao Claude, especialmente se faltar editor, IA visível ou campos pós-Programar.
   Não clique no botão final nem preencha durante a inspeção.

O retrato (`dramatika.tiktok.inspection/2`) mantém caminhos CSS estruturais (`tag:nth-of-type`, sem IDs/classes),
controles, rótulos/textos UI de botões, `aria-label`, `placeholder`, `role`, `data-e2e`, títulos de seção,
visibilidade e estado desabilitado/obrigatório. Não depende de uma lista fechada de palavras: “Editar capa”,
“Quem pode assistir” e outros textos curtos permanecem. Reconhece **Programar/Schedule** como agendamento,
mesmo sem campos de data/hora, além de Publicar/Publish/IA/Descrição.

Redige conteúdo digitado (inclusive quando repetido fora do campo), nome e @ da conta, e-mails, números com
**7 ou mais dígitos**, nome do arquivo e textos **acima de 80 caracteres**. Campos editáveis não fornecem texto
ao retrato. Identidade é localizada por links `/@`, marcadores semânticos de conta/perfil/username/nickname e
nome vizinho do @; nome isolado sem esses sinais não é classificável com segurança como conta só pelo texto.
Marcadores estáticos da interface permanecem; trechos pessoais viram `[redacted]`. Revise o JSON antes de enviá-lo.
Não grava URL/título da aba, cookies, HTML bruto ou screenshot, nem emite eventos, altera campos ou clica.
Iframe e shadow DOM não são inspecionados.

### Primeiro preenchimento assistido — conferência humana obrigatória

1. Recarregue a extensão 0.1.2 conforme acima. Escolha o vídeo no site e espere Enviado. Abra
   **Exibir mais/See more** manualmente para deixar IA disponível. Não clique no botão final.
   Mantenha uma aba do **Estúdio local** aberta (`http://localhost` ou `http://127.0.0.1`, porta da instalação).
   No painel escolha abas de envio/Estúdio → **Ler fichas e agenda**. Não usa vínculo/token da extensão Flow.
2. Escolha a ficha ou a vaga → **Escolher ficha/vaga**. Só aceita ficha `pronto_para_postar` com MP4 disponível e hash.
   Vaga já agendada é recusada para impedir nova preparação acidental.
3. Vaga planejada usa sua data/hora e não permite editá-las aqui. Sem vaga ou sem API da agenda, digite data/hora.
   São de **Brasília**: confira o fuso exibido pelo TikTok, conta, vídeo, capa, direitos, privacidade e demais opções.
4. Deixe **Já escolhido por mim no site** (padrão). Confira nome/tamanho do arquivo local contra a ficha e
   marque a declaração de arquivo exato/upload concluído. Se o site mantém FileList, nome, bytes e SHA-256
   são conferidos automaticamente. Sem input após upload (como no retrato real 2), exige nome exato/Enviado
   visíveis no contêiner real e sua confirmação: **não promete conferir bytes/hash do arquivo remoto**.
   A opção **Tentar anexar da ficha via DataTransfer** só funciona com input MP4 disponível; confere nome e
   tamanho imediatamente e SHA-256 depois. Se o site recusar/remover o input, pare e use escolha manual.
5. **Conferir MP4 e preencher** escreve legenda + cinco hashtags como texto, sem clicar em sugestões.
   No contenteditable usa comandos de edição nativos do Chromium (`insertText`/`insertLineBreak`), não
   `textContent` + evento sintético. Aciona somente checkbox IA e radio **Programar/Schedule**; espera os
   campos de data/hora aparecerem. Aceita inputs nativos ou textuais com rótulo/placeholder Data/Date,
   Hora/Time; data `YYYY-MM-DD`, `DD/MM/AAAA` ou `MM/DD/YYYY` conforme tipo, placeholder e idioma; hora 24h `HH:mm`.
   Campo ausente, somente leitura, formato desconhecido ou ambíguo interrompe a conferência: faça nova
   inspeção com **Programar escolhido**. Não adivinha ordem de inputs nem manipula calendário desconhecido.
6. A ação final **Publicar/Publish ou Programar/Schedule-confirmar** fica contornada, **sem clique, Enter
   ou submit automático**. Confira visualmente todos os campos. Use **Conferir novamente** após ajustes.
   Depois da sua revisão, **Coletex decide clicar no botão final do site** e aguarda a confirmação do TikTok.
   Só então declare no painel → **Sim, agendei · registrar pela pessoa**. **Não agendei** não grava nada.
7. Com agenda instalada, registra `agendado` na vaga pela pessoa, com revisão esperada. Se a ficha não tiver vaga,
   cria uma planejada com a data/hora preenchidas e registra a confirmação. Não muda a ficha para `postado`.
   Conflito de revisão/dia ocupado é exibido; não significa que o Estúdio registrou o agendamento.
   Prefira planejar a vaga no Estúdio antes do envio para reservar o dia.
8. Sem API da agenda, preencher funciona, mas o botão de registrar permanece desabilitado: não existe vaga a
   marcar nesse backend. Não inventa `agendado`. Depois de postagem efetiva, URL/data ficam na Publicação do Estúdio.

**Ponte:** `bridge.js` usa `chrome.scripting` só nas abas escolhidas. Requisições de Publicação são feitas na
origem da aba local do Estúdio, com rotas delimitadas e sem cookies; a API continua recusando a origem direta da
extensão. Não há fila, timer de envio, ação em segundo plano ou armazenamento de conta. O MP4 passa em memória
como base64 e validado por SHA-256 antes de editar. Pós-upload via input permite conferir nome/tamanho/hash;
sem input, a confirmação do arquivo escolhido é humana, não inferida dos MB arredondados mostrados pelo site.

### Testes reproduzíveis, sem TikTok

- Unitários: em `frontend`, `npm ci` → `npm test -- tests/extensao-tiktok.test.ts`.
- Backend: em `backend`, ambiente de desenvolvimento preparado → `python -m pytest tests/test_publicacao.py -q`.
- Smoke: na raiz, `node extensao/dramatika-tiktok/tests/smoke.cjs`; requer dependências frontend/backend, **Chrome
  ou Edge** e FFmpeg com `libx264`. `F236_BROWSER=edge` (padrão) ou `F236_BROWSER=chrome` escolhe o navegador;
  `F236_PYTHON`, `F236_EDGE`, `F236_CHROME` e `F236_FFMPEG` escolhem os binários.
  Usa o backend integrado com a agenda: ficha com vaga travada e ficha sem vaga, sem injetar rotas.
  Perfil, downloads, banco e vídeo são descartáveis; servidor recebe porta livre (não 8742/8799).
  Página local replica os contêineres/rótulos do retrato 2: campos após vídeo, IA recolhida, Agora/Programar
  e data/hora montadas depois do radio. Editor controlado do simulado só aceita `InputEvent.isTrusted`;
  o smoke prova texto multilinha aceito, hashtags sem sugestões, DataTransfer e manual sem input em PT-BR/EN.
  No Chrome de marca, o **runner de teste** carrega a extensão pela API CDP `Extensions.loadUnpacked` em perfil
  temporário (não é código/permissão de depuração da extensão nem instrução para o perfil de Coletex).
  Evidências novas em `resultados/F2-36/retomada-2/{chrome,edge}/`; anteriores preservadas.
  O teste simula a pessoa no botão final **somente na página falsa**, nunca no TikTok.

## AlterLife Flow

**Navegador:** por enquanto, o caminho é a extensão no **Microsoft Edge**, onde a conta do Flow já está logada.
- **CDP fora:** o Google recusa o login no perfil separado do Chrome que o modo CDP pede.
- **Testada no Edge 154 desta máquina (03/10/2026), com um Flow simulado:**
  - a extensão carrega sem ajuste;
  - o estúdio aceita a origem do Edge;
  - o vínculo, o batimento e a inspeção funcionam.
- **Não conferido:** o Flow real.


### .38 — Gemini Imagens: Correção 1

- Usa as telas g1–g3 de Coletex: **+ → Criar imagem**, modelo (3.5 Flash Lite / 3.8 Flash / 3.1 Pro) e
  nível **Mín./Médio/Máx.**, botão **Proporção**. Padrão da ficha: **3.8 Flash + Máx.**.
- A referência entra por **+ → Enviar arquivos**, sem abrir o seletor do sistema; colar e soltar são reservas.
  A extensão confere anexo, prompt e seleções antes do clique único. Não clica em estilo pronto.
- Cada passo e erro aparece no **Monitor**, com horário. A trilha fica também no Estúdio, por pedido/tentativa.
  Resultado registra modelo, nível, proporção, conta, SHA-256 e tempo.
- Página **Flow**: escolha por vínculo **Flow (vídeos)**, **Gemini (imagens)** ou **os dois**, e edite o nome.
  O navegador é informado no vínculo/batimento. Edge e Chrome podem atender filas diferentes ao mesmo tempo;
  cada fila continua um por vez. O topo e a página Flow descrevem navegador, papel, contas e atividade.
- Gemini usa `/u/N/app` e não depende de uma aba do Flow. O pacote MV3 é o mesmo para Edge e Chrome.
- Instalar no Chrome:
  1. Abra `chrome://extensions`, ligue **Modo do desenvolvedor** e clique em **Carregar sem compactação**;
     selecione `extensao/alterlife-flow` do checkout integrado.
  2. Abra o painel pelo ícone, clique em **Conectar ao Estúdio**, confira/autorize o código na página **Flow**
     e escolha o papel desse vínculo. Não copie o token do Edge: cada navegador deve ter seu próprio vínculo.
- Testado headless em DOM simulado e com Estúdio/dados temporários. **Sem prova no Gemini logado**, conta real
  ou créditos; não autoriza geração enquanto a pausa de Coletex estiver vigente.

### .37 — Gemini Imagens (X01)

- Módulo novo na mesma extensão: `gemini.js` (content script de `gemini.google.com`) e `sidepanel/gemini.js`.
  Hosts: `gemini.google.com`, `*.googleusercontent.com` e `*.usercontent.google.com` (a imagem gerada só sai
  para a sessão do navegador; o download pode ser redirecionado para o segundo domínio).
- O Estúdio monta a fila: **Personagens novos → Gerar ficha pelo Gemini** (descrição + referência → frente, folha 16:9 recortada, close e expressões) ou
  **Variação pelo Gemini** num candidato. A frente sai primeiro; as outras levam a imagem da frente anexada.
- Com a escuta ligada, o painel pega **um pedido por vez** (`/api/ponte/gemini/proxima`), abre conversa nova em
  `gemini.google.com/u/N/app` na aba do Gemini (cria uma em segundo plano se não houver), cola a referência no campo,
  cola o prompt, confere o texto e envia com a entrada confiável (faixa de depuração, como no Flow). Espera a imagem
  nova, baixa (tamanho cheio primeiro) e devolve os bytes com SHA-256, conta, tempo e modo. Estúdio confere hash e
  dimensões; download que falha tenta só o download de novo (endereço atual da imagem) e, se falhar, para o pedido
  sem gerar outra imagem; o registro mostra host e caminho de cada tentativa. Com todos os pedidos, o lote vira candidato de origem **gemini-web**. Ritmo: o Estúdio impõe **40 s**
  entre pedidos. Limite de geração: o pedido volta à fila sem gastar tentativa e a próxima conta da ordem (0–4,
  mesma chave “revezar” do Flow) assume. Erro: até 3 tentativas por vista; depois o lote para.
- **Inspecionar a tela do Gemini (não envia)** lê campo, botões, modo, imagens das respostas e sinal de limite, e
  salva em `pesquisa/inspecao-flow/` pelo contrato existente. Não clica nem digita.
- **Não conferido no Gemini logado:** botão de enviar, onde a imagem aparece, download em tamanho cheio, texto do
  limite e aceitação do anexo colado. A leitura headless sem login (11/10) só confirmou campo, menu de envio e seletor de modo.

### .35 — Trocar a pessoa pelo Omni e ler o menu automaticamente (F2-37 retomada 3)

- **Projeto → Influencer → Trocar a pessoa → Flow · Omni 1.1 Flash**. A pessoa configura o teto em créditos,
  confere a estimativa e digita os créditos exatos antes de enviar. MCP só propõe; nenhuma geração autorizada por esta entrega.
- Na **caixa normal** (`flow-base-prompt-box` / editor ProseMirror, “O que você quer criar?”), sobe o MP4
  e depois **uma imagem por vez**, na ordem do pacote. Usa o caminho existente de **Adicionar elementos →
  Enviar mídia**, com captura da entrada criada pelo Flow; não precisa de input visível nem abre o seletor do Windows.
  Confirma cada mídia pelo **tipo do chip e id**: vídeo também tem miniatura `img` `/image/<id>`; a tela pode mostrar
  imagens antes do vídeo. O recibo conserva a ordem lógica do pacote, não a posição visual.
  Do 2º trecho em diante, acrescenta o quadro de continuidade escolhido pelo Estúdio no resultado anterior.
  Escolha/leitura de modelo, 720p e ×1 reutilizam `direto.js`; nenhuma configuração paralela.
  Na edição, duração vem **somente do gatilho**, conferida contra o pacote; ausente ou diferente bloqueia,
  sem procurar opção de duração, ajustar ou arredondar. Preserva o formato e cola o prompt literalmente.
  Na retomada 1, o prompt mantém campos da ficha em português e pontuação original; a diretiva genérica de roupa/corpo
  não acrescenta listras/ombros. Banco aceita **Referência de terceiro** em post/troca, com link/autor/data em Origem,
  sem aviso/confirmação extra de direitos; confirmação humana de **gasto** continua obrigatória.
- Faz um único clique de geração por autorização persistida. Reinício/recibo perdido só procura o resultado;
  recusa de política termina o pedido sem retry. Confere histórico/anexos, baixa pelo menu 720p e devolve o MP4.
  Créditos registrados são o valor **indicado na caixa do Flow**, não auditoria de saldo/débito.
- Direitos de imagem **e vídeo**: no `flow-upload-consent-dialog`, prefere **“Concordo, não mostrar essa mensagem
  de novo”**; se não existir, **“Concordo”**. Nunca Cancelar. Botão indisponível ou janela persistente mantém espera humana.
- `FLOW_VIDEO_EDIT_SELECTORS`: compositor/anexos/consentimento conferidos nos JSONs de 10/10.
  Menu e lista conferidos em `inspecao-20261011-011235-be1621` e `-021951-2b62f5`: toggles
  `button[role=radio][aria-checked]` dentro de `mat-button-toggle`, família **Omni 1.1 Flash**,
  720p, ×1, duração **10 s no gatilho**, custo **20 créditos** no link próprio; sem grupo de duração.
  Classe `mat-button-toggle-checked` e `aria-pressed` também são reconhecidas.
  Automação, histórico/download e durações restantes/fracionárias ainda não exercitados no Flow real.
  Ausência, ambiguidade ou diferença de prompt/anexos/custo impede envio, sem retry.
- **Inspecionar continua passivo**: observa a rede por 10 s e só então lê DOM e captura. A pessoa pode reabrir
  um menu nesse intervalo: clicar no painel o fecha. Registra a caixa normal, anexos tipados, botão de adicionar
  e controles já expostos; não abre menus, não toca no comando e não chama geração.
  Abra o painel **pelo ícone da extensão com o Flow ativo** para conceder `activeTab`. Sem `<all_urls>`:
  captura vinculada à aba/janela pedida; navegação ou troca de aba durante a captura descarta o PNG.
  A concessão/captura no Edge real ainda precisa ser conferida; erro continua registrado, sem pedir permissão ampla.
- **Ler configurações do Flow (não envia)** é uma leitura **ativa limitada**, separada de Inspecionar:
  abre o gatilho e, se existir, a lista de modelos usando **`AL_DIR_SETTINGS` fresco**, o mesmo leitor do envio.
  Registra texto interno do botão da família e lista de modelos, papéis/estados/classes de cada opção,
  estrutura plana dos nós do custo (índice/pai/filhos) e conclusão de `lerConfiguracoes`.
  Fecha com **Escape, fundo ou próprio gatilho**, conferindo menu e lista fechados; só então indica leitura completa.
  Salva no contrato existente `/api/ponte/inspecoes`, em `relatorio.configuracoes_flow`; falhas também ficam registradas.
  Não clica em opção, em direitos ou em Gerar; não modifica prompt/anexos. Bloqueado enquanto a fila trabalha.
  O aviso histórico externo do arquivo do Estúdio descreve inspeção passiva; nesta leitura, as ações autorizadas
  e efetivas estão explicitadas em `relatorio.travas` e `relatorio.configuracoes_flow.acoes`.

#### Coletex: inspeção de edição, depois da revisão de Claude (5 passos)

1. Recarregue a **1.5.3-alterlife.35** no Edge **e a aba do Flow (F5)** para atualizar o script da página; desligue **Escutar fila**.
2. Deixe o projeto correto com **Agente desligado**, MP4 e ficha já anexados na caixa normal.
3. Clique uma vez em **Ler configurações do Flow (não envia)**. Não precisa abrir menu à mão nem esperar 10 s.
4. Aguarde **Configurações salvas no Estúdio**: menus abertos/lidos/fechados automaticamente; nenhum envio.
5. Entregue o JSON salvo ao Claude. Se a leitura estiver incompleta, envie mesmo assim: contém o diagnóstico.
   **Inspecionar a tela** continua disponível para captura/passivo, inclusive diálogo de direitos já aberto.

#### Verificação sem Flow e sem navegador

Na raiz, com dependências backend/frontend e FFmpeg com libx264 no PATH:

- `node --test scripts/tests/flow-video-edit.test.cjs`: Flow JSDOM, uploads sequenciais, prompt intacto,
  crédito lido sem concatenar ×2/20, recusa de prompt/anexo divergente e inspeção sem cliques.
- `node --test scripts/tests/flow-settings-inspection.test.cjs`: leitura automática, opções/estados/nós do custo,
  fechamento/preservação de comando/anexos, ausência de escolha/envio e salvamento do diagnóstico.
- `node --test scripts/tests/flow-settings-real.test.cjs`: DOM do menu real, estados checked/classe/pressed,
  Omni completo até antes do clique, duração pelo gatilho (inclusive fracionária), divergência bloqueada,
  modelo/custo frescos e Escape sem efeito com fechamento por fundo/gatilho ou leitura incompleta.
- No backend, `python -m pytest tests/test_flow_omni.py tests/test_trocar_pessoa.py -q`.
  `F237_KIT=<pasta kit-teste-jonny>` habilita o teste opcional que **só corta/prepara pacote** com os inputs reais.
- `backend\.venv\Scripts\python scripts\smoke-flow-omni.py --portrait <retrato de teste local> --report <pasta>`:
  app/worker reais, banco temporário, porta livre excluindo 8742/8797/8799, painel/content scripts reais em JSDOM,
  provedor simulado. Retrato apenas na saída local fictícia para exercitar detector; nada enviado a serviço.
  Prova 13 s → 10+3 s → continuidade → costura candidata com áudio, e recusa sem retry.

### .32 — conta, direitos de imagem e grade

- Cada leitura direta, envio e relatório de resultado informa `conta_flow`: `indice` vem de `/u/N/` (sem `/u/`, conta 0);
  `email_mascarado` vem da identidade visível na página, se houver, como `n***@gmail.com`. Não abre o menu da conta nem
  lê cookies/senhas; não transmite o endereço completo. O índice é local à sessão do navegador, não um identificador
  permanente da pessoa. Na página antiga de `labs.google`, sem índice explícito, a conta fica desconhecida.
- O Estúdio guarda a conta na fila, no item e na tentativa usando os JSON existentes (sem migração). Na vez global,
  mudar só a conta também conta como mudar de projeto: sem **seguir no projeto aberto** (`allow_copy`), pausa e informa
  as contas esperada/aberta; com essa autorização, segue na conta aberta e sobe o que falta nela. Mídias registradas em
  outra conta não são consideradas presentes nessa conta.
- **Aceite automático autorizado por Coletex desde a .30:** ao começar o item e após cada subida, a extensão clica
  em **Concordo** em cada janela empilhada. Só aceita diálogo visível com texto sobre direitos e botão de concordar
  utilizável; **nunca clica em Cancelar** nem aceita outros diálogos.
- A espera humana é **reserva**: se não achar botão utilizável ou a janela continuar aberta **3 s após concordar**,
  a Fila do Flow, o topo e o painel mostram **“espera humano: aceite de direitos de imagem na conta N”**. Não repete
  o clique nesse diálogo. A espera segura a vez global e a tentativa; quando o diálogo some, continua a mesma
  operação e confere o anexo antes de outra subida. Não desfaz pausa/parada manual solicitada no Estúdio.
- Caixa da grade ainda ausente: leitura inicial e até **3 novas tentativas**, com **400 ms** antes de cada uma.
  Cada tentativa aparece no console da aba (`[AlterLife] caixa da grade: nova tentativa N/3`); após a terceira,
  informa a falha. O ajuste não reinicia esse contador depois de uma leitura sem grade.
- **INT3:** corrigida a redeclaração de `const aceitas` no mesmo escopo que impedia carregar `direto.js`.
  Preservadas a leitura após cada subida, a nova conferência caso o diálogo apareça durante a busca e a reserva humana.

### Coletex: recarregar a .32

**Só quando Claude disser, com o Flow parado e sem envio/resultado pendente. Não recarregar durante a espera humana.**

1. Claude deve primeiro disponibilizar esta versão no caminho já instalado da extensão e no Estúdio.
2. No Edge, abra `edge://extensions` e clique em **Recarregar** no cartão **AlterLife Flow**.
3. Recarregue a aba do Flow (F5) e abra o painel lateral. Confira **1.5.3-alterlife.32**.
4. Confira a conta e o projeto no topo/Fila do Flow antes de iniciar. O vínculo existente deve permanecer.
5. O aviso de direitos é aceito automaticamente conforme a autorização de Coletex. Se persistir ou faltar botão,
   resolva a janela à mão no Flow; a operação retoma sozinha quando ela some. Não peça outro envio.

### Edge, passo a passo (instalar ou atualizar)
**A atualização abaixo também depende do aviso de Claude e do Flow parado.**
1. Feche e abra de novo o estúdio (`scripts\start.ps1`), para ele ter a versão nova.
2. No Edge, abra `edge://extensions`.
3. **Se a AlterLife Flow já está lá:** clique em **Recarregar** (↻) no cartão dela e pule para o passo 6.
4. **Se não está:** ligue **Modo de desenvolvedor** (canto da página) → **Carregar descompactada** → escolha a pasta
   `...\alterlife-studio\extensao\alterlife-flow`. O script `scripts\extensao-flow.ps1 -Navegador edge` mostra esse
   caminho, copia para a área de transferência e abre a página de extensões.
5. Se a ELTON FLOW original estiver instalada, **desative-a**.
6. Abra o projeto do Flow (`flow.google.com/project/…`) e recarregue a aba (F5).
7. Com a aba do Flow à frente, clique no ícone da **AlterLife Flow** (se não aparecer, está no menu de extensões, o
   quebra-cabeça). Abre o painel lateral.
8. **Primeira vez:** clique em **Conectar ao Estúdio**. No estúdio, em **Produção**, aparece o pedido com o mesmo
   código de 4 letras; confira e clique em **Autorizar esta extensão**. **Se já estava vinculada,** o painel mostra
   “Conectado”.

**Origem e distribuição.** A AlterLife Flow é uma versão própria de Coletex, derivada da ELTON FLOW 1.5.3 de
[Elton Machado](https://www.youtube.com/@eltonmachadoIA) e alterada para falar com o estúdio. O original não traz
arquivo de licença. Coletex declarou em 05/10/2026 que a versão própria pode ir na entrega do Dramatika Studio aos
amigos que ele indicar. O crédito ao autor do original continua no painel, no manifesto e nos comentários do código,
e a cópia intacta do original fica em `original/`, conferida por hash.

## O que a adaptada faz (e o que não faz)

- **Recebe do estúdio uma cena por vez**: o texto do prompt aprovado, inteiro (multilinha), e as imagens de referência
  aprovadas daquela cena. Não lê TXT, não divide por linha, não monta nome de arquivo a partir do prompt.
- **Anexa as referências no Flow e confere**: remove o que sobrou da cena anterior, cola cada imagem e confirma que a
  miniatura apareceu. Se a contagem não bater, não envia.
- **Avisa o estúdio antes de clicar em Criar.** Daí em diante nada é reenviado sozinho: se algo cair, a extensão só
  procura o resultado, e o estúdio pede a sua decisão quando não tem certeza.
- **Traz as imagens para o estúdio** (sem passar pela pasta Downloads). Quem decide se uma imagem pertence ao envio é
  o estúdio: mídia nova, com o mesmo texto, criada depois do envio e do mesmo pedido do Flow. Senão vira "escolha o item".
- **Usa a sessão do Flow que já está aberta no navegador.** Não pede, não copia e não guarda cookie ou senha do Google.
- **Só envia depois que você clica em Iniciar no estúdio.** Cada envio gasta créditos da sua conta.

## Instalar no Windows (Chrome ou Edge)

1. Atualize a cópia do estúdio (`baixar-ou-atualizar.bat` ou `git pull`) e rode
   `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\extensao-flow.ps1`. O script confere a pasta e a cópia
   do original, mostra o caminho da extensão (e o copia para a área de transferência) e abre a página de extensões.
   Nada é instalado sozinho e nada é enviado ao Flow.
2. Na página de extensões (`chrome://extensions` ou `edge://extensions`), ligue o **Modo do desenvolvedor**.
3. Clique em **Carregar sem compactação** (Edge: **Carregar descompactada**) e escolha a pasta
   `...\alterlife-studio\extensao\alterlife-flow` (a que o script mostrou).
4. Se a ELTON FLOW original estiver instalada, **desative-a** enquanto usa a fila: as duas agem na mesma página do Flow.
5. Abra o estúdio e vá em **Flow** no menu superior (`#/flow`), fora de qualquer projeto.
6. Clique no ícone da AlterLife Flow para abrir o painel lateral e clique em **Conectar ao Estúdio** (o endereço
   padrão é `http://127.0.0.1:8742`; para mudar, abra **Configurações manuais**). O painel mostra um **código de
   conferência** de 4 letras e o **ID desta extensão**.
7. O pedido aparece sozinho na página **Flow** e na faixa superior de qualquer página, com o mesmo código.
   Confira o código (e o ID da extensão no quadro, também disponível em `chrome://extensions`).
   Clique em **Autorizar** na faixa ou **Autorizar esta extensão** no quadro. Se não foi você que pediu,
   clique em **Recusar** na página Flow. Nada se vincula sem esse clique.
   Outra forma: **Vincular por código** na página Flow mostra um código de uso único; digite-o no painel em
   **Configurações manuais → Vincular com código**.
8. Abra **um** projeto do Flow (`flow.google.com/project/...`; o endereço antigo `labs.google/fx/tools/flow/project/...` também é aceito) na sua conta. Se a aba já estava aberta antes
   de instalar, recarregue-a (F5).
9. No painel, ligue **Ativar escuta da fila do estúdio**. O estúdio passa a mostrar "Extensão disponível" e "Flow aberto".

O vínculo vale só para esta instalação: o estúdio guarda o hash de um token e só aceita pedidos vindos da origem
`chrome-extension://<id>` que se vinculou. O token é entregue uma única vez, à extensão que fez o pedido autorizado.
Para desfazer, use **Desvincular** no estúdio (ou no painel). Se o vínculo for desfeito, o painel não se vincula de
novo sozinho: clique em **Conectar ao Estúdio** e autorize de novo.

## Atualizar
**Não executar enquanto Claude não liberar a atualização e o Flow não estiver parado.**

1. Atualize a cópia do estúdio como de costume (`baixar-ou-atualizar.bat`).
2. Em `chrome://extensions` (ou `edge://extensions`), clique em **Recarregar** (↻) na AlterLife Flow.
3. Recarregue a aba do Flow (F5). O vínculo continua; se o estúdio disser que a extensão não está vinculada, clique
   em **Conectar ao Estúdio** no painel e autorize de novo no estúdio.

Se o caminho da pasta mudar (outra cópia do estúdio), remova a extensão e carregue de novo; o id muda, então é preciso
vincular de novo.

## Usar

> **A partir da versão 1.5.3-alterlife.4, a fila de cenas abaixo está desligada no painel da extensão** (caminho antigo). Use a
> fila de pacotes de imagens (seção seguinte).

1. **Produção → Imagens automáticas no Flow**: marque as cenas e clique em **Conferir referências**. Cada cena mostra o
   prompt (revisão), as miniaturas com nome, variante e papel, e o que impede o envio (referência sem arquivo,
   arquivo mudado, personagem sem imagem aprovada, mais de 3 referências). O frame do vídeo original não vai para o
   Flow: ele é só guia de enquadramento.
2. **Criar fila (não envia)**: cria a fila, com até N tentativas por cena.
3. **Iniciar**: escolha **Quem envia** (a extensão ou o Chrome por CDP) e o **Projeto do Flow** (a lista mostra os
   projetos que a extensão, ou o Chrome, tem abertos agora; nenhum é escolhido sozinho). O estúdio pede a confirmação
   de que pode gastar créditos. Só quem foi escolhido envia, uma cena por vez, e só com aquele projeto aberto: um
   envio em outro projeto é recusado antes de clicar em Criar.
4. **Pausar / Parar** a qualquer momento. O que já foi enviado não é reenviado sozinho.
5. As imagens aparecem em **Resultados gerados** como "a revisar", com o nome `AL-<código>-B<nn>_tentativa<n>.png`.
   **Nada é aprovado sozinho.**
6. Se um envio ficar sem resultado confirmado ("incerto"), use **Procurar de novo (não gasta)** ou, se quiser gastar,
   **Nova tentativa**. As tentativas anteriores ficam guardadas.
7. Se o Flow interromper (verificação, atividade incomum, falha), a fila pausa e o item mostra o que aconteceu. O que
   pode ter sido enviado nunca é reenviado sozinho: depois de resolver no Flow, use **Procurar de novo (não gasta)**
   ou peça **Nova tentativa** e clique em **Continuar**.
8. Um envio em andamento fica com quem o enviou. Se a extensão (ou o Chrome) que enviou sumiu, **Procurar de novo**
   libera a busca para outro consumidor da mesma fila, sem reenviar.

## Bloco antigo com outro endereço não volta como resultado — versão 1.5.3-alterlife.26 (06/10/2026)

**Situação:** implementado e testado só em simulação (F2-09, incidente da refação da C10). **Não observado no Flow
real.**

- **O caso:** o mesmo bloco da grade aparece como `/video/<id>` na linha de base e `/image/<id>` depois (o pôster do
  vídeo). A comparação pelo texto do endereço tomava o bloco antigo por novo; com o mesmo texto do pedido, o histórico
  conferia, e o arquivo da tentativa anterior foi importado de novo.
- **Agora:**
  - “novo” é pelo recurso: `/video/<id>` e `/image/<id>` do mesmo id (UUID inteiro, no host `flow-content.google`) são
    o mesmo bloco, também em linhas de base gravadas antes;
  - outro host, id incompleto e outros formatos não são juntados;
  - o endereço real continua o usado para abrir e baixar; abrir o bloco também o acha se o endereço mudou;
  - o mesmo recurso duas vezes na grade conta uma.
- **No estúdio (independe da versão da extensão):**
  - bloco da linha de base, ou já importado por tentativa anterior no mesmo projeto do Flow (mesmo recurso, editor ou
    arquivo), não vira resultado; arquivo com o mesmo SHA-256 de outro resultado da fila não entra como novo;
  - **Procurar o resultado deste envio** (item concluído com importação equivocada): só procura o envio já aceito,
    sem nova tentativa nem envio; o candidato antigo fica no histórico e fora da procura.

## Incerteza depois do Enter preservada na procura — versão 1.5.3-alterlife.25 (04/10/2026)

**Situação:** implementado e testado só em simulação (revisão Codex de `2954e8c`). **Não observado no Flow real.**

- **O caso:** depois do Enter, os anexos mudaram e o clique não foi feito (`.24`).
  - O painel registra no estúdio “Enter tentado, efeito incerto”. A tentativa continua enviando, com possível gasto.
  - A procura segue **sem** checar a caixa e **sem** reenviar. Se nada aparecer, fica incerta.
  - O estúdio recusa “não aceito / nada enviado” para essa tentativa.
- **Retomada:** a tarefa volta com a marca (`uncertain_after_enter`) e a procura também pula a checagem da caixa.
- **Checagem “o pedido continua na caixa”:**
  - agora confere ids, posições e funções, além do texto e da quantidade;
  - sem essa conferência, ou com anexos diferentes, não conclui “nada enviado”;
  - caixa realmente intacta e grade igual seguem como antes: “não aceito”.

## Clique de fallback conferido — versão 1.5.3-alterlife.24 (04/10/2026)

**Situação:** implementado e testado só em simulação (revisão Codex de `4157cce`, R1-F). **Não observado no Flow
real.**

- **Antes do clique, nova conferência.** Quando o Enter não dá sinal de aceite, a extensão relê os anexos (ids,
  posições e funções) **antes** do clique em “Iniciar geração”.
- **Anexos mudaram depois do Enter:** imagem trocada, ordem invertida ou Início/Fim trocados.
  - A extensão **não clica**.
  - Como o Enter já tinha sido tentado, o resultado é **incerto**, não “nada enviado”: a fila procura o resultado sem
    reenviar.
- **Caixa intacta:** o clique de fallback continua como antes.
- **Aceite logo depois do Enter:** nenhum clique.

## Conferência final dos anexos — versão 1.5.3-alterlife.23 (04/10/2026)

**Situação:** implementado e testado só em simulação (revisão Codex de `5b4060c`, R1). **Não observado no Flow real.**

- **Leitura atual da caixa:** antes de enviar, a extensão **lê de novo** a caixa (id da mídia em cada anexo, posição e
  função Início/Fim/elemento) em três momentos:
  - logo depois de colar o texto;
  - na leitura final, depois de esperar outras gerações da grade;
  - **imediatamente antes do Enter**.
- **O que ela compara:** a leitura com o pacote e com os ids aceitos de cada imagem.
- **Divergência recusa antes do Enter:** imagem trocada, ordem invertida, Início/Fim trocados, anexo a mais ou a menos e
  id ilegível. **Nada é enviado**, a caixa é limpa e as mídias já registradas continuam registradas (a retomada não sobe
  de novo).
- **No estúdio:** o “vou enviar” leva essa leitura final, e o estúdio a confere outra vez. Ele também confere outra vez
  o pacote e os quadros fixados (R2).

## Reuso das imagens já no Flow e vídeo em Elementos — versão 1.5.3-alterlife.22 (04/10/2026)

**Situação:** implementado e testado só em simulação (DOM simulado e painel com dependências simuladas). **Não
observado no Flow real.** Nada foi gerado nem enviado para validar esta versão.

- **Sem cópias repetidas.**
  - Antes, a fila procurava a imagem pelo nome do arquivo do estúdio. A imagem gerada no Flow tem outro título, então
    a fila não a achava e subia uma cópia.
  - Agora o estúdio manda, para cada imagem, as **mídias já conhecidas** naquele projeto do Flow: a original gerada e
    as cópias.
  - A extensão busca no “+” pelo título, inclui a candidata, **lê o id do anexo** e só aceita id dessa imagem.
  - Candidata errada: a caixa é esvaziada (“Apagar comando”) e refeita, conferindo cada id de novo. Limite de 5
    candidatas e 5 reconstruções.
  - O seletor do Flow não mostra o id (inspeções de 04/10); por isso a conferência é no anexo.
- **Não localizada nesta busca.**
  - Quando a imagem é conhecida e não é achada, **nada sobe e nada é enviado**. O item pausa com o motivo: limite,
    sem título, sem candidata, nenhuma confere, falha de leitura ou escolha manual.
  - Na Fila do Flow há quatro saídas:
    - **Procurar de novo**, com termo digitado;
    - **Escolher no Flow**: você inclui à mão na caixa (até 5 min) e o id é conferido;
    - **Subir uma cópia nova**: vale uma vez, para aquela imagem;
    - **Pular**.
- **Primeira vez:** imagem sem mídia conhecida no projeto do Flow sobe como antes. O id lido no anexo é registrado no
  estúdio, e a próxima vez já reusa.
- **Antes de qualquer envio:** o estúdio confere a lista completa de anexos (id, função Início/Fim/elemento, posição e
  ordem). Qualquer diferença impede o envio.
- **Resultados:** o título do bloco na grade vai junto. A imagem gerada passa a ser mídia conhecida daquele conteúdo.
- **Vídeo:** o modo (Elementos, o padrão, ou Frames) vem do pacote. Em Elementos, o primeiro anexo é o quadro inicial
  aprovado.
- **Ainda não conferidos (inspeção só de leitura pendente):** retirar um único anexo (hoje a caixa inteira é refeita)
  e reler no editor o título de uma mídia renomeada (hoje, use o termo digitado).

## Fila de pacotes de imagens (modo direto do Flow) — versão 1.5.3-alterlife.7 (vale na .8)

Testada só com o Flow simulado; o primeiro envio real será um teste de 1 item. Usa a **caixa da grade com o Agente
desligado** (não a conversa do Agente). A versão anterior (modo Agente, `agent.js`) saiu.

**Antes, no Flow (à mão):**
- deixe o **Agente desligado** na caixa;
- o **Gatilho de configurações** a extensão ajusta sozinha desde a 1.5.3-alterlife.9 (ver abaixo): quando a leitura
  não confere com a fila, ela escolhe no menu o que a fila pede e lê de novo. Mudar o menu não gasta; nunca salva;
- deixe a caixa vazia (sem texto nem anexos) e sem geração em andamento na grade.

**No estúdio, página “Fila do Flow” do projeto** (ou “Gerar no Flow” no cartão do pacote, na Biblioteca, ou no item do elenco, na tela da cena; o selo do topo abre a página global **Flow**, com links para as filas):
1. Escolha o pacote e os itens.
2. Informe o esperado (modelo, formato, quantidade) e os envios por item.
3. **Criar fila** (não envia).
4. Com a escuta da fila ligada no painel da extensão e o projeto do Flow aberto, espere aparecer a **leitura da
   caixa**: modelo, formato, quantidade, Agente e **custo indicado pelo Flow**. Se algo não conferir, ajuste no Flow e
   espere a nova leitura (a cada ~20 s).
5. Escolha o projeto do Flow, marque “pode gastar créditos” e clique em **Iniciar**.

**O que a extensão faz em cada item:**
- confere a caixa de novo. Agente ligado, configuração ou custo diferentes → a fila pausa sem enviar;
- anexa as imagens de apoio conferindo cada passo: procura o nome exato no projeto; senão, sobe o arquivo tentando
  soltar na caixa, depois colar no campo, depois “Enviar mídia” (com a escolha de arquivo capturada, sem abrir a
  janela do Windows). Seleciona, “Incluir no comando” se preciso, +1 anexo e imagem carregada. O método que funcionou
  aparece no item; se nenhum funcionar, para antes do envio e o item oferece **Tentar de novo (nada foi gasto)**;
- cola o texto do item (conferido também no estado do editor) e guarda a linha de base da grade;
- avisa o estúdio e só então envia com **entrada de verdade**: aperta **Enter** no campo do comando pela API
  `chrome.debugger` (o Flow ignora eventos criados pela página). **Enviar já gera e gasta**. Sem sinal de aceite e com
  nada mudado, **um** clique de verdade em “Iniciar geração”. **Durante o envio o Edge mostra no alto a faixa
  “AlterLife Flow começou a depurar este navegador”, por alguns segundos: não clique em Cancelar.** A extensão
  precisa da permissão “debugger” (o Edge pode pedir ao recarregar);
- se ainda assim nada mudar (texto e anexo na caixa, grade igual), a tentativa fica **“não aceito pelo Flow (nada
  enviado)”** e a extensão **apaga sozinha** o que colocou na caixa (“Apagar comando”). Clique em **Iniciar** (ou
  **Tentar de novo**). Antes de enviar de novo, a fila confere a grade: se você tiver enviado à mão, ela acha e importa
  o resultado, sem reenviar. Se você enviou à mão, também pode marcar no item **“Foi enviado à mão (procurar o
  resultado)”**;
- mantenha a aba do Flow na **grade** do projeto (não na página de uma imagem) enquanto a fila procura os resultados;
- o menu do “Gatilho de configurações” abre só para ler (uma vez por carregamento da página, e de novo se o gatilho ou
  os anexos mudarem); a leitura é reaproveitada;
- espera os blocos novos e abre cada um no editor da mídia. O histórico precisa trazer o texto completo e os anexos na
  ordem;
- baixa o arquivo exibido (endereço assinado) e volta para a grade.

Os resultados chegam como tentativas do item, **a revisar na tela da cena**, com editor, arquivo, SHA-256 e tempos.
Recusa, falha ou alerta do Flow pausam a fila: nada é reenviado, e a extensão nunca clica em “Tentar novamente”.
Pausar e Parar valem a qualquer momento.

## A extensão ajusta a caixa sozinha — versão 1.5.3-alterlife.9

Pedido do usuário (03/10/2026): trocar modelo e tipo de geração sem intervenção dele.
- **Quando:** na leitura da caixa antes de iniciar (a cada 20 s, com a fila pronta) e antes de cada envio, só se a
  leitura não confere com a fila.
- **O quê:** pelo menu do gatilho, na ordem: Imagem/Vídeo, Frames/Elementos, formato, modelo (pela lista do seletor),
  resolução, duração e quantidade. Depois, uma leitura nova vai ao estúdio, que confere tudo e o custo como antes.
- **Travas mantidas:** o ajuste usa o mesmo ponto de clique com a lista proibida; nunca toca em “Iniciar geração”
  (envio só pela entrada confiável, depois do aceite do estúdio); com o Agente ligado, não ajusta.
- **Leitura corrigida:** no Flow real o texto dos botões traz o nome do ícone (“crop_free Frames”); a leitura agora
  ignora os ícones. Era por isso que “Frames” não era lido.
- **Testado:** no DOM simulado (jsdom), com ícones por ligadura e lista de modelos. No Flow real: a conferir.
- **Atenção:** uma fila pronta e esquecida faz a extensão voltar a caixa ao que ela pede. Pare a fila que não for usar.

## Quadro inicial e vídeo das cenas em Frames — versão 1.5.3-alterlife.8

**Testado só com o Flow simulado no Edge** (`pesquisaila-pacotes-edge	-testar-quadro-e-video-no-edge.cjs`).
Nenhum vídeo foi gerado no Flow real.

**O caminho, com o mesmo envio da fila de imagens:**
1. **Quadro inicial da cena** (imagem, grátis): na tela da cena, “Montar o pacote do quadro inicial” e “Gerar quadro
   inicial no Flow”. A fila é a de imagens (origem “Quadros das cenas”).
   - **O texto:** sai do roteiro de produção aprovado — o instante de “Começa:” (ou o campo Quadro inicial), quem
     aparece, o cenário e o enquadramento.
   - **O apoio:** as imagens do elenco.
   - **A revisão:** o resultado volta à tela da cena e é aprovado ali.
   - O quadro final é opcional (“Termina:”).
2. **Vídeo da cena** (pago): “Gerar vídeo no Flow (Frames)” na tela da cena, quando o quadro inicial está aprovado.
   - **Na fila** (origem “Vídeo das cenas”), você escolhe:
     - **Frames** (padrão) ou Elementos;
     - o modelo: **Omni 1.1 Flash** (4/6/8/10 s) ou **Veo 3.1 Lite/Fast/Quality** (8 s);
     - a duração e o formato.
   - **Fixos:** **720p** e **x1**.
   - **O custo da tabela** aparece antes de criar a fila:

     | Modelo | Duração | Créditos |
     | --- | --- | --- |
     | Omni 1.1 Flash | 4 / 6 / 8 / 10 s | 7 / 10 / 12 / 15 |
     | Veo 3.1 Lite | 8 s | 10 |
     | Veo 3.1 Fast | 8 s | 20 |
     | Veo 3.1 Quality | 8 s | 100 |

**Antes, no Flow (à mão):** no Gatilho, escolha **Vídeo → Frames**, o modelo, **720p**, a duração e x1. O botão da
caixa mostra, por exemplo, “Vídeo · 720p · 10s ▯ x1”; o menu mostra “A geração vai usar N créditos”. A extensão só
lê.

**O que a extensão faz no vídeo:**
- confere modo, Frames/Elementos, modelo, 720p, duração e o **rótulo do custo** contra a tabela. Diferente → não
  inicia ou pausa **sem enviar** e limpa o que colocou na caixa;
- **imediatamente antes de enviar um vídeo**, abre o menu do gatilho de novo para ler o custo e o modelo. Não
  reaproveita a leitura anterior, porque o gatilho não mostra o modelo e trocar Omni 8 s por Veo Lite 8 s não muda o
  gatilho. O estúdio confere essa leitura inteira e recusa o envio se algo mudou;
- **Frames:** anexa o quadro inicial **aprovado** no espaço **Início** e, se houver quadro final aprovado, no **Fim**,
  nessa ordem:
  - primeiro procura a mídia no projeto pelo seletor do espaço;
  - senão, solta o arquivo no espaço e **espera a subida terminar** antes do próximo;
- envia uma vez (Enter confiável), confere o resultado pelo histórico e baixa o MP4 exibido (até 15 min de espera);
- no estúdio, o MP4 é conferido com ffprobe: **contrato** (720×1280 em 9:16, duração dentro de ±0,3 s, áudio
  registrado). O vídeo vira resultado da cena, “a revisar”. Na montagem, **fica o áudio original da cena** (o áudio do
  vídeo fica registrado; dá para escolher outro na cena).

**A conferir no Flow real (o simulado foi montado pelo que você descreveu):**
- os seletores dos espaços Início/Fim (texto “Início”/“Fim”);
- o seletor de mídia aberto pelo espaço;
- soltar arquivo no espaço;
- o `<video>` do editor e o endereço `/video/` do arquivo exibido;
- se o histórico do vídeo traz o texto completo e os quadros.

**A fila de cenas (Produção → Imagens automáticas no Flow) está desligada no painel da extensão nesta versão.** Ela
usava o caminho antigo (`content.js`, editor Slate e API antiga), que não confere com a tela atual do Flow. O
`content.js` continua carregado, mas a fila de pacotes não passa por ele.

## Inspeção da tela do Flow (só leitura)

No painel da extensão, cartão **Inspeção da tela**, o botão **“Inspecionar a tela do Flow (não envia)”**:
- **Lê a página do projeto aberto:**
  - campos (do campo de digitação, só o tamanho do texto);
  - botões, marcando os que parecem enviar, criar ou gerar;
  - menus e opções visíveis;
  - imagens e vídeos;
  - o menu à esquerda;
  - o **texto já visível da conversa** (suas mensagens e as respostas do assistente), para comparar com o texto do
    pacote.
- **Rede:** anota por 10 s só o **método e o caminho** das chamadas da própria página, sem query string, cabeçalhos ou
  corpo.
- **Captura:** tira a captura da aba.
- **Salva no estúdio**, como `inspecao-<data>-<hora>-<id>.json` e `.png`, na pasta de inspeções: `ALTERLIFE_INSPECTION_DIR`;
  senão `pesquisa\inspecao-flow\` ao lado do repositório, se essa pasta já existir; senão `inspecao-flow\` dentro da
  pasta de dados (instalação nova). A Produção mostra as inspeções recebidas.

**Travas:**
- não clica, não foca, não digita, não cola e não anexa;
- não toca no campo do prompt;
- botões de enviar, criar ou gerar são só marcados;
- nada de cookies ou tokens;
- não roda com a fila trabalhando.

**Para a captura funcionar,** abra o painel clicando no ícone da extensão **com a aba do Flow à frente**: o Edge só
deixa capturar a aba nesse caso. Sem isso, a inspeção é salva sem captura e o painel avisa; um print com Win+Shift+S
resolve.

## Modo CDP (fora por enquanto)

O Google recusa o login no perfil separado do Chrome que este modo pede, com ou sem a depuração ligada (relato do
usuário, 03/10/2026). O caminho é a extensão no Edge. O texto abaixo fica como referência.

Instale com `scripts\start.ps1 -ComCDP` (acrescenta o Playwright; a extensão não precisa dele). Abra o Chrome com
`--remote-debugging-port=9222`, abra o projeto do Flow e clique em **Iniciar worker** no estúdio. O worker não liga
sozinho quando o estúdio abre e só envia filas iniciadas com **Quem envia: Chrome por CDP**, no projeto escolhido.

## Limites conhecidos (ainda não conferidos no Flow real)

- **O Flow mudou** (visto no Windows em 02/10/2026): agora fica em `flow.google.com/project/…` e a tela virou um
  formato de conversa. A extensão já reconhece os dois endereços, mas a caixa do prompt, os anexos, o botão de
  enviar e a API que lista as mídias (`/fx/api/trpc/...`, da 1.5.3) **não foram conferidos na tela nova**. Até a
  inspeção sem gerar, espere que a extensão pare com "não achei a caixa do prompt" ou "não consegui ler as mídias"
  em vez de enviar: ela não envia sem confirmar os anexos.

- Os seletores dos anexos (miniaturas e botão de remover) e o limite de referências do Flow **não foram conferidos no
  Flow real**: foram testados num Flow simulado. Até conferir, o estúdio limita a 3 referências por cena e bloqueia
  (não corta) acima disso. Ajustes ficam em `alterlife-flow/selectors.js`.
- A associação depende de o Flow guardar o texto enviado igual (com espaços normalizados) e o id do pedido
  (`workflowId`) de cada mídia, como a 1.5.3 lê hoje. Se o Flow reescrever o prompt, o envio fica "incerto" e nada
  é reenviado.
- Vídeo em Frames (versão .8): testado só no Flow simulado. Ver os pontos a conferir na seção do vídeo.
