# Próxima evolução: entender o vídeo e preparar sua história

Direção solicitada por Coletex em 02/10/2026. Método inicial escolhido explicitamente pelo usuário:
**Claude da assinatura existente, por pacote de análise ou MCP, sem contratar uma API nova.**
Este documento define a entrega para Claude planejar e implementar; não afirma que ela já esteja no Studio.
Preservar correções em andamento e não alterar automaticamente o código da automação Flow/reCAPTCHA.

## Problema observado pelo usuário

Depois de importar um link, o Studio mostra frames e falas, mas não explica a história, as ações de cada
bloco, o elenco e os locais. A Biblioteca fica vazia ou depende de cadastro manual/exemplo do piloto.
O usuário quer receber uma primeira organização completa do vídeo, corrigir o necessário e seguir para
adaptação, prompts e produção. Uma transcrição isolada não representa análise visual ou narrativa.

Referências: capturas enviadas por Coletex do Studio atual e de um Studio local do amigo, que apresenta
roteiro, segmentos/cortes, personagens, ações, falas, referências e montagem em etapas compreensíveis.
Usar como referência funcional; não presumir que temos acesso ao código desse Studio nem copiar sua UI.

Vídeo disponível para experimentar: `C:\Users\Coletex\Desktop\AlterLife Studio\exemplo-novela.mp4`.
FFprobe nesta sessão: 259,1 segundos, 576×1024, com áudio. Não foi feita uma leitura narrativa completa
desse arquivo nesta sessão; não confundir com o projeto Bebe tomate de 378,2 segundos.

## O que já existe e deve ser aproveitado

- Importação por arquivo/link, jobs retomáveis, extração de falas, detecção de mudanças, blocos e frames.
- Blocos com `observed_visual`, `narrative_inference` e `uncertainty_notes`.
- Biblioteca com personagens/cenários/objetos, variantes e vínculos aos blocos.
- Aprovações humanas por revisão, propostas e proveniência.
- MCP com get_frame, list_references e propose_storyboard_patch, com verificação das evidências visuais.
- Exportação/importação de pacotes de revisão existentes: conferir o contrato antes de estendê-lo.

Ainda não há a etapa que interpreta os frames e organiza automaticamente o vídeo novo em elenco,
ações e roteiro. Whisper transcreve áudio; não deve ser tratado como leitor de personagens ou cenários.

## Experiência desejada

**Importar → entender o vídeo → revisar história e elenco → adaptar/criar → preparar prompts → produzir.**

Ao terminar a extração, mostrar que a leitura narrativa está pendente, com uma ação clara para iniciá-la.
O usuário não deve precisar cadastrar cada personagem e repetir manualmente a história de cada bloco.
Quando a resposta válida do agente for importada, criar/preencher os rascunhos e os vínculos em lote.
Criação automática de rascunhos é autorizada como parte desta direção; aprovação continua humana.
Essa direção atualiza a ideia anterior da Biblioteca, que previa apenas preenchimento sugerido sem salvar.

### Visão geral do vídeo

Sinopse, premissa, tema, gênero/categorias sugeridas, conflito central, objetivos dos personagens,
estrutura da trama, principais acontecimentos, reviravoltas e desfecho, quando presentes nas evidências.
Não forçar uma estrutura de três atos ou uma moral em todo vídeo; campos não aplicáveis podem ficar vazios.
Separar o observado do interpretado e do que ainda não foi possível identificar.

### Cada bloco

- Título que descreva a cena, sem usar apenas a primeira frase da transcrição.
- O que acontece, quem aparece e onde estão.
- Ação de cada personagem, objetos relevantes e mudanças visuais ao longo do intervalo.
- Falas vinculadas por ID e quem possivelmente fala, com atribuição incerta quando necessário.
- Função narrativa: apresentação, conflito, reação, revelação, transição, desfecho etc., quando justificável.
- Relação com o bloco anterior/seguinte e estado no início/fim.
- Evidências: IDs dos frames, tempos, IDs das falas e trechos observados.

