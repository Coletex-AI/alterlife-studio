# Refino de apresentação da etapa 2 — Biblioteca e Prompts

Retorno do usuário em 01/10/2026, sobre a etapa 2 recebida em a7beead. Complemento de experiência e apresentação; preservar o plano funcional, a sequência das fases e os dados existentes. Não iniciar etapa 3 nem geração no Flow.

## Problema observado pelo usuário

Há informação demais ao mesmo tempo. Biblioteca e Prompts, dentro das abas do editor, não explicam claramente a ordem de trabalho, quais campos preencher nem como o cadastro se relaciona com o vídeo. “Antes/depois da transformação” aparece sem contexto visual, parecendo uma obrigação para todo personagem. O usuário quer páginas próprias, apresentação guiada e distinção entre usar o piloto e criar um personagem novo.

## Direção de experiência

Manter o sistema visual atual (fontes, tokens, temas, ícones e componentes). Separar revisão do vídeo, biblioteca e prompts em páginas do mesmo projeto, com nome do projeto sempre visível e navegação simples: Estúdio · Biblioteca · Prompts. Mostrar o local atual, voltar ao Estúdio e preservar seleção de bloco quando aplicável. Não montar três aplicativos nem replicar serviços do backend. Links existentes devem continuar funcionando ou ser encaminhados corretamente. Mudanças não salvas devem ser protegidas na navegação.

A Biblioteca abre numa visão de cartões com imagem/nome/tipo/estado e próximo passo, não num formulário enorme. Oferecer filtros Personagens, Cenários e Objetos. Um personagem selecionado entra num percurso curto, com voltar, salvar progresso e resumo; campos avançados, histórico e detalhes de versões são recolhidos até necessários. Não esconder avisos de pendências ou desatualização.

### Cadastro guiado de um personagem

1. **Quem é:** nome, breve descrição e características que devem permanecer. Explicar com exemplo preenchível, sem inserir automaticamente descrição do piloto. Para um item existente, permitir editar sem recriar.
2. **Como aparece:** aparência principal e pergunta “Ele tem outra aparência em alguma cena?”. Uma única aparência deve funcionar. Outra roupa, forma ou fase da história cria uma variante do mesmo personagem, não outro personagem. Permitir pular esta parte; não exigir transformação.
3. **Imagens de referência:** carregar/selecionar imagens e associar ao personagem ou à aparência específica. Mostrar miniatura grande, legenda e associação legível. Se não houver imagem, dizer “Ainda sem imagem de referência” e mostrar a ação de carregar; não fingir resultado gerado nem copiar automaticamente um frame do vídeo como imagem aprovada da adaptação.
4. **Onde aparece:** escolher as cenas/blocos com miniaturas, título e intervalo, e indicar qual aparência é usada em cada um. Para projeto sem vídeo, explicar que as cenas poderão ser vinculadas depois; não apresentar sugestões ou vínculos fictícios. Não tornar obrigatório um vínculo inexistente para salvar rascunho.
5. **Conferir:** resumo visual de personagem, aparências, referências e cenas, com o que falta revisar e as ações de aprovação existentes. Mostrar resultado do cadastro e caminho para preparar os prompts. Salvar e aprovar continuam ações distintas; não aprovar silenciosamente ao avançar.

O percurso é uma ajuda de apresentação sobre os dados existentes. Manter revisões exatas, imagens por variante, ligações por bloco, desatualização e histórico. Cenários e objetos usam apenas as partes pertinentes, sem perguntas sobre transformação por padrão.

### Contexto do piloto e explicação visual de variantes

No piloto, o personagem verde em forma de 6 aparece com um corpo/figurino inicial e, depois da bebida, aparece esguio de vestido preto. São duas aparências do mesmo personagem naquela história. Isso não é regra geral nem uma geração que o aplicativo já realizou.

Para o piloto reconhecido pelo mecanismo existente, oferecer uma seção opcional “Entenda este exemplo” com duas imagens lado a lado, títulos e tempos:

- **Antes, na história original:** frame observado a 40 s, pacote/piloto/frames/frame_021_040.000.jpg.
- **Depois, na história original:** frame observado a 52 s, pacote/piloto/frames/frame_027_052.000.jpg.

Entregar essas imagens pela rota segura de assets já existente, não expondo caminhos absolutos do disco ao navegador. Identificar ambas como frames da referência; não chamá-las de imagens geradas, aprovadas ou resultado futuro garantido. Ao lado, explicar “Na sua adaptação, você pode manter essas duas aparências, criar outras ou usar só uma”. Se o frame estiver ausente, exibir estado explícito, sem substituir por imagem inventada.

