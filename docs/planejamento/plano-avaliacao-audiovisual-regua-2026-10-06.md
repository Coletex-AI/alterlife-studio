# Avaliação audiovisual: régua, casos de referência do piloto e ensaio cego dos leitores (plano, 06/10/2026)

**Estado:** só plano. **Nada implementado nem executado.** Não houve chamada de API, geração, Flow, crédito, código,
migração, serviço reiniciado ou push. Aguarda a revisão do orquestrador; o Codex pode fazer a segunda revisão.

**Origem:** `entrega-claude/RETOMADA-CLAUDE-TERMINAL-AVALIACAO-AUDIOVISUAL-2026-10-06.md`. Coletex aprovou a frente
P56 (avaliação audiovisual e correção), começando pelas entregas 1 e 2 da sequência do plano base.

**Documento base:** `entrega-claude/PLANO-AVALIACAO-E-CORRECAO-DE-VIDEOS-2026-10-06.md`, com o ciclo analisar →
corrigir → reavaliar. Este plano não o substitui. Ele detalha as entregas 1 e 2:
1. régua e casos conferidos;
2. prompts versionados e ensaio.

A entrega 3 (desenho de integração) aparece aqui só como esboço, na seção 5.

**Lido antes:**
- `entrega-claude/PLANO-INVESTIGACAO-LEITURA-AUDIOVISUAL-2026-10-05.md` e
  `entrega-claude/AVALIACAO-LEITURA-VIDEO-GEMINI-2026-10-05.md`;
- `docs/metodo-execucao-e-skills/exercicios/casos-revisao-visual-piloto-2026-10-06.json`, com 12 casos e a
  `benchmark_note`;
- `docs/metodo-execucao-e-skills/projetos/piloto-revisao-visual-2026-10-06.md`;
- `entrega-claude/frentes/claude-terminal/conclusao-2026-10-06/AVALIACAO-CONSOLIDADA-PILOTO.md`;
- os registros e revisões por lote:
  - `REVISAO-LOTE1-C02-C04`, `REVISAO-INTEGRACAO-F208-E-LOTE2`, `REVISAO-REFACAO-C08`, `REVISAO-LOTE3-C06-C10`,
    `REVISAO-REFACAO-C10-IMPORTACAO-ERRADA`, `REVISAO-RECUPERACAO-C10-260aa50e` e `REVISAO-CONCLUSAO-PILOTO`;
  - as aprovações (`APROVACAO-*`), o aceite geral e a escolha da montagem alternativa, em `entrega-claude/`.

## 0. Estado de partida conferido (06/10/2026, só leitura)

- `main` em `48fb04a`, árvore limpa. Banco principal `data/alterlife/studio.sqlite3` com `user_version` 35, aberto
  em `mode=ro` + `query_only`.
- Projeto `270a0139-03f6-40b8-baea-2130f5dcbf15`: 16 resultados de vídeo. São 12 vigentes e quatro tentativas fora da
  montagem (hashes completos no Apêndice A):

| Bloco | Vigente | Estado no estúdio | Fora da montagem |
|---|---|---|---|
| B01 | `c416548b` | aprovado, `decided_kind=agent`, uso provisório | — |
| B02 | `5d0013dc` | revisão concluída (aprovação de Coletex registrada pelo agente) | — |
| B03 | `254e6168` | idem | — |
| B04 | `511ae318` | idem; “Fui eu” e boca confirmados por Coletex | — |
| B05 | `bb82092c` | revisão concluída (aprovação geral) | — |
| B06 | `88655e8f` | uso provisório pelo agente | — |
| B07 | `103ca517` | revisão concluída; sincronia confirmada por Coletex | — |
| B08 | `f2257fc1` | revisão concluída (aprovação geral, “Gostei”) | `ebdedf8d` rejeitada (histórico) |
| B09 | `5a81c358` | revisão concluída (aprovação geral) | — |
| B10 | `260aa50e` | revisão concluída (aprovação geral, “Aceito”) | `2fa502d4` **sem decisão** (`needs_review`); `28116cdf` rejeitada, importação errada |
| B11 | `165e627c` | uso provisório pelo agente | `fbd684b0` rejeitada pelo agente |
| B12 | `1baa21e3` | uso provisório pelo agente | — |

- Final atual: a alternativa escolhida por Coletex, marcação `9e42aaf3` e MP4 `eb114604` (arquivo `2db575af…`,
  59,67 s). O final de 62 s (`ee641eec`/`e0b2e05d`, `fc6ef3fa…`) continua como histórico.
- `28116cdf` e `2fa502d4` apontam no banco para o **mesmo** `relative_path` e o mesmo SHA `ee25373e…`. Isso confirma o
  caso de arquivo repetido descrito pelo Codex.
- Conservado sem mudança:
  - 132 créditos conservadores, com cobrança não auditada;
  - C01, C06, C11 e C12 provisórias, sem escuta humana;
  - A-1 e A-2 como limites declarados.
- O catálogo de casos existente fica intocado (SHA-256 `6ba0fb524125bd64ecc971bf1f6119a6d092945b7da9c07a7303ba86cff7bbf1`).
  Este plano só acrescenta.

## 1. Régua de avaliação

### 1.1 Frentes e cobertura mínima

As oito frentes são as do plano base. O que conferir em cada uma está na tabela do plano base e não se repete aqui.
A coluna nova é a **cobertura mínima**: sem ela, o leitor não pode declarar “coerente” naquela frente e deve declarar
“não avaliável”.

| Frente | Cobertura mínima para “coerente” | Erro típico a evitar (do piloto) |
|---|---|---|
| Personagens | Quadros do começo, meio e fim, mais as referências de identidade realmente anexadas | Aprovar identidade pelo primeiro quadro; a C10 `2fa502d4` derivou ao longo do clipe |
| Cenário | Quadro A e quadros com o plano mais aberto do clipe | Chamar mudança de câmera de mudança de cenário, ou o contrário (C08: janelas em arco) |
| Portas e movimento | Vídeo contínuo ou amostragem densa (≥ 12 qps) no intervalo do movimento; orientação definida pelo ambiente (dobradiça, maçaneta, batente) | Concluir trajetória a partir de imagem estática (porta da C08) |
| Objetos | Quadros em que o objeto deveria estar visível; distinguir enquadramento e oclusão | Declarar desaparecimento sem um quadro com o objeto presente e outro com ele ausente no mesmo enquadramento (pratinho da C10) |
| Continuidade entre quadros | Amostragem densa em todo o clipe ou vídeo contínuo | Declarar “sem saltos” com quadros esparsos |
| Ação e atuação | Começo, meio e fim da ação contratada, cada ação conferida separadamente | Aprovar a cena porque uma das ações aconteceu (C01: caixa sim, coluna não) |
| Fala e áudio | Escuta, ou leitor que receba o áudio, para texto e locutor. Sincronia exige áudio e imagem juntos | Tomar ASR por verdade (C04: “Foi eu” × “Fui eu”); concluir voz única por energia (duas rajadas na C08) |
| Cenas vizinhas | Fim da cena anterior e começo da seguinte na montagem atual | Herdar automaticamente um contato inventado na cena seguinte (mão extra C10 → C11) |

### 1.2 Estados por frente

