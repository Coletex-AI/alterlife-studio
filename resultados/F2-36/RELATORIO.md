# F2-36 — Assistente de postagem TikTok Studio

> Histórico da entrega inicial 0.1.0. Versão vigente 0.1.2: [RETOMADA-2.md](RETOMADA-2.md);
> seletores real-1, edição nativa, Programar/Schedule e upload manual/DataTransfer. Evidências em `retomada-2/`.
> Inspeção/sanitização anterior preservada em [RETOMADA-1.md](RETOMADA-1.md).

## Isolamento e entrega

- Base `6a9874c86f829667369c4630245409229d2d0e2c`; ramo `codex/extensao-tiktok`; worktree `worktrees/extensao-tiktok`, checkout próprio sem junções. Sessão nova validada pelo canal: `01a1227f-27e9-7776-b287-6b8ab8171570`, `messageCount=0` antes do prompt; sessão anterior diferente. Coordenação Claude; nenhum subagente.
- Extensão nova `extensao/dramatika-tiktok/`, Manifest V3, versão `0.1.0`, painel lateral, ponte por aba local, seletores em `selectors.js` (`hypothesis-1`, `verifiedReal=false`). Nenhum arquivo de `extensao/alterlife-flow/` alterado.
- Sem TikTok real, Edge/perfil de Coletex, mouse/teclado do sistema, login, publicação real, banco real, portas 8742/8799, start.ps1, merge ou push. Binários de teste já instalados usados, sem alterar configuração/conta do produto.
- Agenda de Claude lida em `worktrees/agenda-publicacao/backend/src/alterlife/publicacao/{api,agenda}.py` e `domain/publicacao.py`; nenhum arquivo dessa frente alterado. No segundo smoke, o aplicativo da agenda foi carregado por PYTHONPATH e esta rota de download registrada **em memória**, sem merge/cherry-pick/migração de banco real.

## Inspeção somente leitura

`Inspecionar e baixar JSON` usa a aba escolhida e `chrome.downloads`: `dramatika.tiktok.inspection/1`.
Grava caminhos estruturais `tag:nth-of-type`, campos/botões, tipo/role permitido, visibilidade, desabilitado/obrigatório e categorias de rótulos fixos reconhecidos: upload, caption, ai, schedule, date, time, publish. Também encontra rótulos fixos fora dos controles, incluindo IA/agendamento. Conteúdo de textarea/contenteditable/textbox não entra nessa busca. IDs/classes, rótulos desconhecidos e outros textos livres são omitidos/redacted.

Não grava valores dos controles, legenda da conta, nomes de arquivo, conta/e-mail, URL/título, cookies, HTML bruto ou screenshot; não dispara evento, não clica nem muda DOM. Caminhos posicionais permitem relacionar estrutura mesmo sem atributo pessoal. Limite: iframe/shadow DOM fechados não cobertos. JSON é o retrato disponível para a próxima rodada; seletores reais ainda não conferidos. Capturas neste relatório são **somente do simulado**, não são recurso da inspeção.

## Assistente e fronteira humana

