# Piloto — registro da revisão visual e audiovisual de 06/10/2026

## Objetivo e estado

Coletex pediu documentar o que foi analisado, como as diferenças foram identificadas e os erros/correções de hoje para refinar futuras gerações e preparar skills do executor. Este registro consolida a revisão do Codex; os registros de geração do Claude Terminal continuam sendo a fonte dos envios, prompts e custos.

**Projeto real:** `270a0139-03f6-40b8-baea-2130f5dcbf15`, “O bolo da mãe — piloto 62 s”. Flow real; banco v34. Sete cenas concluídas (C02/C03/C04/C05/C07/C08/C09), C06 provisória, C10 divergente/sem decisão; C11/C01/C12 não geradas. Acumulado identificado: **82 créditos**. Nada reenviado ou aprovado no banco pelo Codex durante estas revisões.

**Cobertura real:** quadros A, imagens de referência e folhas de **frames amostrados**, prompts/pacotes, hashes e registros nativos. Não foi análise exaustiva frame a frame nem reprodução contínua por Codex. Não houve escuta pelo Codex. Feedback de movimento/áudio de Coletex tem autoria própria. Estudar todos os frames, sincronia e movimento contínuo permanece um requisito de capacidade para a futura integração.

## Fontes e organização

Os caminhos de `entrega-claude/` abaixo são relativos à pasta de trabalho que contém este repositório, **fora do Git do produto**. Os arquivos pesados permanecem lá; não copiar vídeos, banco, credenciais ou sessões para a skill. A documentação textual e o catálogo de casos ficam versionados nesta pasta.

- Gerações: `entrega-claude/frentes/claude-terminal/piloto-execucao-2026-10-05/`, `lote1-2026-10-06/`, `lote2-2026-10-06/`, `refacao-c08-2026-10-06/`, `lote3-preparo-2026-10-06/`.
- Revisões próprias: `REVISAO-LOTE1-C02-C04-2026-10-06.md`, `REVISAO-INTEGRACAO-F208-E-LOTE2-2026-10-06.md`, `REVISAO-REFACAO-C08-2026-10-06.md`, `REVISAO-LOTE3-C06-C10-2026-10-06.md`, todas em `entrega-claude/`.
- Evidência da revisão C10: `entrega-claude/revisao-lote3-2026-10-06/`; sete conferências próprias de arquivo em `conferencia.json`, script exato `conferir-referencias.py`, cópias byte a byte das referências do pacote.
- Planejamento: `entrega-claude/PLANO-AVALIACAO-E-CORRECAO-DE-VIDEOS-2026-10-06.md` e investigação audiovisual vinculada (P56).
- Catálogo legível por agente: `../exercicios/casos-revisao-visual-piloto-2026-10-06.json`. As conclusões ali não devem ser fornecidas antes de um exercício cego.

## Procedimento realmente usado

| Passo | Entrada e ferramenta | O que foi conferido | Saída/limite |
|---|---|---|---|
| 1. Fixar o pedido e as fontes | Conversa, registro do executor, ids do projeto/cena/pacote | Qual versão foi enviada, modo, elenco, fala, duração e limites autorizados | Não comparar com uma referência mais nova como se fosse a usada na geração |
| 2. Ver o quadro A | `view_image` sobre arquivo local aprovado | Identidade, roupa, cenário, bolo/fatia, utensílios, posição e estado inicial | Descrição visual separada de interpretação; não adivinhar o que não aparece |
| 3. Ver o resultado amostrado | `view_image` sobre folhas de frames já produzidas pelo executor | Mudanças persistentes ao longo da amostra e ações visíveis antes/depois | Localizar suspeitas; amostragem não cobre defeitos entre imagens nem prova trajetória completa |
| 4. Comparar esperado e observado | Quadro A + roteiro + referências + cenas vizinhas | Cabeça/cor/material, pele/roupa, bolo, arquitetura, mãos, colher, porta e contato | Não confundir câmera, deslocamento autorizado ou objeto fora do quadro com defeito |
| 5. Conferir o que foi enviado | Texto exato do pacote e SHA256; versão do roteiro | A orientação existia realmente no texto? A compilação incluiu a correção? | A porta não pode ser classificada como instrução ignorada se o adendo não foi enviado |
| 6. Conferir os anexos | ZIP em leitura, bytes/SHA256; GET das filas locais | Quadro A correto, referências equivalentes, ids/papéis/posições, resultados e contrato | Na C10, os arquivos eram corretos; não culpar referência antiga sem evidência |
| 7. Separar áudio e decisão | ASR/energia do executor, fala planejada, feedback literal de Coletex | Texto/locutor suspeitos e tipo de confirmação humana | ASR e rajadas de energia não comprovam voz única, repetição, escuta ou lip sync |
| 8. Propor correção e registrar | Parecer e histórico | Menor mudança útil, antes/depois, fator do teste, custo/limite e parada | Proposta não é execução; gastar para uma cena não autoriza automaticamente refazer outra |