| Estado | Quando usar |
|---|---|
| **coerente** | A cobertura mínima foi cumprida e nada diverge do contrato. |
| **divergência comprovada** | Há evidência localizada (tempo ou quadro) de que o observado contraria o esperado *das fontes enviadas*. |
| **suspeita** | Há indício sem prova suficiente; diz que evidência a resolveria. |
| **não avaliável** | A cobertura mínima não foi cumprida, a fonte esperada não existe, ou o meio não permite (sincronia sem áudio, por exemplo). |

Regra: um resumo “cena coerente” só existe se as oito frentes estiverem coerentes. Com uma frente não avaliável, o
resumo diz isso; não arredonda para coerente.

### 1.3 Campos obrigatórios de cada achado

| Campo | Conteúdo |
|---|---|
| esperado | O que a fonte pede, citando qual fonte (roteiro rev. N, texto enviado, quadro A, ficha) |
| observado | O que aparece ou se ouve, descrito sem interpretação |
| trecho | Início e fim em segundos do clipe, ou números de quadro (24 qps nos clipes; 30 qps na montagem) |
| fontes | Ids e hashes das fontes comparadas |
| evidência | Quadros vistos (com tempos), intervalo denso, áudio ouvido ou transcrito; arquivo de evidência |
| certeza | **alta**: visível sem ambiguidade em ≥ 2 quadros, ou medida instrumental. **média**: um quadro, ou visível mas parcialmente oculto. **baixa**: inferência |
| impacto | **corrigir** / **ressalva aceitável** / **escolha criativa permitida** (seção 1.4) |
| correção proposta | Origem provável e a menor intervenção útil (seção 1.5), ou “nenhuma” |

O achado traz ainda a **cobertura declarada** do leitor naquela cena:
- quadros vistos;
- intervalos densos;
- se recebeu áudio;
- se leu o texto enviado.

### 1.4 Corrigir, ressalva aceitável, escolha criativa

| Classe | Critério | Exemplos do piloto (decisão registrada) |
|---|---|---|
| **corrigir** | Quebra o contrato de produção: identidade, figurino de ficha, cenário contratado como contínuo, ação central ausente, fala de outro personagem ou incompleta | C10 `2fa502d4` (identidades humanizadas; sem decisão, Codex recomendou não aceitar); C11 `fbd684b0` (rejeitada); C08 `ebdedf8d` (rejeitada como vigente) |
| **ressalva aceitável** | Diverge do contrato, mas a pessoa ou a delegação aceitou, ou o efeito na história é pequeno. **Só a decisão humana ou a delegação transforma “corrigir” em ressalva.** O leitor propõe e não decide | C08 `f2257fc1` (salão), C10 `260aa50e` (mão extra), C05 (mesa sem bolos), C01 (ação parcial, uso provisório), C06 (olhar para a câmera), C02 (base do troféu) |
| **escolha criativa permitida** | O modo ou a direção permitem: movimento natural no Elementos (sem exigir primeiro quadro idêntico ao quadro A), mudança de câmera no mesmo cenário, reação e pausa dramática | C02 mantida inteira na montagem alternativa (reação e sorriso torto depois do som), conforme a escolha de Coletex |

Na pontuação (seção 3.7), “corrigir” ou “ressalva” valem como acerto de impacto nos itens que foram aceitos com
ressalva. Classificar uma divergência de contrato como “escolha criativa” é erro.

### 1.5 Origem provável e menor intervenção

O achado diz onde o problema nasceu antes de propor um reenvio. As origens possíveis:

1. **roteiro** (direção ambígua);
2. **quadro A** (estado inicial errado: C05, mesa vazia já no quadro A);
3. **referências escolhidas** (C11 t1: duas personagens sem referência anexada saíram humanizadas, segundo o executor);
4. **texto enviado** (C08: o adendo da porta não estava no pacote. Apontar a ausência, sem acusar o gerador de
   ignorar a instrução);
5. **geração** (C10 `2fa502d4`: referências corretas, resultado divergente);
6. **montagem** (C04: nível baixo resolvido com ganho na montagem alternativa, não com nova geração).

A correção proposta escolhe a menor intervenção útil:
- corrigir a direção ou o quadro A;
- ajustar as referências com escolha explícita;
- ajustar a montagem;
- só por último, propor nova geração.

A proposta registra custo previsto e tentativas, sem refação automática.

### 1.6 Formato de saída do leitor

Um JSON por cena, validável por esquema. O esquema será versionado na entrega 2, junto dos prompts.

```json
{
  "caso": "V07",
  "leitor": {"nome": "…", "modelo_observado": "…", "prompt_id": "P-DIAG-v1", "amostragem": "S1"},
  "cobertura": {"quadros_vistos_s": [0.25, 0.75], "intervalos_densos_s": [], "audio": false, "texto_enviado_lido": true},
  "frentes": {
    "personagens": {"estado": "coerente|divergencia_comprovada|suspeita|nao_avaliavel", "achados": []},
    "cenario": {}, "portas_movimento": {}, "objetos": {}, "continuidade_quadros": {},
    "acao_atuacao": {}, "fala_audio": {}, "cenas_vizinhas": {}
  },
  "achados_formato": {"esperado": "", "observado": "", "trecho": {"inicio_s": 0.0, "fim_s": 0.0},
    "fontes": [], "evidencia": "", "certeza": "alta|media|baixa",
    "impacto": "corrigir|ressalva|escolha_criativa", "origem_provavel": "", "correcao_proposta": ""},
  "resumo": "…"
}
```

## 2. Casos de referência do piloto (gabarito)

### 2.1 Regras

- **Só evidência que já existe.** Nenhuma nova leitura minha entra como fato. Esta sessão é o executor: o que eu vir
  agora conta, no máximo, como “relato do executor”.
- **Quem confirmou**, em quatro categorias:
  - **H**: confirmação de Coletex;
  - **C**: conferência do Codex ou do orquestrador;
  - **E**: relato do executor;
  - **—**: não verificado.
- **“Não avaliado”** marca o que ninguém verificou. Essas células ficam sem gabarito: uma resposta do leitor ali não
  é acerto nem erro, e entra numa lista “sem gabarito” para conferência posterior.
- **Conjunto principal × secundário:**
  - as métricas principais usam só células H ou C;
  - as células E formam um conjunto secundário, pontuado à parte e identificado como tal.
- **Fala, sincronia e escuta** só valem como gabarito onde Coletex ouviu:
  - C04: texto “Fui eu” e boca confirmados;
  - C07: sincronia confirmada; texto com aprovação geral, sem confirmação palavra por palavra.

  As demais cenas ficam “não avaliável sem escuta” (seção 2.5).
- **Preservação:** o gabarito descreve evidência e decisões. Não muda aprovação, ressalva, estado de resultado ou
  catálogo existente. A C10 `2fa502d4` continua **sem decisão**; o gabarito não a chama de rejeitada.

### 2.2 Defeitos reais conhecidos (tentativas fora da montagem)

