# Referência drika7020 → piloto autoral de ~1 minuto (05/10/2026)

> **Só leitura proposta e documento.** Nada foi aprovado ou aceito, nada foi implementado, e não houve geração nem
> Flow. A leitura narrativa foi registrada **como proposta pelo MCP** e aguarda decisão na página História. Evidências
> e scripts: `pesquisa/referencia-drika7020-2026-10-04/`.

## 0. Material e limitações

- **Projeto:** “Referência — drika7020 — piloto curto” (`9f5f5dc1…`), importado pelo Codex pela interface.
  - 95,97 s, 576×1024, 30 fps.
  - 20 blocos sugeridos, 38 segmentos de transcrição automática e 108 frames.
  - Pacote L-5eade3, com 105 frames.
- **Lido pelo MCP:**
  - os 66 frames citados como evidência foram recebidos por `get_frame` na mesma sessão da proposta;
  - os 105 frames do pacote foram vistos em folhas de contato (`folhas/`).
- **Conferência das falas, sem escuta humana** (eu não ouço áudio):
  1. A transcrição do estúdio (whisper base).
  2. Uma 2ª transcrição independente com o mesmo modelo, outro ajuste (filtro de voz, tempo por palavra, sem
     condicionar no texto anterior).
  3. Uma 3ª com o modelo **small**, maior, baixado agora do Hugging Face, público e gratuito.
  - **Legendas:** não há legenda gravada na imagem para conferir.
  - **Locutores:** atribuídos pela boca aberta nos frames e pelo contexto, como inferência.

## 1. Leitura proposta no estúdio

**Registro:**
- proposta `eb442242-e481-45da-a2a3-18a1e2a5594f`, “Claude Code (MCP)”, **pendente**;
- 20 cenas, contexto da história e 47 ligações de fala;
- cada afirmação marcada como observado, dito, inferido ou proposto, com a certeza declarada.

**Aviso do estúdio:** na cena 03, a aparência da tia cita um frame da cena 05 (o close dela). A descrição está
certa, mas o frame é de fora do bloco. Os frames de outro plano das cenas 02, 12 e 19 não foram usados.

### 1.1 Transcrição: erros prováveis e incertezas

| Seg. | Estúdio (base) | 3ª passada (small) | Leitura proposta | Certeza |
|---|---|---|---|---|
| 0,00 | “Mã, eu te amo mais que tudo.” | “Mano, …” (baixa) | Provável “Mana” (fala entre irmãs) | baixa |
| 6,00 | “Enquanto tivermos uma outra…” | igual | Provável “uma à outra” (elisão) | média |
| 31,60 | “A mãe de vocês…” (a 2ª passada ouviu “de você”) | “de vocês” | “de vocês” | alta |
| 55,60 | “…com **a Liz**, eu **entenda**.” | “…com **Alice**, eu **entendo**.” | “entendo”; **nome em aberto: Liz × Alice** | baixa no nome |
| 61,90 | “…eu sou egoí.” | “…eu sou egua.” (baixa) | Provável “egoísta”, cortado | baixa |
| 86,00 | “Vocês nos deram mais importante” | “o mais importante” | “o mais importante” | média |
| 50,70 | “a títia” | “a Titia” | “a titia” | alta |

- **Locutores:** os 38 segmentos estão sem locutor. A atribuição é inferida:
  - tia: cenas 03–09;
  - mãe: cenas 09–20;
  - irmãs: várias falas com “uma das irmãs”, quando os frames não mostram quem fala.
- **Segmentos atravessando o limite das cenas** (já sinalizados pela análise): ficam nas cenas listadas pelo pacote,
  com nota.

### 1.2 Personagens

| Personagem | Papel (interpretação) | Aparência e estilo (observado) | Voz e atuação |
|---|---|---|---|
| **Irmã de cristal** (Liz ou Alice?) | A que consola, pede desculpas à mãe e é o “tesouro” da lição | Pele de mosaico de cristal facetado; cabelo platinado ou loiro com trança e flores; vestidos de brilho | Fala acolhedora; lágrimas grandes no close (cena 12) |
| **Irmã de prata** | A que foi egoísta com a mãe-empregada, chora e teme ser preterida | Pele de prata polida e lisa | Chora com as mãos no rosto (01); olhos baixos e culpa (13–14) |
| **Tia de diamante** | Irmã do pai falecido; rica; conduz a revelação | Rosto e “cabelo” de diamante facetado; paetês champanhe; colar de diamante em coração | Sorriso cúmplice, olhos marejados; closes em cada revelação |
| **Mãe (disfarçada de empregada)** | Mãe biológica; viveu como empregada perto das filhas para ensinar uma lição | Pele prateada, coque; uniforme preto com avental e touca brancos. No epílogo, terninho prateado | Choro sozinha (09); ternura, mão no peito (17); abraços |

