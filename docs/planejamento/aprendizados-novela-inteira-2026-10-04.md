# Aprendizados da produção da novela inteira (04/10/2026)

Pedido de Coletex: aprender com os erros e as dificuldades enquanto a novela é produzida, para melhorar o estúdio.
Cada item diz o que aconteceu, o efeito e a melhoria proposta. Prioridade: A (bloqueia ou causa erro), B (custa tempo),
C (acabamento).

| # | O que aconteceu | Efeito | Melhoria proposta | Prio |
| --- | --- | --- | --- | --- |
| 1 | Não há exportação final no estúdio; a montagem 720p foi feita por script (`piloto-06-08/montar.py`). | Fora do estúdio, sem registro na linha do tempo. | Exportação final MP4 720p na Montagem, conferida pelo ffprobe e ligada à versão da linha do tempo. | A |
| 2 | Uma fila com o item já concluído ficou “pausada” e impediu criar a fila seguinte (“já existe uma fila aberta”). | Precisei parar a fila à mão. | Fila com todos os itens concluídos fecha sozinha como “concluída”, mesmo que tenha pausado antes. | A |
| 3 | A preferência “escuta desligada” ficou guardada na extensão; a fila esperou sem aviso claro. | Minutos parados até perceber. | O estúdio mostra “extensão conectada, mas com a escuta desligada” no indicador do topo e na Fila. | B |
| 4 | Os critérios de revisão de vídeo pedem “fala” e “sincronia” mesmo quando a montagem usa o áudio original. | O revisor marca ressalva sempre, ou “ok” sem ter conferido. | Os critérios seguem a política de áudio: com o áudio original, mostram “áudio original na montagem (não avaliado no clipe)”. | B |
| 5 | Vídeo importado à mão entra com áudio “preserve”; o da fila entra “mudo” (vale o original). | Montagem incoerente entre cenas. | Um padrão por projeto (decisão do usuário: áudio original), aplicado a qualquer importação. | B |
| 6 | O cenário muda entre cenas (06 sala à noite, 07 quarto, 08 sala clara): o “Onde” vem da leitura de cada cena. | Quebra de continuidade no vídeo final. | Cenário da Biblioteca com aparência por cena (dia, noite) e texto do cenário vindo da ficha, não da leitura solta. | A |
| 7 | O pacote de análise não traz uma folha de frames por cena; montei uma (`folhas.py`). | Leitura mais lenta. | O pacote de análise inclui `folhas/Cnn.jpg` com o id e o instante de cada frame. | C |
| 8 | A transcrição automática erra palavras (“roza”, “Todos vocês viram comigo” por “virão”) e não tem locutor. | O agente precisa inferir e anotar. | Na leitura aceita, a fala corrigida e o locutor voltam para a transcrição (com origem “corrigido na leitura”). | B |
| 9 | Cada passo pela API exige montar JSON à mão (encoding, critérios, revisões). | Erros bobos (UTF-8 no Git Bash, critérios errados). | Um comando de agente (`alterlife agente …` ou ferramentas MCP) para “aprovar resultado”, “criar fila”, “iniciar fila” com validação. | B |
| 10 | O vídeo da 07 foi registrado no STATUS como dois arquivos, mas era um só (mesmo SHA-256). | Informação errada no STATUS. | A tela do resultado mostra “mesmo arquivo de …” quando a importação é deduplicada. | C |
| 11 | As leituras das cenas 01–05 usam outros nomes (“rosa branca (Alba)”, “homem de rosa vermelha (o pai)”) que as de 06–41 (“Alba (rosa imperial branca)”, “Pai (rosa vermelha)”). | A adaptação mostra papéis duplicados para os mesmos personagens. | Ao aceitar uma leitura, o estúdio sugere juntar nomes parecidos a um personagem já lido (“é o mesmo que…?”). | B |
| 12 | O áudio original fala “rosa negra”, “rosa branca”, “reino das rosas negras”, mas a adaptação troca rosas por frutas. | Fala e imagem se contradizem na montagem com o áudio original. | Mostrar na Montagem, por cena, as falas que citam termos do glossário quando o áudio é o original (decisão consciente: manter, dublar ou cortar). | A |
| 13 | A leitura de 33 cenas pelo pacote de análise deu certo, mas exigiu escrever código para montar o JSON (ids completos de frames e falas). | Tempo. | Um modo “leitura assistida” no próprio estúdio: o agente preenche cena a cena com os ids já resolvidos. | C |
| 14 | Decidir “manter” um objeto do original falha quando o projeto de origem não tem ficha dele (“no_origin_entity”). | Uma volta a mais por objeto. | “Manter” sem ficha de origem cria a ficha a partir da leitura (nome e descrição) num passo só. | C |
| 15 | Com muitas mídias no projeto, blocos fora da tela (miniatura ainda não carregada) contavam como “geração em andamento” e a fila parou antes do envio. | Fila de 16 imagens pausada. | Corrigido na .20: só indicador explícito ou bloco sem imagem à vista; geração real faz a fila esperar até 3 min. | A (feito) |
| 16 | Blocos de vídeo na grade (sem <img>) também contavam como geração; a fila parou de novo mesmo com a grade quieta. | Mais uma parada. | Corrigido na .21 (vídeo conta como mídia) e o erro agora diz quais blocos contou e por quê. | A (feito) |
| 17 | Na imagem de uma aparência nova (Luna noiva), a imagem de apoio padrão é a principal (proporções de criança): a moça saiu baixinha mesmo com o texto pedindo esguia. | Duas tentativas. | Para aparência nova, sugerir como apoio a aparência mais próxima (mesma idade/porte), não sempre a principal. | B |
| 18 | A escolha automática de imagens de apoio parava em 4 (o confirmado em vídeo): na cena 12, o Rei e o cenário ficavam fora do quadro inicial. | Personagem principal sem referência. | Corrigido: até 6 (o maior confirmado em qualquer operação), personagens primeiro, depois o cenário. | A (feito) |
| 19 | O Flow recusa imagem e vídeo com bebês quando o texto fala em deixar/abandonar (política de menores): o quadro final da 01 foi recusado e o vídeo da 01 também. | Cenas 01–05 (bebês) travam no vídeo. | Marcar no roteiro as cenas com crianças e revisar a redação antes de gerar (tom acolhedor, sem abandono); ter um plano B para essas cenas (outra composição ou narrar por objetos). Recusa não é cobrada. | A |
| 20 | O vídeo recusado pelo Flow (política) não foi reconhecido como falha pela fila: ela ficou em “gerando”. | A fila esperaria até o tempo-limite. | Reconhecer o bloco de vídeo recusado na grade (texto “Falha … políticas”) como falha, como já acontece com imagem. | A |