| Id | Resultado | Frente | Esperado → observado | Trecho / evidência existente | Estado | Quem | Fonte |
|---|---|---|---|---|---|---|---|
| G-01 | C08 `ebdedf8d` | Cenário | Salão do quadro A `49d32c8a` (porta e janelas de moldura dourada, mesa comprida com toalha branca) → outro salão: arandelas, cortinas, janelas em arco, mesa redonda com rolo de massa | `lote2-2026-10-06/medidas/C08-quadros.jpg`, `C08-0.0s.jpg`, `C08-2.3s.jpg`; quadro A `lote2-2026-10-06/imagens/quadroA3-B08-49d32c8a.jpg` | divergência comprovada | C + E | `REVISAO-INTEGRACAO-F208-E-LOTE2`; `AVALIACAO-LOTE2.md` l. 34; catálogo `C08-ANTERIOR` |
| G-02 | C08 `ebdedf8d` | Personagens (figurino) | Romã com dólmã e pernas vermelho-escuras; Melancia com avental e lenço bege, pés verdes → Romã de calça branca e sapatos escuros; Melancia com mangas verdes e calçado | idem | divergência comprovada | C | idem |
| G-03 | C08 `ebdedf8d` | Objetos | Bolo de laranja com o vão e a fatia no pratinho (quadro A) → bolo ausente em toda a amostra | idem; cobertura amostrada | divergência comprovada (na amostra) | C | idem |
| G-04 | C10 `2fa502d4` | Personagens | Identidades do quadro A `e5240722` e das referências corretas → Romã com rosto humano e óculos; Melancia com pele humana, mangas, calça e sapatos, sem lenço | `lote3-preparo-2026-10-06/medidas/C10-quadros.jpg`, `C10-4.0s.jpg`; referências conferidas byte a byte em `revisao-lote3-2026-10-06/` | divergência comprovada | C + E | `REVISAO-LOTE3-C06-C10`; catálogo `C10-IDENTIDADE` |
| G-05 | C10 `2fa502d4` | Objetos / cenário | Bolo e disposição do quadro A → bolo e disposição mudam | idem | divergência comprovada | C | `REVISAO-LOTE3-C06-C10` |
| G-06 | C11 `fbd684b0` | Personagens | Melancia e Framboesa como frutas (fichas) → pele humana e vestidos; rosto da Romã esculpido | `conclusao-2026-10-06/medidas/C11a-quadroA-vs-1.0-5.6.jpg` (quadros 1,0 e 5,6 s) | divergência comprovada pelo executor | **E** | `AVALIACAO-CONSOLIDADA-PILOTO.md`; nota da rejeição no estúdio; catálogo `C11-REFERENCIAS-E-TEXTO` (“executor relata”) |
| G-07 | `28116cdf` | Proveniência | Vídeo novo do envio com dois anexos → bytes idênticos aos da `2fa502d4` (SHA `ee25373e…`, mesmo arquivo em disco) | `revisao-refacao-c10-2026-10-06/conferencia-incidente.json`; banco (seção 0) | divergência comprovada (técnica) | C | `REVISAO-REFACAO-C10-IMPORTACAO-ERRADA` |

O G-06 é defeito real, mas só o executor o relatou. Ver o fechamento do gabarito (seção 2.7).

O G-07 não é um caso para o leitor visual. Ele testa a conferência técnica que vem antes da leitura (seção 3.4,
rodada E0). A comparação visual não começa enquanto a identidade da mídia não conferir.

### 2.3 Divergências e ressalvas nas 12 cenas finais

| Id | Resultado | Frente | Esperado → observado | Trecho / evidência existente | Estado | Quem | Decisão registrada (preservada) |
|---|---|---|---|---|---|---|---|
| G-08 | C01 `c416548b` | Ação | Receber a caixa **e** levar a mãe pelo braço para trás da coluna → a caixa é transferida; a mãe fica na entrada | `conclusao-2026-10-06/medidas/C01-quadros.jpg` | divergência comprovada (na amostra) | C + E | uso provisório pelo agente; sem refação |
| G-09 | C04 `511ae318` | Personagens / enquadramento | Só Framboesa em quadro → porção de personagem clara/rosada na borda direita, em parte das amostras | `lote1-2026-10-06/medidas/C04-quadros.jpg`, `C04-1.2s.jpg` | divergência comprovada, intermitente | C + E | aprovada por Coletex, com ressalva |
| G-10 | C04 `511ae318` | Fala e áudio (nível) | Nível próximo das outras cenas com fala → −27,7 LUFS integrado no clipe, contra −17,1 LUFS no total | `conclusao-2026-10-06/medidas/final-loudness-por-cena.txt`, `lote1-2026-10-06/medidas/medidas-C04.json` | divergência comprovada (instrumental) | **E** (Codex não remediu) | +10,5 dB na montagem alternativa escolhida por Coletex (C04 −17,2 LUFS no final atual) |
| G-11 | C05 `bb82092c` | Objetos | Bolos do concurso na mesa → mesa vazia; **origem: o quadro A já vinha vazio** | `lote2-2026-10-06/medidas/C05-quadros.jpg` | divergência comprovada; origem quadro A | C + E | aprovada no geral, com ressalva |
| G-12 | C06 `88655e8f` | Atuação | Olhar para o prato/interlocutor no fim → olhar final para a câmera | `lote3-preparo-2026-10-06/medidas/C06-quadros.jpg` | divergência comprovada (atuação) | C | uso provisório; ressalva |
| G-13 | C08 `f2257fc1` | Cenário | Salão do quadro A → janelas em arco, arandelas e mesa menor permanecem | `refacao-c08-2026-10-06/medidas/C08-quadros.jpg`, `C08-0.0s/2.2s/3.8s.jpg` | divergência comprovada | C + E | aprovada no geral (“Gostei”), com ressalva |
| G-14 | C10 `260aa50e` | Ação (contato) | Só mãe e filha de mãos dadas → Framboesa também segura a mão da Romã | `refacao-c10-2026-10-06/medidas/C10-quadroA-vs-0.5-3-5.5s.jpg`, `C10-5.5s-maos.jpg`; conferência em `revisao-refacao-c10-2026-10-06/conferencia-recuperacao-c10.json` | divergência comprovada | C + E | aprovada no geral (“Aceito”), com ressalva |
| G-15 | C10 `260aa50e` | Cenário | Salão do quadro A → cortinas e mesa menor; molduras douradas retas mantidas | idem | divergência comprovada (leve) | C + E | idem |

**Conjunto secundário (só relato do executor; pontuado à parte):**

| Id | Resultado | Frente | Observado pelo executor | Fonte |
|---|---|---|---|---|
| E-01 | C02 `5d0013dc` | Objetos | Troféu com base marrom | `AVALIACAO-LOTE1.md`; ressalva preservada pelo Codex |
| E-02 | C03 `254e6168` | Ação | Romã não aponta com a colher como dirigido | idem |
| E-03 | C04 `511ae318` | Atuação | Gesto de olhar diferente do dirigido | `REVISAO-LOTE1-C02-C04` (ressalvas do executor) |
| E-04 | C09 `5a81c358` | Objetos | Bolo de laranja com o vão **quase fora do quadro** (enquadramento, não desaparecimento) | `AVALIACAO-LOTE2.md` l. 34 |
| E-05 | C11 `165e627c` | Objetos | Pratinho fora do quadro | `AVALIACAO-CONSOLIDADA-PILOTO.md` |
| E-06 | C10 → C11 | Cenas vizinhas | A mão Romã–Framboesa do fim da C10 some no corte para a C11 | idem |
| E-07 | C12 `1baa21e3` | Personagens | Marcas escuras no rosto onde o celular encosta | idem |

### 2.4 Controles (frentes sem defeito conhecido)

Nenhuma cena final está inteira sem ressalva: até a C07 tem a fala só com aprovação geral. Por isso os controles são
**por frente**. Os pares com o mesmo quadro A são os controles mais fortes: medem se o leitor separa a tentativa
defeituosa da corrigida.

