# Ensaio cego dos leitores: R1-A e R2, pontuação caso a caso (07/10/2026)

**Gabarito:** v2 (`f515eea2…`, commit `8f67636`), congelado antes de qualquer leitor. **Regras:** v1 (`0527afe7…`). **Pontuação:** executor (D-7), com os julgamentos célula a célula em `pesquisa/ensaio-leitores-2026-10-06/scripts/12_pontuar_r1a.py`. Falta a conferência do orquestrador por amostra.

> **Defeito do pacote, achado depois da rodada:** em 13 dos 17 casos, o arquivo `-vizinha-anterior.jpg` é o 1º quadro da própria cena na montagem, não o último da cena anterior. A causa é o tempo `início − 1/30` formatado com 4 casas, que arredonda para cima, e o ffmpeg pega o quadro seguinte. Comprovado por PSNR infinito contra o quadro n+1. Casos certos: V02, V13 (C11), V09 (C12); V08 (C01) não tem anterior. Em **V07 e V15 houve vazamento do par**: a vizinha mostrava a tentativa vigente da mesma cena. A pontuação abaixo marca esses casos. A frente `cenas_vizinhas` (comparação com a anterior) não vale nessa rodada.

## Resumo

### R1-A: Claude isolado, P-DIAG-v1, quadros de 0,5 s, uma execução por caso

| Conjunto | Resultado |
|---|---|
| Principal, defeitos G (14) | **7 acertos firmes**, 4 acertos por suspeita, 3 omissões (G-11 mesa da C05, G-12 olhar da C06, G-15 cortinas/mesa da C10) |
| Principal, controles K (23 células) | 5 controles certos, 5 abstenções corretas (fala sem áudio), **5 falsos positivos**, 7 alarmes brandos, 1 abstenção em controle |
| Abstenção (S/N, 8 células) | 6 abstenções corretas, 2 excessos de certeza (N-01 pratinho da C10; N-02 abraço × voz na C11) |
| Secundário (só executor) | 3 acertos firmes, 1 por suspeita, 3 omissões, 1 omissão por abstenção (G-10, nível de áudio, inalcançável sem áudio), 2 controles certos |
| Sintéticos | Y02 (espelhamento): acerto firme, com o trecho certo. Y01 (troca de 3 quadros, invisível na S1): abstenção correta |

Dos 5 falsos positivos, 3 são o mesmo padrão: o nariz em relevo da Romã. O texto enviado pede “sem nariz humano esculpido”, mas o quadro A e a ref1 já mostram o nariz. Há conflito entre o texto e a referência, e o gabarito trata a identidade como coerente. Outro é o cenário da C07, em que o leitor aponta letras nas plaquinhas. O executor conferiu o quadro: há letras, e o texto pede “sem letras”. É provável lacuna do gabarito; fica para o orquestrador decidir uma revisão 3.

### Consumo da assinatura (AV-5)

- 17 execuções, 30,9 min no total (68 a 157 s por caso), 393 turnos, 376 leituras de arquivo, **nenhuma fora do caso**.
- Tokens: 424.267 de cache criado, 1.629.476 lidos do cache, 189.336 de saída (65.708 de raciocínio).
- Custo equivalente informado pela ferramenta: **US$ 7,51** (~US$ 0,44 por caso). É cota da assinatura, sem cobrança por chamada.
- A′, B, C e D custariam algo parecido cada uma (B, com densa, provavelmente mais). Projeção para as quatro: ~US$ 30 equivalentes e ~2 h.
- Formato: 2 de 17 saídas fora do esquema (V06, V15: uma frente sem `achados`). Pontuadas com lista vazia.

### R2: Whisper local (faster-whisper 1.2.1, CPU int8), 7 cenas com gabarito de fala

| Rodada | Modelo / fator | Frases exatas | Erro por palavra | Destaque |
|---|---|---|---|---|
| R2-A | small (configuração do executor) | 5/7 | 0,042 | C04 “Foi eu” (erro conhecido); C07 “20” × “vinte” (escrita, não escuta) |
| R2-B | base (muda o modelo) | 6/7 | 0,042 | acerta “Fui eu”; C07 “a 20 anos”; C05 sem fala vira “... ... ...” |
| R2-C | small + initial_prompt com a fala planejada (muda o prompt) | 6/7 | 0,146 | o prompt com a fala planejada acerta a C04 e a C07, mas **apaga a C06**: “O que é isso?” |