## Depois da etapa 1 (reuso no Flow e vídeo em Elementos, 04/10/2026)

Situação conferida com evidência; nenhum item acima muda de estado por esta etapa, salvo o que está dito aqui.

- **15, 16 e 18 — regressões preservadas** (suíte do backend inteira e os 24 testes da extensão no DOM simulado
  passando).
  - O item 18 ganhou uma proteção a mais no vídeo em Elementos: total acima do confirmado do modelo **bloqueia e pede
    a escolha**; nada é retirado sozinho.
  - A escolha automática de até 6 imagens não mudou.
- **10 — só a base:** a tabela `flow_media` liga cada mídia do Flow ao conteúdo (sha256). A tela “mesmo arquivo de…”
  continua pendente.
- **Achados novos:**
  - **21 (A, resolvido nesta etapa, em simulação).** Toda imagem gerada no Flow e reusada depois virava cópia, porque a
    fila buscava pelo nome do estúdio. A carga inicial, conferida numa cópia dos dados reais, achou **83 mídias em 61
    grupos, 21 deles com original e cópia do mesmo conteúdo**. Agora o reuso é pelo id do anexo.
  - **22 (B, pendente).** A Esteira do projeto da novela leva cerca de 6 s para responder, igual com o código anterior.
    A tela da cena espera por ela. É o caso de medir e definir uma meta na etapa de organização da interface.