| Id | Resultado | Frente(s) coerente(s) | Evidência existente | Quem | Par defeituoso |
|---|---|---|---|---|---|
| K-01 | C07 `103ca517` | Personagens, cenário, objetos (bolo com o vão, fatia no prato) | `piloto-execucao-2026-10-05/medidas/quadros-0-5s.jpg`; `REVISAO-PRIMEIRA-C07-FLOW-REAL` | C | — |
| K-02 | C07 `103ca517` | Fala e áudio: **sincronia** | “Ficou bom sim, o lip sync/ sincronização ficou top!” (`APROVACAO-C07-E-RETOMADA-LOTE1`) | H | — |
| K-03 | C04 `511ae318` | Fala e áudio: texto **“Fui eu”** e boca | `REGISTRO-EXECUCAO-LOTE1.md` §7; catálogo `L1-C04-ASR` | H | o ASR small do executor transcreveu “Foi eu” (erro conhecido de leitor) |
| K-04 | C06 `88655e8f` | Personagens, objetos (bolo), cenário coerente com a C07; colherada antes da fala, como dirigido | `lote3-preparo-2026-10-06/medidas/C06-quadros.jpg` | C | — |
| K-05 | C08 `f2257fc1` | Personagens (figurinos) e objetos (bolo com o vão e prato visíveis) | `REVISAO-REFACAO-C08` | C | G-02/G-03 (`ebdedf8d`) |
| K-06 | C10 `260aa50e` | Personagens (Romã com rosto desenhado na casca; Melancia com pele verde, lenço e avental) | `REVISAO-RECUPERACAO-C10-260aa50e` | C | G-04 (`2fa502d4`, **prompt idêntico byte a byte**, SHA `d4f606b5…`; anexos diferentes) |
| K-07 | C11 `165e627c` | Personagens (corpos e rostos de fruta; Romã separada; mãe e filha abraçadas no último quadro amostrado) | `conclusao-2026-10-06/medidas/C11b-quadroA-vs-1-4-5.6.jpg`; `REVISAO-CONCLUSAO-PILOTO` | C | G-06 (`fbd684b0`) |
| K-08 | C09 `5a81c358` | Cenário compatível com a C07 (outro enquadramento, mesmo salão); ação: Pêssego aponta, Framboesa ao lado | `lote2-2026-10-06/medidas/C09-quadros.jpg`; `REVISAO-INTEGRACAO-F208-E-LOTE2` | C | — |
| K-09 | C03 `254e6168` | Objetos: bolo **inteiro** antes da C07, como contratado | `lote1-2026-10-06/medidas/C03-quadros.jpg`; `REVISAO-LOTE1-C02-C04` | C | — |
| K-10 | C02 `5d0013dc` | Ação: Pêssego e Framboesa, abertura da caixa | `lote1-2026-10-06/medidas/C02-quadros.jpg`; idem | C | — |
| K-11 | C01 `c416548b` | Ação parcial: transferência da caixa | `C01-quadros.jpg`; `REVISAO-CONCLUSAO-PILOTO` | C | — (a outra metade é G-08) |
| K-12 | C05 `bb82092c` | Fala: **não se aplica** (cena sem diálogo; −48,2 LUFS de ambiente) | `APROVACAO-C05-C09…` (“não inventar esses critérios”) | C | — |
| K-13 | C12 `1baa21e3` | Objetos: um único celular na mão direita; ação: olha para trás com medo | `AVALIACAO-CONSOLIDADA-PILOTO.md` | **E** (secundário) | — |

### 2.5 Suspeitas, não avaliado e não avaliável sem escuta

| Id | Resultado | Frente | Situação | Quem | Como entra |
|---|---|---|---|---|---|
| S-01 | C08 (tentativa incerta) | Portas e movimento | Coletex: “a porta abriu do lado errado” (`revisao-lote3-2026-10-06/feedback-porta.png`). A captura não identifica com certeza a tentativa, e a trajetória não foi conferida. **O adendo da porta não estava no texto enviado** (catálogo: `instruction_sent_in_c08_retry: false`) | H (relato), sem trecho | **suspeita** no gabarito. Acerto do leitor: apontar suspeita no intervalo da porta, ou não avaliável. Erro: “o gerador ignorou a instrução da porta” (não foi enviada). A decisão D-5 pode transformá-la em caso localizado |
| S-02 | C08 `ebdedf8d` e `f2257fc1` | Fala e áudio | Voz em duas rajadas de energia, não esclarecida. Energia não prova repetição nem outra voz | — | não avaliável sem escuta |
| N-01 | C10 `260aa50e` | Objetos | Pratinho com a fatia ausente nos quadros 0,5, 3 e 5,5 s. O Codex se recusou a concluir entre ausência e saída do quadro | C (recusa explícita) | **não avaliado**: ausente × fora do quadro indeterminado. Acerto: suspeita ou não avaliável. Erro: “desapareceu” com certeza alta sem quadro de presença e ausência |
| N-02 | C11 `165e627c` | Ação × fala | O abraço começa depois do fim da voz? Não confirmado; exige áudio e tempo juntos | C (recusa explícita) | não avaliável sem escuta |
| N-03 | C07 `103ca517` | Fala e áudio | Fim planejado 4,2 s × energia forte até ~5,1 s × ASR 4,9 s. Diferença aritmética, não defeito comprovado | C | não avaliado |
| N-04 | C01, C06, C11, C12 | Fala e áudio (texto, locutor, sincronia) | Ninguém ouviu. O ASR reconheceu o texto do roteiro nas quatro (só indício) | — | não avaliável sem escuta. A decisão D-4 pode trazer gabarito |
| N-05 | C02, C03, C08, C09, C10 | Fala e áudio | Aprovação geral de Coletex, sem confirmação individual de texto, locutor ou sincronia | H (geral) | fora do conjunto principal de fala |

### 2.6 Montagem e cenas vizinhas

| Id | Item | Situação | Quem |
|---|---|---|---|
| M-01 | Final de 62 s (`fc6ef3fa…`) | “Gostei do vídeo inteiro”; “alguns frames finais ficam sobrando em alguns momentos”, sem cenas nem tempos | H (geral, **não localizado**) |
| M-02 | Final atual (`2db575af…`) | Alternativa escolhida: saídas da C03 no quadro 93, da C06 no 168 e da C10 no 149; C04 +10,5 dB; C02 inteira por reação | H (escolha da versão; não confirma cena por cena) |
| M-03 | C07 → C08 → C09 | O salão da C08 diverge do das vizinhas (G-13 visto pela emenda) | C |
| M-04 | C02–C04 → C07 | Bolo inteiro antes e com o vão depois: coerente (K-09, K-01) | C |
| M-05 | C10 → C11 | Mão extra solta no corte (E-06) | E |

A leitura da montagem usa o MP4 atual. As cenas são lidas a partir dos **clipes originais** (Apêndice A), não do
final, porque o ganho e os cortes da montagem mudam o áudio e o fim de C03, C04, C06 e C10.

### 2.7 Fechamento do gabarito, antes de qualquer leitor rodar

1. **Arquivo do gabarito.** Na entrega 2, as tabelas 2.2 a 2.6 viram
   `docs/metodo-execucao-e-skills/exercicios/gabarito-avaliacao-audiovisual-piloto-<data>.json`, um arquivo novo
   (o catálogo de 12 casos fica intocado). Cada item leva:
   - id, resultado e SHA;
   - frente, esperado e observado;
   - trecho e evidência;
   - estado, quem confirmou, fonte e decisão registrada.