Scripts usados na revisão foram lidos e executados como registrados nos diretórios de evidência. Não foram usados para clicar no Flow, alterar vídeo ou gerar mídia. A API local foi usada em **GET**, para ler filas/resultados; o executor fez as decisões nativas. A tentativa de localizar o Edge pela ferramenta de navegador mostrou apenas Chrome disponível; Codex não clicou no Edge. Coletex fechou o editor, a fila releu a caixa e continuou.

## Casos de hoje e como a diferença foi percebida

| Caso | Comparação concreta | Diferença/resultado | Origem e aprendizado |
|---|---|---|---|
| C07, prova inicial | Fala e rosto de Romã no clipe, feedback de Coletex | Coletex: “Ficou bom sim, o lip sync/ sincronização ficou top!” | Sincronia explicitamente confirmada pela pessoa; não atribuir essa escuta ao Codex/Claude. Primeira geração foi em 05/10; decisão foi usada na continuação de 06/10. |
| C02–C04 | Quadros e continuidade do bolo/troféu; ASR vs. escuta da C04 | ASR trouxe “Foi eu”; Coletex ouviu “Fui eu” e confirmou a boca. C04 tem volume mais baixo; C02 tem base marrom no troféu; C03 gesto da colher não exato | Aprovação geral preservada, critério individual só quando explicitamente respondido. Transcrição automática é evidência auxiliar, não verdade final. |
| C05 | Mesa no quadro A vs. mesa no vídeo | Mesa sem bolos já estava no quadro A; vídeo reproduziu esse estado | Defeito pode nascer da preparação, não da execução do vídeo. Conferir quadro antes de gastar; Coletex aceitou o resultado no geral. |
| C08 anterior | Quadro A vs. folha de frames e cenas C07/C09 | Mudança de salão, calça/calçado/roupa dos personagens; bolo com vão ausente | Identificar por itens visuais concretos, não por impressão “ficou diferente”. Refação específica autorizada; anterior preservada como histórico. |
| Direção da refação C08 | Texto proposto pelo Codex vs. quadro A real | A direção inicial descrevia mal a localização da colher e simplificava calçados; Claude corrigiu: colher ao lado do prato, Romã com sapatos vermelho-escuros, Melancia descalça | O próprio parecer pode conter erro. Conferir cada descrição contra a imagem antes de compilar; não impor um detalhe inventado. Não afirmar que houve conferência literal de todos os pixels. |
| Porta da C08 | Captura e relato de Coletex vs. geometria da referência | Coletex: “a porta abriu do lado errado”. A captura não identifica com certeza a tentativa nem prova a trajetória | Registrar como observação humana de movimento. Conferir dobradiças, maçaneta, batente e passagem no vídeo contínuo; não usar “esquerda/direita” sem referencial. |
| C08 refeita | Mesmo quadro A/4 referências; texto enviado; folha de frames nova | Roupas e bolo melhores; arquitetura ainda com janelas em arco e mesa menor. Adendo da porta ausente no texto enviado | Correção pode ser parcial e introduzir/manter outros problemas. Não concluir causa só pela melhora; Coletex aceitou no geral com ressalvas. |
| C08 envio incerto | Uma tentativa nativa, captura da pausa e procura posterior | Dois blocos estranhos não correspondiam ao pedido; resultado correto encontrado por procura sem reenvio | Um resultado na grade não basta: conferir histórico/pedido. Dois blocos extras têm origem/cobrança não confirmadas; 82 é soma identificada do piloto, não auditoria do saldo Flow. |
| C06 | Folha de frames + cenário/bolo da C07 | Colher se afasta antes da fala; Romã continua fruta, figurino/bolo coerentes; olhar final para câmera, não prato | Ressalva de atuação é diferente de identidade quebrada. Sem escuta/sincronia confirmadas nesta revisão. |
| C10 | Quadro A correto vs. frames do resultado + referências extraídas/filas | Romã vira uma senhora de óculos dentro da fruta; Melancia ganha pele humana, mangas, calça e sapatos e perde lenço; quadro A/refs tinham identidades corretas. Mudam bolo e disposição | Divergência importante: recomendação de não aceitar; Claude parou antes da C11. Mesmo arquivo de Romã funcionou na C06; não foi demonstrada troca para referência rejeitada. |
| Quantidade de referências | C08 duas tentativas e C10 com quatro; outros casos com menos | Três resultados com quatro referências tiveram deriva | Associação pequena e confundida por cena, ação/composição e seleção de referências. Não é regra “4 dá erro”. Proposta: testar conjunto reduzido na mesma C10. Não executado. |

