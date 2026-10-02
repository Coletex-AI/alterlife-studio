# Complemento autorizado: automatizar imagens com ELTON FLOW 1.5.3

O usuário confirmou que usa a versão 1.5.3. Quer automatizar o envio do prompt e das imagens de referência ao Flow, a recuperação das imagens geradas e a entrada dos resultados no AlterLife Studio. Este pedido complementa a etapa 5; não declarar a integração pronta apenas porque o pacote neutro já existe.

## Contexto e entrega esperada

Concluir primeiro as correções pendentes do relatório `revisao-correcoes-etapas4-6-d936b4d.md`. Trabalhar sobre a ponta atual das branches e preservar as regras existentes de dados, migrações, aprovação e entrega. Não substituir trabalho de outra sessão nem reescrever histórico.

O resultado desejado é: selecionar cenas com prompts aprovados → conferir quais referências cada cena vai usar → iniciar a fila explicitamente → a extensão anexa as referências certas e envia o texto no Flow → os resultados voltam ligados à cena e à versão do prompt → o usuário revisa e aprova no estúdio.

Começar por geração de IMAGENS. Animação/vídeo é um incremento posterior, depois desse circuito funcionar. Uma pessoa usa o estúdio local, uma fila sequencial por vez. A extensão usa a sessão já aberta do Flow; não solicitar, copiar nem guardar cookies ou senhas do Google no estúdio. A geração real consome os créditos do usuário e só começa por ação explícita dele. Não disparar geração real durante desenvolvimento ou instalação.

## Código original fornecido

A pasta `ELTON-FLOW-v1.5.3` acompanha este documento no ZIP. É a cópia original encontrada no computador, não uma extensão já adaptada. Preservar o original e a atribuição; criar a versão adaptada em local separado e documentar instalação/atualização. Não confundir com a pasta do pacote portátil chamada “v2”: seu manifesto declara versão 1.3.4.

Achados da inspeção estática (não foi executada geração real):

- `sidepanel/sidepanel.js:77`: importação de TXT converte CADA linha não vazia em um prompt. O `prompts.txt` do estúdio contém cabeçalhos, nomes de cenas e texto possivelmente multilinha. Portanto não é compatível para importação direta sem um leitor estruturado.
- `sidepanel/sidepanel.js:793`: a fila envia `FLOW_BATCH_RUN` com `refImage: null`. Não envia referências de personagem/cenário/objeto do estúdio.
- `content.js:608`: `runQueue` aceita uma referência em `refImage` (data URL) ou `refImageUrl`, convertida em arquivo. Isso é uma base existente, não suporte comprovado a múltiplas referências por cena.
- `content.js:275`: a rotina tenta colar/anexar a imagem. Há detecção por alteração do HTML/contagem global de imagens e caminhos que apenas avisam quando não há confirmação. Não gerar se o anexo exigido não tiver sido confirmado.
- `sidepanel/sidepanel.js:524`: o nome de download vem de um número e dos primeiros caracteres do prompt. Adaptar para preservar o `file_prefix` do estúdio sem colocar esse identificador no texto enviado ao modelo.
- `sidepanel/sidepanel.js:579`: a espera pela API prefere o prompt correspondente, mas faz fallback para a primeira mídia nova. Isso não prova que o resultado pertence à tarefa: não importar silenciosamente uma geração concorrente.
- `sidepanel/sidepanel.js:847`: após baixar, a fila pode marcar o item concluído sem garantir sucesso do download. Diferenciar geração concluída, arquivo recuperado e importação concluída.
- `background/service-worker.js:255`: já existe recuperação de mídia pela aba logada, conversão para blob e download. Reaproveitar onde apropriado.
- `manifest.json`: permite `https://labs.google/fx/*`, sem integração atual com a origem local do estúdio. A API local também verifica `Host` e `Origin` nas escritas. Não remover essas proteções para conectar a extensão.

## Requisitos de integração