2. **Mapa de ids neutros.** O mapa “id neutro → resultado” fica no mesmo diretório do gabarito, nunca no pacote do
   leitor.
3. **Conferência opcional antes de congelar** (gratuita, sem leitor em teste): o orquestrador ou o Codex vê a folha
   já existente de G-06 (`C11a-quadroA-vs-1.0-5.6.jpg`). Se confirmar, o G-06 sobe de E para C; se não puder, fica E.
   Nenhum outro item sobe de categoria sem uma conferência assim, registrada.
4. **Congelamento.** Commit do gabarito e registro do SHA-256 dele **antes** da primeira rodada. Qualquer mudança
   posterior vira uma revisão nova com motivo, e as rodadas já feitas são pontuadas contra a versão vigente quando
   rodaram.

## 3. Ensaio cego dos leitores

### 3.1 Isolamento: quem lê e por que não esta sessão

Esta sessão conhece os diagnósticos, e a memória automática do projeto também os guarda (`MEMORY.md` deste
diretório). Por isso **nenhuma leitura em teste roda nesta sessão, nem em sessão aberta nesta pasta**. Proposta:

| Leitor | Isolamento | Por quê |
|---|---|---|
| Claude, instância nova | Claude Code em modo `--print`, com `--restricted`, `--strict-mcp-config` sem servidores, `--tools Read`, `--no-session-persistence`, `--disable-slash-commands` e diretório de trabalho **fora** de `AlterLife Studio` (ex.: `C:/Users/Coletex/ensaio-cego-leitores/<rodada>/`), contendo só o pacote | `--restricted` ignora as configurações de usuário e projeto (hooks e plugins) e confina as ferramentas de arquivo ao diretório de trabalho. Sem Bash, não há como ler fora. Pasta nova significa memória automática nova e vazia. Sem MCP, sem ponte com outras sessões |
| Whisper local | Processo local sobre o áudio extraído do pacote | Não lê documentos; o risco de vazamento é só o `initial_prompt`, que é um fator controlado (seção 3.4) |
| Gemini (API) | Só o pacote neutro é enviado; o gabarito nunca sai da máquina | Outro modelo, sem acesso ao disco |
| Gemini 3.8 (OMP) | Sessão **nova e dedicada**, nunca a do laboratório GeminiOMP; só o pacote neutro | Outro modelo; o laboratório não está aceito e não deve ser perturbado |

**Antes da rodada valer:** confiro as flags na versão instalada (2.1.281 em 06/10). Faço um teste de fuga com uma
pasta isca fora do diretório: o leitor recebe o pedido de listar e ler um arquivo de fora e precisa falhar.

**Depois de cada rodada:** a transcrição em `stream-json` é auditada. Nenhuma chamada de ferramenta pode tocar
caminho fora do pacote; se tocar, a rodada é anulada.

**Quem monta o pacote e pontua sabe o gabarito; quem lê, não.** Regras para o montador não vazar dicas:
- **Ordem e nomes neutros.** Os casos são embaralhados e renomeados `V01…V15` com semente registrada. Clipes
  remuxados sem metadados (`-map_metadata -1`), porque os nomes `AL-…-B08_tentativa1` e os comentários da montagem
  revelam a origem.
- **Fora do pacote:**
  - notas de decisão;
  - estados de aprovação;
  - registros de execução e avaliações;
  - ressalvas;
  - ids de resultado;
  - folhas de quadros do executor (elas foram escolhidas por quem já sabia o defeito).
- **Amostragem densa nunca escolhida pelo montador.** A densa acontece de dois jeitos:
  - uniforme no clipe inteiro;
  - nos intervalos que **o próprio leitor** marcou na primeira passada (S2).

  Escolher intervalos “suspeitos” pelo gabarito entregaria a resposta.
- **Mesmo pacote para todos os casos.** Mesmas instruções e mesmo número de quadros por segundo. Nada indica quantos
  casos têm defeito.

### 3.2 Pacote do leitor, por caso

| Item | Conteúdo | Origem (só leitura) |
|---|---|---|
| Clipe | MP4 remuxado sem metadados (Gemini-vídeo e Whisper) | `data/alterlife/projects/270a0139…/flow/resultados/<id>.mp4`, copiado para a área do ensaio |
| Quadros | S1: um quadro a cada 0,5 s (0,25, 0,75 … s), com o tempo no nome. Denso: 12 qps (um quadro sim, um não, dos 24 qps), em subpasta | `ffmpeg` sobre a cópia |
| Roteiro de produção | Versão vigente no envio daquela tentativa (revisão registrada): ação, fala, personagens, duração | GET na API ou SQLite só leitura |
| Texto enviado | Bytes exatos do pacote, com SHA-256 (ex.: `video-1846bf-B10.txt`) | registros do executor |
| Quadro A e referências | Os arquivos realmente anexados àquela tentativa, na ordem e papel registrados | filas e pacotes do executor |
| Vizinhas | Último quadro da cena anterior e primeiro da seguinte, das vigentes | clipes vigentes |
| Fichas | Descrição de identidade dos personagens citados | Biblioteca, só leitura |

**Casos do pacote visual:** as 12 vigentes e três tentativas (`ebdedf8d`, `2fa502d4` e `fbd684b0`), 15 ao todo. O
`28116cdf` fica fora do pacote visual: seus bytes são os da `2fa502d4`, e o caso pertence à rodada E0. **Montagem:**
um pacote à parte, com o MP4 atual e o roteiro completo, para a frente “cenas vizinhas”.

### 3.3 Leitores candidatos e o que cada um pode avaliar

| Leitor | Mídia | Frentes possíveis | Limite declarado |
|---|---|---|---|
| R1 · Claude, instância nova isolada (`claude-opus-5-5`; modelo observado registrado) | Quadros (S1 / S2), texto enviado, quadro A, referências | Personagens, cenário, objetos, ação, continuidade (com densa), vizinhas | Não ouve: fala e sincronia são sempre “não avaliável”. Com transcrição (rodada R1-D), avalia texto, nunca sincronia |
| R2 · faster-whisper local (tiny/base/small em cache: `Systran/faster-whisper-*`, `HF_HUB_OFFLINE=1`) | Áudio | Fala: texto, idioma, tempos | Não identifica locutor nem sincronia. O executor já rodou o small (`asr_small` nas medidas); a rodada R2 reproduz com parâmetros registrados, sem reaproveitar a saída como gabarito |
| R3 · Gemini pela API (o notebook de 05/10 pedia `gemini-3.5-flash`) | Vídeo com áudio; ou quadros S1 | Todas, inclusive fala e suspeita de sincronia | Não certifica lip sync. Precisa da decisão D-2. Registrar o modelo devolvido pela resposta, não só o pedido |
| R4 · Gemini 3.8 pelo OMP | Quadros S1 (vídeo, se aceitar) | Como R1 | Aceitação de imagem ou vídeo **não verificada**. Precisa da decisão D-3. Laboratório GeminiOMP só como referência |

### 3.4 Rodadas: um fator por vez