O primeiro bloco da captura do hospital permite observar personagens e bebês no ambiente; parentesco,
profissão exata, nomes e motivação não devem ser deduzidos só da aparência. Usar áudio e contexto quando
disponíveis, rotulando inferências. Uma imagem isolada não comprova movimento, causalidade ou quem falou.

### Biblioteca criada a partir da análise

Rascunhos de personagens, cenários e objetos, com descrições visuais, evidências, frames representativos
e vínculos aos blocos. Se um nome não for conhecido, usar rótulo descritivo editável.
Não criar outro personagem a cada mudança de roupa/idade/forma: propor identidade e aparências separadas,
mantendo dúvidas de identidade para revisão. Não unir personagens semelhantes sem justificativa.
Imagens com várias pessoas precisam indicar qual elemento está sendo descrito; recorte opcional deve
preservar a fonte e não ser confundido com uma imagem nova aprovada para geração.

Frames de origem são observações/referências candidatas. Torná-los imagem-âncora de produção exige a revisão
normal. Uma transformação só deve ser cadastrada se houver evidência; não obrigar campos antes/depois.

## Como usar a conta Claude existente

### Primeira entrega: pacote de análise e resposta estruturada

1. Studio reúne manifesto, identificação/revisões do projeto e mídia, blocos, transcrição e frames com tempos.
2. Exporta pacote e instrução pronta para a pessoa enviar ao Claude. Dividir por lotes quando necessário.
   Manter imagens utilizáveis individualmente; folha de contato serve para orientação, não substitui
   evidência legível. Planejar início/meio/fim e múltiplos frames em ações/transições.
3. Claude recebe material visual e temporal e devolve um arquivo estruturado versionado, com visão geral,
   análise por bloco, entidades/aparências e vínculos. Fornecer exemplo completo do contrato.
4. Studio valida formato, IDs, fonte, revisões, tempos, evidências e limites antes de alterar qualquer dado.
5. Mostrar resumo da importação e conflitos; criar os rascunhos/vínculos automaticamente após importar
   a resposta válida, sem aprovar. Aceitar progresso parcial e deixar os blocos restantes pendentes.

Esse caminho tem uma passagem manual entre Studio e Claude. Uma assinatura Claude não é uma chave API
nem, por si só, permite ao backend invocar a conta em segundo plano. Não prometer que colar o link executa
sozinho a leitura sem essa integração. O pacote precisa ser adaptado aos limites efetivos do cliente usado.
Não pressupor que todo ZIP ou vídeo longo seja aceito em qualquer interface Claude.

### MCP como complemento

Para um cliente que consiga acessar o MCP local, reutilizar a leitura por get_frame e os serviços do
Studio, acrescentando propostas de contexto e Biblioteca com o mesmo contrato/regras. Não dar ferramenta
de aprovação ao agente. Claude na nuvem não acessa automaticamente localhost do computador de Coletex;
não expor o Studio à internet para contornar isso. Documentar somente clientes realmente testados.

## Roteiro, enriquecimento e criação futura

Manter duas camadas distintas: **análise da referência** e **roteiro da nova história**.
Na análise, conservar o que o vídeo contém e suas dúvidas. Na criação, permitir enriquecer diálogos,
ritmo, conflito, motivação, transições e final, como versões propostas. Alterar a adaptação não deve
reescrever a transcrição ou a análise da referência silenciosamente.

Elenco e cenário devem acompanhar o roteiro e alimentar os prompts de cada cena. Se o usuário mudar
uma identidade, aparência ou ação, indicar quais prompts/resultados ficam desatualizados.
Primeiro implementar análise e Biblioteca; depois acrescentar adaptação assistida e criação livre.
Evitar introduzir canvas complexo antes de validar um caminho guiado com Coletex.

## Acervo de aprendizagem e Notion