**Relações:**
- irmãs reconciliadas;
- tia como reveladora;
- a mãe pede perdão;
- a filha de prata confessa;
- a mãe tranquiliza e explica.

**Identidade por material** (padrão já observado no laboratório): diamante, cristal e prata dizem riqueza e
“preciosidade”, e o uniforme diz a máscara social.

**Inconsistências visíveis** (observado; a causa é hipótese, possivelmente a geração):
- as irmãs mudam de idade aparente e de tom entre piscina, sofá e casebre;
- na cena 17, a mãe parece falar com a irmã de cristal uma lição dirigida à de prata;
- no epílogo aparecem bolsas com logotipos de marcas reais (não reproduzir).

### 1.3 Ações, conflito, viradas e final

| Tempo | Movimento | Viradas |
|---|---|---|
| 0–9,5 s | Reconciliação das irmãs à beira da piscina | Abre já resolvendo uma briga anterior (parte final de série, inferido) |
| 9,5–37,7 s | A tia revela, no sofá ao pôr do sol | ① a tia é parente (“minhas sobrinhas”) → ② filhas do irmão falecido, roubadas ao nascer → ③ a mãe “sempre esteve aqui bem pertinho” |
| 37,7–75,8 s | O encontro com a mãe no casebre | ④ a mãe é a empregada (corte para ela antes das filhas chegarem: ironia dramática) → confissão da filha de prata → ⑤ o disfarce era uma lição (“o amor da sua irmã é o maior tesouro”) |
| 75,8–96 s | Epílogo, anos depois, no portão da mansão | Filhas adultas e com profissão agradecem; abraço; **final fechado** |

**Conflito central:** culpa e perdão. A mãe teme não ser perdoada; a filha egoísta teme perder o amor da mãe.

### 1.4 Ritmo, diálogo, enquadramento e continuidade (observado e medido)

- **Ritmo:** a cada 4–15 s há uma virada.
  - 20 blocos, 4,8 s em média.
  - 2 fusões para preto marcam as grandes passagens (9,6 s e 75,7 s).
- **Diálogo:** quase contínuo.
  - Os intervalos da transcrição cobrem 99% do vídeo: é cobertura de intervalos, não tempo de voz medido.
  - 38 segmentos de ~2,5 s, 7,7 palavras por segmento, ~182 palavras/min.
  - Falas curtas e explicativas; a revelação é toda **falada**.
- **Enquadramento:**
  - close em cada linha de revelação (tia 22–28 s, meninas 28 s e 36 s, irmãs 53–58 s, reação 74 s);
  - plano de conjunto para situar (sofá, casebre, portão);
  - abraço como fecho de movimento (cenas 02, 15 e 20).
- **Cenários:** 4 (piscina, sala de luxo, casebre, portão), em contraste deliberado de classe (luxo × pobreza).

### 1.5 Interpretação: o que a construção ensina (hipóteses, não regras)

1. **Começar no meio da emoção** prende quem chega, mesmo sem contexto. Aqui é uma parte final e funciona porque a
   emoção é legível.
2. **Uma cadeia de revelações curtas**, cada uma com close e reação, segura a atenção melhor que uma explicação
   longa.
3. **Ironia dramática:** mostrar a mãe antes das filhas a encontrarem dá ao público vantagem e expectativa.
4. **Material e figurino dizem classe e papel** sem diálogo.
5. **O custo:** quase tudo é dito. As falas explicam a trama (“vocês são filhas do meu falecido irmão…”).

## 2. Piloto autoral proposto: “O bolo da mãe” (~62 s, Parte 1)

**Logline:** uma aluna de confeitaria tem vergonha da mãe simples e apresenta o bolo dela como seu num concurso. A
jurada reconhece o sabor de uma campeã que sumiu há vinte anos.