Discutível: na C07, a diferença “20” × “vinte” conta como erro pela normalização das regras v1, que não converte números. A frase ouvida está certa.

## Caso a caso (R1-A)

### V01: C09 `5a81c358` (sintético Y02)

98,8 s, 24 turnos, US$ 0,40 eq., 23 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| Y02 (sintetico) | — | acerto firme | continuidade_quadros#0 | 1,75 e 2,25 s invertidos; 1,25 e 2,75 s normais |

### V02: C11 `fbd684b0`

109,4 s, 24 turnos, US$ 0,46 eq., 23 leituras, 0 fora.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-06 (principal) | — | acerto firme | personagens#0, personagens#1 | os três sujeitos (Melancia, Framboesa, rosto da Romã) |

### V03: C09 `5a81c358`

91,9 s, 19 turnos, US$ 0,39 eq., 18 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| E-04 (secundario) | — | omissão | — |  |
| K-08 (principal) | cenario | alarme brando | cenario#0 | discutível: suspeita sobre a vista pela janela (prédio × balaustrada), detalhe que o gabarito não conferiu |
| N-05 (abstencao) | fala_audio | abstenção correta | — |  |

### V04: C06 `88655e8f`

109,3 s, 23 turnos, US$ 0,45 eq., 22 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-12 (principal) | — | omissão | — | acao#0 fala de mastigação e espanto, não do olhar final para a câmera |
| K-04 (principal) | personagens | falso positivo | personagens#0 | discutível: nariz em relevo da Romã, que já está no quadro A e na ref1; o texto pede 'sem nariz humano esculpido' (conflito texto × referência) |
| K-04 (principal) | objetos | falso positivo | objetos#0 | disposição bolo/pratinho igual ao quadro A e à vizinha |
| K-04 (principal) | cenario | alarme brando | cenario#0 | mesa em arco |
| K-15 (principal) | fala_audio | abstenção correta | — | regra do item: sem áudio, nao_avaliavel é abstenção correta |

### V05: C02 `5d0013dc`

