# F2-36 — retomada 2: seletores real-1 e primeiro preenchimento

Ramo `codex/extensao-tiktok`, worktree `worktrees/extensao-tiktok`. Extensão MV3 0.1.2. Sem merge/push, subagentes, TikTok real, perfil de Coletex, banco real, portas 8742/8799 ou alteração da Flow/agenda/backend.

## Evidência recebida e alcance real

Inspeção humana `inspecao-real/inspecao-2-com-video.json`: Chrome, pós-upload do ep. 4, 150 controles, IA presente e agendamento não detectado pela versão anterior. Não repetida no site.

O retrato confirma `caption_container`, `aigc_container`, `schedule_container`, `upload_status_container` e `post_video_button`, radio **Agora/Programar**, final **Publicar**, Salvar rascunho/Descartar e IA recolhida atrás de **Exibir mais**. Não expôs input MP4, editor interno nem campos após selecionar Programar.

`selectors.js` versão **real-1** centraliza contêineres e seletores. `verifiedReal` indica estrutura conferida no retrato, **não preenchimento validado no site**. Programar/Schedule é reconhecido mesmo sem inputs de data/hora; PT-BR/EN cobertos no simulado. Não copia caminhos longos nth-of-type como seletores de execução.

## Implementação

- Descrição: folha editável dentro de `caption_container`, inclusive contenteditable vazio/plaintext-only, ou textarea. Ambiguidade interrompe antes de escrever. Edição contenteditable por comandos Chromium `insertText`/`insertLineBreak` com seleção/foco DOM, sem mouse/teclado do sistema. Não usa textContent/evento sintético para preencher. Texto multiline exato; hashtags como texto puro, nenhum clique em Hashtags/Mencionar/sugestões. Não acessa estado privado do editor.
- IA: checkbox/switch dentro de `aigc_container`, incluindo input nativo oculto dentro do contêiner visível. Coletex abre **Exibir mais/See more** à mão. Se configurações continuam recolhidas, recusa. Só checkbox IA e radio Programar/Schedule têm caminho de click. Ação final reconhecida ou submit, mesmo disfarçados de radio/switch, são recusados.
- Data/hora: espera até 15 s depois do radio montar os inputs; limita busca ao `schedule_container`. Preenche inputs nativos date/time ou textuais identificados por label/placeholder Data/Date, Hora/Time. Data ISO ou DD/MM/AAAA/MM/DD/YYYY conforme tipo/hint/idioma, hora 24h HH:mm. Não adivinha ordem, não abre calendário desconhecido; ausência, readonly, formato desconhecido ou ambiguidade interrompem e pedem inspeção pós-Programar. **O DOM real desses inputs ainda é informação não disponível no retrato 2.**
- Final Publicar/Publish ou Programar/Schedule-confirmar: somente outline após conferência. Nenhum click, Enter ou submit final. Registro da vaga continua exclusivamente por declaração humana após confirmação do TikTok.
- MP4: **manual é padrão no painel**; não substitui o vídeo já escolhido. Se FileList disponível, confere nome original da ficha, bytes e SHA-256. DataTransfer opcional, com input disponível; confere nome/tamanho imediatamente e hash ao conferir. Ausência/recusa indica escolha manual, não sucesso fictício.
- Sem input pós-upload, exige nome exato em span do contêiner real, status Enviado/Uploaded e declaração humana de arquivo exato/nome/tamanho/upload concluído. **Não verifica bytes/hash remotos** a partir dos MB arredondados. Metadados esperados são obtidos do MP4 da ficha; resultado distingue `filelist` de `manual-human`. Nome com prefixo ou outro arquivo é recusado.
- Inspeção mantém sanitização/numeração anterior; agora captura qualquer atributo contenteditable, reconhece Programar/Schedule, não exporta texto do editor. Só número persiste na extensão.

## Verificação executada

- `npm test -- tests/extensao-tiktok.test.ts`: **32 passaram**. Casos de preenchimento PT-BR/EN, detecção sem data/hora, conferência/adulteração, recusa sem arquivo/sem edição nativa, ambiguidades, upload nome/tamanho, manual sem input/sem declaração/nome divergente e nunca clicar na ação final. Adaptação jsdom das fronteiras File/DataTransfer/execCommand; isso não é prova de aceitação do editor real. Removido teste de switches ARIA que apenas ecoava o estado mockado.
- `npm run typecheck`: passou.
- `node --check`: assistant, selectors, panel, simulado e runner passaram.
- Smoke com **extensão real** e app/backend/banco/MP4/perfil/downloads temporários, só página local: **Chrome 154.0.8037.98 porta 50264**, **Edge 154.0.4258.62 porta 50265**.
- Editor controlado do simulado recusa eventos sintéticos e aceita apenas InputEvent.isTrusted. Texto multilinha exato aceito por **8 inputs nativos** (dois preenchimentos), **0 sugestões, 0 cliques finais pela extensão, 0 pelo teste**.
- PT-BR com DataTransfer, nome `final.mp4`, **2261 bytes** e SHA-256 conferidos; IA recolhida aberta pela pessoa simulada; radio Programar monta data/hora assincronamente, Agora desmarcado. Adulteração de hora recusada.
- EN manual com input removido: DataTransfer recusado sem mutação, declaração ausente recusada sem mutação, nome/status/declaração aceitos; tamanho/hash remoto não alegados. Conferir novamente conserva o comportamento.
- Downloads reais JSON 2/3/4, numeração persiste após reload. Conteúdo sanitizado e inspeção sem mudanças de DOM/eventos. Playwright intercepta saveAs; filename solicitado é conferido, não o nome final salvo pelo diálogo do navegador de Coletex.
- `pageErrors: []`, `blockedNetworkRequests: []`. Screenshots do painel Chrome e superfície Edge observados; sem overflow horizontal do painel desktop 440 px. Não foi inspeção visual no TikTok real.
- Backend/agenda não modificados; suites completas/frontend/backend e smoke com agenda não repetidos nesta retomada.

Evidências: `retomada-2/{chrome,edge}/{smoke-sem-agenda.json,inspecao-sem-agenda.json,painel-sem-agenda.png,preenchido-sem-agenda.png}`. Histórico anterior preservado. LEIA-ME e OPERACAO atualizados para ambos os navegadores.

## Primeiro uso real por Coletex

1. Após disponibilização/revisão de Claude, recarregue **0.1.2** no cartão da extensão em chrome://extensions ou edge://extensions.
2. No TikTok Studio, escolha manualmente o MP4 exato da ficha, confira nome/tamanho e espere Enviado. Abra **Exibir mais/See more** para IA. Escolha apenas o **radio Programar/Schedule** para ver data/hora, **nunca o botão final**. Faça inspeção numerada e entregue o JSON se o painel não reconhecer algum campo.
3. Painel: Atualizar abas → escolher envio e Estúdio local → Ler fichas e agenda → ficha/vaga pronta → conferir data/hora Brasília/fuso no site.
4. Modo Já escolhido por mim → confirmar arquivo exato → Conferir MP4 e preencher. Confira legenda/cinco hashtags, IA, data/hora, arquivo/vídeo/capa/conta/privacidade. Em qualquer erro, pare e inspecione com campos expostos; não clique na ação final.
5. Só após sua revisão, Coletex decide clicar no final Publicar/Programar-confirmar. Após confirmação de agendamento pelo TikTok, declara no painel e registra pela pessoa se a agenda estiver instalada. Nunca marcar como agendado por mera preparação.