**Formato:**
- Parte 1 de uma série, ~62 s, vertical 9:16, PT-BR;
- personagens-fruta em 3D de bonequinho, o estilo do estúdio;
- 2 cenários e até 3 personagens por plano;
- clipes de 4–8 s;
- **nenhuma criança em cena** (aprendizado 19): a protagonista é uma moça, aluna adulta;
- sem marcas reais.

### 2.1 Fichas curtas (propostas)

| Personagem | Função | Quer | Medo ou segredo | Voz | Como o visual comunica |
|---|---|---|---|---|---|
| **Framboesa** (moça, aluna) | Protagonista; erra e se redime | Ganhar a bolsa e ser aceita pelas alunas ricas | Ser vista como “a filha da confeiteira do bairro” | Frases curtas, defensivas; no fim, firmes | Framboesa vermelha viva, avental de aluna novo e engomado |
| **Dona Melancia** (mãe) | Coração da história; ex-campeã escondida | Que a filha vença, mesmo sem crédito | Largou a carreira; algo aconteceu na final de vinte anos atrás | Pouca fala; olhar diz tudo | Casca verde fosca, avental de algodão com farinha, caixa de bolo simples |
| **Vovó Romã** (jurada) | Agente da revelação | Achar de novo a massa que perdeu | — | Lenta, solene, com pausas | Romã com cálice dourado como coroa; açúcar cristalizado brilhando nos ombros (o “material” de prestígio) |
| **Pêssego** (rival) | Pressão e espelho da vaidade | A bolsa | — | Debochada | Pêssego de **porcelana** brilhante com filetes dourados (riqueza fria) |
| **Dona Ameixa** (avó do Pêssego) | Gancho da Parte 2 | Que o passado não volte | **Sabotou a final de Melancia** (revelado só como suspeita) | Uma fala, em sussurro | Ameixa escura com colar de pérolas; aparece calada desde a cena 2 |

### 2.2 Cenas planejadas (~62 s)

| Cena | Tempo | Onde | O que acontece | Falas (planejadas) | Virada / função |
|---|---|---|---|---|---|
| 1 | 0–6 s | Entrada da escola de confeitaria (manhã) | Framboesa puxa a mãe para trás de uma coluna; a mãe segura a caixa de bolo | **Framboesa:** “Mãe, fica aqui fora.” · “Ninguém pode saber que você é minha mãe.” | Premissa em ~5 s: vergonha da mãe |
| 2 | 6–12 s | Salão do concurso | Pêssego de porcelana entra com a avó Ameixa (calada); troféu de açúcar na mesa | **Pêssego:** “A bolsa de estudos é minha, Framboesa.” · **Framboesa:** “Vamos ver.” | Rival e o que está em jogo; Ameixa plantada |
| 3 | 12–19 s | Salão; a mãe na porta de vidro | Framboesa põe o bolo da mãe na mesa com a plaquinha dela; a jurada chega | **Romã:** “Quem fez este bolo?” · **Framboesa:** “Fui eu.” | Mentira + **ironia dramática**: a mãe vê, leva a mão ao peito (sem fala) |
| 4 | 19–26 s | Salão (close da jurada) | Romã prova e para | **Romã:** “Esse sabor…” · “Só uma confeiteira no mundo fazia essa massa.” | Suspeita (revelação ①) |
| 5 | 26–32 s | Salão (closes) | Framboesa engole seco | **Romã:** “A minha melhor aluna. Ela sumiu há vinte anos.” | Revelação ②: a massa é de uma campeã sumida |
| 6 | 32–39 s | Salão; a mãe entra | Romã reconhece a mãe | **Romã:** “Melancia?!” · **Melancia:** “Eu larguei tudo para criar a minha filha.” | Revelação ③: **a mãe é a campeã** |
| 7 | 39–45 s | Salão | Pêssego ri; Framboesa, de olhos marejados, sem fala | **Pêssego:** “A famosa confeiteira é a sua mãe? E você tinha vergonha dela?” | Pressão máxima |
| 8 | 45–52 s | Salão | Framboesa encara a jurada e diz a verdade | **Framboesa:** “O bolo não é meu. É da minha mãe.” · **Romã:** “Isso vale mais que a bolsa.” | Escolha moral; pequena recompensa |
| 9 | 52–56 s | Salão | Mãe e filha se abraçam (sem fala) | — | Respiro emocional |
| 10 | 56–62 s | Salão (close de Ameixa) | Ameixa, ao fundo, fecha a cara | **Ameixa (sussurro):** “Ela voltou. Ninguém pode saber o que eu fiz.” | **Gancho** da Parte 2: a sabotagem antiga |

