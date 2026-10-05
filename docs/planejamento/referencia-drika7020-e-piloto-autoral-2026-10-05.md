# Referência drika7020 → piloto autoral de ~1 minuto (05/10/2026)

> **Só leitura proposta e documento.** Nada foi aprovado ou aceito, nada foi implementado, e não houve geração nem
> Flow. A leitura narrativa foi registrada **como proposta pelo MCP** e aguarda decisão na página História. Evidências
> e scripts: `pesquisa/referencia-drika7020-2026-10-04/`.
>
> **Revisão 2 (parecer do Codex `REVISAO-PILOTO-AUTORAL-09b3a89`):**
> - corrigido: o “Projeto vazio” existe na interface;
> - cena 7: Pêssego fala só do que presenciou;
> - cena 8: o reconhecimento moral fica separado da premiação;
> - desenho técnico completo: entrada pela interface e pelo MCP, fonte planejada validada contra os consumidores,
>   montagem com o áudio dos vídeos gerados e exportação final.
>
> A história, a leitura e a implementação seguem aguardando Coletex.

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
- 20 cenas, contexto da história e 47 ligações de fala. São 38 segmentos: o que atravessa duas cenas aparece nas
  duas, então as ligações não são 47 falas independentes;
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

- **Não é transcrição conferida:** as três passadas automáticas apontam dúvidas, mas não confirmam o texto nem quem
  fala. “Liz × Alice”, “Mana” e “egoísta” seguem incertos até alguém ouvir.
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
| 7 | 39–45 s | Salão | Pêssego ri; Framboesa, de olhos marejados, sem fala | **Pêssego:** “O bolo é da sua mãe? Você mentiu para a jurada!” | Pressão máxima: a mentira exposta em público (revisão 2) |
| 8 | 45–52 s | Salão | Framboesa encara a jurada e diz a verdade | **Framboesa:** “O bolo não é meu. É da minha mãe.” · **Romã:** “Esse bolo sai do concurso. Mas a sua verdade, eu respeito.” | Escolha moral; reconhecimento **sem** prêmio; a bolsa fica em aberto (revisão 2) |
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

### 2.3 Esclarecimentos da revisão 2

**Cena 7: como Pêssego sabe.**
- Ela **não** presenciou a vergonha: a cena 1 acontece na entrada, sem ela.
- Ela presenciou duas coisas no salão:
  - a mentira (cena 3, “Fui eu.”);
  - a revelação de que a confeiteira famosa é a mãe de Framboesa (cena 6), cuja massa a jurada reconheceu no bolo.
- A fala nova usa só isso: “O bolo é da sua mãe? Você mentiu para a jurada!”
- **Alternativa,** se Coletex quiser manter a vergonha na boca dela: na cena 1, Pêssego passaria ao fundo e veria
  Framboesa esconder a mãe. Isso põe uma terceira personagem no plano e muda o quadro inicial.

**Cena 8: reconhecimento, não premiação.**
- A fala anterior (“Isso vale mais que a bolsa”) podia soar como prêmio.
- A intenção é **reconhecimento moral**:
  - o bolo apresentado como dela **sai do concurso**, porque não pode concorrer;
  - a jurada respeita a confissão.
- **Ninguém ganha a bolsa na Parte 1.** O destino dela fica em aberto e soma tensão à Parte 2: Pêssego ainda pode
  vencer.

**Produção:**
- cinco personagens e dez clipes custam mais que um teste com dois personagens;
- em troca, permitem testar relações, identidade visual e mais de um locutor.
- A escolha do elenco é de Coletex; nada foi reduzido.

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
| Projeto vazio já existe | Interface: Novo projeto → **“Projeto vazio”** (`NewProject.tsx`, `createEmpty`); API `POST /api/projects` | Ótimo ponto de partida, e a Biblioteca já pode ser cadastrada. Mas ele nasce **sem cenas e sem falas**. A lacuna está em criar cenas e falas planejadas e montar sem vídeo original (corrigido na revisão 2: a 1ª versão dizia “só pela API”) |
| Roteiro de produção exige cena | `POST /api/blocks/{block_id}/prompt` | Sem cena, sem roteiro, pacote ou fila do Flow |
| Derivar copia cenas, tempos e mídia de origem | `adaptation/derive.py` | Útil para adaptação, não para obra autoral |
| Exportação final no estúdio | Pendência 1 dos aprendizados; o piloto 06–08 foi montado por scripts externos | A entrega final ainda depende de etapa futura |

### 3.2 Operações disponíveis hoje