As sugestões do piloto ficam num caminho escolhido, “Usar o exemplo do piloto”, separado de “Criar meu personagem”. Não abrir todos os detalhes/sugestões por padrão. Personagens novos, como os de Rosinha, não recebem rótulos “antes/depois” automaticamente. Sugestões específicas só aparecem no projeto em que são pertinentes, nunca por mera coincidência de nome.

No resumo do personagem, cartões de aparências mostram nome, miniatura quando disponível, o que muda e cenas em que aparecem. Quando não há imagem da adaptação, explicar essa ausência; uma comparação dos frames originais serve apenas para ensinar o conceito. Resultado de cadastro e resultado de geração são coisas diferentes.

### Página de Prompts

Abrir com contexto e uma sequência clara: Escolher cena → Conferir personagens e referências → Preparar texto → Revisar. Mostrar título/miniatura/tempo da cena e a lista de recursos que entrarão no prompt; oferecer link direto para resolver pendências na Biblioteca. Rascunho pode ser preparado conforme as regras já existentes, mas dependências inválidas não permitem aprovação.

Apresentar primeiro o prompt legível e seu estado. Composição, câmera, continuidade, negativos e dados de versões ficam em seções com nomes compreensíveis, abertas quando necessárias. Exportar para agente, importar proposta e comparar alterações são ações de aprimoramento, separadas do percurso inicial, mantendo aceitação por campo e aprovação humana.

Usar “Preparar prompt” para criação determinística de texto, sem sugerir que isso gera imagem ou vídeo. Geração pelo Flow ainda não está implementada e permanece na etapa 5. Não criar botão ativo que simule uma integração futura. Não chamar APIs pagas nem gastar créditos de mídia nesta rodada.

## Revisão dos limites visuais e das falas — retorno adicional do usuário

O usuário também encontrou inícios/finais de blocos pouco coerentes com a imagem e com a fala. Ele ainda não enviou este briefing ao Claude: tratar este documento atualizado como um único pedido de refino, não como duas rodadas independentes. Melhorias automáticas do detector continuam na etapa 3; nesta rodada, tornar a revisão manual de dados existentes clara e utilizável.

### Evidências conferidas no piloto original

- B1 termina/B2 começa em 5,50 s. Frame extraído exatamente em 5,50 s ainda mostra a personagem verde apontando para o cartaz; em 5,80 s há sobreposição visual da transição para o close do 7. O início de B2 com conteúdo da imagem anterior é compatível com o arquivo original, não prova busca incorreta do player.
- B2 termina/B3 começa em 16,50 s. Frame desse instante mistura o close do 7 rindo com o interior da loja; em 17,20 s a loja está claramente estabelecida. Há transição gradual, não um corte instantâneo inequívoco em 16,50 s.
- O Whisper base registra “Skinnier than me.” em 4,20–5,76 s, portanto cruza matematicamente o limite de 5,50 s. O rótulo atual deriva dessa sobreposição temporal, não de validação auditiva. Não afirmar que esses tempos estão corretos nem que a fala cruza de fato sem escutar e revisar. Legenda queimada e transcrição são evidências diferentes.
- Capturas do usuário mostram “Tocar bloco 02” com o cursor em 16,52 s e a leitura de bloco 03. O player pausa quando currentTime >= endUs; pode ultrapassar o fim em uma fração de quadro. Investigar a consistência entre seleção, cursor, quadro exibido e rótulo, sem atribuir toda imagem misturada à busca do navegador.

### Fluxo manual solicitado nesta rodada

1. No Estúdio, oferecer uma ação explícita “Ajustar início e fim” para o bloco, abrindo uma área dedicada. Usar os serviços de edição existentes; os campos em segundos já existem, mas não estão fáceis de descobrir/usá-los com o vídeo.
2. Mostrar o bloco anterior, o atual e o próximo, seus títulos/tempos e imagens próximas do limite. Separar “Limite do bloco”, “Tempo da fala” e “Frame de referência escolhido”. Eles não são a mesma coisa e não devem mudar juntos silenciosamente.
3. Permitir aproximação temporal, pequenas buscas para trás/frente e escutar alguns instantes antes/depois do limite. Oferecer “Usar este instante como início/fim”, exibir o tempo preciso e permitir entrada manual. Não prometer busca exata por quadro no HEVC sem validar que o método suporta isso; não usar fastSeek para confirmação de precisão.
4. Explicar antes de salvar que mover um limite interno ajusta o vizinho, mantendo continuidade; manter travas do primeiro/último extremo. Mostrar quais blocos e dependências ficarão desatualizados. Não apagar aprovações/histórico nem alterar dados automaticamente pela abertura do painel.
5. Permitir revisar início/fim de uma fala com áudio no mesmo contexto ou por link direto para a fala. Uma fala continua sendo um único segmento mesmo se cruzar blocos. Não dividir nem duplicar o SRT para esconder a sobreposição.
6. Na indicação listrada, explicar “Pelos tempos registrados, esta fala passa do limite em X s”, com acesso à revisão e estado automático/revisado já existente. Usar os tempos atuais depois da edição e destacar separadamente a evidência visual. Não rotular a fala como validada só por não estar listrada.
7. Em transições graduais, mostrar que pode haver imagens misturadas no início/fim; deixar a escolha editorial do instante para o usuário. Permitir escolher um frame nítido posterior dentro do bloco como referência, sem mover o início do bloco para coincidir com a imagem. Não chamar esses frames de imagens-âncora originais.
8. Rever a pausa de “Tocar bloco”: definir fim exclusivo e impedir que o resumo sugira que está tocando outro bloco quando a prévia acabou. Se for necessário buscar um quadro interno ao pausar, preservar o tempo editorial original e explicar a distinção. Não introduzir recorte/alteração do áudio original só para ajustar a interface.