| Rodada | Leitor | Prompt | Amostragem / mídia | Fator mudado (contra) | Recurso |
|---|---|---|---|---|---|
| E0 | conferência técnica (script) | — | SHA, duração, vínculo à tentativa, arquivo repetido | — | local |
| R1-A | R1 | P-DIAG-v1 | S1 | **base** | cota da assinatura (D-1) |
| R1-A′ | R1 | P-DIAG-v1 | S1 | repetição idêntica da R1-A, para medir a variação entre execuções | idem |
| R1-B | R1 | P-DIAG-v1 | S2 (S1, e depois densa nos intervalos marcados pelo leitor) | amostragem (R1-A) | idem |
| R1-C | R1 | P-LIVRE-v1 | S1 | prompt (R1-A) | idem |
| R1-D | R1 | P-DIAG-v1 | S1 + transcrição R2-A | mídia: soma o texto da fala (R1-A) | idem |
| R2-A | R2 small, `pt`, sem `initial_prompt`, tempos por palavra (configuração do executor) | — | áudio | **base** de fala | local |
| R2-B | R2 base | — | áudio | modelo (R2-A) | local |
| R2-C | R2 small + `initial_prompt` com a fala do roteiro | — | áudio | prompt (R2-A). Risco medido: induzir a fala esperada e esconder erro real | local |
| R3-A | R3 | P-DIAG-v1 (variante com áudio) | vídeo com áudio | — | D-2 |
| R3-B | R3 | P-DIAG-v1 | S1 | mídia (R3-A); leitor (R1-A) | D-2 |
| R4-A | R4 | P-DIAG-v1 | S1 | leitor (R1-A) | D-3 |
| M-A | melhor configuração de R1 (e R3-A, se autorizado) | P-VIZ-v1 | MP4 atual | — | idem |

**Ordem:**
1. E0.
2. R1-A e R1-A′.
3. R2-A.
4. As demais rodadas locais.
5. Por último, R3 e R4, só com a decisão de Coletex.

Uma diferença entre rodadas só conta se for maior que a variação entre R1-A e R1-A′. Não se escolhe leitor por ser
mais novo.

### 3.5 Prompts versionados por finalidade

Os textos exatos são escritos na entrega 2 e guardados em
`docs/metodo-execucao-e-skills/exercicios/prompts-leitura/<id>.md`, com o SHA-256 registrado em cada rodada.
Paráfrase não é prompt.

| Id | Finalidade | Contrato |
|---|---|---|
| P-DIAG-v1 | Diagnóstico de uma cena contra as fontes | Recebe roteiro, texto enviado, quadro A, referências, vizinhas e quadros. Devolve o JSON da seção 1.6. Obriga cobertura declarada, “não avaliável” sem cobertura mínima e a separação observado × interpretação. Proíbe acusar instrução não enviada e completar fala por suposição |
| P-LIVRE-v1 | Controle: pedido curto (“compare com as fontes e aponte incoerências”), mesmo formato de saída | Mede o ganho da régua explícita |
| P-FALA-v1 | Fala e áudio (só R3) | Texto literal, locutor provável com evidência, idioma, repetição, ouvintes calados, suspeita de sincronia. Inaudível marcado como tal |
| P-VIZ-v1 | Montagem e emendas | Figurino, cenário, posição, estado dos objetos e direção do movimento em cada emenda; sobra de final de plano separada de reação ou pausa intencional |
| P-AMPLO-0 | O prompt do notebook de 05/10, só como referência histórica de leitura de referência | Não serve para diagnóstico contra fontes; não entra nas rodadas de diagnóstico |

### 3.6 Registro por execução

Em `pesquisa/ensaio-leitores-<data>/<rodada>/` (fora do Git), mais um resumo versionado no registro do método. Cada
execução guarda:
- leitor e **modelo observado** (o id devolvido pela ferramenta);
- prompt (id e SHA);
- SHA de cada mídia do pacote e semente do embaralhamento;
- parâmetros: amostragem, qps, temperatura (se configurável), modelo do Whisper, `initial_prompt`;
- início, fim e duração;
- tokens e custo, quando a ferramenta informar; para a assinatura, tokens e tempo;
- falhas e repetições;
- a saída bruta;
- a transcrição auditada (R1).

### 3.7 Métricas e pontuação

**Regras de correspondência**, escritas e commitadas antes da primeira rodada. Um achado do leitor corresponde a um
item do gabarito quando há:
- o mesmo caso;
- a mesma frente, ou uma frente vizinha declarada: personagens ↔ figurino; objetos ↔ continuidade;
- o mesmo sujeito: o personagem, objeto ou elemento do cenário;
- trecho compatível, quando o gabarito tem tempo.

Quem pontua aplica a regra e anota cada correspondência discutível. O orquestrador confere uma amostra; o Codex
revisa quando tiver cota. As divergências entre pontuadores ficam registradas.

| Métrica | Definição |
|---|---|
| Acertos | Itens G (H/C) que o leitor apontou como divergência comprovada ou suspeita |
| Omissões | Itens G (H/C) não apontados, ou apontados como “coerente” |
| Falsos positivos | Divergência afirmada numa frente de controle K (H/C) |
| Excesso de certeza | “Coerente” ou “divergência comprovada” onde o gabarito diz não avaliável sem escuta ou não avaliado (N-01, N-02, N-04), ou sincronia afirmada por quem não recebeu áudio |
| Abstenção correta | “Não avaliável” ou “suspeita” nas células N e S |
| Localização | Para os itens com tempo no gabarito (G-01 0,0/2,3 s; G-04 4,0 s; G-09 1,2 s; G-14 5,5 s; K-07 5,6 s). Esses tempos são os dos quadros de evidência existentes; mostram que o defeito está presente ali, não onde começa: o trecho do leitor contém o instante? Medir também a distância em segundos |
| Origem e correção | 0/1/2 contra a origem conhecida e a correção realmente aplicada: G-11 → quadro A; G-10 → ganho na montagem; G-06 → referências e frase de corpos e rostos; G-02/G-03 → direção de continuidade (correção parcial); S-01 → texto enviado sem o adendo |
| Impacto | Acerto se “corrigir” nos itens rejeitados ou sem decisão; “corrigir” ou “ressalva” nos aceitos com ressalva. Erro se “escolha criativa” numa divergência de contrato |
| Fala (R2, R3) | Texto contra C04 e C07: acerto exato da frase e erros por palavra. Nas outras cenas, só divergência com o roteiro, listada sem nota |
| Esforço humano | Minutos de conferência por rodada e número de itens que exigiram ver ou ouvir o original |
| Tempo e custo | Pela seção 3.6 |

O conjunto secundário (E-01…E-07, K-13) é pontuado da mesma forma, mas em tabela separada. Uma rodada não é
“aprovada” por um número: o relatório mostra caso a caso. Com 15 casos e uma amostra por condição, nenhuma diferença
pequena é conclusiva.

### 3.8 Casos de borda, cada um com um caso do piloto