| Para o piloto autoral | Interface | MCP |
|---|---|---|
| Criar projeto | Sim: vídeo, link, pacote ou **projeto vazio** | Não há |
| Criar cenas pelo roteiro | Não há | Não há |
| Falas planejadas com locutor | Só editar falas vindas da transcrição | Não há |
| Personagens e cenários na Biblioteca | Sim (criar item, aparências, imagens enviadas por Coletex) | `propose_library_item` exige frame do vídeo como evidência e cenas |
| Ficha dramática | Sim | `propose_character_profile` (personagem já cadastrado) |
| Sinopse | Sim (REST e abertura do Roteiro) | Só leitura (`get_story_synopsis`) |
| Roteiro por cena e pacote para o Flow | Sim, se houver cena | `propose_prompt_revision` só sobre roteiro existente |
| Montagem e final | Sim, se houver vídeo original | Não há |

### 3.3 Caminhos

- **A. Derivar da referência:** não recomendado. O piloto herdaria as 20 cenas e os 96 s da referência, e o áudio
  dela; seria uma adaptação, não uma obra autoral.
- **B. Vídeo-guia importado como “original”:** só como ensaio. Passa um falso original adiante e depende de passos
  manuais.
- **C. Projeto autoral nativo (recomendado):** o percurso inteiro está em 3.4–3.8. É implementação própria, em
  worktree, com ensaio em cópia antes de qualquer aplicação.

### 3.4 Percurso de ponta a ponta (caminho C)

1. **Proposta da história:** pela interface ou pelo agente (MCP).
2. **Decisão de Coletex na interface:** a proposta aprovada **cria** as cenas e as falas planejadas.
3. **Biblioteca e referências:** personagens, cenários, aparências e imagens enviadas por Coletex, sem frame de vídeo.
4. **Fluxo que já existe:**
   - roteiro de produção por cena, a partir dos campos do roteiro autoral;
   - Quadro A;
   - pacotes e fila do Flow.
5. **Revisão do resultado:** imagem, voz e sincronia, nas telas que já existem (cena, Produção, Esteira).
6. **Montagem sem vídeo original,** com o áudio dos vídeos gerados.
7. **Exportação final no estúdio.** O piloto só está concluído de ponta a ponta com esta etapa.

### 3.5 Entrada pela interface e pelo MCP

**Interface** (no projeto vazio), uma seção “Roteiro autoral” na página Roteiro, reaproveitando a abertura e a
tabela já aprovadas:
- **A história:** frase, sinopse e elenco (itens da Biblioteca).
- **As cenas:**
  - onde, o que acontece, começa e termina, atuação, objetos;
  - falas com locutor e tempo planejado;
  - duração planejada.
- **Revisões:** salvar cria uma revisão em proposta; aprovar exige as fontes atuais. É o mesmo padrão da sinopse e
  das fichas, com FD1/FD2: revisão, estado e decisão.
- **Ao aprovar,** o estúdio cria as cenas e as falas planejadas daquela revisão. Mudanças posteriores geram revisão
  nova e marcam como desatualizados os roteiros de produção afetados. Nada é recriado em silêncio.

**MCP** (o agente propõe; não há ferramenta de aprovar):
- **`get_authored_script`:** leitura das revisões, do estado e das fontes.
- **`propose_authored_script`:** história, cenas e falas, com `expected_revision` e as fontes lidas.
- **`propose_library_item` sem frame:** aceitar proposta de item com descrição e imagens que Coletex já enviou (por id
  de asset), marcada como “proposto”. Hoje a ferramenta exige frame do vídeo e cenas.
- **`propose_story_synopsis`:** já prevista no recorte de 04/10.
- **O que já serve:** `propose_character_profile` e `propose_prompt_revision` funcionam sobre as cenas criadas.

### 3.6 “Fonte planejada”: validação

**O contrato atual de `source_media` é de arquivo físico:**
- `relative_path`, `mime_type`, `storage` e `availability` são obrigatórios;
- os papéis são só `original` e `compat_copy`;
- **16 módulos** o consultam: player e cópia compatível (`media/compat.py`), análise (`analysis/*`), frames e
  `get_frame` (MCP), pacote de revisão (`exports/storyboard.py`), pacote de análise, Biblioteca (recortes), derivação
  e cópia da adaptação, Workspace (disponibilidade do arquivo) e montagem (`original_media`).