## Prompts e mídia exatos

Paráfrase de um parecer não substitui o texto enviado. Os prompts completos estão nos arquivos do executor e permanecem preservados:

| Envio | Arquivo relativo a `entrega-claude/frentes/claude-terminal/` | SHA256 |
|---|---|---|
| C08 refação | `refacao-c08-2026-10-06/textos/video-7a8598-B08.txt` | `12c8d99f0aa070288a5c36f3a4ebbf7ec4543b2b2918c5d75f2cc28baa158393` |
| C06 | `lote3-preparo-2026-10-06/textos/video-1846bf-B06.txt` | `c3b2323999436c09e58a6d0e6e4d52fba2ec8f8287d21f834aad3126a9be5656` |
| C10 | `lote3-preparo-2026-10-06/textos/video-1846bf-B10.txt` | `d4f606b55f978bbfda1fbf7101e314d611205417fe94b2a502956ae00d34a3c9` |

O catálogo JSON fixa também hashes de quadro A/referências/resultados dos casos conferidos. Os demais prompts do lote 1/2 apontam para seus registros completos; não reconstruir um prompt exato por memória.

## Correções, decisões e custo

1. Lote 1: 24 créditos; acumulado 34 com C07. C02–C04 aprovadas por Coletex; fala/sincronia explícitas na C04.
2. Lote 2: +21 → 55. C05/C09 aceitas no geral; C08 divergente.
3. Refação C08: uma tentativa de +7 → 62. Roupa/bolo melhores, salão ainda diferente; aprovação geral “Gostei”, ressalvas mantidas. Adendo da porta não estava no texto enviado.
4. Lote 3: até 30 autorizados por cena, uma tentativa; C06/C10 gastaram +20 → **82**. Parada em divergência da C10 antes de gastar C11. Os 10 restantes eram para C11.
5. Proposta pendente: testar C10 com quadro A + Framboesa, mantendo direção/fala/modelo/duração, registrar diferenças exatas de compilação. Requer decisão para redistribuir os 10 restantes; **não autorizado nem executado** até este registro. C11/C01/C12 permanecem paradas/não geradas.

Não trocar silenciosamente referência, usar o resultado ruim para modificar a identidade aprovada, apagar tentativa, refazer até “dar certo” ou marcar todos os critérios como confirmados a partir de um “gostei”.

## Ferramentas, modelos e skills

- **Executor Claude Terminal:** `claude-opus-5-5` conforme o registro que ele entregou; geração Flow Omni 1.1 Flash, Elementos, 720p, conforme leituras das filas. Skills de geração declaradas: **nenhuma**. Codex não verificou a configuração da sessão Terminal diretamente.
- **Codex revisor:** identificador exato do modelo desta sessão **não registrado**. Ferramentas efetivamente usadas: leitura/busca local via terminal, `view_image`, ZIP/SHA256 com Python, GET via PowerShell/API local, escrita documental e validação do HTML. Versões de Python/PowerShell não registradas para estas revisões.
- **Skills do Codex aplicadas na documentação:** `skill-creator` (fonte `.codex/skills/.system/skill-creator/SKILL.md`, versão não declarada), para separar método/exemplos/validação; `superpowers:brainstorming` 6.4.1, ao detalhar o requisito futuro sem implementar; `superpowers:verification-before-completion` 6.4.1, na conferência documental antes do commit. `using-superpowers` 6.4.1 consultada no início desta retomada. Nenhuma skill de análise audiovisual criada/instalada/validada nesta rodada.
- ASR, energia, loudness, FFmpeg/TVideo e extração das folhas de frames são **medidas entregues pelo executor**, salvo as conferências explicitamente identificadas como próprias. Não atribuir ao Codex uma execução que não fez.

