# Direção visual do AlterLife Studio

Referência para a interface (criada no refino da etapa 1, 01/10/2026). Baseada no retorno do usuário
("visualmente poderia ser mais amigável"; "a sequência do que tem que ser feito ficou confusa"; "não entendi
as barras amarelas") e nos guias que ele forneceu (camadas visuais, tokens obrigatórios, anti-genérico,
estados explícitos, verificação com Playwright e axe).

## Conceito: "estúdio calmo de revisão"

Ferramenta de trabalho, não vitrine. Fundo grafite (ou papel, no tema claro), superfícies em camadas,
uma cor de destaque, estados sempre com ícone + texto + cor, tempos em fonte monoespaçada.

## Princípios

1. **Uma tarefa por tela.** Projetos (escolher), Novo projeto (assistente em etapas), Estúdio (revisar),
   Ambiente (diagnóstico). Nada de misturar importação, criação e diagnóstico na mesma página.
2. **Sequência visível.** Etapas numeradas, um único botão primário por área, botão "Voltar" sempre ao lado.
3. **Revisão primeiro.** No estúdio, a decisão humana (aprovar/rejeitar a revisão exata) fica no topo do
   painel do bloco; edição e estrutura vêm depois.
4. **Tempo legível.** Linha do tempo com régua, trilhas rotuladas ("Blocos", "Falas"), legenda e leitura do
   que está sob o cursor. Nenhuma cor sem legenda.
5. **Observado ≠ interpretado.** Visual observado (ícone de olho, borda contínua) separado de leitura
   narrativa (ícone de lâmpada, borda tracejada, itálico).
6. **Sem efeitos decorativos.** Sem glassmorphism, gradiente roxo, partículas ou 3D. Movimento curto
   (120–180 ms) só para dar retorno; `prefers-reduced-motion` desliga.
7. **Acessível por padrão.** Contraste ≥ 4,5:1 (conferido por script), foco visível, teclado em tudo,
   diálogos nativos (`<dialog>`), auditoria axe-core no teste ponta a ponta.

## Tokens (fonte única: `frontend/src/styles/tokens.css`)

| Papel | Escuro ("grafite", padrão) | Claro ("papel") |
|---|---|---|
| Fundo | `#0F1217` | `#F6F7F9` |
| Superfícies 1/2/3 | `#161A21` / `#1C212A` / `#252B36` | `#FFFFFF` / `#F3F5F8` / `#E9EDF2` |
| Texto / secundário / sutil | `#E7EAF0` / `#A3ACBA` / `#8792A2` | `#141A23` / `#4D5768` / `#5B6677` |
| Destaque | `#7AA7FF` | `#1D4ED8` |
| Aprovado | `#4ADE80` | `#166534` |
| Rejeitado | `#F87171` | `#B91C1C` |
| Desatualizado | `#FBBF24` | `#92400E` |
| Rascunho | `#C4B5FD` | `#6D28D9` |
| Precisa revisar | `#CBD5E1` (borda tracejada) | `#475569` (borda tracejada) |

Contraste medido (WCAG): texto principal ≥ 11:1; secundário ≥ 6:1; estados ≥ 4,9:1 sobre todas as
superfícies em que aparecem; botões ≥ 5:1.

- **Tipografia:** Figtree (interface) e JetBrains Mono (tempos, números, revisões), ambas embutidas no app
  (Fontsource, licença OFL) — nenhuma fonte é baixada da internet. Escala: 12,5 / 14 / 16 / 20 / 26 px.
- **Espaçamento:** 4, 8, 12, 16, 20, 24, 32, 40. **Raios:** 6 (controles), 10 (cartões), 14 (painéis,
  diálogos), 999 (pílulas). **Elevação:** 3 níveis de sombra. **Camadas (z-index):** fixo 10, menu 20,
  aviso 30, diálogo 40.
- **Ícones:** Lucide (um conjunto só, traço 1,75–2 px). Sem emoji na interface.

## Linha do tempo (antes: "barras amarelas" sem explicação)

- Régua com marcas a cada 10 s e o fim (69,4 s); no celular, só marcas alternadas, sem sobrepor o fim.
- Trilha **Blocos**: cor = estado de revisão, número e ícone do estado no próprio bloco (aparecem só quando
  cabem, medindo a largura real); o bloco selecionado tem contorno azul.
- Trilha **Falas**: cápsulas neutras; as falas do bloco selecionado ficam realçadas; a fala que atravessa o
  limite entre dois blocos ganha **listras na mesma cor das falas** — o padrão distingue, sem criar outra cor
  (o amarelo antigo se confundia com "aprovação desatualizada"). A legenda explica: "fala que atravessa o
  limite entre dois blocos (é uma fala só)". A mesma marca listrada aparece na transcrição e no painel do bloco.
- Ao passar o mouse: tempo sob o cursor + bloco/fala daquele ponto. Clique leva o vídeo ao instante.
- É um atalho de mouse (oculto para leitores de tela); a lista de blocos e a tabela de falas dão o mesmo
  acesso pelo teclado.