| Opção | Avaliação |
|---|---|
| 1. Linha em `source_media` sem arquivo, com papel “planejada” | **Rejeitada.** Satisfaz a chave obrigatória, mas os consumidores tratariam a linha como arquivo: disponibilidade “ausente”, player e cópia compatível falhando, análise disparável, e `original_media` deixando a montagem procurar um áudio que não existe. Seria fingir um vídeo. |
| 2. **Origem planejada própria** (recomendada) | Tabela `planned_sources` (projeto, revisão do roteiro autoral, duração = soma planejada). Cenas e falas referenciam **ou** `source_media_id` **ou** `planned_source_id`, com uma regra de banco de **exatamente um**. Os tempos passam a ser “tempo da obra” (sequência planejada). As falas ganham a origem “roteiro”, distinta de “transcrição”. Exige migração com reconstrução das duas tabelas no SQLite, num worktree |
| 3. Tabelas separadas só para a obra autoral | **Rejeitada.** Duplicaria roteiros de produção, pacotes, fila e Esteira, que dependem das cenas atuais |

**Consumidores a ajustar na opção 2** (cada um com teste próprio):
- **Workspace:** mostra “obra autoral, sem vídeo”, sem aviso de mídia ausente.
- **Cenas:** dividir e unir funcionam pela duração planejada.
- **Análise:** desligada para a origem planejada.
- **Frames:** o MCP não oferece frames de vídeo; o Quadro A vem da geração.
- **Pacote de revisão:** sai sem mídia.
- **Derivação:** recusa a origem planejada.
- **Montagem:** ramo próprio (3.7).
- **Regressão geral:** em nenhum caminho o estúdio tenta abrir um arquivo da origem planejada.

### 3.7 Montagem sem vídeo original, com o áudio dos vídeos gerados

**A linha do tempo da obra autoral:**
- **Ordem e duração:** as cenas em ordem, cada uma com a duração planejada.
- **Imagem:** o vídeo aprovado da cena.
- **Áudio:** o **áudio do próprio vídeo gerado** (a política “preserve” de hoje passa a ser o padrão). Não há trilha
  original. Trilha musical é opcional e fica para depois.

**Avisos e conflitos** (as regras atuais, com áudio gerado):
- vídeo menor que a cena: lacuna (conflito, como hoje);
- vídeo maior: corte no fim da cena. Se a fala gerada passa desse ponto (`speech_end_us` do resultado), é conflito
  “fala cortada”;
- vídeo sem áudio, numa cena com fala planejada: conflito.

**Voz:**
- no primeiro teste, preservar o áudio que o modelo gerou junto com o vídeo;
- trocar a voz (TTS) **não corrige** sincronia labial e seria uma etapa própria;
- a comparação com o Colab continua separada, porque ainda não está integrado.

**Saídas que já existem e são reaproveitadas:** prévia MP4, pacote para o CapCut e marcação de final, com a mesma
exigência de tudo aprovado.

### 3.8 Exportação final

- **Hoje:**
  - “final” é uma marcação da montagem, mais a prévia;
  - a entrega em 720p do piloto 06–08 foi feita por script externo (`pesquisa/piloto-06-08/montar.py`);
  - a exportação final 720p no estúdio é aprendizado de prioridade A, ainda aberto.
- **Proposta:** um MP4 final 720×1280 gerado pelo estúdio a partir da linha do tempo marcada como final, com hash,
  registro e download. Serve à novela e ao piloto.

### 3.9 Lacunas e ordem

| Fase | O quê | Por quê |
|---|---|---|
| 1. Fundação e entrada | G1 origem planejada · G2 cenas e falas planejadas · G3 entrada pela interface e pelo MCP · G4 Biblioteca sem frame · G7 sinopse pelo MCP | Sem a entrada, a criação dependeria de operações manuais externas |
| 2. Fechamento | G5 montagem sem original, com áudio gerado · G6 exportação final no estúdio | Sem elas, o piloto não chega ao fim pelo estúdio |

Cada fase segue o mesmo caminho:
1. plano próprio;
2. worktree;
3. testes;
4. ensaio numa cópia;
5. aplicação ao principal só com autorização.

## 4. Decisões para Coletex

| # | Decisão | Recomendação |
|---|---|---|
| R-1 | Aceitar (no todo ou em parte) a leitura `eb442242` na História | Revisar as falas incertas (nome Liz × Alice, “Mana”, “egoísta”) ouvindo o trecho |
| R-2 | Piloto “O bolo da mãe” como base (história, personagens, 10 cenas, ~62 s) | Ajustar o que quiser; depois, sinopse e fichas pelo fluxo de proposta |
| R-3 | Caminho de entrada | **C** (autoral nativo, seção 3.4), com plano próprio. B só como ensaio, se quiser testar antes |
| R-4 | Ordem das lacunas | **Fase 1:** G1, G2, G3, G4 e G7, fundação e entrada pela interface e pelo MCP. **Fase 2:** G5 e G6, montagem com áudio gerado e exportação final. Revisão 2: G3 e G4 subiram para a fase 1 |