## Requisitos para a skill futura

Entradas: pedido de revisão, versões realmente enviadas/aprovadas, vídeo e áudio, quadro A/B, referências e cenas vizinhas, ferramentas disponíveis e autorização. Saída: esperado → observado → tempo/frames/evidência → certeza → impacto → proposta → decisão → versão corrigida → reavaliação.

O procedimento deve declarar cobertura (frames amostrados, intervalo denso, movimento contínuo, áudio), marcar “não avaliável”, revisar um trecho mais densamente quando necessário e respeitar o modo de geração. Elementos não exige primeiro frame idêntico ao quadro A; exige a coerência que o projeto contratou. Não transformar o tropeço desta novela em restrição universal de gênero, figurino ou número de referências.

Para validar: casos com e sem defeito, novos personagens/cenários, objeto fora do quadro vs. desaparecimento, porta com mudança de câmera vs. inversão física, áudio em duas rajadas vs. repetição, correção parcial com regressão, fontes alteradas e orçamento por cena. Antigravity recebe materiais brutos e instruções sem o gabarito na rodada cega; as conclusões do Codex também precisam de revisão, especialmente em movimento/áudio que não avaliou.

Estado: **registro e procedimento candidato**, não skill pronta. Colab/Gemini de análise e outros geradores são caminhos futuros, não ferramentas usadas por Codex para avaliar estes clipes. A coleta agora não modifica pesos de modelos.

## Atualização — C10 recuperada e comparação do teste de anexos (06/10/2026)

O estado histórico acima é o da primeira revisão; a proposta de refação foi posteriormente autorizada por Coletex, enviada uma vez e recuperada após F2-09/FQ1, sem novo envio. Vídeo novo `260aa50e`, SHA256 `8f7e00a94619289fa6e33901511b0dde2dd5d4d9a952657c24b9dadc3cf91b06`, a revisar e fora da montagem. Créditos conservadores 92, cobrança efetiva não auditada. C06 provisória; C11/C01/C12 paradas. Nenhuma aprovação de resultado por esta atualização.

**Como foi analisado:** Codex releu o registro do envio/recuperação, viu a folha com o quadro A e frames 0,5/3/5,5 s e a ampliação de mãos em 5,5 s, conferiu SHA do arquivo local, GET da fila e IDs/hashes em SQLite só leitura. Nove conferências próprias passaram: mesma tentativa única, clique/aceite originais e gasto possível preservados, novo arquivo/hash/vínculo e importação antiga preservada, procura encontrada. Fonte: `entrega-claude/REVISAO-RECUPERACAO-C10-260aa50e-2026-10-06.md`; script e evidência JSON em `entrega-claude/revisao-refacao-c10-2026-10-06/`. Sem áudio por escuta, reprodução contínua ou todos os frames.

**Esperado e observado:** a humanização anterior não aparece nos frames vistos: Romã voltou a ter rosto desenhado na casca; Melancia voltou a pele verde/lenço/avental. Porém Framboesa termina segurando a mão de Romã além da mãe. A direção contratava apenas o contato mãe–filha; o gesto extra pode antecipar acolhimento da jurada e altera encenação. O pratinho com fatia existe no quadro A, mas não aparece nos três frames do vídeo; não concluir desaparecimento temporal ou ausência em todo o clipe com essa cobertura. Salão e disposição mudam, mantendo molduras douradas retas. Conferir cena seguinte antes de aceitar continuidade de contato: não pressupor que C11 deva começar com três mãos dadas só porque o gerador inventou o gesto.

**Comparação controlada parcialmente:** prompts idênticos byte a byte (SHA `d4f606b55f978bbfda1fbf7101e314d611205417fe94b2a502956ae00d34a3c9`); quadro A/mode/modelo/duração mantidos; anexos passaram de quadro A + três personagens para quadro A + Framboesa. Melhoraram identidade e figurino; surgiu erro novo de contato. Só uma amostra por condição, sem seed controlado registrado; quantidade e seleção de imagens variaram juntas. Nada demonstra causa nem superioridade universal de dois anexos. Registrar como hipótese apoiada neste caso, a testar em cenas novas.