Coletex mencionou Notion para guardar vídeos de aprendizagem, storytelling, roteiro, criação futura
e categorias. Tratar inicialmente como ficha de estudo/exportação: link/fonte, sinopse, categorias,
estrutura narrativa, técnicas observadas, cenas com timestamps e ideias para uso futuro.
Não confundir uma interpretação sobre retenção com uma métrica medida de público.
Confirmar posteriormente se Notion é o destino desejado e qual página/base usar. Esta sessão não
configura integração, publica conteúdo, acessa conta Notion nem cria outra Biblioteca como fonte da verdade.
Reutilização de assets entre histórias deve ter versão/vínculo explícito e preservar os projetos existentes.

## Contrato e confiabilidade

- Toda proposta identifica projeto, hash da mídia, revisão-base, versão do contrato, agente e origem.
- Evidências devem pertencer ao projeto/bloco e cair no intervalo compatível com o que descrevem.
- Informar cobertura: blocos vistos, não vistos e insuficientes; nunca completar faltas inventando cenas.
- Separar observação visual, informação do áudio/transcrição, interpretação e criação proposta.
- Nenhuma fala ou atribuição de locutor é verdade confirmada apenas porque veio do modelo.
- Reimportar a mesma resposta não duplica entidades nem vínculos. Tratar IDs estáveis, respostas parciais,
  revisão alterada, importação interrompida e conflitos com edições humanas.
- Não sobrescrever textos revisados/aprovados. Oferecer revisão explícita para aplicar substituições.
- Quando evidências/limites do bloco mudarem, marcar descrições derivadas afetadas para nova revisão.
- Operações longas: progresso, cancelamento e retomada. Nunca disparar geração Flow durante a análise.
- Suposições iniciais: uso pessoal, vídeos de minutos, lotes de blocos, sem meta de tempo prometida antes
  do ensaio real; conta existente do usuário, sem API paga nem compartilhamento automático de material.
- Estimativas de tamanho/material antes da exportação e cobertura depois da importação ajudam a controlar
  contexto e uso da assinatura. Não inventar preço em dólares para a conta Claude.

## Ordem da entrega e aceite

1. Concluir e isolar as correções em andamento; verificar branch/commit e arquivos locais antes de começar.
2. Registrar este escopo em docs/planejamento e STATUS. Definir contrato e pacote inicial sem API nova.
3. Entregar importação da análise com visão geral, descrição dos blocos e Biblioteca em rascunho.
4. Mostrar a experiência guiada no Studio e experimentar o piloto e exemplo-novela.mp4 com Claude real.
5. Depois do aceite de Coletex: roteiro adaptado/enriquecimento, reutilização e ficha de aprendizagem/Notion.

Critérios da primeira entrega:

- Vídeo novo gera análise sem depender de nomes/itens codificados do piloto.
- Cada bloco analisado explica quem/onde/o que acontece, ou expõe insuficiência de evidências.
- Biblioteca recebe os personagens/cenários/objetos e ligações reais aos blocos, como rascunhos editáveis.
- Troca de roupa não duplica identidade automaticamente; dúvida não vira certeza e nome não é inventado.
- Usuário corrige descrições, elenco e aparências sem ter que reconstruir tudo manualmente.
- Reimportação é idempotente; resposta de outro projeto, frame alheio ou revisão antiga não entra em silêncio.
- Prompts aproveitam a descrição e o elenco revisados, com rastreabilidade e aprovação humana.
- Testes de contrato podem usar fixtures; aceite de qualidade exige análise real e revisão no Windows.
  Registrar modelo/cliente, material enviado, cobertura, falhas e ajustes humanos, sem afirmar precisão universal.

## Situação desta sessão

Documento criado fora do checkout ativo para não conflitar com Claude, que já possui alterações locais
em backend, frontend, extensão, scripts e duas migrações pendentes. Nenhuma implementação, commit ou push
de análise narrativa foi feito por Codex. Claude deve incorporar este documento ao planejamento do repo.