## Telas

- **Projetos:** cartões com capa (frame candidato do 1º bloco), progresso de storyboard e transcrição,
  "próximo passo" e "Abrir estúdio". Sem projetos: cartão "Comece pelo piloto" com o pacote encontrado e os
  3 passos do fluxo. *Novo projeto* fica só na barra superior (um caminho, sem botão repetido).
- **Novo projeto (assistente):** 1) Origem (pacote encontrado ou projeto vazio) → 2) Como importar
  (copiar × vincular, nome) → 3) Confirmar (o que vai acontecer) → 4) Pronto (diagnóstico + abrir estúdio).
- **Estúdio:** cabeçalho com caminho, progresso e Exportar; aviso de origem/incertezas recolhível. Duas
  colunas: à esquerda o **vídeo** (fixo ao rolar, altura ajustada à tela para caber com os frames) e os frames;
  à direita o guia rápido, a linha do tempo e as abas Storyboard / Transcrição / Histórico com contagem de
  pendências. Assim o vídeo aparece inteiro já na primeira tela de um notebook 1366×768. Painel do bloco com
  cartão de revisão no topo, seções e barra de salvar fixa só quando há alteração; "Próximo pendente";
  filtros por estado nas falas; botões desabilitados ficam neutros (não parecem clicáveis).
- **Ambiente:** servidor, dados e backup, FFmpeg, pastas de importação, revisor, versões — cada um com o que fazer.

## Identidade Dramatika Studio (04/10/2026)

Nome **Dramatika Studio**, slogan **“Crie a história. Dirija cada detalhe.”**, símbolo cobre/champanhe e paleta
aprovados por Coletex. O pacote de origem é `entrega-claude/identidade-dramatika-2026-10-04/`.

- **Cabeçalho:** o símbolo separado vai num chip carvão (legível nos dois temas), com o nome e o slogan como texto. O
  slogan sai abaixo de 900 px; o nome, abaixo de 480 px.
- **Marca completa:** aparece só na página Projetos, sempre sobre um painel carvão com luz âmbar/vinho. Ela nunca fica
  atrás de texto de leitura.
- **Arquivos derivados**, recortados pela transparência, quadrados e sem distorção, em `frontend/public/`:
  - `dramatika-simbolo-{32,64,128,192}.png`;
  - `dramatika-marca-{240,480}.png`;
  - `favicon-{32,64}.png` e `apple-touch-icon.png`, com o símbolo sobre carvão.
- **Escuro:** fundo `#100f0e`, superfícies `#1c1b19`/`#25221e`, bordas `#3a332b`/`#514333`, texto `#f2e6d3`, secundário
  `#b9b1a5`, ação/destaque `#d58b45` com texto `#17120c`, champanhe `#e8c58e` (foco, links, nomes na Área da Cena) e
  luz âmbar/vinho de baixa opacidade.
- **Claro:** papel quente (`#f7f3ec`/`#fffdf9`), texto `#1e1914`, cobre escuro `#9a5520` com texto branco.
- **Contraste:** pares conferidos, todos ≥ 4,5:1 (por exemplo, `#f2e6d3`/`#100f0e` 15,5; `#d58b45`/`#1c1b19` 6,2;
  `#17120c`/`#d58b45` 6,7; `#9a5520`/`#fffdf9` 5,6).
- **Estados semânticos sem mudança:** aprovado, pendente, bloqueado, falha, incerto e rascunho. Eles continuam
  diferentes do cobre da marca.
- **Nada interno foi renomeado:** pastas, identificadores, protocolos, dados, API (`"app": "AlterLife Studio"`) e a
  extensão “AlterLife Flow” ficam como estão; a extensão ganha a marca numa reformulação futura.

## Verificação

- Contraste dos tokens conferido por script (WCAG) nos dois temas.
- Teste ponta a ponta (Playwright, Chromium) com auditoria **axe-core 4.13** (WCAG 2.2 A/AA) em 12 telas e
  estados — projetos vazio, assistente, estúdio, diálogo, transcrição, projetos, ambiente, celular — nos temas
  escuro e claro: **0 violações**. O mesmo teste falha se houver erro no console (inclusive bloqueio de CSP).
- Capturas reais em `docs/capturas/` (escuro e claro; 1920×1080, 1366×768 e 390×844), revisadas uma a uma;
  a revisão encontrou e corrigiu: vídeo cortado em telas baixas, legenda listrada sem listras, guia quebrando
  no celular, marcas da régua sobrepostas e fonte embutida bloqueada pela CSP.

## Fora de escopo agora (consciente)

Tailwind/shadcn, Motion, Storybook: avaliados e adiados. O app tem poucas telas, CSS com tokens atende,
e trocar a base de estilos não traria ganho funcional nesta etapa. Podem entrar se a biblioteca (etapa 2)
pedir componentes mais complexos.