**Erro da própria conferência:** a API de mídia da fila não expõe result_id nos elementos de `results`; o script inicial esperava IDs ali e falhou em duas asserções. Foram corrigidas para consultar vínculos na tabela de opções em leitura, sem mudar testes do produto ou registros de execução. Uma falha no script de avaliação não é automaticamente defeito do estúdio.

**Para a skill futura:** verificar integridade/vínculo antes de analisar conteúdo; revisão em três camadas (identidade, encenação/contato, continuidade de objetos). Melhora em uma não aprova as demais. Distinguir recuperação, uso provisório e decisão; não aprovar voz/sincronia por ASR. Preserve o antes/depois com prompts exatos, referências por identidade e custos, incluindo os erros novos e limites da amostragem. Nenhuma skill criada ou validada nesta atualização.

## Conclusão do piloto — 06/10/2026

Coletex autorizou concluir com autonomia e créditos disponíveis. Terminal entregou 12 cenas e MP4 pelo Estúdio, 62 s, 720×1280/30 fps; 40 créditos adicionais, total conservador 132, cobrança efetiva não auditada. C10 aprovada/revisão concluída; C01/C06/C11/C12 provisórias, sem escuta humana. Fonte: `entrega-claude/frentes/claude-terminal/conclusao-2026-10-06/AVALIACAO-CONSOLIDADA-PILOTO.md`. Autonomia de execução não é confirmação humana de todos os critérios.

**C11, o que mudou:** a tentativa com quadro A + Romã humanizou as outras duas, segundo o registro do executor. A refação acrescentou as referências de Melancia/Framboesa e reforçou a redação de corpos/rostos. Codex viu quadro A e frames 1/4/5,6 s do resultado corrigido: corpos/rostos de frutas; Romã separada; mãe e filha abraçadas no último quadro. Não confirmou o instante do abraço em relação à fala por escuta. Houve melhora após duas mudanças juntas, sem isolamento causal. Junto à C10, isso enfraquece uma regra universal sobre quantidade de imagens. Preservar ambos os resultados e prompts, incluindo a falha da recomendação anterior de poucos anexos.

**C01, ação incompleta:** na folha amostrada, a transferência da caixa acontece, mas a mãe permanece na entrada; não aparece o gesto contratado de levá-la atrás da coluna. Avaliar ações separadamente: caixa e identidade corretas não tornam o restante da encenação correto. Um quadro A com contato iniciado é hipótese de correção, não solução comprovada. O executor não a testou.

**Mixagem:** executor mediu C04 em −27,7 LUFS, contra −17,1 no total. Sem escuta ou nova medição pelo Codex. Ganho por cena é lacuna do Estúdio; uma regeneração visual não deve ser o remédio automático para diferenças de volume. A fala e sincronia já confirmadas por Coletex permanecem aprovadas.

**Conferência da entrega:** Codex usou SHA256, ffprobe e GET da timeline; nove critérios passaram: integridade/formato, 62 s, timeline completa sem bloqueios/emendas novas, marcação e MP4 atuais, autoria de agente e cenas provisórias `[1, 6, 11, 12]`. Script/JSON em `entrega-claude/revisao-conclusao-piloto-2026-10-06/`; parecer em `entrega-claude/REVISAO-CONCLUSAO-PILOTO-2026-10-06.md`. Não equivale a qualidade artística integral nem escuta. Catálogo agora com 12 casos. Skills do Codex efetivamente consultadas nesta revisão: `using-superpowers` e `verification-before-completion` 6.4.1; nenhuma skill criada/validada. Terminal declarou nenhuma skill nessa rodada.

### Feedback humano sobre o corte completo

Coletex confirmou “Gostei do vídeo inteiro” e observou que alguns finais de planos sobram. Resultado geral aceito, com ressalva de ritmo, sem lista de cenas/tempos nem confirmação individual de voz/lip sync. Fonte: `entrega-claude/ACEITE-GERAL-PILOTO-COMPLETO-2026-10-06.md`. Na skill futura, distinguir ação/fala concluída, reação intencional, pausa dramática e sobra realmente dispensável. Não cortar por limiar de silêncio automaticamente; propor entrada/saída com evidências e conferir o resultado na sequência. Preservar o MP4 original e os clipes. Nenhum corte aplicado nesta documentação.