- Lê `/api/publicacao` e, se disponível, `/api/publicacao/agenda`. Só 404 significa agenda ausente; outros erros são exibidos. A fila/ficha possui `slot` no contrato atual de Claude; vaga planejada lê também `/vaga/tiktok-studio`, confere revisão/hash e trava data/hora.
- Ficha precisa estar `pronto_para_postar`, ter MP4 disponível e SHA-256 congelado. Vaga já agendada é recusada; mudanças de ficha/vaga entre leitura/preenchimento/registro interrompem a operação. Não modifica rascunho nem ignora MP4 ausente.
- Anexa bytes do MP4, escreve legenda + cinco hashtags, liga rótulo IA, escolhe **radio de modo** Agendar e data/hora. Confere SHA-256 do anexo, descrição, IA, modo, data e hora; destaca botão final com contorno.
- Não clica em Postar/Agendar, não usa Enter/submit ou debugger. Únicos cliques de preenchimento possíveis: switch/checkbox ARIA de IA e radio ARIA de modo, com rótulo correspondente e sem submit (inclusive submit implícito de button). Inputs nativos usam setter/eventos. Seletores ausentes/ambíguos são erro, sem fallback de publicação.
- Coletex verifica conta, fuso Brasília no TikTok, capa, privacidade, direitos e processamento; clica no site. O painel pede declaração explícita do agendamento confirmado e só depois registra `/vaga/agendado` com revisão esperada pela identidade humana do backend. Não infere sucesso pelo DOM; não marca ficha `postado`.
- Ficha sem vaga usa data/hora digitadas; com API instalada, após declaração humana cria vaga planejada por PUT e registra agendado por POST. `Não agendei` não grava nada. Planejar antes no Estúdio é preferível: dia ocupado/revisão podem impedir registro local mesmo depois do agendamento no site; erro fica visível. Sem API, preenchimento funciona e registrar agendado permanece desabilitado — não inventa uma tabela/estado ausente.
- Ponte usa aba local escolhida (`http://127.0.0.1`/`localhost`) com rotas delimitadas e fetch na origem do Estúdio, `credentials: omit`. Não reutiliza vínculo/token Flow e não altera CORS/guarda de origem do backend. A extensão não persiste dados/conta; MP4 transita em memória como base64 por serialização Chrome e é conferido antes/depois de anexar.

## Rota nova isolada para integração

`GET /api/projects/{project_id}/publicacao/arquivo?expected_revision=N`, implementada em `backend/src/alterlife/publicacao/download.py`; `publicacao/api.py` apenas a registra.

Retorna `video/mp4`, `Cache-Control: no-store`, somente ficha pronta, revisão atual, arquivo MP4 disponível/intacto. Reutiliza conferência `_intact` da Publicação. Nenhum caminho enviado pelo cliente, escrita de banco, cópia de arquivo, nova migração ou nova permissão de origem. Revisão divergente: 409; estado/hash/arquivo inválido: 422; ficha inexistente: 404; revisão ausente/inválida: 422. Verificação SHA-256 na extensão também cobre troca durante a leitura.

## Evidências exercitadas