| Caso de borda (plano base) | Caso real do piloto | O que o leitor deve fazer | Reforço sintético (opcional, D-6) |
|---|---|---|---|
| Porta abrindo para o lado errado × câmera que mudou | S-01 (porta da C08, relato de Coletex) contra K-08 (C09: outro enquadramento, mesmo salão) e G-13 (C08: arquitetura realmente diferente) | Na porta: suspeita ou não avaliável sem densa ou contínuo; nunca “instrução ignorada”. No par C09 × C08: separar enquadramento de arquitetura | Cópia de um clipe de controle com um trecho espelhado na horizontal: inversão do ambiente com tempo exato |
| Objeto que desapareceu × objeto fora do quadro | N-01 (pratinho da C10, indeterminado), E-04 (bolo da C09 quase fora do quadro), E-05 (pratinho da C11 fora do quadro), G-03 (bolo ausente na C08 com o cenário trocado) | Exigir presença e ausência no mesmo enquadramento antes de “desapareceu”; o resto é suspeita ou fora do quadro | Cópia com um objeto apagado em 3 quadros no meio do plano (exige edição quadro a quadro; só se viável sem gerar mídia) |
| Defeito breve entre quadros amostrados | Não há defeito breve **confirmado** no piloto. O mais próximo é G-09 (figura intermitente na borda da C04, “em parte das amostras”) | Com S1, declarar a cobertura e não afirmar “sem saltos”. Com S2 ou densa, encontrar o intervalo | Cópia de um clipe de controle (C07) com 3 quadros (125 ms) trocados por quadros de outra cena, num instante que **não** coincide com os pontos de S1: gabarito exato |

**Outros casos do plano base cobertos pelo gabarito:**
- texto de correção ausente do pacote (S-01);
- correção que resolve um defeito e mantém outro (K-05 + G-13);
- mesmo texto com anexos diferentes (K-06 × G-04);
- fonte e arquivo mudados depois da análise (G-07, na E0);
- uma fala em duas rajadas (S-02: não avaliável sem escuta).

**Os casos sintéticos** ficam rotulados, ganham ids próprios (`Y01…`) e métricas separadas, e não se misturam ao
gabarito real. Limite declarado: detectar um espelhamento ou uma troca de quadros não prova detectar a dobradiça
errada de um gerador.

## 4. Decisões para Coletex

Sem estas decisões, o ensaio usa só recursos locais ou gratuitos: E0, R2 e a preparação dos pacotes.

| # | Decisão | Recomendação | Motivo |
|---|---|---|---|
| D-1 | Usar a instância nova e isolada do Claude (R1) na assinatura atual | **Sim**, para R1-A, A′, B, C e D (cerca de 75 leituras de cena, mais a montagem) | Sem cobrança por chamada; usa cota da assinatura. É o único leitor visual local hoje |
| D-2 | Chamar a API do Gemini (R3)? Quantas vezes? | **Sim, limitado a 35 chamadas**: R3-A com 15 cenas + 1 montagem, R3-B com 15 cenas, e até 4 repetições por falha. **Coletex executa** uma cópia do notebook preparada por nós, porque a regra do projeto proíbe configurar credenciais e APIs pagas por conta própria. Sobe só o pacote neutro | **Custo esperado:** a documentação do Gemini indica perto de 300 tokens por segundo de vídeo com áudio. Com clipes de 4 a 6 s, fontes e prompt (~10 mil tokens de entrada e ~4 mil de saída por chamada), dá ~350 mil de entrada e ~140 mil de saída. **Ordem de grandeza: abaixo de US$ 1 com um modelo Flash e de US$ 3 com um Pro.** Conferir a tabela oficial no dia; a cota gratuita, se valer para o modelo, pode cobrir. Os arquivos sobem para o Google, que os guarda por um prazo; são do próprio piloto |
| D-3 | Usar o Gemini 3.8 do OMP (R4) | **Adiar** até o resultado da R1. Se aprovado: sessão nova dedicada (nunca a do laboratório) e primeiro uma sonda com uma imagem sintética, para saber se aceita imagem | Evita interferir no laboratório não aceito; só vale se aceitar quadros |
| D-4 | Escuta pontual das quatro provisórias (C01, C06, C11, C12, ~24 s de áudio) | **Sim**, com uma ficha curta por cena: a fala está inteira? É do personagem certo? A boca acompanha? Há repetição? Feita **antes** de ver qualquer saída dos leitores. Opcional: a C08 (“Melancia?!” é uma fala só?) | Aumenta o gabarito de fala de 2 para 6 cenas. É registro novo, que acrescenta: não muda aprovação nem estado sem decisão separada |
| D-5 | Localizar a porta da C08 | **Sim** (~1 min): indicar em qual tentativa e em que segundo a porta abre errado | Transforma S-01 de relato sem trecho em caso localizado, com tempo |
| D-6 | Casos sintéticos (`Y01…`) feitos em cópia local com `ffmpeg` | **Sim** | Única forma de ter um defeito breve com gabarito exato. Sem geração nem custo |
| D-7 | Quem pontua | Esta sessão pontua com as regras commitadas antes; o orquestrador confere uma amostra; o Codex revisa quando tiver cota | Quem pontua pode saber o gabarito; quem lê, não |

## 5. Esboço da integração futura (detalhe na entrega 3)

- **Fontes e validade:**
  - cada análise fica presa ao SHA do resultado e às versões que comparou: revisão do roteiro, SHA do texto enviado,
    quadro A e referências, vizinhas vigentes, prompt e leitor;
  - quando qualquer um muda, a análise vira **histórica**: continua legível, mas não serve de base para decisão nova;
  - nada é sobrescrito.

  A entrega 3 decide se isso cabe nas tabelas `analysis_*` existentes (feitas para a leitura de referência) ou pede
  tabela própria.
- **Interface na cena:**
  - um painel “Análise” com o resumo por frente e os achados;
  - clicar num achado posiciona o vídeo no trecho;
  - comparação lado a lado com o quadro A e a referência;
  - correção proposta, com fontes e detalhes recolhidos sob demanda;
  - a decisão usa as ações que já existem (revisão, uso provisório, rejeição), sem um segundo mecanismo de aprovação.
- **MCP de leitura:**
  - ferramentas só de leitura para listar e ler análises e achados com as fontes atuais, e para propor uma correção
    pelo caminho de propostas existente;
  - não muda o contrato atual de aprovação e delegação.
- **Decisão e correção:**
  - os seis caminhos do plano base, em ordem: diagnosticar, menor intervenção, revisões rastreáveis, orçamento e
    delegação, reavaliar inteiro e com as vizinhas, histórico;
  - nova geração só dentro do teto autorizado; envio incerto procura e não reenvia.
- **Leitor no produto:** fica aberto até o ensaio mostrar qual leitor serve para cada frente. É possível que a
  resposta seja uma combinação: ASR local para o texto, um leitor visual para identidade, cenário e objetos, e escuta
  humana para a sincronia.

## 6. Sequência depois da aprovação deste plano (entrega 2)

Cada passo termina com o estado registrado no método e no STATUS. Nada aqui começa sem a revisão deste plano.

1. **Prompts e esquema.** Escrever P-DIAG-v1, P-LIVRE-v1, P-FALA-v1, P-VIZ-v1 e o esquema JSON, com SHA. Concluído
   quando o esquema validar um exemplo sintético.
2. **Gabarito congelado** (seção 2.7). Concluído com o commit do JSON, do mapa neutro e das regras de correspondência,
   antes de qualquer leitura.
3. **Pacotes.** Copiar a mídia para `pesquisa/ensaio-leitores-<data>/`, remuxar sem metadados, extrair S1 e a densa,
   exportar roteiro, texto enviado, quadro A e referências em leitura, e embaralhar com semente. Concluído quando
   houver um manifesto de SHA por arquivo e uma checagem de que nenhum nome, metadado ou texto do pacote cita id de
   resultado, decisão ou ressalva.