- **Fala planejada:** quase contínua nas cenas 1–8 (como observado na referência), com respiros sem fala nas cenas 3
  (mãe), 7 (Framboesa) e 9 (abraço).
- **Continuidade:**
  - a caixa de bolo vai da mãe (1) para Framboesa (2–3) e para a mesa (3–10);
  - a plaquinha “Framboesa” fica na mesa de 3 a 8;
  - o troféu de açúcar está na mesa;
  - a luz é de manhã, a mesma em todo o salão;
  - Ameixa aparece desde a cena 2, calada, para o gancho não surgir do nada.
- **Partes seguintes** (só direção): a Parte 2 investigaria a final de vinte anos atrás; a pergunta “o que Ameixa
  fez?” abre a série.

### 2.3 O que aproveitei, o que criei e o que evitei

- **Aproveitado da referência** (construção, não conteúdo):
  - começar na emoção, aqui a vergonha, em ~5 s;
  - a cadeia de revelações curtas com close (①②③), uma a cada ~7 s;
  - a ironia dramática (o público vê a mãe ver a mentira);
  - material e figurino dizendo classe (porcelana e pérolas × casca fosca e avental com farinha);
  - fala curta e quase contínua;
  - o abraço fechando o movimento.
- **Criado:** a premissa (vergonha da mãe confeiteira, concurso, mãe ex-campeã), os cinco personagens-fruta, todas
  as falas e o gancho da sabotagem antiga.
- **Evitado:**
  - o enredo da referência (filhas roubadas, mãe disfarçada de empregada, tia que revela);
  - a pele de prata, cristal e diamante;
  - marcas;
  - salto de tempo e epílogo;
  - monólogo explicativo;
  - crianças;
  - mais de 3 personagens por plano.
- **Do laboratório:** terminar com pergunta (7 de 9 finais abertos na amostra) em vez do final fechado da
  referência, porque esta é uma Parte 1.
- **Hipóteses não testadas:**
  - se ~62 s com 10 cenas mantém a atenção;
  - se o gancho final pesa mais que a satisfação da cena 8;
  - o efeito no Shorts.

## 3. Como o piloto entraria no estúdio e chegaria à montagem (verificado no código)

### 3.1 Dependências confirmadas

| O quê | Onde | Efeito para um piloto autoral |
|---|---|---|
| A montagem exige vídeo original | `timeline/service.py`, `original_media()`: “O projeto não tem vídeo original” (`no_media`) | Sem vídeo, não há linha do tempo, prévia nem final |
| A linha do tempo segue os tempos das cenas **no vídeo original** e o áudio original inteiro (o modo “áudio da adaptação” troca a voz, mas mantém essa grade) | `build_timeline()` | As durações das cenas vêm do vídeo de origem, não do roteiro |
| Cenas e falas exigem mídia de origem | `storyboard_blocks.source_media_id` e `transcript_segments.source_media_id` são `NOT NULL`, com tempos na fonte (migração 0001) | Não dá para criar cenas planejadas sem vídeo |
| Cenas só nascem da análise de vídeo, da importação do piloto antigo ou da divisão de uma cena | `analysis/store.py`, `imports/pilot.py`, `storyboard/service.py` | Não existe “criar cena a partir do roteiro” |
| Projeto vazio existe só na API | `POST /api/projects`; a interface oferece pacote, vídeo do computador e link público | O projeto nasce sem cenas |
| Roteiro de produção exige cena | `POST /api/blocks/{block_id}/prompt` | Sem cena, sem roteiro, pacote ou fila do Flow |
| Derivar copia cenas, tempos e mídia de origem | `adaptation/derive.py` | Útil para adaptação, não para obra autoral |
| Exportação final no estúdio | Pendência 1 dos aprendizados; o piloto 06–08 foi montado por scripts externos | A entrega final ainda depende de etapa futura |

