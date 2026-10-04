# Plano — Visão Geral do Roteiro e Área de Trabalho da Cena (protótipo Antigravity rev. 4) — 04/10/2026

> **Situação (04/10/2026, noite):** Coletex aprovou L1, L2, L3, L5, L6 e L7 como recomendadas e a consulta de L4 com
> os cuidados de `entrega-claude/REVISAO-PLANO-ANTIGRAVITY-9bf103a-2026-10-04.md` (seção 2.1). Implementação em
> sequência autorizada. O estúdio real na 8742 fica como está: sem reiniciar, sem migrar o banco (v29), sem enviar ao
> Flow, sem gerar mídia. A interface nova é compilada fora de `frontend/dist` (a 8742 serve essa pasta) e conferida
> numa cópia nova dos dados na 8797.
>
> **Execução (04/10/2026, noite):** implementado e conferido em simulação (commits `c977223`, `b96a437`, `5534e75`);
> resultados, medidas e pendências em `docs/STATUS.md`, seção “Roteiro e cena no layout do Antigravity rev. 4”.

**Fontes:**
- `entrega-claude/RECORTE-ANTIGRAVITY-ROTEIRO-CENA-PARA-CLAUDE-2026-10-04.md` (recorte consolidado);
- `pesquisa/prototipo-roteiro-cena-2026-10-04/index.html` (rev. 4);
- capturas da rev. 4 renderizadas por Claude em `pesquisa/prototipo-roteiro-cena-2026-10-04/revisao-claude/`;
- `MATRIZ-MAPEAMENTO-PROTOTIPO.md` (apoio; o contrato vigente do código prevalece);
- seção 10 de `entrega-claude/REVISAO-PROTOTIPO-ROTEIRO-CENA-2026-10-04.md`.

A versão “Mesa de direção” foi reprovada e não é usada.

## 1. O que entra

Duas telas conectadas, com a **aparência, a organização e a hierarquia do Antigravity**: o cabeçalho com a cena e a
troca de cena, a faixa do modo, o banner do próximo passo e duas colunas de cards na mesma ordem.

- **Visão Geral do Roteiro:**
  - tabela panorâmica das cenas do projeto aberto: número, título, cenário, elenco, duração, situação e ação;
  - filtros com contagem e “Abrir área”;
  - uma cena pode estar em mais de um filtro (a 07: vídeo validado **e** pendência);
  - a volta da cena preserva o filtro e a rolagem.
- **Área de Trabalho da Cena:**
  - coluna esquerda: Roteiro e decupagem (com a leitura original integral sob demanda, incluindo o JSON do registro),
    Atuação e expressão por personagem, Falas e áudio;
  - coluna direita: Elenco, cenário e referências (com a escolha das imagens que vão no vídeo), Mídias efetivas de
    produção (Quadro A, Quadro B e vídeo, com o resultado, a tentativa, o pacote, a decisão e a autoria), Textos
    integrais e pacotes históricos;
  - histórico de revisões em modal, com foco acessível.
- **Fora:**
  - a aba “Matriz” fica como documentação;
  - o selo “Flow conectado (Simulação)” vira o indicador real que já existe;
  - as decisões demonstrativas do protótipo (ressalva provisória em modal próprio) **não** viram mecanismo novo: ligam-se
    à decisão de resultado que já existe, com critérios e autoria.
  - Esteira e Fila continuam como estão.

## 2. Diferenças entre o protótipo e o estúdio que pedem decisão de Coletex