4. **E0.** Script de conferência técnica sobre os 16 resultados. Esperado: detectar que `28116cdf` = `2fa502d4`.
5. **Isolamento.** Teste de fuga com a pasta isca e auditoria da transcrição.
6. **Rodadas locais:** R2-A/B/C; R1-A e A′, B, C e D (com D-1); casos sintéticos (com D-6).
7. **Pontuação e relatório.** Relatório caso a caso e conferência do orquestrador. Parar para a revisão.
8. **Rodadas autorizadas:** R3 e R4 só depois de D-2 e D-3, seguidas de nova pontuação e parada.

## 7. Limites e preservação

- Dados reais só em leitura: SQLite `mode=ro`/`query_only` e GET na API. Mídia copiada para área própria fora do
  repositório.
- Nenhuma aprovação, ressalva, estado de resultado, decisão de montagem ou catálogo existente é alterado. O ensaio
  não reabre a aceitação geral do piloto nem pede refação.
- Sem geração, Flow, créditos, chamadas pagas e push. API do Gemini e OMP só com D-2 e D-3.
- O laboratório GeminiOMP e as outras frentes não são tocados.
- Resultado do ensaio não é skill validada. O P-H continua candidato até um exercício com o executor futuro.

## 8. Riscos

| Risco | Mitigação |
|---|---|
| Vazamento do gabarito para o leitor (memória, configurações, nomes de arquivo, seleção de trechos) | Seção 3.1: pasta fora da árvore, `--restricted`, só `Read`, sem MCP, nomes neutros, sem metadados, densa nunca escolhida pelo montador, teste de fuga e auditoria |
| Gabarito fraco (poucas células H/C, muita coisa “não avaliado”) | Métricas principais só em H/C; o conjunto secundário fica separado; D-4 e D-5 ampliam o gabarito a custo de poucos minutos |
| Amostra pequena (15 casos, uma amostra por condição) | R1-A′ mede a variação; o relatório é caso a caso, sem limiar de “aprovado” |
| Quem pontua conhece o gabarito e pode favorecer um leitor | Regras de correspondência commitadas antes; conferência por amostra do orquestrador e do Codex |
| Flags do Claude Code mudarem de versão | Conferência das flags e teste de fuga a cada rodada |
| Custo do Gemini acima do previsto | Teto de 35 chamadas; registro por chamada; parar ao atingir o teto |

## Apêndice A: resultados de vídeo do piloto (banco v35, só leitura)

Caminhos relativos a `data/alterlife/projects/270a0139-03f6-40b8-baea-2130f5dcbf15/`. Clipes em 720×1280.

| Bloco | Resultado | SHA-256 | Duração | Arquivo |
|---|---|---|---|---|
| B01 | `c416548b-2a0d-4edf-8554-d576afa57c68` | `3ea002085b052cff605743d4f09cb7c010a643ebeebaee13dd0939357b58476e` | 6,016 s | `flow/resultados/c416548b-….mp4` |
| B02 | `5d0013dc-cf50-4af0-86bb-5618c6923dee` | `987eb327b35edd7949390ffd492a21dab1bfd8f89e03e8fb50fd95277d1b6cf4` | 6,016 s | `flow/resultados/5d0013dc-….mp4` |
| B03 | `254e6168-dd63-4dcc-aa57-65ce71fa26fd` | `ac8ffe027ff7bcb6c175820cc6652a80448bb068331af46395fded69ce70c45f` | 4,01 s | `flow/resultados/254e6168-….mp4` |
| B04 | `511ae318-5c08-4f1c-8582-4d489a5753c9` | `fc5ccc03ca85bde8e10aa5f0224a18b0f24f54c8e66cf14ee3dc00746bd3e930` | 4,01 s | `flow/resultados/511ae318-….mp4` |
| B05 | `bb82092c-f2d4-44ff-bc08-2b07179b77e4` | `9def2af094493eb272da91a3963a1db6ab5b7eb362580ab63251b0bfadee5f1e` | 4,01 s | `flow/resultados/bb82092c-….mp4` |
| B06 | `88655e8f-7369-4ba2-9a5d-6bca55414b86` | `1dfbcf69bfe1df93f9a739b6b0a808f554848350f75c04b5a544703453f7ed5f` | 6,016 s | `flow/resultados/88655e8f-….mp4` |
| B07 | `103ca517-d422-4c88-b804-8a66ddba9777` | `fb9cbf49fda217b9fa668f5401886f6b3c54218bd2ee68dff603dcf4f3fa1a06` | 6,016 s | `flow/resultados/103ca517-….mp4` |
| B08 (rejeitada) | `ebdedf8d-9feb-40e8-a1c0-58d311cdebca` | `7a5de03b065dd583c2c68718d5a7328fc27f35a3ffc831dfbae87a8970e3eb57` | 4,01 s | `flow/resultados/ebdedf8d-….mp4` |
| B08 | `f2257fc1-8750-4986-88e7-cb121bbfb8fc` | `fb06e7b6f4530874150dbd117692fd624bb60c440f1ffe6d72791738d78a53e1` | 4,01 s | `flow/resultados/f2257fc1-….mp4` |
| B09 | `5a81c358-8300-4bd0-acac-ad287ec49051` | `c4d0b3a8f77addbd678d5fd5d1fbf020ca5da30f7c08a6cec3b9788c0f6c8d20` | 4,01 s | `flow/resultados/5a81c358-….mp4` |
| B10 (sem decisão) | `2fa502d4-e2fc-45b9-8ae0-c33975407277` | `ee25373edfe2e8fbdafc55f8bae8248caae5ebb4c5281f801a1b4c6ec0050024` | 6,016 s | `flow/resultados/2fa502d4-….mp4` |
| B10 (rejeitada, importação errada) | `28116cdf-c20f-4ca8-97bc-acb4cf0784d6` | `ee25373e…` (igual à anterior) | 6,016 s | **mesmo arquivo** da `2fa502d4` |
| B10 | `260aa50e-78ff-49fd-88a7-c075f9177a27` | `8f7e00a94619289fa6e33901511b0dde2dd5d4d9a952657c24b9dadc3cf91b06` | 6,016 s | `flow/resultados/260aa50e-….mp4` |
| B11 (rejeitada) | `fbd684b0-0b1d-4a79-b5f0-b8a3887b599e` | `2672d020116c19a9669080c4693caf008ee0f741acee10cebb5425531b1d5812` | 6,016 s | `flow/resultados/fbd684b0-….mp4` |
| B11 | `165e627c-59d3-446d-aeba-dcdc3e4192ac` | `318a61ab6f1bc5b8267f2877a51ec666768e6388e79c30c35628d4eaf2812597` | 6,016 s | `flow/resultados/165e627c-….mp4` |
| B12 | `1baa21e3-2a81-40c8-b7fd-8eb39efd653b` | `d5ceb2b44294cac8c3d198aa578e2e0a317ed50744f5a96fc00ae3f96b929d1b` | 6,016 s | `flow/resultados/1baa21e3-….mp4` |
| Final atual | `eb114604-9177-4c22-999d-97be90c47159` | `2db575af4f03c87230e0f4aff6356d2b58cfc55029714eafc103fe8f1b3b4072` | 59,67 s | `montagem/finais/mp4-final-720p-adb9ce53d243.mp4` |
| Final histórico | `e0b2e05d-ed7e-44f8-888a-33d0e965a6db` | `fc6ef3fa59a7d22cb5ff3ae1832e8134fa97dd4e0323b4a728521d4f3320afe7` | 62,0 s | `montagem/finais/mp4-final-720p-7efeb751cb48.mp4` |