### Por que isso importa depois

O intervalo e o frame escolhido ajudam a definir personagens/cenários, conteúdo do prompt e duração planejada. Um início ainda no cenário anterior pode levar a uma referência pouco representativa. Na montagem futura, tempos de fala imprecisos podem provocar pausas/cortes ou sincronização ruim. Isso não significa que todo bloco deve coincidir com um corte ou que uma fala jamais pode atravessar blocos: a interface deve permitir decisões editoriais explícitas e a etapa 3 melhorar as sugestões automáticas.

**Verificação adicional:** limite em corte seco e em fade; fala terminando antes, exatamente no limite e depois dele; ajuste de limite sem lacunas/sobreposição; um segmento único no SRT; recalcular listras e dependências depois de salvar; prévia ao fim sem confundir bloco selecionado e bloco sob o cursor. Comparar quadro exibido após seeked/requestVideoFrameCallback quando disponível com o vídeo real. Não corrigir o pacote preservado: ajustes do usuário são novas revisões no projeto.

## Critérios observáveis de aceite

- Um usuário abre a Biblioteca e identifica o primeiro passo e o próximo sem precisar ler um manual.
- Criar personagem com uma aparência não exige inventar uma transformação, variante ou cena.
- A escolha entre exemplo do piloto e cadastro próprio é explícita e não altera dados sem ação do usuário.
- O exemplo antes/depois mostra a origem e explica o conceito visualmente; a ausência de referência da adaptação não parece uma falha de geração.
- O usuário consegue responder “quem é”, “o que muda”, “qual imagem vale para essa aparência” e “em quais cenas ela aparece” pelo resumo visual.
- Biblioteca e Prompts têm páginas próprias do projeto; não competem com o formulário e timeline do Estúdio. Nome/contexto do projeto e caminho de retorno permanecem visíveis.
- Cadastro existente pode ser retomado, editado e revisado, preservando IDs, aprovações/histórico e desatualização dos prompts dependentes.
- Proteção de alterações não salvas, teclado, foco, temas e estados carregando/vazio/erro/arquivo ausente continuam funcionando. Notebook de 1366×768 e 1280×720 não corta campos ou ações; telas menores permitem consulta/fluxo adaptado.
- Inspecionar visualmente no navegador: biblioteca vazia de projeto novo, exemplo do piloto, personagem de aparência única, duas aparências com imagens, ligação às cenas, prompt com pendências e prompt pronto para revisão. Capturas devem mostrar os estados reais.
- Testes devem verificar o percurso e a conservação dos dados/dependências, não apenas reproduzir a estrutura do componente. Conferir acessibilidade depois de estabilizar a renderização, sem relaxar a auditoria de contraste.

## Pedido para o Claude

Leia CLAUDE.md, STATUS e este retorno. Conclua as pendências de teste já apontadas (IDs das imagens no Windows e investigação da auditoria de contraste). Depois faça este refino da etapa 2 e do ajuste manual dos limites, mantendo as regras de domínio e o visual estabelecido. Registre uma direção curta antes de codificar, implemente sequencialmente, inspecione as telas renderizadas e execute os checks pertinentes. Não exigir bibliotecas novas para reorganizar páginas e percurso se os componentes atuais atenderem. Detecção automática melhorada, alinhamento automático e novos imports continuam reservados à etapa 3.

Não reconstruir etapas anteriores, não alterar pacote/ ou manifesto, não perder dados/aprovações nem iniciar etapa 3. Documente o roteiro de uso e as verificações reais, atualize STATUS e envie à mesma branch claude/brave-fermat-zuqffm. Pare para o usuário experimentar o percurso antes de continuar.