| # | Diferença | Recomendação |
|---|---|---|
| L1 | **Título da cena.** O protótipo mostra o título da **leitura do original** (“O pai manda a rosa negra varrer”). O estúdio mostra o **título de produção** (“O pai manda a jabuticaba varrer”) e o original como apoio. | Título de produção em destaque; o original logo abaixo, rotulado “leitura do original”. |
| L2 | **Elenco na Visão Geral.** O protótipo lista os nomes da leitura do original (“rosa negra, rosa vermelha…”). | Elenco da adaptação (roteiro de produção). Sem roteiro de produção, os nomes da leitura com o rótulo “leitura do original”. Nunca misturar sem dizer a origem. |
| L3 | **Seletor de modo do próximo pacote.** No protótipo é global, no topo. No estúdio, o modo é do pacote de vídeo, e hoje não há botão para montar em Frames (a Esteira monta em Elementos). | Seletor na Área da Cena, valendo para o **próximo pacote de vídeo desta cena**: “Montar pacote” envia `video_mode`. Pacotes e aprovações anteriores não mudam. Lote da Esteira continua em Elementos. Alternativa: um padrão por projeto. |
| L4 | **“Falha/Recusa histórica no Flow”** (01). A Esteira não sabe da recusa: ela está só nas tentativas da fila. | Uma consulta nova, **só leitura**, com a última tentativa de cada cena (recusada/falhou, incerta, não localizada, concluída), para a tabela e o banner. Nada muda nas regras R1/R2. |
| L5 | **Onde fica a Visão Geral.** O protótipo tem abas próprias. O estúdio tem o menu do projeto (Estúdio, Esteira, Cena, História…). | Área nova “Roteiro” no menu do projeto, ao lado de “Cena”. O menu atual fica. |
| L6 | **Tema.** O protótipo só tem o escuro; o estúdio tem claro, escuro e sistema. | Reproduzir o protótipo no tema escuro com os tokens do estúdio e manter a mesma hierarquia no claro. Alternativa: fixar o escuro nessas duas telas. |
| L7 | **Status da 04 e outras.** O protótipo diz “Sem pacote para o Flow”. O estúdio, desde a etapa 1, diz “Aguarda o quadro inicial aprovado”, com o pacote do quadro já montado. | Usar o estado real da Esteira (vocabulário do estúdio) nos filtros e na tabela. Os rótulos do protótipo valem onde coincidem. |

Decisão de Coletex (04/10/2026): L1, L2, L3, L5, L6 e L7 aprovadas como recomendadas; L4 aprovada com os ajustes abaixo.

### 2.1 L4 — última tentativa por operação e ocorrências históricas (ajustes do Codex, aprovados)

- **Consulta só de leitura e agregada** (`GET /api/projects/{id}/flow-occurrences`): uma chamada para todas as cenas,
  sem uma espera por linha, sem gravar nada e sem tocar nas regras R1/R2/R1-F/R1-G.
- **Por operação, não por cena:** quadro A (pacote de imagem com quadro `inicio`), quadro B (`fim`) e vídeo
  (`scene_video`); a imagem antiga da cena (pacote de imagem sem quadro) fica como operação própria. Uma tentativa
  mais nova do B não substitui a última do vídeo.
- **Pertencimento por ids:** cena pelo `block_id` do item no pacote gravado (nunca pelo título ou pela posição na
  tela); cada linha traz a fila, o pacote (código e id), o item, a revisão do texto, a tentativa (número e id), a data
  e a origem da fila.
- **Duas listas separadas:**
  - `last`: a última tentativa de cada operação, com o estado como está;
  - `history`: as ocorrências que merecem registro (o Flow recusou ou falhou, incerto, erro com possível gasto, não
    aceito, não localizada, Enter incerto), consultáveis mesmo depois de uma tentativa bem-sucedida.
- **Sem classificação inventada:** `failed` continua “o Flow recusou ou falhou”, com a mensagem e o motivo gravados,
  sem virar “recusa de conteúdo”.
- **Enter incerto:** a tentativa em `sending` com `stage = enter_incerto` sai como incerta (`enter_incerto`) e mantém
  `may_have_spent`; a tela não oferece reenvio nem diz “nada enviado” a partir desse resumo.
- **Falha antiga não bloqueia:** o banner continua mostrando o próximo passo real da Esteira; o histórico aparece em
  contexto próprio (no card de mídia e num filtro “Com ocorrência no Flow”, que consulta o histórico). O filtro que
  olha só a última tentativa se chama “Última tentativa com problema”.
- **Casos verificados:** falha antiga seguida de sucesso; quadro mais recente que a tentativa de vídeo; sem tentativa;
  envio em andamento com Enter incerto.
- **Medição:** linha de base de Cena e Esteira medidas separadamente, nas mesmas condições (cópia nova na 8797), antes
  e depois.

Sem decisão (seguem o recorte):
- **Quadro B:** em Elementos aparece “dispensável/sob demanda” e não bloqueia; em Frames aparece “obrigatório”. Um B
  aprovado mantém a procedência nos dois modos.
- **Limites:** A + 3 extras = 4 permitido; A + 4 = 5 bloqueado, pelo modelo efetivo. Os extras ficam desabilitados em
  Frames, com a escolha preservada.
- **Atuação e falas:** separadas em “o que se vê” / “emoção · intenção” e em falas com tempos e notas **só quando o
  texto existente já traz essa forma**. Senão, o texto fica como está. Nada é inventado nem preenchido com dados das
  cenas 01/04/07.

## 3. Destino das operações atuais da tela da cena

