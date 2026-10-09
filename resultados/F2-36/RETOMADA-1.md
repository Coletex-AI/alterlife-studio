# F2-36 — Retomada 1: inspeção pós-upload, textos UI e Chrome/Edge

## Continuidade e escopo

Continuação no ramo `codex/extensao-tiktok`, worktree `worktrees/extensao-tiktok`, sobre a entrega `1366e00`. A execução anterior interrompida não deixou alterações pendentes; encaminhamento `F2-36-RETOMADA-1-INSPECAO-REAL.md` e retrato real fornecido por Coletex foram lidos, sem repetir a inspeção real.

Observação de Coletex aceita como fato: inspeção 1 no Chrome **antes do vídeo**, 21 controles, 20 `redacted`, 1 `upload`, IA/agendamento ausentes. O arquivo original está preservado em `entrega-claude/frentes/codex-omp/resultados/F2-36/inspecao-real/inspecao-1-sem-video.json`.

Sem subagentes, TikTok real, Chrome/Edge/perfil de Coletex, mouse/teclado do sistema, login, postagem real, banco real, portas 8742/8799, start.ps1, merge ou push. Nenhuma alteração em AlterLife Flow, backend ou frente da agenda. Smoke usa os binários instalados **com perfis próprios temporários**, não as sessões do usuário.

## Mudanças entregues

- Manifest MV3 **0.1.1**, Chrome e Edge; permissão `storage` guarda **somente o contador**, não retratos/contas. Painel inclui: **“Escolha o arquivo do episódio no TikTok Studio, espere carregar e só então Inspecione; não clique em Postar.”** Explica que legenda/capa/IA/privacidade/agendamento aparecem só após upload manual.
- Inspeção pode ser repetida na mesma página. A real 1 fica preservada: próximos downloads `dramatika-tiktok-inspecao-2.json`, `-3.json`, `-4.json`, …, com `number` também no JSON. Contador persiste ao reabrir o painel; reinstalar/remover dados locais reinicia em 2. Falha/cancelamento após reservar um número pode deixar um salto, não reaproveita retrato antigo.
- Retrato **`dramatika.tiktok.inspection/2`**: mantém texto UI de botões, rótulos, `aria-label`, `placeholder`, `role`, `data-e2e`, títulos de seção e texto curto da interface. Categorias reconhecidas ficam em `kinds`, sem substituir os rótulos reais. Caminhos posicionais, visibilidade, tipo, estado desabilitado/obrigatório continuam presentes.
- Redação: texto digitado/input/textarea/contenteditable/textbox não é exportado; valores conhecidos também são removidos quando repetidos em texto/atributos. Nome/@ da conta, e-mails, números com **7+ dígitos**, nome do arquivo e textos **>80 caracteres** viram `[redacted]`. Campos/arquivos/identidade só são lidos em memória para redigir, não persistidos nem enviados crus.
- Nome da conta é reconhecido por links `/@`, marcadores semânticos de profile/account/user-info/username/nickname e nome vizinho do @. Marcadores estáticos e ações como **Sair** continuam visíveis. E-mail não transforma texto vizinho de Ajuda em identidade. Nome isolado sem sinais de conta não é classificável apenas pelo texto: limite documentado; Coletex deve revisar o JSON antes de enviá-lo.
- Não exporta IDs/classes, URL/título da aba, cookies, screenshot ou HTML bruto. Inspeção não dispara eventos, altera DOM, escolhe arquivo nem clica. Iframes/shadow DOM não cobertos.
- `selectors.js`: **`hypothesis-2`**, **não conferidos na página real**. Os seletores de preenchimento não foram adivinhados a partir do retrato antigo sem textos; a nova estrutura pós-upload será usada na próxima rodada.
- Simulado agora tem transição real: campos **não existem antes** de escolher um vídeo; o evento local de upload monta descrição, IA, modo Agendar, data/hora, capa, privacidade e botão final. Nenhuma requisição TikTok ou publicação.
- `extensao/LEIA-ME.md` explicita instalação/recarregamento em **`chrome://extensions` e `edge://extensions`**; seção operacional atualizada. Histórico de evidências e relato 0.1.0 preservados, com referência a esta correção.

## Verificação exercitada

### Unitários e sintaxe