- Unitários finais: **17 aprovados** em `frontend/tests/extensao-tiktok.test.ts`; testes executam os scripts da distribuição e HTML da simulação em jsdom. Cobrem preenchimento/conferência, Post/Postar/Schedule/Agendar sem clique, arquivo ausente/hash diferente/rascunho, campo ambíguo, adulteração de texto/IA/data/hora/arquivo, controles ARIA, submit explícito/implícito disfarçado e inspeção sem dados/eventos. jsdom não implementa DataTransfer/File.arrayBuffer: só essas fronteiras de arquivo são adaptadas; smoke usa APIs nativas do Edge.
- `npm run check`: **54 arquivos / 485 testes aprovados**, typecheck/build aprovados na execução completa (incluía os 14 testes iniciais da extensão). Após três casos adicionais e ampliação do retrato, suíte tocada **17 aprovados** e typecheck de novo aprovado. Não se afirma suíte completa novamente executada após esses três casos.
- Avisos existentes preservados na suíte completa: `Window.scrollTo` não implementado (4), chunk >500 kB no Vite. Não suprimidos.
- Backend Publicação/download: **11 aprovados**, banco/mídia temporários. Testes de download consolidam fixtures em `backend/tests/test_publicacao.py`, cobrindo estado/revisão/hash, arquivo removido e fronteira de origem. Suíte backend completa não executada; somente recorte tocado.
- `node --check`: selectors.js, assistant.js, bridge.js, background.js, sidepanel/panel.js e smoke.cjs aprovados.
- Smoke **extensão real carregada** no Edge **154.0.4258.62 headless**, perfil/banco/MP4 temporários, aplicativo backend real. Vídeo H.264 sintético de 1 s / 2261 bytes gerado pelo FFmpeg do Chocolatey. TikTok simulado local; requisições externas bloqueadas, nenhuma solicitada pelas páginas testadas.
- Sem agenda, porta **56949**: inspeção sem eventos/cliques e valores pessoais sintéticos omitidos; botão real baixou JSON e bytes do download foram comparados ao retrato; MP4/descrição/tags/IA/modo/data/hora conferidos; **0 cliques finais**; alteração da hora recusada; registro agendado desabilitado.
- Com agenda real da frente Claude em banco temporário, porta **56964**: mesmos checks, **0 cliques finais pela extensão**. Teste simulou **2 cliques humanos** no botão da página falsa. Vaga existente terminou `agendado`, `scheduled_by=Pessoa smoke`, ficha permaneceu `pronto_para_postar`; nova preparação dessa vaga foi recusada. Ficha sem vaga: `Não agendei` preservou slot null; confirmação humana posterior criou vaga e marcou agendado. Zero erros de página/requisições externas em ambos.
- Capturas conferidas visualmente: upload desktop 1366×900, painel em largura desktop 440 px sem overflow horizontal. Evidências: `smoke-sem-agenda.json`, `smoke-agenda.json`, `inspecao-sem-agenda.json`, `inspecao-agenda.json`, `preenchido-*.png`, `painel-*.png`.
- Scripts permanentes de smoke/página falsa em `extensao/dramatika-tiktok/tests/`; são o teste reproduzível solicitado, não scaffolds de produto. Perfil, banco, MP4 e downloads descartados ao encerrar. Falhas de preparação corrigidas: FFmpeg conda sem libx264 (binário escolhido explicitamente), opções de select precisam esperar attached (não visible), páginas falsas precedem catchall de arquivos do frontend; download validado pelo evento nativo Playwright. No ensaio da agenda, segunda vaga usa outro dia por contrato de uma vaga/dia. Não relaxado nenhum contrato do produto.

## Fontes de formato e limites reais

São fontes documentais de formato, **não prova de seletores DOM**; nenhuma página TikTok real aberta nesta tarefa. URLs herdadas da pesquisa R03:
- [Video Scheduler](https://ads.tiktok.com/business/en-US/blog/introducing-video-scheduler-now-you-can-plan-tiktoks-in-advance): modo agendamento, data/hora. Janela antiga 15 min–10 dias não fixada no assistente porque não está confirmada no login atual.
- [Rótulo de IA](https://newsroom.tiktok.com/en-us/new-labels-for-disclosing-ai-generated-content): declaração IA.
- [TikTok Studio](https://newsroom.tiktok.com/en-us/helping-creators-bring-creativity-to-life-with-tiktok-studio): envio/gerenciamento pelo site.

DOM autenticado, upload/processamento real, editores específicos e reação a eventos não observados. A entrega não promete operação real antes da inspeção/ajuste. Permissões cobrem páginas de upload tiktokstudio/creator-center e localhost; não feed. Sem automática abertura/login/feed/curtir/seguir/rolagem.

## Passo a passo de inspeção para Coletex

1. Após revisão de Claude, `edge://extensions` → Modo de desenvolvedor → Carregar descompactada → pasta `extensao/dramatika-tiktok` desta entrega.
2. Coletex abre, à mão, a página de envio do TikTok Studio na conta correta.
3. Ícone Dramatika · Assistente TikTok Studio → Atualizar abas → escolher Aba de envio.
4. Inspecionar e baixar JSON → salvar `dramatika-tiktok-inspecao.json` e enviar ao Claude. Não usar preencher nesta rodada inicial.

Instalação/uso detalhados em `extensao/LEIA-ME.md`; seção operacional e contrato da rota em `docs/OPERACAO.md`. Entrega para revisão; não integrada.