1. Registrar este complemento em `docs/planejamento/integracao-flow-referencias.md`, linkar no índice e no STATUS. Distinguir o plano, implementação, testes simulados e validação real pendente.
2. Reutilizar os serviços e versões da etapa 5. A fila precisa de identificadores explícitos de projeto, exportação, item, bloco, revisão do prompt e tentativa. O texto do prompt continua separado dos nomes de arquivo e metadados.
3. Transmitir as referências aprovadas que já constam em `reference_versions`, com identidade, variante, função e arquivo. Separar referência de identidade de frame de enquadramento. Não usar um frame observado como identidade aprovada automaticamente.
4. Mostrar miniaturas e nomes antes de gerar. Se falta uma referência obrigatória, se o arquivo sumiu ou a aprovação ficou desatualizada, bloquear o item e explicar como resolver. Não simplificar para uma referência só sem avisar quando a cena exige várias.
5. Inspecionar no Flow real os controles de referência disponíveis e seus limites antes de definir o upload múltiplo. Confirmar as referências efetivamente anexadas; remover anexos da cena anterior. Testar cenas consecutivas com referências diferentes para impedir contaminação de personagens.
6. Definir uma comunicação local autenticada e limitada entre a extensão e o estúdio. Preferir um vínculo explícito por instalação/sessão com permissões restritas a loopback e ao Flow. Não aceitar ordens de qualquer página nem liberar CORS/Origin indiscriminadamente. Não permitir executar comandos arbitrários nem acessar caminhos livres do computador.
7. O estúdio deve mostrar extensão disponível/indisponível, Flow aberto/desconectado, fila em andamento, item aguardando upload, enviado, gerando, recuperando, importando, concluído ou com erro. Interface curta e guiada, sem expor detalhes técnicos desnecessários.
8. Recuperar o resultado associado à tentativa certa. Prompt igual ou “primeira imagem nova” não basta quando há gerações repetidas ou concorrentes. Se a associação não puder ser comprovada, pedir escolha/revisão; não vincular silenciosamente.
9. Usar nome como `AL-<codigo>-B<nn>_tentativa<n>.<extensão>` e a associação estruturada no retorno. Validar o conteúdo da mídia e reutilizar os serviços de importação, hashes e revisão. Falha de download ou importação não pode aparecer como sucesso.
10. Resultados entram como “Precisa revisar”. A automação não aprova prompt, referência, imagem nem montagem. Gerar de novo conserva as tentativas anteriores; trocar o resultado aprovado mantém a confirmação existente.
11. Persistir progresso e permitir parar/retomar. Diferenciar item ainda não enviado de item cujo envio foi confirmado ou ficou incerto. Não reenviar automaticamente depois de timeout/reabertura e gastar novamente sem saber se a primeira geração concluiu. Consultar o estado antes de repetir; quando incerto, explicar e oferecer decisão ao usuário.
12. Começar com uma fila sequencial, limite de itens/tentativas e pausa clara. Validar as revisões novamente antes de cada envio. Se o usuário alterar o prompt ou as referências no meio, o item antigo fica desatualizado; não adaptar silenciosamente o pedido já enviado.

## Testes e aceite

Na nuvem, testar o contrato com a extensão e o Flow simulados, sem contas nem créditos reais. Incluir:

- prompts multilinha são um item só e cabeçalhos não viram solicitações;
- referências certas por item, ausência de arquivo, múltiplas referências e limpeza da cena anterior;
- revisões desatualizadas antes do envio e durante a fila;
- mídia concorrente não é atribuída ao item errado;
- download/importação recusados não aparecem como concluídos;
- parar, reiniciar extensão/estúdio, retomar e entrega duplicada não geram reenvio ou importação duplicada;
- nomes e IDs corretos; aprovação sempre humana;
- conexão local não aceita origem não vinculada.

Entregar instruções simples de instalação da extensão adaptada e um roteiro Windows. O primeiro aceite real deve ser apenas UMA cena autorizada pelo usuário, com imagem de referência, geração real, recuperação e importação para revisão. Em seguida, duas cenas com referências diferentes. Informar o que foi enviado, recebido e comprovado; não chamar uma simulação de integração validada.

Ao entregar, informar commits, arquivos, testes, limitações e o que precisa ser testado no Windows. Não gastar os créditos do usuário por iniciativa própria.