### 3.2 Operações disponíveis hoje

| Para o piloto autoral | Interface | MCP |
|---|---|---|
| Criar projeto | Só com vídeo, link ou pacote (vazio só pela API) | Não há |
| Criar cenas pelo roteiro | Não há | Não há |
| Falas planejadas com locutor | Só editar falas vindas da transcrição | Não há |
| Personagens e cenários na Biblioteca | Sim (criar item, aparências, imagens enviadas por Coletex) | `propose_library_item` exige frame do vídeo como evidência e cenas |
| Ficha dramática | Sim | `propose_character_profile` (personagem já cadastrado) |
| Sinopse | Sim (REST e abertura do Roteiro) | Só leitura (`get_story_synopsis`) |
| Roteiro por cena e pacote para o Flow | Sim, se houver cena | `propose_prompt_revision` só sobre roteiro existente |
| Montagem e final | Sim, se houver vídeo original | Não há |

### 3.3 Caminhos

- **A. Derivar da referência:** não recomendado.
  - O piloto herdaria 20 cenas e 96 s da referência, e o áudio dela.
  - Seria uma adaptação, não uma obra autoral.
- **B. Vídeo-guia como “original”, possível hoje sem código:**
  - **Como seria:** um MP4 local de cartelas com as durações planejadas, sem áudio, entra como “Vídeo do
    computador”. A análise sugere cenas, e os limites são ajustados à mão. As falas são digitadas. A montagem usa o
    áudio da adaptação.
  - **Contras:**
    - um “original” falso;
    - a análise erra os cortes;
    - a transcrição fica vazia;
    - passos manuais, a “muleta” que Coletex pediu para evitar.
  - Serve só como ensaio, se Coletex quiser testar antes de qualquer código.
- **C. Projeto autoral nativo (recomendado):** implementação própria, em worktree, com migração e aplicação
  autorizada. As peças estão na seção 3.4.

### 3.4 Lacunas mínimas para o caminho C (propostas, não implementadas)

| # | Lacuna | Proposta mínima |
|---|---|---|
| G1 | Projeto sem vídeo e cenas planejadas | Uma “fonte planejada” por projeto: um registro de mídia sem arquivo, com a duração do roteiro, para cenas e falas manterem a referência obrigatória. Cenas criadas a partir de um roteiro aprovado, com duração planejada |
| G2 | Falas planejadas | Falas criadas do roteiro (texto, locutor, tempos planejados), marcadas como “roteiro” e não “transcrição” |
| G3 | Entrada pelo agente | MCP `propose_authored_script` (história, cenas, falas, elenco) como **proposta**; Coletex aceita na interface, e só então as cenas são criadas. Sem ferramenta de aprovar |
| G4 | Biblioteca sem frames | O MCP aceitar proposta de item com descrição e as imagens que Coletex enviar (sem frame do vídeo), marcada como “proposto” |
| G5 | Montagem sem original | Linha do tempo pela soma das durações planejadas, áudio dos vídeos gerados (o modo adaptação já existe) e trilha opcional. As regras de final (falas aprovadas, sem lacuna) continuam |
| G6 | Exportação final | É a pendência 1 dos aprendizados, comum à novela e ao piloto |
| G7 | Sinopse pelo MCP | `propose_story_synopsis` (prevista no recorte de 04/10), útil para a história autoral |

**Sem G1, G2 e G5 o piloto não chega à montagem pelo estúdio. G3 e G4 evitam passos manuais.**

## 4. Decisões para Coletex

| # | Decisão | Recomendação |
|---|---|---|
| R-1 | Aceitar (no todo ou em parte) a leitura `eb442242` na História | Revisar as falas incertas (nome Liz × Alice, “Mana”, “egoísta”) ouvindo o trecho |
| R-2 | Piloto “O bolo da mãe” como base (história, personagens, 10 cenas, ~62 s) | Ajustar o que quiser; depois, sinopse e fichas pelo fluxo de proposta |
| R-3 | Caminho de entrada | **C** (autoral nativo), com plano próprio. B só como ensaio, se quiser testar antes |
| R-4 | Ordem das lacunas | G1 + G2 + G5 primeiro (sem elas não há montagem); depois G3, G4 e G7; G6 segue a pendência 1 |