| Operação atual (`ScenePage.tsx`) | Lugar no layout do Antigravity |
|---|---|
| Próximo passo da Esteira: executar só esta cena, escolhas, vizinhas no mesmo pacote, exigências do arquivo | **Banner do próximo passo**, com a ação principal; escolhas e exigências abrem no próprio banner. |
| Troca de cena (anterior, próxima, lista) | **Cabeçalho**, no lugar dos botões de casos 07/04/01. |
| Roteiro de produção, texto final, leitura do original | **Roteiro e decupagem** e **Textos integrais**; a leitura integral no acordeão. |
| Elenco: aparência, função da imagem, imagens importadas, “rever decisão” de aparência, gerar imagem, tentativas | **Elenco, cenário e referências**: resumo no card, o resto sob demanda em cada membro. |
| Imagens que vão no vídeo (etapa 1) | **Referências ativas**, no topo do card de elenco, com a conta do modelo. |
| Quadro inicial e final: montar pacote, “Gerar no Flow”, revisar resultados | **Mídias de produção**: cards de Quadro A e Quadro B, com a decisão existente (critérios, provisório com nota, rejeitar) e o histórico de tentativas. |
| Vídeo: pacote atual, texto do pacote, quadro fixado, resultados, áudio na montagem | **Card de vídeo** em Mídias. O texto e o quadro fixado vão para **Textos integrais e pacotes**. |
| Importar imagem, vídeo ou recibo | **Mídias de produção** (ação do card). |
| Detalhes técnicos (etapas da Esteira) | Acordeão no fim da coluna direita. |
| Aprovação em conjunto (review set) | Fica onde está hoje (Prompts/Esteira); o banner leva até lá quando for o próximo passo. |

As regras não mudam:
- R1, R2, R1-F e R1-G e a Fila não são tocadas;
- nenhum botão novo envia ao Flow;
- “Gerar no Flow” continua levando à Fila, onde só “Iniciar” envia.

## 4. Sequência

1. **Base e dados reais.**
   - Fixtures de teste no formato da API para 01/04/07, uma cena sem roteiro, uma com várias tentativas e uma com erro
     de carga.
   - Consulta só leitura da última tentativa por cena (L4, se aprovada).
   - Medir o tempo de abertura atual da cena e da Esteira numa **cópia nova** dos dados (porta 8797).
2. **Estilo do Antigravity no estúdio:** cards, badges, banner, faixa de modo, tabela e colunas, com classes próprias e
   os tokens do estúdio (L6). Nada de identidade visual nova.
3. **Visão Geral do Roteiro** (área “Roteiro”, L5): tabela, filtros, contagens, estados de carregamento, erro e vazio, e
   a volta preservando o filtro.
4. **Área de Trabalho da Cena:** os cards na ordem do protótipo, reaproveitando os componentes e operações atuais
   (seção 3), o histórico de revisões (`/api/prompts/{id}/revisions`), o acordeão da leitura integral e o seletor de
   modo (L3).
5. **Responsividade e teclado:**
   - desktop, tablet (1024) e celular (390), sem rolagem lateral;
   - foco e ordem de tabulação;
   - modais com foco contido e restaurado.
6. **Verificação e STATUS.**

## 5. Critérios de verificação

- **Comparação visual:** a interface renderizada lado a lado com a rev. 4 (visão geral e cenas 01/04/07) em desktop,
  tablet e celular. Capturas guardadas.
- **Percursos com dados reais**, numa cópia nova dos dados, sem `start.ps1`, sem envio e sem gerar nada:
  - **01:** recusa histórica com A e B aprovados;
  - **04:** A em revisão; B obrigatório só em Frames;
  - **07:** vídeo aprovado com pendência, aparecendo nos dois filtros;
  - cena sem roteiro, com várias tentativas e com erro de carga.
- **Preservação:**
  - textos integrais, leitura completa (com JSON), histórico, decisões e referências iguais aos de hoje;
  - trocar modo ou cena não altera pacotes, aprovações nem a escolha de extras.
- **Operações:** cada uma da seção 3 alcançável e funcionando (testes da interface atualizados, não apagados).
- **Regras:** R1/R2/R1-F/R1-G intactas (suítes do backend, da extensão e do painel passando).
- **Tempo:** abrir a cena e a Esteira não fica mais lento que a linha de base medida no passo 1, cada uma separada e
  nas mesmas condições (os cerca de 6 s citados antes não são medição nova). A consulta de L4 é uma chamada só.
- **Registro:** em cada entrega, o que foi implementado, o que foi verificado em simulação e o que falta aceitar.