`npm test -- tests/extensao-tiktok.test.ts`: **24 aprovados**. `npm run typecheck`: aprovado. Novos casos cobrem UI fora da lista antiga (capa/privacidade), atributos/títulos, dados de campo repetidos, nome/@ sem marcador ou unidos, e-mails versus UI vizinha, números/arquivo, limite 80/81 e fragmentos longos, menu da conta com Sair preservado e inspeções antes/depois do upload sem mutação/eventos. Mantidos os casos de preenchimento/conferência e nunca clicar em publicar.

Os três casos novos iniciais falharam antes do sanitizador novo (ausência de atributos/textos reais), depois passaram. O unitário de transição usa fixture das etapas do DOM; o smoke abaixo exerce o evento nativo no simulado, sem copiar o conteúdo dos scripts da extensão.

`node --check`: assistant.js, selectors.js, sidepanel/panel.js, tiktok-simulado.js e smoke.cjs aprovados. Não repetidas suítes frontend/backend completas da entrega inicial; backend está intocado.

### Smoke em ambos os navegadores

Runner permanente: `node extensao/dramatika-tiktok/tests/smoke.cjs`, `F236_BROWSER=edge|chrome`. Dependências existentes, app/backend real, banco/MP4/downloads/perfil temporários; FFmpeg H.264 sintético (2261 bytes). Chrome de marca usa **API CDP oficial `Extensions.loadUnpacked`** apenas para carregar a extensão no **perfil descartável** do teste, com `--enable-unsafe-extension-debugging`; Playwright não desabilita extensões nesse perfil. Esse mecanismo não é código/permissão da extensão nem foi aplicado ao Chrome de Coletex. Edge usa a carga descompactada do runner.

Execuções finais:

| Navegador | Versão observada | Porta temporária | Resultado |
|---|---|---|---|
| Edge | 154.0.4258.62 | 64670 | passou |
| Chrome | 154.0.8037.98 | 64687 | passou |

Ambos carregaram a **extensão real** e o painel real, com rede externa das páginas bloqueada:

1. Antes do upload: IA/agendamento ausentes, inspeção não muda DOM nem eventos, download real com `number=2`.
2. Pessoa simulada escolhe vídeo no input nativo; campos surgem. Retrato mantém Editar capa/Privacidade/data-e2e e remove legenda, nome/@, e-mail, número longo e nome de arquivo sintéticos.
3. Novo download com `number=3`; reabertura do painel e terceira inspeção com `number=4`. Conteúdo de **cada arquivo baixado** comparado ao retrato esperado, sem alteração no site. Nomes numerados passados à API nativa downloads observados; Playwright intercepta a gravação para seu diretório temporário e expõe um nome UUID, portanto não se afirma teste do nome final escolhido no diálogo do perfil real.
4. Preenchimento/conferência original continua passando: MP4/legenda/tags/IA/modo/data/hora corretos, hora adulterada recusada, botão final apenas destacado, **0 cliques finais pela extensão e 0 pelo teste** (smoke sem agenda nesta retomada).
5. Zero erros de página e zero requisições externas solicitadas pelas páginas testadas. Painel desktop 440 px sem overflow horizontal; upload 1366 px. Captura do painel Chrome observada: orientação visível no topo da inspeção.

Evidências novas: `retomada-1/{edge,chrome}/smoke-sem-agenda.json`, `inspecao-sem-agenda.json`, `painel-sem-agenda.png`, `preenchido-sem-agenda.png`. Teste da agenda inicial não foi repetido nesta retomada porque suas rotas/decisões não mudaram.

## Segunda inspeção de Coletex

1. Após Claude disponibilizar a 0.1.1, Chrome: `chrome://extensions` (Edge: `edge://extensions`) → **Recarregar** no cartão Dramatika · Assistente TikTok Studio. Se não instalada: Modo de desenvolvedor → Carregar sem compactação/descompactada → pasta `extensao/dramatika-tiktok`.
2. Coletex abre o envio no TikTok Studio e **escolhe o arquivo do episódio manualmente**. Espere carregar e aparecerem os campos; **não clique em Postar ou Agendar**.
3. Ícone da extensão → Atualizar abas → escolha a aba de envio → **Inspecionar e baixar JSON numerado**.
4. Salve/revise `dramatika-tiktok-inspecao-2.json` e envie ao Claude. Se ainda faltarem campos, espere e repita; cada retrato recebe o próximo número. Não usar Anexar MP4 e preencher nesta inspeção.

Entregue para revisão, não integrado. Seletores reais e reação do DOM autenticado à versão corrigida ainda não observados.