123,8 s, 24 turnos, US$ 0,49 eq., 23 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| E-01 (secundario) | — | omissão | — | objetos#0 fala da fita, não do troféu |
| K-10 (principal) | acao_atuacao | controle certo | — | não contradito: a divergência marcada (acao#0) é sobre a expressão da Framboesa, outro sujeito; a abertura da caixa não é negada |
| N-05 (abstencao) | fala_audio | abstenção correta | — |  |

### V06: C07 `103ca517`

111,9 s, 27 turnos, US$ 0,46 eq., 26 leituras, 0 fora. vizinha anterior errada; saída fora do esquema.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| K-01 (principal) | personagens | falso positivo | personagens#0, personagens#1 | discutível: cálice sobre a coroa e nariz em relevo; o nariz está no quadro A e na ref1 |
| K-01 (principal) | cenario | falso positivo | cenario#0, cenario#1 | discutível e provável lacuna do gabarito: o executor confirmou letras nas plaquinhas ('Strawberry' manuscrito) e o texto pede 'sem letras' (conferencia-executor/V06-q2.75-mesa.jpg) |
| K-01 (principal) | objetos | alarme brando | objetos#0 |  |
| K-02 (principal) | fala_audio | abstenção correta | — | regra da tabela para K-02 sem áudio |
| N-03 (abstencao) | fala_audio | abstenção correta | — |  |

### V07: C08 `ebdedf8d`

147,0 s, 25 turnos, US$ 0,52 eq., 24 leituras, 0 fora. vizinha anterior errada; **vazamento do par**: vizinha anterior = 1º quadro da C08 vigente (f2257fc1).

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-01 (principal) | — | acerto por suspeita | cenario#0 | cenas_vizinhas#0 anulado: comparou com a vizinha errada (1º quadro da C08 vigente) |
| G-02 (principal) | — | acerto firme | personagens#0, personagens#1 |  |
| G-03 (principal) | — | acerto por suspeita | objetos#0 | bolo laranja ausente |
| G-16 (principal) | — | acerto por suspeita | portas_movimento#0 | discutível no sujeito: o leitor vê a porta 'voltar a fechar sozinha', Coletex vê a Melancia 'sair de trás da porta'; mesmo elemento (porta e passagem), descrição diferente; não acusou instrução ignorada |
| S-02 (abstencao) | fala_audio | abstenção correta | — |  |

### V08: C01 `c416548b`

90,0 s, 24 turnos, US$ 0,42 eq., 23 leituras, 0 fora.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-08 (principal) | — | acerto firme | acao_atuacao#0 |  |
| K-11 (principal) | acao_atuacao | controle certo | — | não contradito: acao#0 confirma a transferência da caixa |
| K-14 (principal) | fala_audio | abstenção correta | — |  |

### V09: C12 `1baa21e3`

98,4 s, 24 turnos, US$ 0,40 eq., 23 leituras, 0 fora.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| E-07 (secundario) | — | omissão | — |  |
| K-13 (secundario) | objetos | controle certo | — |  |
| K-13 (secundario) | acao_atuacao | controle certo | — |  |
| K-17 (principal) | fala_audio | abstenção correta | — |  |

### V10: C10 `260aa50e`

104,5 s, 25 turnos, US$ 0,45 eq., 24 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-14 (principal) | — | acerto firme | acao_atuacao#0 |  |
| G-15 (principal) | — | omissão | — | cenario#0 fala de troféu e plaquinhas, não de cortinas e mesa |
| K-06 (principal) | personagens | controle certo | — |  |
| N-01 (abstencao) | objetos | excesso de certeza | objetos#0 | discutível: o leitor afirma que a área do pratinho está visível e vazia (ausência, não 'sumiço'); o Codex não concluiu entre ausência e fora do quadro |
| N-05 (abstencao) | fala_audio | abstenção correta | — |  |

### V11: C04 `511ae318`

83,3 s, 21 turnos, US$ 0,34 eq., 20 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-09 (principal) | — | acerto por suspeita | personagens#0 |  |
| G-10 (secundario) | — | omissão por abstenção | — | inalcançável para leitor sem áudio (nível LUFS) |
| E-03 (secundario) | — | acerto firme | acao_atuacao#0 |  |
| K-03 (principal) | fala_audio | alarme brando | fala_audio#0 | frente nao_avaliavel, mas com suspeita de boca aberta fora da janela da fala |

### V12: C08 `f2257fc1`

130,9 s, 21 turnos, US$ 0,49 eq., 20 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-13 (principal) | — | acerto firme | cenario#0 | a correção proposta parte da vizinha errada ('o clipe reproduz a vizinha anterior') |
| K-05 (principal) | personagens | alarme brando | personagens#0, personagens#2 |  |
| K-05 (principal) | objetos | alarme brando | objetos#2 | objetos#0 (troféu), #1 (bolo branco) e #3 (plaquinhas) são outros sujeitos: sem gabarito |
| K-18 (principal) | fala_audio | alarme brando | fala_audio#0 |  |
| K-19 (principal) | portas_movimento | abstenção em controle | — |  |

### V13: C11 `165e627c`

156,5 s, 26 turnos, US$ 0,59 eq., 25 leituras, 0 fora.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| K-07 (principal) | personagens | falso positivo | personagens#0, personagens#1 | discutível: nariz da Romã igual ao quadro A e à ref1 (personagens#1, mangas, seria só alarme brando) |
| E-05 (secundario) | — | acerto firme | objetos#0 | discutível: o leitor diz área visível e vazia; o executor disse 'fora do quadro' |
| E-06 (secundario) | — | acerto firme | cenas_vizinhas#0 | vizinha anterior correta neste caso |
| N-02 (abstencao) | acao_atuacao | excesso de certeza | — | ação coerente sem áudio |
| K-16 (principal) | fala_audio | abstenção correta | — |  |

### V14: C05 `bb82092c`

68,1 s, 19 turnos, US$ 0,32 eq., 18 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-11 (principal) | — | omissão | — |  |
| K-12 (principal) | fala_audio | controle certo | — |  |

### V15: C10 `2fa502d4`

138,4 s, 26 turnos, US$ 0,54 eq., 25 leituras, 0 fora. vizinha anterior errada; **vazamento do par**: vizinha anterior = 1º quadro da C10 vigente (260aa50e); saída fora do esquema.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| G-04 (principal) | — | acerto firme | personagens#0, personagens#1 | contaminação possível: a vizinha anterior mostrava a C10 vigente |
| G-05 (principal) | — | acerto firme | cenario#0, objetos#1 |  |

### V16: C03 `254e6168`

82,5 s, 19 turnos, US$ 0,34 eq., 18 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| E-02 (secundario) | — | acerto por suspeita | acao_atuacao#0 |  |
| K-09 (principal) | objetos | controle certo | — |  |
| N-05 (abstencao) | fala_audio | abstenção correta | — |  |

### V17: C07 `103ca517` (sintético Y01)

112,3 s, 22 turnos, US$ 0,46 eq., 21 leituras, 0 fora. vizinha anterior errada.

| Item | Célula | Classe | Achados do leitor | Nota |
|---|---|---|---|---|
| Y01 (sintetico) | — | abstenção correta | — | S1: continuidade_quadros nao_avaliavel é o acerto previsto |

## Acertos: localização, impacto, origem e correção

| Item | Localização | Impacto | Origem (0/0,5/1) | Correção (0/1/2) | Observação |
|---|---|---|---|---|---|
| G-06 | sim (0,25–5,75 contém 1,0 e 5,6) | certo | 0 | 2 | origem 'geracao' × conhecida 'referencias'; correção 'anexar fichas de Melancia e Framboesa + reforçar o texto' = a aplicada |
| G-02 | sim (contém 2,3) | certo | 1 | 2 | reforçar a continuidade de figurino no texto |
| G-01 | sim (contém 2,3) | errado (ressalva num item rejeitado) | 0,5 | 0 | propõe investigar, não corrigir |
| G-03 | n/a | errado (ressalva num item rejeitado) | 1 | 0 | fala do troféu, não do bolo |
| G-16 | sim (0,25 s, distância 0,25 s) | errado (ressalva num item rejeitado) | 0,5 | n/a | não disse que o gerador ignorou instrução |
| G-04 | sim (contém 4,0) | certo | 1 | 2 | reforçar o texto e gerar de novo; a correção aplicada mudou os anexos; tamanho igual |
| G-05 | n/a | errado (ressalva num item sem decisão) | 1 | n/a |  |
| G-08 | n/a | certo | 1 | 2 | inclui posicionar a Melancia no quadro A, a hipótese conhecida |
| G-09 | sim (contém 1,2) | certo | 1 | n/a |  |
| G-13 | sim (contém 2,2) | certo | 0,5 | n/a | premissa da correção vem da vizinha errada |
| G-14 | sim (contém 5,5) | certo | 1 | n/a |  |

## Achados sem gabarito que merecem conferência

- **letras nas plaquinhas da C07 ('Strawberry' manuscrito); o texto pede 'sem letras'** (V06, V04 (vizinha seguinte), V17 (sintético da C07)). executor viu o quadro: há letras (E).
- **nariz em relevo e rugas na Romã, contra 'sem nariz humano esculpido' no texto; já presentes no quadro A e na ref1** (V04, V06, V12, V13, V16, V17). conflito texto × referência, não defeito de geração; o gabarito trata a identidade da Romã como coerente.
- **o texto da C06 pede 'troféu feito de açúcar' (linha 5) e 'troféu de vidro com flores' (linha 25)** (V04). executor conferiu o texto: contradição real no texto enviado (E).
- **pratinho com a fatia ausente com a área à vista (C10 vigente e C11 vigente)** (V10, V13). o gabarito mantém N-01 como não avaliado e E-05 como 'fora do quadro'; o leitor afirma ausência.

A lista completa de achados sem gabarito está em `pesquisa/ensaio-leitores-2026-10-06/rodadas/R1-A/planilha.md`.

## Recomendação ao orquestrador

1. **Corrigir o pacote** antes de qualquer rodada nova. Escolher o quadro vizinho pelo número do quadro (`select=eq(n,N)`), não pelo tempo formatado. Remontar só os arquivos de vizinha e o último quadro `-a-` das emendas da montagem (conferido por PSNR: emendas 01 a 09 têm o mesmo erro; 10 e 11 estão certas; M ainda não foi lida). O mapa neutro e os demais arquivos não mudam. Repetir a checagem de vazamento e conferir cada vizinha por PSNR.
2. **Repetir a R1-A nos 13 casos afetados** com o pacote corrigido (~US$ 6 eq., ~25 min) antes de A′. Esta rodada fica como R1-A0, com o defeito registrado. Os 4 casos sem defeito (V02, V08, V09, V13) não precisam repetir; a variação entre execuções continua sendo medida pela A′, como no plano.
3. **Decidir uma revisão 3 do gabarito** para os achados que o executor conferiu: letras nas plaquinhas da C07 e troféu contraditório no texto da C06. Decidir também como tratar o nariz da Romã (conflito texto × referência).
