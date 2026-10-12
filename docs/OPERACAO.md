# Operação do Dramatika Studio (etapas 1 a 3)

Guia prático para baixar, atualizar, instalar, usar, configurar e diagnosticar o estúdio no Windows.
Linux/macOS funcionam igual com `scripts/start.sh`. Para instalar num computador novo (perfis, dependências,
TVideo, vTower e extensão), veja primeiro [`INSTALACAO.md`](INSTALACAO.md).

Ensaio P65 com clone local da `main` e dados novos: [instalação manual isolada](INSTALACAO.md#41-instalação-manual-isolada-sem-startps1)
e [smoke TCP para colaboradores](INSTALACAO.md#42-smoke-tcp-e-páginas-para-colaboradores), sem inicializador normal,
Flow ou serviços de produção. Use somente a porta autorizada **8795**; se estiver ocupada por outra frente,
não pare nem opere o serviço/banco alheio para declarar instalação limpa. GitHub privado fica com o dono.
Método do executor: [auditoria P63 e quatro skills](metodo-execucao-e-skills/AUDITORIA-INT9-INT10.md).

> O que foi validado onde: tudo abaixo foi executado na nuvem (Linux, Python 3.11–3.14, Node 22,
> Chromium 141, PowerShell 7.4 para o `start.ps1` e para a parte PowerShell do `baixar-ou-atualizar.bat`).
> Você já rodou no seu Windows a etapa 1, o refino visual e as correções (o vídeo HEVC tocou no seu
> navegador). Os 38 testes do `baixar-ou-atualizar.bat` passaram no seu Windows (Windows PowerShell 5.1 e, em 3
> deles, o .bat inteiro pelo `cmd.exe`); **a atualização da sua cópia real com login do GitHub ainda não foi
> validada**, e o FFmpeg do seu computador não foi exercitado. Se algo
> falhar, a mensagem do script costuma dizer o que fazer; a seção [Problemas comuns](#9-problemas-comuns)
> cobre os casos previstos. **A etapa 2 refinada (páginas Biblioteca e Prompts, cadastro guiado e "Ajustar início
> e fim") ainda não rodou no Windows**: foi testada na nuvem com o piloto real, no Chromium, incluindo o fluxo de
> ponta a ponta. A versão anterior da etapa 2 (com abas) foi experimentada por você no Windows.
>
> **Etapa 3 (vídeo do computador, link público, análise e transcrição): o fluxo testado foi aceito por você no
> Windows com `7ec44c6`** (link real, download e transcrição reais, retomada da tarefa, frames até o fim); a etapa
> ainda não está encerrada ([o que falta](STATUS.md#o-que-falta-para-encerrar-a-etapa-3)). A revisão de `7509e66` achou contratos diferentes nas ferramentas reais (o `destino` do vTower,
> o arquivo padrão de cookies dele e o TVideo que escolhe o próprio modelo); esta versão corrige o estúdio para
> esses contratos, **testados na nuvem com vTower e TVideo simulados que reproduzem as assinaturas relatadas**.
> Nenhum download real nem transcrição real foi feito daqui; os reais foram feitos por você.
> Roteiro de validação: [STATUS](STATUS.md#roteiro-de-validação-no-windows-etapa-3).

## Arquivar itens de teste na Biblioteca (P47)

- Na Biblioteca global ou na Biblioteca de um projeto, abra **Mais ações → Arquivar itens de teste**.
  A lista usa nomes de teste/ensaio (inclusive Juca) apenas como indício; não decide que o item é descartável.
- Itens com vínculos de elenco, adaptação, mapeamento narrativo, cópias de origem, roteiro autoral,
  publicação, ficha de influencer ou pedido ativo ao assistente ficam fora. A conferência é conservadora,
  inclusive para registros históricos, e é repetida no momento da confirmação.
- Marque somente os candidatos desejados e clique em **Propor arquivamento**. Nada sai da Biblioteca ainda.
  Em **Para aprovar**, a pessoa escolhe **Aprovar** e **Confirmar arquivamento**, ou **Recusar**.
  Instâncias de agente e pedidos identificados com `X-Alterlife-Agente` não podem confirmar nem restaurar.
- O arquivamento usa a visibilidade lógica existente: imagens, variantes, revisões, decisões e arquivos
  permanecem intactos. Em **Arquivar itens de teste → Arquivados**, **Restaurar** devolve o mesmo item.
  Não é a ação antiga de remoção: não retira vínculos nem invalida revisões.
- Se o item mudar ou passar a ter uso depois da proposta, o aceite é bloqueado sem arquivar.
  Recuse a proposta antiga, liste de novo e confira antes de enviar uma proposta nova.

## Abrir e atualizar sem um agente (P34)

- O percurso existente de instalação/atualização é da pessoa: `baixar-ou-atualizar.bat` por duplo clique;
  após atualizar, `scripts/iniciar.cmd` abre a aplicação. Não exige sessão de agente.
- Na instalação de Coletex, o atualizador local `pesquisa/atualizador/atualizar-estudio.ps1 -Integracao
  integracao-1110a` aplica o kit aceito da INT9 com backup, avanço e conferência. Esse comando é referência
  histórica, não instrução para reaplicar uma integração antiga. Só usar o kit vigente aceito pela coordenação.
  O script controla instâncias e `main`; não é um atualizador portátil de colaboradores.
- O **ligar tudo**, atalho e painel Serviços pertencem à A03, em outra frente. Esta entrega não os duplica
  nem os declara integrados. A proposta de fechamento da P34 está no relatório da P47/P34: autonomia local
  existente comprovada; abrir todos os serviços num clique depende do aceite/aplicação da A03.
- A atualização remota com a conta de um colaborador continua não certificada. O ensaio desta entrega
  executou o `.bat` real contra um remoto local temporário e comprovou avanço e preservação dos dados;
  não conectou ao GitHub nem executou `start.ps1`, atualizador real ou serviços de produção.

## O que fazer agora (U05)

- Ao abrir a página inicial, antes das Séries, veja até cinco cartões: autorização da extensão, conexão do Flow,
  decisões pendentes, episódios parados, publicação pronta e fichas prontas para o primeiro vídeo.
  Uma resposta do assistente a uma ficha ainda não aprovada também oferece **Ver ficha**.
- Cada cartão explica o motivo e abre a página existente. **Mostrar onde** abre o mesmo destino, leva você ao
  botão real e o destaca por cinco segundos; não clica, autoriza, aprova, prepara episódios nem gera vídeos.
  Se o botão estiver bloqueado, o destaque avisa que ainda faltam informações.
- **Como conectar** mostra três passos: abrir a extensão, pedir a conexão e conferir/autorizar o código.
  Só autorize um pedido que você iniciou, com o mesmo código exibido na extensão.
- Sem ações pendentes, aparece **Tudo em dia** e a sugestão de um novo episódio; sem projetos, **Novo projeto**.
  Uma consulta indisponível nunca é apresentada como **Tudo em dia**. **Atualizar** consulta os mesmos GET.
- O roteiro ainda não aprovado abre diretamente em **Roteiro**. Outras esperas do episódio abrem **Montagem**,
  onde já ficam as etapas e confirmações. Um episódio postado não reaparece como parada ou publicação pendente.
- Nesta base, a página global de conexão da U04 ainda não está integrada: conexão/autorização abrem a
  **Fila do Flow** de um projeto existente. Sem projetos, abrem a escolha atual em `#/flow`;
  é preciso criar um projeto antes de alcançar a conexão por esse caminho. A U04 poderá substituir esse destino.
- Usa somente as consultas já existentes de projetos, Publicação, Para aprovar, Influencers, ponte do Flow,
  episódios e pedidos de ficha. Não altera a página/contador de Para aprovar nem reimplementa ações de outras frentes.
- O tutorial antigo da página inicial e o guia genérico **Como revisar** foram retirados. As explicações próprias
  dos formulários e o auxílio de atalhos de teclado continuam disponíveis.

## Ir para…: achar no Estúdio (U02)

- A caixa **Ir para…** fica no topo de todas as páginas; no computador, continua visível ao rolar. Clique nela ou
  use **Ctrl+K** (também **⌘K**). Digite um nome ou área, use **↑/↓** para escolher e **Enter** para abrir.
  **Esc** fecha; com o atalho, devolve o foco à tela anterior. Também é possível clicar no resultado.
- A busca ignora acentos e maiúsculas: `jonny ficha`, `imagem jonny`, `ep 4`, `fila`, `aprovar` e `biblioteca`.
  Cada resultado mostra o caminho, por exemplo **Influencers › Jonny › Ficha**. O número `4` não corresponde a `40`.
- O índice reúne páginas/áreas, projetos, séries e episódios (com os dados da Publicação e o agrupamento existente),
  fichas/cadastros/imagens dos influencers, entidades/aparências da Biblioteca e filas do Flow.
  **Imagens** abre o passo de imagens da entidade, não um arquivo individual; **Série** abre os episódios daquela série.
- Sem texto, aparecem **Para aprovar**, **Novo episódio**, **Influencers**, **Fila do Flow** e **Publicação**.
  **Novo episódio** leva à página Séries, onde está o botão de preparo já existente. **Fila do Flow** abre a fila
  do projeto atual; fora de um projeto, mostra os destinos de fila para escolher.
- O índice é atualizado a cada abertura, com cinco GET existentes (`/api/projects`, `/api/publicacao`,
  `/api/influencers`, `/api/library/catalog` e `/api/flow-vez`); digitar não faz novas requisições.
  Falhas parciais identificam a fonte indisponível e preservam os demais resultados. Fechar e abrir atualiza a consulta.
- Abrir respeita a confirmação de alterações não salvas. A busca não aprova, não cria projetos/episódios,
  não envia nada ao Flow e não muda o contador nem a página **Para aprovar**.

## Flow: conexão fora de projeto (U04)

- Abra **Flow** no menu superior (`#/flow`). O selo **Flow conectado/desconectado** também abre essa página,
  mesmo dentro de um projeto; a fila de cada projeto continua no seu endereço próprio.
- O quadro **Conexão com o Flow** mostra os vínculos, disponibilidade, versão, último sinal, conta e projeto aberto.
  Um pedido novo aparece automaticamente, em até cerca de **5 segundos** com o servidor respondendo.
- Em qualquer página aparece a faixa **A extensão do Flow pede autorização (código XXXX) → Autorizar**.
  Confira o código com o painel da extensão e autorize ali mesmo. Na página Flow também há **Recusar**;
  **Vincular por código** gera um código de uso único para as configurações manuais do painel.
- As consultas automáticas são apenas **GET**: `/api/flow-ponte` no shell (compartilhado com o quadro da fila)
  e `/api/flow-painel` enquanto a página Flow está aberta. Autorizar, recusar, desvincular e gerar código
  continuam sendo ações explícitas. Nenhuma consulta inicia fila, gera mídia ou chama o Google Flow.
- **Contas conhecidas** reúne observações dos vínculos e de todo o histórico das filas, sem o limite de vinte
  filas recentes por projeto. Mostra só índice e email mascarado; não consulta login nem saldo do Google.
- **Filas de todos os projetos** inclui em andamento, na vez, aguardando, pausadas e prontas, com posição de espera
  e motivo da pausa quando disponíveis. Clique no projeto/pacote para abrir a fila dele.
  A página não contém controles de iniciar/pausar filas.


## Séries com capas e etapas do episódio (UX-S9 / UX R3/R4)

- A página inicial (`#/`, também `#/series`) mostra **um cartão por série**, com capa, número de episódios,
  quantos têm arquivo de vídeo disponível e último episódio. **O que fazer agora** continua no topo.
  A série e o número da ficha de Publicação prevalecem; sem ficha, o nome `<série> — Ep. N` identifica a série e a ordem.
- Clique na capa para abrir `#/series?serie=…`: episódios em miniaturas, estados **roteiro · cenas · pronto · postado**
  e **Próximo passo** em cada um. O endereço aceita recarga; **Voltar para Séries** retorna à lista.
- A capa usa `cover_frame_id` quando disponível; sem quadro, lê o MP4 final existente no instante `cover_seconds`
  da ficha de Publicação. O vídeo fica pausado e mudo, sem controles ou reprodução automática. Nenhuma mídia é gerada.
  Na série, prevalece o episódio com final disponível cuja ficha foi atualizada mais recentemente; sem final, o quadro
  do projeto atualizado mais recentemente. Arquivo/quadro indisponível ou incompatível mostra **Sem capa**.
- **Com vídeo** não conta vídeo de origem nem arquivo ausente. Falha da Publicação mostra **vídeos não conferidos**,
  em vez de afirmar zero. Os endereços e contratos existentes de API/MCP não mudam.
- **Influencer — candidatos** fica fora desta lista: seu destino é **Influencers**.
  Pilotos comuns e projetos sem série ficam em **Avulsos**. Nomes com “ensaio”, “teste” ou “Piloto” seguido de
  identificador numérico longo ficam em **Arquivo**, recolhido. **Restaurar** devolve aos Avulsos; **Arquivar** recolhe
  novamente. A escolha persiste **só neste navegador** (`alterlife.series.archive`), sem apagar ou alterar o projeto
  no banco e sem sincronização entre computadores.
- O cartão de uma obra autoral ou de um projeto vazio oferece **Abrir episódio** e abre a visão geral do roteiro;
  o de um vídeo abre o **Estúdio**. O próximo passo do autoral não usa as aprovações de storyboard/transcrição do vídeo.
- No autoral, a linha principal é **Roteiro · Biblioteca (elenco e cenários) · Cenas · Montagem · Publicação**.
  Biblioteca mantém seu endereço; Montagem usa Produção. **Mais ferramentas** contém **Progresso por cena**
  (antiga Esteira), Prompts, Análise, Fila do Flow e História.
- No vídeo, a linha principal mantém **Estúdio · História · Análise**; as demais páginas ficam nas ferramentas.
  Ao entrar por um endereço técnico, o recolhível abre para mostrar a página ativa. Nas etapas principais, começa fechado.
- Se a consulta da Publicação falhar, os cartões permanecem disponíveis e são agrupados pelo nome;
  **Tentar de novo** consulta novamente a Publicação.
- Cada série tem **Novo episódio**: abre o preparo da F2-38 com o último episódio da ordem numérica pré-selecionado.
  Se ele tem ficha de Publicação, a série e o próximo número já vêm preenchidos. O caminho principal é **Pedir roteiro
  ao agente** (A02); o arquivo fica em **Tenho um roteiro pronto (avançado)**. Abrir o fluxo não cria projeto, aprova
  roteiro ou gera mídia.
- **Biblioteca**, no topo, abre a Biblioteca do projeto atual. Fora de um projeto, abre a escolha do projeto.
- O selo **Flow conectado/desconectado** é um link em todas as telas: abre a fila do projeto atual;
  fora de um projeto, lista os projetos com fila. Abrir não cria nem inicia fila.
- **+ Criar → Novo episódio de série** abre a escolha da série. **Cancelar** sai sem preparar outro episódio.
- Na ficha da Publicação, **Registrar como postado no TikTok** permanece visível mesmo no rascunho.
  Desabilitado, explica o que falta e oferece o atalho para a Montagem, salvar a ficha ou marcar **Pronto para postar**.
  A pergunta é **Já postou no TikTok?**; registrar não envia nada ao TikTok.

## Pendências de Produção e Esteira (UX R6)

- As duas páginas começam por **O que falta agora**: a primeira ação disponível abre a cena correspondente.
  Uma espera externa não toma o lugar de uma decisão local disponível. Falha de consulta aparece como erro, não como conclusão.
- Cenas com vídeo validado, todas as etapas concluídas e nenhuma ação ou bloqueio ficam em **cenas prontas**,
  recolhidas. Pacote exportado, vídeo provisório ou etapa reaberta continuam nas pendências.
- Na Produção, os atalhos abrem e levam a Etapas do episódio, Pacotes, Fila, Resultados, Montagem ou Edição.
  Essas seções começam recolhidas; nenhum controle foi removido. Depois das cenas prontas, a ação aponta para
  Montagem; se já há montagem final atual, aponta para Edição.
- Resultados de cenas prontas ficam recolhidos. Uma nova tentativa aguardando revisão, um aprovado desatualizado
  ou provisório volta à lista principal. Tentativas rejeitadas/substituídas ficam no histórico expansível de cada cena.
  Nos pacotes antigos, a lista de itens começa recolhida; avisos de substituição permanecem visíveis.
- Na Esteira, as cenas pendentes são agrupadas pela próxima etapa, com atalhos para cada grupo e para o lote.
  Origem/adaptação, imagens/importação e execuções anteriores ficam disponíveis em recolhíveis. Escolhas e
  limites do lote continuam os mesmos; abrir uma seção não executa nem envia nada.
- Os atalhos são internos à página: os endereços existentes não mudam. Para ver uma cena pronta ou um resultado
  antigo, expanda o respectivo resumo.

## Tempo por etapa (F2-41)

- Na visão geral do episódio, o card **Tempo e progresso → Ver Tempo por etapa** abre o painel já posicionado.
  Em **Mais ferramentas → Progresso por cena**, o painel **Tempo por etapa** mostra Preparo, Roteiro, Biblioteca, Quadros A, Vídeos,
  Montagem e Publicação. As barras separam agente, espera do Flow, recuperação/refação, espera até
  decisão humana e testes; o trecho hachurado fica **não medido**.
- **Limites e evidências** mostra primeiro/último registros e suas fontes, não início/fim presumidos
  do trabalho. Sem intervalo explícito, a parcela não vira zero nem estimativa.
- **Mais tempo medido** destaca a maior união das parcelas atribuíveis. É comparação parcial,
  não prova do gargalo nem de lentidão do modelo. Rotina local não é tempo do agente; espera por
  decisão humana inclui noite, não mede trabalho ativo. Pausa da fila antes do envio não é tempo do Flow.
- O total termina na publicação registrada ou, sem conclusão válida, no último registro disponível,
  nunca no relógio atual. Etapas podem se sobrepor: não some suas barras para obter o total.
- Na **Publicação**, a média dos últimos até cinco episódios postados aparece quando existe intervalo
  válido, com tamanho da amostra e faltas. Sem dados, a linha não aparece. Ela mede tempo decorrido,
  não comprova a meta de um episódio por dia.
- **Atualizar tempos** só consulta registros existentes; não gera, importa, aprova ou grava.

## 1. Baixar e atualizar o projeto

O **`baixar-ou-atualizar.bat`**, na raiz do repositório, baixa o projeto na primeira vez e depois o atualiza,
com dois cliques e sem depender de agentes. É um arquivo só (lote + PowerShell): funciona baixado sozinho do
GitHub ou dentro da pasta do projeto. Usa o Git do computador e nunca pede, grava ou mostra senhas e tokens.

### Antes da primeira vez

- **Git para Windows**, com o **Git Credential Manager** (já vem marcado no instalador):
  `winget install --id Git.Git -e` ou <https://git-scm.com/download/win>. O GitHub Desktop sozinho não
  basta: o Git dele fica fora do PATH. O .bat não instala nada; se faltar o Git, ele explica e para.
- Uma conta do GitHub com acesso ao repositório privado `Coletex-AI/alterlife-studio`.

### Obter o .bat na primeira vez

1. No navegador, entre no GitHub com essa conta e abra o arquivo na branch `main`:
   <https://github.com/Coletex-AI/alterlife-studio/blob/main/baixar-ou-atualizar.bat>
   (ou, na página do repositório, clique no arquivo `baixar-ou-atualizar.bat`).
2. Clique em **Download raw file** (ícone de download acima do conteúdo). Não use "Salvar link como" na
   página (isso salva o HTML) e não repasse o endereço "raw": no repositório privado ele leva uma chave
   temporária.
3. Salve o arquivo na pasta **onde o projeto deve ficar** — de preferência a pasta **acima** da sua cópia,
   se ela já existir: por exemplo `%USERPROFILE%\Desktop\Dramatika\` (a cópia fica em
   `...\Dramatika\alterlife-studio`). **Não salve dentro da cópia antiga**: a versão nova traz esse
   mesmo arquivo, e o atualizador para em vez de sobrescrever o seu (a mensagem pede para movê-lo para a
   pasta de cima). Se o navegador perguntar, escolha **Manter**.
4. Dê dois cliques. Se o Windows avisar que o arquivo veio da internet ("O Windows protegeu o computador" ou
   "Aviso de Segurança"), use **Mais informações → Executar assim mesmo** (ou **Executar**).

O que acontece depende da pasta do .bat:

| Situação | O que o .bat faz |
|---|---|
| Uma cópia Git do projeto ao lado dele (ex.: `AlterLife Studio\alterlife-studio`) | reconhece e **atualiza essa cópia**; não baixa outra |
| Nenhuma cópia | sugere `<pasta do .bat>\alterlife-studio` (Enter aceita; ou cole outro caminho, com ou sem aspas) e **baixa** (`git clone`) na branch da entrega |
| A pasta escolhida já é a cópia certa | atualiza essa cópia |
| A pasta escolhida tem outros arquivos, outro repositório Git ou o projeto sem Git (ZIP) | **para e explica**; nada é baixado nem misturado |
| O próprio .bat está numa pasta do projeto sem Git (ZIP) ou numa cópia com outra origem | **para e explica** como passar a usar uma cópia com Git (e copiar `data\alterlife` e `alterlife.toml` para ela) |

Depois de baixado, use o `baixar-ou-atualizar.bat` **de dentro** da pasta do projeto: ele vem sempre na
versão mais nova, junto com o projeto. O que ficou na pasta de cima também continua funcionando (reconhece a
cópia ao lado).

### Atualizar

1. Feche o estúdio (Ctrl+C na janela dele). Se esquecer, o .bat percebe — pela porta configurada ou pelo
   Python da própria cópia em uso — e pede para fechar.
2. Dois cliques no `baixar-ou-atualizar.bat`.
3. **Antes de mudar qualquer coisa**, ele confere: estúdio fechado; a origem (`origin`) da cópia; operação do
   Git pela metade (mesclagem, rebase); arquivos do projeto alterados ou em conflito; a branch atual; se a
   branch da entrega existe no GitHub. Então busca as novidades (`git fetch`), mostra os commits novos,
   confere se algum arquivo novo colidiria com um arquivo seu fora do Git e pergunta antes de aplicar.
4. Aplica **somente por avanço** (`git merge --ff-only`) e mostra a pasta, a branch, a versão recebida
   (commit, data e assunto) e a versão do estúdio. Então oferece abrir `scripts\iniciar.cmd`, que instala o
   que mudou e recompila a interface. Se o estúdio estava aberto, abra-o de novo aqui.

Sem novidades, ele diz "A cópia já estava atualizada" e não muda nada. A janela fica aberta até você
pressionar Enter, também quando algo falha; a última linha é **Concluído.** ou **Não concluído (código N)**.

O atualizador **nunca** usa `reset --hard`, `clean`, `stash`, rebase, `push` ou força; não troca de branch
sem a sua confirmação; não apaga nada; não instala programas. **Sempre preserva** `data\alterlife` (projetos,
aprovações, histórico, mídia), o `alterlife.toml` e qualquer arquivo fora do Git. Se a versão nova trouxer um
arquivo com o nome de um arquivo seu que está fora do Git — mesmo ignorado, como o `alterlife.toml`, que o
próprio Git sobrescreveria sem avisar —, ele para antes e diz qual é.

Quando ele para, a mensagem diz o motivo e o que fazer:

| Mensagem | O que fazer |
|---|---|
| "Há arquivos do projeto alterados nesta cópia" | desfaça as alterações listadas (GitHub Desktop: *Discard changes*; ou `git restore "<arquivo>"`), guardando antes o que importar |
| "O próprio baixar-ou-atualizar.bat desta cópia foi alterado" | veja [Escolher a branch](#escolher-a-branch-da-entrega): copie-o para a pasta de cima, desfaça a alteração na cópia e rode o de cima |
| "seguiram caminhos diferentes" | há commits só nesta cópia e outros só no GitHub; o atualizador não mistura históricos. Peça ajuda antes de mexer |
| "A versão nova traz arquivos que já existem nesta pasta fora do Git" | mova esses arquivos para fora da pasta e rode de novo; depois compare com as versões novas |
| "A branch '…' não existe no repositório" | confira a branch da entrega (abaixo); ele não procura outra sozinho |
| "O AlterLife Studio está aberto" | feche a janela do estúdio (ou outra janela usando o Python do projeto, como testes) e pressione Enter |
| "O GitHub recusou o acesso" | veja [Acesso ao repositório privado](#acesso-ao-repositório-privado) |
| "Não consegui falar com o GitHub" | confira a internet, o proxy ou o firewall e rode de novo |
| "O Git não está instalado" | instale o Git para Windows (acima) e abra o .bat de novo |
| "tem os arquivos do AlterLife Studio, mas sem o Git" | a pasta veio de um ZIP: rode o .bat de outra pasta para baixar uma cópia com Git e copie `data\alterlife` e `alterlife.toml` para ela, com o estúdio fechado |
| "não vem do repositório oficial" | a cópia tem outra origem: baixe uma cópia nova em outra pasta e copie os dados, como acima |
| "O Git recusou a pasta … por segurança" | a pasta pertence a outro usuário do Windows; se for sua, rode o comando `git config --global --add safe.directory …` que a mensagem mostra |

Códigos de saída: **0** concluído; **1** parou antes de alterar (algo a resolver, ou cancelado); **2** falha
do Git, da rede ou de acesso; **3** Git ausente. O .bat devolve esse mesmo código a quem o chamou (por exemplo,
`cmd /c`).

### Acesso ao repositório privado

O repositório é privado. Quem autentica é o próprio Git, com a conta que você escolher:

- **Git Credential Manager** (padrão do Git para Windows): na primeira vez, abre a janela de login do GitHub
  no navegador. Entre com a conta que tem acesso. A credencial fica no **Gerenciador de Credenciais do
  Windows**, não no .bat nem no projeto.
- **GitHub CLI**, se a janela não aparecer: `winget install --id GitHub.cli`, abra um Prompt de Comando novo,
  rode `gh auth login` (GitHub.com → HTTPS → login pelo navegador) e depois `gh auth setup-git`.
- **Conta errada salva** (o GitHub continua recusando): Painel de Controle → Gerenciador de Credenciais →
  Credenciais do Windows → remova `git:https://github.com` e rode o .bat de novo para entrar com a conta certa.

Nunca coloque token ou senha no .bat, no endereço do repositório ou em arquivos do projeto. Se a origem de
uma cópia tiver usuário e senha no endereço, o .bat os esconde (`***`) em tudo o que mostra.

### Escolher a branch da entrega

A branch fica numa linha, no começo do .bat:

```bat
set "ALTERLIFE_BRANCH=main"
```

A entrega está na `main`. Uma cópia feita antes, ainda na branch antiga da entrega (`claude/brave-fermat-zuqffm`),
recebe do `.bat` novo o aviso de que está em outra branch e **só troca para a `main` com a sua confirmação** (o
padrão é não). Quando uma entrega estiver em outra branch:

1. Abra no Bloco de Notas o `baixar-ou-atualizar.bat` **da pasta de cima** (fora da cópia): botão direito →
   *Editar* (ou *Abrir com → Bloco de Notas*). Troque só o nome entre o `=` e a aspa final, mantenha as
   aspas e salve. Se só existir o .bat de dentro da cópia, copie-o antes para a pasta de cima.
2. Dê dois cliques nele. Ele confere se a branch existe no GitHub (se não existir, para — não procura outra
   sozinho), avisa que a cópia está em outra branch e **só troca com a sua confirmação** (o padrão é não);
   depois atualiza por avanço.

Não edite o .bat **de dentro** da cópia: ele é um arquivo do projeto, e a alteração faz o atualizador parar
(a mensagem explica como sair disso sem perder nada). Quando uma entrega trouxer o .bat já apontando para a
branch seguinte, ele avisa no fim da atualização: basta rodá-lo de novo e confirmar a troca.

## 2. Instalação (uma vez)

Versões, origens e o perfil completo (TVideo, vTower, extensão): [`INSTALACAO.md`](INSTALACAO.md).

1. **Python 3.14** (o script aceita 3.11 a 3.14) — `winget install Python.Python.3.14` ou o instalador do
   python.org (marque *Add python.exe to PATH*). O script também encontra o Python pelo inicializador `py`. Se só
   houver um Python mais novo que o 3.14, o script para e pede o 3.14: as dependências travadas ainda não têm
   pacotes prontos para ele.
2. **Node.js 24 LTS** (o script aceita 22.13 ou mais novo) — `winget install OpenJS.NodeJS.LTS`. Só é usado para
   compilar a interface quando ela muda; depois de compilada, o estúdio roda só com Python.
3. **FFmpeg** — `winget install Gyan.FFmpeg`. Abrir e revisar projetos funciona sem ele; ele é necessário para
   analisar vídeo, gerar a cópia de compatibilidade, a prévia MP4 e o pacote CapCut. Sem FFmpeg, essas funções
   mostram "ferramenta indisponível".
4. Abra um **terminal novo** depois das instalações (para o PATH atualizar).

## 3. Iniciar e encerrar

- Duplo clique em `scripts\iniciar.cmd`, ou no PowerShell, na raiz do repositório:

  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1
  ```

  Opções: `-Porta 8750`, `-SemNavegador`, `-Reinstalar` (recria `backend\.venv`),
  `-SomentePreparar` (instala e compila sem iniciar), `-ComCDP` (instala também o Playwright do modo opcional do
  Flow pelo Chrome via CDP, por `backend\requirements-cdp.lock`; a extensão não precisa dele).
- O script: acha o Python → cria `backend\.venv` → instala `backend\requirements.lock` (ou o `requirements-cdp.lock`
  com `-ComCDP`) com
  `--require-hashes` → compila `frontend\dist` se faltar ou estiver desatualizada (`npm ci` + `npm run build`)
  → inicia `python -m alterlife` e abre o navegador em `http://127.0.0.1:8742`.
- Encerrar: **Ctrl+C** na janela. Fechar a janela também encerra.
- Rodar de novo com o estúdio já aberto não cria outra instância: o script avisa e abre o navegador.
- **Atualizar**: depois de atualizar o projeto (seção 1, ou `git pull`), rode o script de novo — o
  `baixar-ou-atualizar.bat` oferece abri-lo no fim. Ele recompila a interface se algum arquivo dela mudou e
  roda `npm ci` se o `package-lock.json` mudou. Os dados em `data\alterlife` são mantidos.

### Ligar tudo num clique (estúdio, instância do agente e atendente)

- `scripts\ligar-tudo.ps1` liga o que estiver parado, nesta ordem: o estúdio (8742) pelo `start.ps1 -SemNavegador`
  numa janela própria minimizada, esperando `/api/health` responder (até 10 min: a primeira vez instala e compila);
  a instância do agente (8799: mesmo banco e configuração, revisor "Claude Code — agente (delegação de Coletex)",
  tipo agente, registros em `data\alterlife\logs\agente-8799*.log`); o atendente de pedidos
  (`ligar-atendente.ps1`). O que já está no ar não é religado nem duplicado; um `start.ps1` desta cópia ainda
  preparando a porta também não é aberto de novo. Porta ocupada por outro programa: avisa e não mexe nela. No fim,
  uma linha (também gravada em `data\alterlife\logs\ligar-tudo.log`), por exemplo
  `Estúdio 8742: no ar · Agente 8799: no ar · Atendente: no ar`. Código de saída 0 só com tudo no ar.
- Portas: `[servidor] porta` e `porta_agente` do `alterlife.toml` (8742 e 8799 sem elas), ou `-PortaEstudio`/`-PortaAgente`.
  `-SemAgente`, `-SemAtendente`, `-AbrirNavegador`.
- **Atalho**: `scripts\criar-atalho.ps1` cria "Dramatika Studio" na Área de Trabalho (roda o `ligar-tudo` e abre o
  navegador; se algo ficar parado, a janela espera um Enter). `scripts\criar-atalho.ps1 -Inicializacao` cria o item
  de inicialização do Windows (`shell:startup`, janela minimizada, sem navegador): depois de uma queda de energia,
  tudo volta ao entrar na conta. Para tirar, apague o atalho.
- **Ajustes › Serviços** mostra estúdio, instância do agente, atendente (PID vivo e último registro) e extensão
  (último sinal). No que estiver parado, **Religar** roda o `ligar-tudo.ps1` (registro em
  `data\alterlife\logs\religar.log`). Só funciona para pessoa, na instância do estúdio, em 127.0.0.1; na instância
  do agente o botão fica desligado. A extensão não é religada daqui: abra o navegador com ela.
- `scripts\reiniciar-estudio.ps1` (parar e religar, para integrações com migração) usa o mesmo `ligar-tudo.ps1`.

## 4. Usar

### Telas

A barra superior leva às telas; cada uma tem uma tarefa:

| Tela | Para quê |
|---|---|
| **Séries / Início** | escolher uma série pela capa, abrir seus episódios com próximo passo; avulsos e arquivo reversível |
| **Novo projeto** | assistente em etapas: pacote, **vídeo do computador**, **link público** ou projeto vazio |
| **Projeto** | cinco páginas, com os botões **Estúdio · Biblioteca · Prompts · Análise · Produção** abaixo do nome do projeto (abre pelo botão *Abrir estúdio*) |
| ↳ Estúdio | revisar e aprovar o vídeo: abas Storyboard, Transcrição, Sons ([fora das falas](#sons-fora-das-falas-aba-sons-do-estúdio)) e Histórico |
| ↳ Biblioteca | cadastrar personagens, cenários e objetos e dizer onde aparecem ([Biblioteca](#biblioteca-etapa-2)) |
| ↳ Prompts | preparar e revisar o prompt de cada cena ([Prompts](#prompts-etapa-2)) |
| ↳ Análise | o que a análise automática encontrou, *Analisar de novo* e o relatório comparativo ([Análise](#página-análise-etapa-3)) |
| ↳ Produção | pacote dos prompts aprovados para gerar no Flow, revisão dos arquivos gerados ([Produção](#produção-flow-assistido-etapa-5)), montagem ([Montagem](#montagem-linha-do-tempo-prévia-e-capcut-etapa-6)) e edição profissional para o TikTok ([Edição](#edição-profissional-f2-27)) |
| ↳ Influencer | ficha do influencer ligada a um personagem, banco de movimentos e rascunhos de post, sem envio ([Influencer](#influencer-f2-26-mvp1)) |
| **Influencers** | todos os influencers (de todos os projetos) com o estado, o banco de vídeos de movimento, **Criar influencer** guiado e **Novo vídeo** em 3 passos ([Área Influencers](#área-influencers-t40)) |
| **Ambiente** (Ajustes) | como o estúdio está rodando: **Serviços** (estúdio, agente, atendente, extensão, com *Religar*; [Ligar tudo](#ligar-tudo-num-clique-estúdio-instância-do-agente-e-atendente)), servidor, pasta de dados e backup, FFmpeg, pastas de pacotes, revisor e as **ferramentas locais** (vTower, TVideo) |

Os três botões ao lado de *Novo projeto* escolhem o tema: **escuro**, **claro** ou **seguir o sistema** (a escolha
fica guardada neste navegador). Se houver alteração não salva, sair da tela pede confirmação.

Cada página tem o próprio endereço (ex.: `#/projeto/<id>/biblioteca`, `#/projeto/<id>/prompts/<cena>`,
`#/projeto/<id>?bloco=<id>`): voltar e avançar do navegador funcionam, e recarregar a página reabre o mesmo ponto.
Os botões do projeto mostram o que pede decisão (ex.: *Prompts 12 pendentes*, *Biblioteca vazia*).

### Importar o piloto (assistente)

Sem projetos, a tela **Projetos** mostra o pacote encontrado nas pastas configuradas (padrão: `pacote\piloto`)
e o botão **Importar o piloto**. O assistente tem quatro etapas:

1. **Origem** — o pacote (com duração, blocos, falas e frames) ou um **projeto vazio**.
2. **Como importar** —
   - **Copiar para o estúdio** (recomendado): vídeo, frames e JSON vão para `data\alterlife\projects\<id>\source`.
   - **Vincular (somente leitura)**: o estúdio lê os arquivos no lugar. Se a pasta do pacote mudar, a mídia
     aparece como **arquivo ausente** (blocos e falas continuam revisáveis).
   - e o nome do projeto.
3. **Confirmar** — resumo do que vai acontecer: o pacote não é alterado, nada é aprovado automaticamente,
   as etiquetas de incerteza são preservadas, reimportar não duplica.
4. **Pronto** — o diagnóstico (ex.: "SHA-256 do vídeo confere com o declarado") e **Abrir estúdio**.

Importar o mesmo pacote de novo **não duplica**: o assistente aponta o projeto existente. Para uma cópia
independente, marque "Criar outro projeto independente mesmo assim". Um **projeto vazio** (nome, idioma,
proporção) pode receber um pacote depois: o próprio estúdio oferece "Importar um pacote neste projeto".

### Novo projeto a partir de um vídeo ou link (etapa 3)

Em **Novo projeto**, além do pacote e do projeto vazio, há duas origens:

- **Vídeo do computador** — escolha o arquivo (MP4, MOV, MKV, WebM…; até 4 GB, ajustável). O navegador **envia o
  conteúdo** ao estúdio, com barra de progresso; o estúdio nunca recebe um caminho do seu disco. O original fica em
  `data\alterlife\projects\<id>\source\` com SHA-256, duração, imagem, codecs e **todas as trilhas de áudio**.
  O mesmo vídeo de novo não duplica o projeto (a menos que você peça).
- **Link público** — pelo **seu vTower**. O estúdio confere o link (só `http`/`https` públicos; recusa endereços
  locais e links com usuário e senha) e chama `vtower.downloader.baixar` num processo separado, com o `destino`
  como **caminho do arquivo final** (`Path`), como o vTower exige. **Sem cookies, de forma explícita:** o vTower usa
  sozinho `%USERPROFILE%\vTower\.vtower\cookies.txt` quando não recebe `cookiefile`; por isso o estúdio sempre
  passa um `cookiefile` **vazio**, criado numa pasta temporária dele e apagado no fim. O arquivo padrão não é lido,
  copiado, alterado nem apagado pelo estúdio. Se a função do vTower não aceitar `cookiefile`, o estúdio **não a
  chama**. Se a plataforma pedir login ou cookies, a tarefa para e explica; nada é contornado. Use só links que você
  tem direito de baixar. A extensão do arquivo guardado sai do **conteúdo** (ffprobe): o vTower renomeia o que
  baixou para `video.mp4` mesmo quando veio WebM/Matroska.

Em ambos você escolhe as **opções da análise**:

- **Falas:** *perfil básico*, *perfil preciso* ou *sem transcrição*. O que cada perfil faz depende da **função do
  seu TVideo**, que o diagnóstico inspeciona:
  - **O TVideo instalado** (`transcribe_audio(audio_path, language=None)`) **não recebe o modelo**: ele usa o da
    própria configuração (`config.whisper_model`). Então o *perfil básico* = "o modelo da configuração do TVideo"
    (o estúdio mostra qual é, mas não o escolhe) e o *perfil preciso* fica **indisponível, com o motivo**. Ele também
    **não oferece tempos por palavra**: a análise guarda só o tempo de cada fala e diz isso nos pontos de atenção.
  - Um TVideo cuja função recebe `model` (e `word_timestamps`) usaria `tvideo_modelo` / `tvideo_modelo_preciso`.
  O estúdio **não baixa modelos**: antes de chamar, procura o arquivo do modelo (o `openai-whisper` baixaria sozinho
  um modelo ausente) e roda o TVideo com o modo offline do Hugging Face. O registro da análise separa o **solicitado**
  do **aplicado** (modelo e de onde veio, tempos por palavra pedidos ou não, e por quê).
- **Idioma da fala** (detectar ou escolher) — é o idioma de quem fala, não o do projeto nem o de uma tradução.
- **Trilha de áudio**, quando o vídeo tem mais de uma (o estúdio não presume que uma delas seja dublagem).

Depois de **Enviar e analisar** (ou **Baixar e analisar**), a tarefa roda **em segundo plano** e a tela mostra o
progresso por passo: preparar o vídeo → medir o áudio → transcrever (TVideo) → ler as imagens → sugerir blocos →
escolher os frames → pontos de atenção → gravar. Você pode fechar a tela: a tarefa continua e aparece em
**Projetos › Tarefas em andamento**. Ao terminar, **Abrir o projeto**.

**O que entra no projeto:** blocos, falas e frames sugeridos, **todos como "Precisa revisar"**. Nada é aprovado.
O Estúdio continua o lugar de corrigir (limites, falas, frame de referência) e aprovar.

### Tarefas: cancelar, tentar de novo, retomar (etapa 3)

- **Cancelar** encerra o passo em andamento (inclusive o processo do vTower/TVideo) e não grava a análise pela
  metade.
- **Retomar** depois de uma falha reaproveita os passos que já tinham terminado com a mesma entrada (ex.: uma
  falha nos frames não faz baixar nem transcrever de novo). É a mesma tarefa, na tentativa seguinte. A tarefa de
  link fica ligada ao projeto que ela criou e aparece na página **Análise** dele.
- Se o estúdio for fechado no meio, na próxima abertura: um passo **local** (FFmpeg, análise) volta sozinho para a
  fila; um passo de **rede** (download pelo vTower) fica **Interrompido** e espera você clicar em *Retomar* — nada
  de rede se repete sozinho.
- Pedir a mesma análise (mesmo vídeo, mesmas opções) devolve o resultado já guardado; *Analisar de novo mesmo
  assim* força uma execução nova.

### Página Análise (etapa 3)

No projeto, **Análise** mostra cada execução da análise automática:

- **Rascunho no projeto** (projeto novo: o que entrou no Estúdio) ou **Proposta para comparar** (projeto que já
  tinha blocos ou falas, como o piloto: **nada no Estúdio muda** — revisões e aprovações ficam como estão).
- **Resumo:** vídeo, trilha usada, como as falas foram obtidas (ferramenta, função, modelo, idioma, tempo) ou por
  que não foram, quantos quadros foram lidos, cortes e transições achados, e o tempo de cada passo.
- **Limitações** desta execução, ditas por extenso (ex.: "transcrição indisponível: …").
- **Pontos de atenção** com o motivo — fala duvidosa, palavra sem tempo, fala atravessando um limite, transição
  ambígua, bloco sem frame nítido, som sem fala — e **Ir ao trecho**, que abre o Estúdio naquele instante.
- **Limites sugeridos** com a **evidência** de cada um (corte, transição gradual com a janela, pausa, intervalo
  entre falas, divisão regular dita como tal). Três coisas ficam separadas: o **limite visual**, os **tempos das
  falas** (nunca cortados nem movidos para caber num bloco: o limite vai para uma pausa perto, ou a fala fica
  marcada como atravessando) e o **frame de referência**.
- **Frames observados** com nitidez (relativa à mediana do próprio vídeo), exposição e o motivo da escolha. O frame
  mais tardio possível é o **último quadro decodificável** da imagem, não o fim do arquivo (que é exclusivo e pode
  ter áudio depois): um pedido depois dele vai para ele, com o motivo "último quadro do vídeo". Parecidos ficam no
  mesmo grupo sem perder o instante. Com muitos frames, a lista abre só com o representativo de
  cada bloco (*Mostrar todos*). Numa proposta, marque **adotar** e *Acrescentar ao projeto* para levar um frame aos
  frames do projeto, um a um.
- **Comparação com a referência do projeto** (nas propostas): distância de cada limite da referência para o limite
  sugerido mais perto, blocos sem frame nítido e, quando a análise transcreveu, a diferença de palavras (trocadas, a
  mais ou a menos, no texto inteiro em minúsculas e sem pontuação) e de tempos, dizendo com qual transcrição e contra
  quais falas (as aprovadas por você ou as atuais do projeto). Sem fala pareada, o desvio de tempo é dito como "não
  medido".
  A referência é **humana** só se os blocos e as falas do projeto estiverem aprovados por você; senão o relatório
  diz que é parcial ou automática. No piloto, aparecem os **pontos de inspeção conhecidos**: o limite aproximado
  02/03 (16,5 s) e o riso não transcrito (~16 s). Mais frames ou blocos não é sinal de qualidade maior.
  Quando há algo aprovado, aparece também a **precisão conferida**: a mesma medida feita **só nas falas e nos
  limites dos blocos aprovados**.
- **Relatório comparativo deste vídeo** (no fim da página, junta todas as análises do projeto e é calculado na hora
  com as aprovações atuais; nada é gravado nem aprovado). Para cada análise: **método** (perfil, ferramenta, modelo,
  idioma), **tempo** de cada passo e memória de pico da transcrição, **cobertura** (blocos com frame bom; quanto do
  vídeo as falas cobrem), **concordância** com o conteúdo atual do projeto (aprovado ou não: diferença ali **não é
  erro**), **precisão conferida** (só o que você aprovou; sem nada aprovado, diz *Precisão não verificada*) e
  **falhas e limitações** (passos que não terminaram, tentativas, limitações da execução). Quando a análise criou o
  conteúdo do projeto, também os **ajustes humanos** feitos depois: palavras corrigidas nas falas que ela criou,
  edições, divisões, uniões, exclusões, limites mantidos e aprovações. As **anotações de sons** têm avaliação
  separada. No fim, as limitações da integração atual (perfil preciso, tempos por palavra e dispositivo CPU/GPU não
  disponíveis com o TVideo instalado) e o que foi adiado (tradução, OCR). **Baixar (Markdown)** grava o relatório
  num arquivo, para guardar ou comparar vídeos diferentes.
- **Analisar de novo** com outras opções; num projeto com falas, *Manter as falas atuais* compara sem transcrever.

### Ferramentas locais: vTower e TVideo (etapa 3)

O estúdio usa as **suas** ferramentas sem mexer nelas: roda cada uma como processo separado, com o Python do
ambiente virtual dela, argumentos separados, tempo limite e troca de dados por arquivo JSON. Não copia, instala,
atualiza nem altera nada nas pastas delas, e não baixa modelos.

- **Onde estão:** sem configuração, o estúdio procura pastas chamadas `vtower` e `Tvideo` na Área de Trabalho
  (inclusive a do OneDrive) e diz que **detectou**. Para fixar, use `[ferramentas]` no `alterlife.toml`
  ([Configuração](#6-configuração)).
- **Ambiente › Ferramentas locais** mostra, para cada uma: pasta, Python usado, módulo e **função encontrada com a
  assinatura**, o que ela **aceita** (vTower: destino como arquivo e `cookiefile`; TVideo: modelo, idioma e tempos
  por palavra), versões, o **modelo usado** (no TVideo instalado, o da configuração dele), os **modelos de
  transcrição Whisper** no computador (só eles: `.bin` de ChromaDB e `.onnx` de outras ferramentas não entram) e o
  que cada **perfil** pode fazer. *Verificar as ferramentas* refaz o diagnóstico.
- Os parâmetros são reconhecidos pelo papel (link, destino, áudio, modelo, idioma, cookies…) e convertidos para o
  tipo que a assinatura pede (ex.: `Path`). Se a assinatura não for reconhecida, o estúdio **não chama** e diz
  por quê.
- **GPU (detecção):** o estúdio diz o que a biblioteca de inferência instalada vê (o CTranslate2, usado pelo
  faster-whisper; o torch, só se o openai-whisper estiver instalado). **Não é o dispositivo usado de fato**: quem
  decide é o TVideo, na hora, e o estúdio não mede isso.

### Revisar (estúdio)

- **Cabeçalho**: caminho (*Projetos › nome*), duração e contagens, progresso do storyboard e da transcrição e
  o menu **Exportar**. Logo abaixo, **Origem e incertezas** (clique para abrir): o que é aproximado/automático.
- **Guia rápido** (coluna da direita, pode ser ocultado no ✕): escolher bloco → assistir e ajustar → aprovar e
  seguir para o próximo pendente → repetir nas falas e aprovar o conjunto.
- **Linha do tempo**: régua em segundos e duas trilhas.
  - *Blocos*: a cor é o estado de revisão (com número e ícone); o bloco selecionado tem contorno azul.
  - *Falas*: cápsulas cinza; as do bloco selecionado ficam azuis; **listras = fala que atravessa o limite entre
    dois blocos** (continua sendo uma fala só, nos dois blocos e no SRT).
  - Passe o mouse para ver o tempo, o bloco e a fala do ponto; clique para levar o vídeo ao instante. A
    legenda abaixo explica cada cor.
- **Vídeo** (coluna da esquerda, acompanha a rolagem): **Tocar bloco NN** toca só o intervalo do bloco, com o fim
  **exclusivo** — o instante do fim já é do bloco seguinte, então a prévia para antes dele. Ao terminar, o vídeo volta
  ao último quadro de dentro do bloco (cerca de 0,04 s antes do fim) e aparece *"Fim da prévia: Bloco NN (…). O vídeo
  parou em X s e voltou para Y s; o fim continua em Z s"*: a prévia nunca muda tempo nenhum. Abaixo, a fala do
  instante atual.
- **Frames observados**: clique para levar o vídeo ao instante; os do bloco selecionado ficam realçados e o
  frame de referência tem a estrela.
- **Aba Storyboard**: no topo, a situação do storyboard inteiro; à esquerda a **lista de blocos** (clique ou
  ↑/↓; o vídeo vai para o início do bloco). À direita, o **painel do bloco**, nesta ordem:
  1. **Revisão humana** — estado, quem decidiu e em qual revisão; *Aprovar revisão N*, *Rejeitar…* (com motivo
     opcional) ou *Retirar aprovação*; e **Próximo pendente** para seguir para o próximo bloco não aprovado.
  2. **Intervalo** — início e fim salvos e o botão **Ajustar início e fim** (veja
     [Ajustar início e fim](#ajustar-início-e-fim-de-um-bloco)). O primeiro bloco começa sempre em 0 e o último
     termina sempre no fim do vídeo (os blocos cobrem o vídeo inteiro); para separar o começo ou o final, divida o
     bloco.
  3. **Descrição** — título, **visual observado** (o que aparece), **leitura narrativa** (interpretação, em
     itálico) e incertezas.
  4. **Frame de referência** — marque o frame que representa o bloco. É separado do limite: escolher outro frame
     não move o início nem o fim.
  5. Barra **Salvar** — aparece fixa no rodapé enquanto houver alteração (*Descartar* desfaz). Decidir só é
     possível com tudo salvo: a decisão vale para a revisão salva.
  6. **Falas neste intervalo**, **Dividir ou unir** (com diálogo de confirmação explicando o efeito) e
     **Histórico deste bloco** (cada revisão com o conteúdo completo).
- **Aba Transcrição**: cada fala uma vez; filtros por estado (*Precisam revisar*, *Rascunhos*, *Aprovadas*…);
  ▶ toca o trecho; ✎ edita texto, tempos e "quem fala" (Ctrl+S salva, Esc cancela); *Aprovar*; ✕ rejeita;
  lixeira exclui (pede confirmação; fica no histórico). "Acrescentar fala que o ASR não transcreveu" cria uma
  fala manual (ex.: `[risos]`).
- **Aba Histórico do projeto**: importações, edições e decisões com data, revisor e etiqueta do tipo — inclusive
  as da biblioteca, das imagens e dos prompts.
- Avisos curtos aparecem no canto inferior direito ao salvar, aprovar ou excluir.

Atalhos: ↑/↓ na lista de blocos; Alt+↑/↓ de qualquer lugar; Espaço (fora de campos) toca/pausa; Ctrl+S salva;
←/→ nos frames e nas abas.

### Sons fora das falas (aba Sons do estúdio)

Riso, música, aplauso, ruído e outros sons sem fala ficam numa **camada separada da transcrição**: não viram fala,
não mudam a revisão da transcrição e **não entram no SRT padrão**.

- **Marcar um som**: começa no instante atual do vídeo; ajuste início e fim ouvindo, escolha o tipo e, se quiser,
  uma nota. Marcado à mão já conta como **conferido**.
- **Trazer sugestões da última análise**: traz as pistas da análise como **sugestões a conferir**. Cada uma diz a
  **origem** (ex.: "volume acima do fundo do próprio vídeo num trecho sem fala transcrita" ou "texto parecido com
  riso na transcrição") e a **incerteza** (o tipo do som não é identificado; só o texto sugere riso). Para
  **confirmar**, escolha o tipo; **descartar** não apaga (a sugestão continua no histórico e no relatório).
  Repetir não duplica.
- O fone ao lado do intervalo toca só aquele trecho. **Editar** ajusta tempos, tipo e nota; marcações feitas à mão
  podem ser **removidas**.
- **SRT com os sons conferidos** (link na aba) gera um SRT à parte em que cada som conferido vira uma legenda
  própria entre colchetes (ex.: `[riso]`), sem mudar o texto de nenhuma fala. JSON e Markdown do storyboard trazem
  os sons numa lista própria.

### Ajustar início e fim de um bloco

No painel do bloco, **Intervalo › Ajustar início e fim** abre o ajuste no lugar do formulário (salve ou descarte
antes as outras alterações do bloco). Abrir não muda nada; só **Salvar limites** cria uma revisão nova.

- No topo, os três blocos: o anterior, este e o seguinte, com tempos e estado.
- Um painel para cada limite — **Início — limite com o bloco NN** e **Fim — limite com o bloco NN**. O início do
  primeiro bloco e o fim do último aparecem **travados**, com o motivo.
- Em cada painel: o campo do tempo (aceita `5,8`, `5.8` ou `0:05,8`, até milésimos), **Ir ao limite**, buscas de
  1 s, 0,1 s e cerca de 1 quadro para trás e para frente, **Ouvir em volta (±1,5 s)** e **Usar este instante
  (X s)**, que copia o tempo do vídeo para o campo.
- A linha *"Vídeo em X s · quadro exibido em Y s"*: o primeiro é o tempo pedido; o segundo, o quadro que o navegador
  de fato pôs na tela (quando ele informa — Chrome e Edge informam). Eles podem diferir um pouco: o navegador para no
  quadro mais próximo.
- **Frames perto do limite** (dois antes, dois depois; clique para levar o vídeo) e **Falas perto deste limite**,
  com o texto, o estado e a relação com o limite: *"Termina 0,04 s antes do limite"*, *"Termina exatamente no
  limite"* ou *"Pelos tempos registrados, esta fala passa do limite de 5,50 s em 0,26 s"*. Os tempos das falas
  automáticas são aproximados: confira ouvindo. **Ouvir a fala** toca só ela; **Revisar início e fim desta fala**
  abre a fala na aba Transcrição.
- **Ao salvar:** antes de salvar aparece o efeito — *"Este bloco passa a 5,80–16,50 s"*, *"O fim do bloco 01
  passa de 5,50 s para 5,80 s (ele ganha 0,30 s)"*, quais aprovações de bloco e de prompt ficarão desatualizadas —
  ou, se não der, por quê (*"O início precisa ser antes do fim"*). O vizinho acompanha: nunca há lacuna nem
  sobreposição. As falas não mudam: continuam uma fala só cada uma, e as listras da linha do tempo são recalculadas
  pelos tempos novos.
- **Descartar** desfaz o rascunho; **Fechar** volta ao formulário do bloco.

### Biblioteca (etapa 2)

A página **Biblioteca** guarda **quem e o que aparece no vídeo**: personagens, cenários e objetos da adaptação.
Cadastros novos nascem em **rascunho** e só valem depois da aprovação, sempre sobre a revisão exata.
**Salvar não é aprovar.** No **Novo episódio**, cópia idêntica conferida por hash pode herdar aprovação anterior
(F2-38). No **pacote portátil**, exige também assinatura desta instalação e importação humana (F2-40 abaixo).

**Biblioteca geral (`#/biblioteca`, UX-S8):** busca por nome de projeto ou de item, com filtros
**Todos · Séries · Avulsos · Testes** e lista compacta com capa. Ao achar pelo item, a linha informa
**Tem: …**. Testes ficam recolhidos na lista completa; a busca e o filtro Testes os mostram sem apagar nada.
O nome do projeto e **Abrir Biblioteca** levam à Biblioteca daquele projeto.

**No projeto, itens existentes primeiro:** busca por nome ou aparência e filtros
**Todos · Elenco · Cenários · Objetos**. **Adicionar** reúne cadastro, envio de imagem para preencher,
importação de pacote de personagem e acesso à importação de imagens geradas. Em projeto vazio,
os caminhos de cadastro aparecem diretamente. O exemplo do piloto continua opcional.

Cada cartão informa suas pendências; **“2 imagens esperando você”** abre **Para aprovar** só com
as decisões daquele item (`#/para-aprovar?item=<id>`). Nessa lista, **Voltar para o item na Biblioteca**
retorna ao passo Imagens e **Mostrar tudo o que espera decisão** remove o filtro. Partes ainda não
listadas na caixa continuam acessíveis por **Falta aprovar** no próprio item.
O pacote de imagens do Flow fica recolhido depois dos itens; **Abrir os pacotes de imagens** abre
e destaca a importação via `ShowDestination`, sem importar nem gerar automaticamente.

**Por onde começar** — dois caminhos separados:

- **Criar meu personagem** (ou *Novo cenário*, *Novo objeto*): do zero, com as suas palavras e imagens.
- **Usar o exemplo do piloto** (só em projetos do piloto; fechado até você clicar em *Ver o exemplo do piloto*):
  - **Entenda este exemplo** mostra dois frames de referência do vídeo original — 40 s (antes) e 52 s (depois) —
    com o mesmo personagem em duas aparências. São frames do vídeo, **não imagens da adaptação**.
  - Abaixo, os itens descritos a partir do piloto (6 verde, 7 dourado, o cartaz, os frascos, o copo). Marque os que
    quiser e acrescente como rascunho; com *"Também ligar às cenas sugeridas"* eles já entram nessas cenas. Nada é
    aprovado ao acrescentar, e os nomes são de trabalho.

**Cadastro guiado**, em 5 passos (dá para ir a qualquer passo pela barra *Passos do cadastro*). No rodapé de cada
passo: **Salvar e continuar** quando há alteração (senão *Continuar: próximo passo*), **Pular este passo** nos
passos opcionais e *Voltar*; a situação ao lado diz *Alterações não salvas* ou *Tudo salvo.*

1. **Quem é** — tipo, nome, **identidade** (o que não pode mudar entre as cenas; sem ela o item não pode ser
   aprovado) e **estilo** (como deve parecer na adaptação). *Notas* não entram nos prompts.
2. **Como aparece** — *"Não, uma aparência basta"* (o comum) ou *"Sim, cadastrar outra aparência"* (ex.: antes e
   depois de uma transformação). As outras aparências são **opcionais**; a identidade continua valendo e a aparência
   diz o que muda. Cenários e objetos não falam em transformação.
3. **Imagens de referência** (opcional) — **Carregar imagens…**: PNG, JPEG ou WebP (até 25 MB cada), com legenda e
   *Vale para:* o item todo ou uma aparência. O tipo é conferido pelo conteúdo do arquivo. Cada imagem tem revisão
   própria e a etiqueta *sua adaptação* — os frames do vídeo continuam no Estúdio, só como observação.
4. **Onde aparece** — marque as cenas (com miniatura e tempo); se houver mais de uma aparência, escolha qual vale em
   cada cena. **Salvar cenas** muda quem aparece nas cenas, não a revisão do storyboard.
5. **Conferir** — o resumo do cadastro (*O que falta revisar* lista o que ainda impede usar nos prompts) e a
   aprovação de cada parte: o cadastro, cada aparência e cada imagem. No fim, **Preparar os prompts**. O histórico e
   *Remover da biblioteca…* ficam em *Histórico e opções avançadas*.

**Itens cadastrados** — cartões com imagem, estado, aparências, imagens e cenas, pendências em
**Para aprovar**, *"Falta aprovar: …"* e o **Próximo passo** de cada item.

Mudar identidade, estilo, nome, uma aparência, uma imagem ou as cenas de um item **aprovado** avisa antes de
salvar: o item volta a precisar de aprovação e os **prompts aprovados que o usam ficam desatualizados**.

### Pacote portátil de personagem (.persona.zip, F2-40)

**Baixar:** abra **Projetos → projeto → Biblioteca**. No cartão do personagem, clique em **Baixar pacote do
personagem**, marque os **Objetos para levar junto** (opcional) e clique em **Baixar .persona.zip**. O mesmo botão
está no cartão em **Influencers**. Os objetos são escolhidos explicitamente: a Biblioteca não possui vínculo
“objeto deste personagem”, e a rotina não inventa esse vínculo nem leva todos os objetos de outro episódio.

**Importar:** no projeto de destino, abra **Biblioteca → Adicionar → Importar pacote de personagem →
Escolher .persona.zip → Importar neste projeto** (no projeto vazio, a importação já aparece).
Depois, **Abrir personagem na Biblioteca** para conferir.
Pacote recusado não cria cadastro; substitua o arquivo pelo pacote baixado novamente. Repetir no mesmo projeto
devolve o personagem já importado, mesmo que o ZIP tenha sido recomprimido; não reaplica aprovações sobre edições
locais nem duplica objetos, imagens ou ficha.

CLI no ambiente do backend, com o Estúdio aberto na porta autorizada:

```powershell
python -m alterlife.influencer.exportar pacote <personagem-id> --objeto <objeto-id> --saida Jonny.persona.zip --url http://127.0.0.1:<porta>
python -m alterlife.influencer.importar pacote Jonny.persona.zip --projeto <destino-id> --url http://127.0.0.1:<porta>
```

`--objeto` pode ser repetido ou omitido. Importação de pacote não aceita `--data-dir`: usa a **mesma rota HTTP**
da tela e do MCP, `POST /api/projects/{id}/library/persona-imports`, corpo ZIP bruto. Exportação:
`GET /api/library/entities/{id}/persona?object_id=<id>` (parâmetro repetível).

**Formato aberto `alterlife.persona/1`:**

- `persona.json`: `schema_version`, `name`, `origin` (nome do projeto de origem), `character`, `objects`,
  `influencer` e `audio` (estes dois podem ser `null`).
- Cada cadastro tem `key` local ao pacote, `data` (`kind`, `name`, `identity_spec`, `style_spec`, `notes`),
  `origin`, `state`, `unchanged`, `variants` e `references`.
- Variante: `key`, `data` (`name`, `variant_spec`, `notes`), `origin`, `state`, `unchanged`.
- Referência: `key`, `variant_key` (ou `null`), `caption`, `state`, `file`.
- `file`: `path` relativo em `visual/` ou `audio/`, `sha256` (64 hexadecimais), `bytes`, `verified`.
  Imagens: PNG/JPEG/WebP; os bytes originais não são recodificados.
- `influencer`: `fields` da ficha (sem conta: `handle` vazio), `look` com chaves do pacote (variante, mestra,
  vistas), `state`, `unchanged`, `sources_current`. Leva a revisão mais recente, não o histórico de autores/contas.
- `audio`: `file`, `origin`, `state`. Uma amostra anexada ao personagem em pacote importado é preservada na
  reexportação. A ficha atual guarda descrição/preset da voz, não uma gravação; descrição não cria amostra, e
  gravação de **Direção** não é presumida como voz do personagem.
- `persona.sha256`: SHA-256 dos bytes de `persona.json`; arquivos não declarados, ausentes, duplicados,
  caminhos inseguros e divergência de hash recusam o pacote inteiro. Limite: 100 MB somando arquivos, 25 MB por
  mídia e 2 MB de JSON. Voz é reconhecida pelo FFprobe local; não há TTS, transcrição ou geração.
- `persona.hmac-sha256`: HMAC-SHA256 dos bytes de `persona.json`, que incluem os hashes das mídias, estados e
  cadastros. A exportação assina com segredo privado de 32 bytes em `persona-hmac.key`, na **pasta de dados do
  Estúdio**, criado na primeira exportação. A criação é atômica; instâncias que compartilham os mesmos dados
  compartilham a mesma chave, independentemente da porta. A chave não entra no ZIP, na API ou nos logs.

**Estados:** herança só é permitida quando a assinatura local confere **e** a importação ocorre na instância
**humana**, sem identificação de agente. Além disso, a aprovação precisa ser vigente, com arquivo conferido na
exportação e importação. Nota: **“herdada do pacote &lt;nome&gt; (mesmo arquivo)”**, tipo agente (herança registrada,
não aprovação nova). O cadastro precisa de imagens e todas conferidas;
a aparência precisa das suas imagens conferidas. Uma imagem em rascunho continua em rascunho, mesmo quando o
cadastro era aprovado. Cadastro/aparência sem imagem, rejeitado/desatualizado e item alterado ficam em rascunho.
Ficha de influencer só herda se não mudou e todas as fontes escolhidas continuam aprovadas; remover conta ou
dado privado do texto torna a ficha alterada e ela fica em rascunho. Voz alterada/sem conferência também fica em
rascunho. Pelo **MCP**, por instância de **agente** ou por pedido identificado com `X-Alterlife-Agente`,
**tudo fica em rascunho**, mesmo se a assinatura local for válida: nota **“importação por agente: aprovações não
herdadas”**. Pacote sem assinatura, de outra instalação ou com HMAC inválido também chega **todo em rascunho**,
com nota **“pacote de outra origem: aprovações não herdadas”**. Isso vale para cadastros, variantes, imagens,
objetos, ficha de influencer e voz. O motivo fica na nota da revisão inicial, da ficha e no histórico/resultado.
Reimportar não eleva estados: um pacote já importado em rascunho continua assim até a decisão na tela.

**Privacidade e confiança:** o pacote não leva caminhos absolutos de armazenamento, raízes de importação,
contas, `handle`, emails, autores/decisores, cookies, tokens de serviços ou histórico bruto. Caminhos absolutos,
emails e identificadores `@` encontrados nos textos são omitidos; não coloque segredos nos campos criativos.
Hashes continuam verificando a integridade; recalcular hashes e declarar `"state": "approved"` não autoriza
herança. Sem HMAC válido desta instalação, o pacote é importado para revisão, não aprovado. Alteração/incompletude
que não confere com os hashes ainda recusa o ZIP inteiro. Importar não cria nem troca a chave; restaure-a pelo
backup da pasta de dados se precisar preservar a confiança em pacotes anteriores.
A migração `0046` (renumerada na INT8; a 0045 é o orçamento de fala) acrescenta os registros idempotentes e a amostra de voz; não altera tabelas da Esteira.

### Prompts (etapa 2)

A página **Prompts** tem um prompt por **cena** (bloco do vídeo). À esquerda a lista de cenas, com o estado de
cada prompt (↑/↓ troca de cena); à direita a cena escolhida, em sequência — *Escolher cena → Conferir personagens e
referências → Preparar texto → Revisar*:

1. **Escolher cena** — o cabeçalho mostra a cena (número, tempo, título), a revisão e o estado dela no Estúdio,
   com o link *Abrir no Estúdio*.
2. **Conferir personagens e referências** — quem aparece, nas versões atuais (*Editar quem aparece* acrescenta, tira
   ou troca a aparência), e as imagens. Se algo impede a aprovação, **Antes de aprovar, resolva:** lista cada
   pendência com o link direto: *Abrir no Estúdio* (cena não aprovada) ou *Resolver na Biblioteca* (item, aparência
   ou imagem não aprovados). O texto pode ser preparado mesmo assim; só a aprovação espera.
3. **Preparar texto** — **Preparar prompt** monta o texto a partir da cena e de quem aparece, sem inventar dados (a
   **câmera** fica em branco para você decidir). Primeiro aparece o **texto legível**, com **Copiar**.
4. **Revisar** — a revisão humana (*Aprovar revisão N* só com cena, itens, aparências e imagens aprovados e os
   campos com * preenchidos; o cartão lista o que falta) e **Editar prompt**: os campos em três seções que abrem e
   fecham — *Quem aparece e estilo*, *A cena: enquadramento, ação, câmera e duração* e *Continuidade e o que
   evitar* (as seções com campo obrigatório vazio já vêm abertas). **Ctrl+S** salva só os campos alterados; cada
   salvamento é uma revisão nova. Depois, as **versões usadas nesta revisão** (cena, itens, aparências e imagens,
   com o SHA-256) e o **histórico deste prompt**.

**Quando algo muda depois** (a cena no storyboard, um item, aparência ou imagem da biblioteca, ou quem aparece), o
prompt aprovado fica com **Aprovação desatualizada** e aparece *"O que este prompt usou mudou depois desta
revisão"*, com o nome do que mudou. **Nada é atualizado sozinho.** Você escolhe:

- **Usar as versões atuais e manter o texto**: nova revisão com as versões atuais e os seus campos como estão;
- **Preparar o texto de novo…** (pede confirmação): os campos voltam a ser montados a partir da cena e de quem
  aparece nela; o texto anterior continua no histórico.

Em qualquer caso, a nova revisão precisa de uma nova aprovação. Prompts de cenas que foram unidas ou removidas
aparecem no fim da lista, **só para leitura**. A página não tem botão de gerar nem de Flow: o prompt é só texto.

### Aprimorar com um agente (pacote e proposta)

O estúdio **não chama nenhum agente nem API**: você leva o pacote a quem quiser (por exemplo, o Claude) e traz a
resposta de volta.

1. **Pacote para o agente (.zip)** (na seção **Aprimorar com um agente (opcional)**, no fim da página Prompts,
   fechada até você abrir; abre sozinha quando há proposta esperando): leva `LEIA-ME.md` (instruções para o agente),
   `pacote.json` (blocos, falas, elenco, biblioteca e prompts atuais, com as versões exatas),
   `proposta-modelo.json` (esqueleto da resposta), `imagens/` (imagens da adaptação) e `frames/` (frames do
   original usados como guia). O vídeo não vai.
2. O agente devolve uma **`proposta.json`** (formato `alterlife.prompt_proposal/1`) só com os prompts e campos que
   quiser mudar — um prompt com `fields` vazio faz o arquivo inteiro ser recusado.
3. **Importar proposta…**: o arquivo é conferido inteiro (formato, campos, prompts deste projeto, revisões). Se
   algo estiver errado, aparece **"Proposta recusada: nada foi gravado."** com a lista dos erros. Uma proposta
   válida fica **pendente**: importar não aprova nem troca o texto de nenhum prompt, e nada nela é executado.
4. No passo **Revisar** da cena aparece o cartão **Proposta de …**, com a **comparação campo a campo** (atual × proposto).
   Se o prompt mudou depois da revisão que o agente leu, o cartão avisa. Marque só o que quiser e clique em
   **Aceitar N campo(s) — nova revisão em rascunho**: os campos aceitos entram numa revisão nova, **não aprovada**.
   **Descartar proposta** não muda o prompt.

Nada na etapa 2 gera imagem ou vídeo, usa o Flow ou chama APIs pagas.

### Produção: Flow assistido (etapa 5)

Pelo pacote, o estúdio **não gera nada, não abre o Flow e não gasta créditos**: ele prepara o pacote e recebe de
volta o que você gerou. A fila automática de imagens pela extensão está na seção seguinte.

1. **Pacote para gerar no Flow.** Escolha *Vídeos* ou *Imagens* e clique em *Montar pacote*. Entram só os prompts
   **aprovados na revisão atual**; os outros blocos aparecem em *Blocos que ficaram de fora*, com o motivo. O zip
   (*Baixar pacote*) traz `prompts.txt` (todos na ordem), um `.txt` por item, as referências aprovadas da
   Biblioteca, o frame de enquadramento do original quando houver, `manifesto.json` (revisões exatas de prompt,
   bloco e referências) e `LEIA-ME.txt`.
2. **Gere no Flow com a sua extensão** e salve cada arquivo começando pelo **prefixo do item** mostrado no pacote
   (ex.: `AL-3f9a2c-B03_tentativa1.mp4`). O formato próprio da extensão ainda não foi conferido no seu computador.
3. **Resultados gerados.** *Importar arquivos gerados* aceita MP4, MOV, WebM, PNG, JPEG e WebP (até 500 MB cada).
   Com o prefixo, o arquivo se liga sozinho ao item; sem ele, escolha o item no cartão e clique em *Ligar ao item*.
   O mesmo arquivo importado de novo não duplica.
4. **Revisar.** Os resultados ficam agrupados por bloco. *Aprovar* e *Rejeitar* são decisões suas; rejeitado
   continua na lista. Aprovar um segundo arquivo para o mesmo bloco pede confirmação e o anterior fica
   **substituído**. Vídeo mais curto que o planejado ganha aviso; o áudio do vídeo gerado fica mudo na montagem.
   Se o prompt mudar depois da exportação, o resultado fica **desatualizado** e não pode ser aprovado: exporte de
   novo e gere outra vez.
5. **Imagens do vídeo em Elementos (escolha padrão).** Sem escolha na tela da cena, o pacote de vídeo leva **só o
   Quadro A**, sem as referências do elenco — isso aparece como aviso no pacote, na Esteira e na tela da cena. A tela
   da cena mostra a **escolha padrão** proposta (regra do agente: os essenciais com imagem da própria aparência, depois
   os só com a imagem principal, na ordem do elenco, até o limite do modelo contando o Quadro A). Ela só vale ao
   clicar em *Aplicar escolha padrão* (ou `POST /api/prompts/{id}/video-references/default` com `model`): grava uma
   revisão nova do roteiro, em rascunho, com autor **“regra do agente (escolha padrão)”** e o motivo de cada imagem;
   aprove de novo antes do pacote. Uma escolha existente (sua, mesmo “só o Quadro A”, ou da própria regra) nunca é
   trocada. “Só o Quadro A” vale como escolha quando é gravado na cena (lista vazia em
   `PUT /api/prompts/{id}/video-references`, mesmo numa cena ainda sem escolha).
6. **Conferir o pacote antes de enviar.** `GET /api/flow-exports/{id}/check` (opcional `item_code` e
   `video_mode`) confere o texto exato do zip contra o roteiro aprovado: identidade dos essenciais, Ação, Câmera,
   Continuidade, Falas e duração planejada; modo; imagens esperadas × anexadas (ids e SHA-256, inclusive o arquivo no
   zip); limite do modelo; escolha das imagens; duração que cabe (até 40 ms acima do máximo do modelo cabe, pela
   tolerância da linha do tempo); aprovação em dia; a linha INPUTS × anexos (`inputs:ordem`) e base × variante na
   Identidade (`identidade:contradicao`). Desde a F2-25 vale também para o pacote de **imagem e de quadro** (texto,
   aprovação, essenciais, Continuidade, INPUTS, base × variante e as imagens do zip). Cada item volta `ok`, `falta` ou
   `diverge`, com o trecho esperado e o encontrado. Só leitura. **Cena com personagens indo só com o Quadro A sem
   escolha gravada é `diverge`** (lição da humanização da C11).
   - **Linha INPUTS (F2-25).** O Estúdio escreve, logo depois do título (e da abertura de Elementos ou do quadro
     final), `INPUTS (imagens anexadas, nesta ordem): Imagem 1: …; Imagem 2: …`, pela ordem real dos anexos daquele
     pacote: no quadro, os personagens, o cenário e os objetos; no vídeo, o quadro inicial primeiro. Frases com
     “Imagem N” (ou “a segunda imagem”) escritas à mão no roteiro saem do texto do pacote, com a transformação
     listada e um aviso; o roteiro aprovado não muda. No pacote de imagem sai também texto de clipe (“do começo ao fim
     do clipe”). Lição do quadro A da C03 do ep. 4, em que a foto do Limão virou “o quadro inicial”.
   - **Base × variante.** Cenário com variante: a Identidade usa **só a descrição da variante** (escreva-a completa);
     personagem e objeto: base + variante, marcada “a variante substitui o que contradiz a base”. Roteiros escritos
     antes da F2-25 seguem a regra nova ao atualizar o roteiro (refresh), se a Identidade não foi editada à mão; a
     conferência aponta `diverge`/`falta` até lá.
   - **Cenário vazio.** A descrição do cenário é escrita para a imagem VAZIA da Biblioteca (“Sem personagens, sem
     pessoas…, cenário vazio.”). No texto da CENA (quadro, imagem e vídeo) essas orações saem da Identidade do cenário
     (no roteiro gerado e, para roteiros antigos, no pacote, com a transformação listada); na imagem do item da
     Biblioteca elas continuam. Se sobrar alguma, a conferência dá `identidade:cenario-vazio` = `diverge`.
7. **Rotina por cena** (`python -m alterlife.routine`). Em Elementos, numa cena sem escolha
   das imagens do vídeo, com o roteiro aprovado e escolha padrão disponível, aplica a escolha padrão (modelo da tarefa)
   e aprova só essa revisão por `autonomia/decidir`, com delegação válida de `prompt_cena` para o agente identificado;
   sem delegação, fica em rascunho para revisão humana. Nunca troca uma escolha existente.
   Agente não confirma início/reenvio com gasto; essa decisão permanece humana.
   A fila só é criada com a conferência acima em `ok` e as linhas de `--linha` presentes no texto exato;
   senão, exceção com os itens
   `falta`/`diverge`. Cena que ainda espera o Quadro A: a rotina monta o pacote do quadro pela Esteira, se faltar
   (nada é gerado), e o confere pela mesma conferência antes da fila do quadro — `conferencia_quadro_divergente` ou,
   conferido, `quadro_a_pendente` (a rotina não cria a fila do quadro).
8. **Travas de identidade antes do vídeo (F2-24).** Lição do ep. 4: quadro A com personagem diferente da referência,
   quadro rejeitado enviado e quadro rejeitado reaprovado por outro agente.
   - **Conferência de identidade:** aprovar (ou usar em provisório) uma imagem de cena exige, para **cada personagem
     do elenco**, ok/falha + nota (formato da cabeça, rosto, cor, roupa), comparando com a referência aprovada. Na
     tela da cena, o quadro aparece **lado a lado** com a referência aprovada de cada personagem; a decisão só libera
     com todos conferidos. API: `GET /api/flow-results/{id}/identity` (URLs, conferência registrada e se está aprovado
     agora) e `GET /api/flow-results/{id}/identity-sheet.jpg` (a folha montada); na decisão, `identity: [{entity_id,
     status: ok|falha, note}]`. Recusas: `identity_check_required` (falta alguém) e `identity_check_failed` (uma falha).
   - **Trava no envio:** item de vídeo cujo quadro anexado não está aprovado **agora** (rejeitado, substituído, de
     volta à revisão ou outro aprovado depois) não vai ao Flow: a fila não é criada, não inicia nem retoma, e o item é
     bloqueado antes do envio — código `start_frame_not_approved` (no item da fila: `blocked_code`). Nada é enviado.
   - **Reaprovação de identidade:** decisões novas de imagem/resultado são humanas; nenhum agente reconsidera
     identidade, nem o autor de uma rejeição histórica. Uma pessoa pode desfazer a rejeição com nota
     (`rejection_override_note_required` sem nota). O nome de agente no histórico antigo permanece preservado.
     `X-Alterlife-Agente`, `--agente` ou `ALTERLIFE_AGENTE` identificam a execução; não concedem autonomia.
     Delegações de baixo risco são escolhidas em **Para aprovar → Ferramentas do agente → Autonomia do agente**, com escopo e validade;
     consulte [MCP.md](MCP.md#autonomia-por-tarefa-p36p45-migração-0050) para a lista fechada e os limites.
   - **Rotina:** antes de criar a fila de vídeo, exige o quadro aprovado agora (`quadro_a_nao_aprovado`) e a
     conferência de identidade registrada, toda ok (`identidade_nao_conferida`). Quadro aprovado antes da F2-24 (sem a
     conferência) precisa de uma decisão nova com ela.

### Novo episódio da série (F2-38: preparo, etapa 0)

Em **Séries**, clique em **Novo episódio**, ou use **+ Criar → Novo episódio de série** no topo.
Escolha a série e confira **Episódio anterior** e **Série**. Caminho principal: escreva a **Ideia do episódio** em
uma linha (pode ficar vazia) e clique em **Pedir roteiro ao agente**. Caminho avançado: abra **Tenho um roteiro
pronto (avançado)**, preencha **Número do novo episódio** e use **Escolher arquivo de roteiro**, ou
**Colar o conteúdo do arquivo em vez de escolher**. Clique em **Preparar episódio** e, depois, em **Abrir roteiro**
para ler a proposta e decidir. **Cancelar** fecha o formulário sem preparar outro episódio.
Sem episódio anterior, o formulário indica **Novo projeto** para começar a série.

**Roteiro pedido ao agente (A02).** O pedido `episode_script` (base de pedidos da F2-43) tem a **série** como alvo e
o episódio anterior em `source_project_id`; o anterior com ficha de Publicação precisa ser da mesma série. A base do
pedido é o maior número de episódio conhecido da série (Publicação ou preparo); a instrução pede o seguinte. A tela
consulta a cada 2 s e mostra **aguardando o agente**, **o agente está escrevendo**, **roteiro proposto: conferir e
aprovar** (botão **Conferir e aprovar** abre o Roteiro do episódio novo) ou **cancelado**; pedido ativo oferece
**Cancelar pedido**. Um agente conectado ao MCP atende seguindo
`estudio/skills-dramatika/roteiro-episodio-pelo-agente/SKILL.md` e prepara pelo mesmo `prepare_new_episode`.
Concluir exige `result_ref = project_id:revisão` de um roteiro **proposto** (nunca aprovado ou recusado), de um
preparo concluído desta série, com número maior que a base e projeto criado depois do pedido. Sem agente atendendo,
o pedido fica aguardando; responder nunca aprova.

O mesmo serviço é usado pela tela, CLI e MCP: **`POST /api/episodes/new`**, corpo
`{series, episode, source_project_id, script}`. A CLI envia o conteúdo do arquivo em `script`:

```powershell
python -m alterlife.routine episodio novo --serie "A Herança do Seu Abacaxi" --ep 7 --de "<id-do-ep-6>" --roteiro roteiro.json --url http://127.0.0.1:<porta-autorizada> --agente "<operador>"
```

O preparo cria um projeto único por série/número, usa a cópia existente da Biblioteca (`/library/copy`), propõe o
roteiro pelo serviço autoral e cria a ficha de Publicação **em rascunho**, com cinco tags iniciais editáveis.
A Esteira termina o **preparo** e fica em **aprovar roteiro**. Não materializa cenas, não gera imagens/vídeos,
não chama Flow, não aprova roteiro, produção ou Publicação. Sucesso do preparo retorna código 0, mesmo esperando
a aprovação; erro da CLI retorna 2. A continuação normal da Esteira mantém código 3 nas esperas.

**Herança da Biblioteca:** somente a cópia com bytes conferidos na origem **e** no destino, iguais ao SHA-256
registrado, herda a aprovação vigente, anotada como **“herdada do &lt;projeto&gt; (mesmo arquivo)”**, tipo agente.
Referências não aprovadas, hash ausente/divergente e item renomeado ficam em rascunho. Cadastro/aparência sem imagem
conferida também ficam em rascunho; um arquivo divergente impede a herança do cadastro/aparência a que pertence.
Cada item mantém sua própria decisão: uma referência em rascunho não é aprovada só porque o cadastro está
aprovado. As imagens herdadas são cópias físicas independentes. Nada mais recebe aprovação automática.

**Retomar:** envie o **mesmo** comando/arquivo, inclusive após fechar a CLI. Cada item copiado, proposta e ficha
é gravado junto com seu `episode_checkpoint`; uma interrupção desfaz só o passo incompleto. O que já terminou
não é repetido. Outro arquivo/projeto anterior para o mesmo número é recusado: abra o projeto existente em
**Roteiro** para revisar a história, em vez de criar um segundo episódio.

#### Formato de roteiro.json

É o corpo de `propose_authored_script`: `expected_revision` **0**, `story`, `scenes`, `sources_read` e `note`
opcional. Não inclua `project_id` nem `agent` no arquivo. Use IDs da **Biblioteca do episódio anterior** em
`entity_id`, `variant_id`, `speaker_entity_id` e `acting`; o preparo troca todos pelos IDs das cópias.
`sources_read` vem de `current_sources` de **`get_authored_script(<anterior>)`** (ou
`GET /api/projects/<anterior>/authored-script`). Mantenha revisão, estado e decisão como lidos; leitura velha
é recusada antes de criar o projeto. O serviço lê as cópias e registra suas fontes exatas na proposta nova.

Cenas/falas novas usam `key: null`, sem `derived_from`. Tempos são inteiros em **microssegundos**:
`8_000_000` = 8 s (no JSON, escreva `8000000`). Cada cena tem 1–20 s; 1–60 cenas, soma até 180 s.
Falas ficam dentro da cena, com personagem no elenco ou `speaker_label` para narrador; objetos em `props` (até 6),
cenário em `setting`, aparência opcional em `variant_id`. `where`, `what`, `starts`, `ends`, `acting`, `objects`
e `camera` documentam a direção; a continuação da Esteira exige os campos essenciais antes da produção.

**Exemplo real, C01 do ep. 6**, transcrito de `producao/heranca-seu-abacaxi/ep06/scripts/03-propor-roteiro-longo.py`
e dos IDs/fontes do registro histórico do episódio. É um recorte de uma cena, não o roteiro inteiro nem uma
aprovação para produção. Antes de usar, substitua `sources_read` pela leitura atual da Biblioteca escolhida:

```json
{
  "expected_revision": 0,
  "story": {
    "title": "O segredo da Dona Ameixa",
    "cast": [{"entity_id": "ee9cf904-bb8b-47a8-9adb-4706f964b3ec", "variant_id": null}]
  },
  "scenes": [{
    "key": null,
    "title": "C01 — A chave secreta diante do espelho",
    "planned_duration_us": 8000000,
    "where": "hall centro livre",
    "what": "Dona Ameixa sozinha no hall exibe a chave preta antiga na palma aberta colada à lente com olhar enigmático diante do espelho da mansão.",
    "starts": "No quadro A (0,0 s), Dona Ameixa já está com a mão direita estendida para a câmera exibindo na palma aberta uma chave preta antiga que reluz em primeiro plano, queixo erguido e olhar penetrante por cima dos óculos dourados diante do espelho da mansão.",
    "ends": "Termina: Dona Ameixa sustentando o olhar enigmático com a chave em riste.",
    "acting": [{"entity_id": "ee9cf904-bb8b-47a8-9adb-4706f964b3ec", "visible": "Dona Ameixa em primeiro plano exibindo a chave preta antiga na palma da mão estendida", "emotion": "soberba, enigmática e desafiadora"}],
    "objects": "Chave preta antiga de ferro fosco com relevo esculpido repousando na palma da governanta.",
    "camera": "Plano médio fechado no peito e na chave (cintura para cima), câmera fixa; luz quente do espelho dourado.",
    "cast": [{"entity_id": "ee9cf904-bb8b-47a8-9adb-4706f964b3ec", "variant_id": null}],
    "setting": {"entity_id": "bd33ac4d-6c72-4198-9a07-407dd51cd894", "variant_id": "d1b4552f-cd65-4bf0-b2f8-9a7b05cb5b1b"},
    "props": [{"entity_id": "18ecef05-a9ce-4a6e-a1d6-8ddd3d55b11a", "variant_id": null}],
    "lines": [{"key": null, "speaker_entity_id": "ee9cf904-bb8b-47a8-9adb-4706f964b3ec", "text": "Seu Abacaxi pensa que manda, mas o cofre oculto é meu!", "start_us": 300000, "end_us": 4200000}]
  }],
  "sources_read": [
    {"kind": "identidade", "ref_id": "ee9cf904-bb8b-47a8-9adb-4706f964b3ec", "revision": 1, "state": "approved", "decision_id": "c0846ff9-a2f7-46b8-b653-2079f3ea6b44"},
    {"kind": "identidade", "ref_id": "bd33ac4d-6c72-4198-9a07-407dd51cd894", "revision": 1, "state": "approved", "decision_id": "c7164e31-3767-48c3-932a-e9672a69d5db"},
    {"kind": "aparencia", "ref_id": "d1b4552f-cd65-4bf0-b2f8-9a7b05cb5b1b", "revision": 1, "state": "approved", "decision_id": "7d3c448a-ddf4-4aa3-9d3f-dd94ec39e6d8"},
    {"kind": "identidade", "ref_id": "18ecef05-a9ce-4a6e-a1d6-8ddd3d55b11a", "revision": 1, "state": "approved", "decision_id": "4ce33fb2-9a1f-4a70-bd06-c9fc57b2bc29"}
  ]
}
```

### Esteira do episódio (F2-32)

Com o roteiro autoral aprovado e as referências da Biblioteca prontas, registre na **Produção → Esteira**
o teto de créditos e o projeto/conta do Flow. Execute `python -m alterlife.routine episodio <projeto> --ate edicao
--url <instancia-autorizada> --agente <operador>`. `--ate` aceita `preparo`, `roteiro`, `objetos`, `quadros`, `identidade`,
`videos`, `revisao`, `final` e `edicao`; repetir retoma o que existe, inclusive após fechar a CLI.
Toda imagem no Flow é **×1** (quadro A, objeto e referência), por decisão de Coletex em 09/10/2026.
O único candidato aprovado segue; rejeitado fica sem `selected_frame` e exige `refazer Cxx --motivo …
--prompt-patch …`, revisão do patch e um novo envio ×1. Filas novas recusam ×2/×3/×4; filas antigas
continuam legíveis como histórico, mas não podem enviar nessa quantidade.

As três paradas normais são **quadros A**, **vídeos** e **pronto para postar**. A primeira exige seleção e
conferência de identidade por personagem, comparando começo e fim. A segunda exige seleção, folha densa de
0,2 s, fala conferida e emendas explicitamente confirmadas na Montagem. A terceira exige os sete itens da
Edição profissional F2-27. As decisões são registradas pelo humano/revisor no Estúdio; a esteira não aprova
roteiro, patch, identidade, vídeo nem edição e não publica. Pendências anteriores do roteiro/Biblioteca são
pré-condições, não aprovações automáticas.

Refação dentro da parada em curso: `python -m alterlife.routine episodio <projeto> refazer C09
--motivo "ouro antes da revelação" --prompt-patch "barra ainda preta no quadro A" --url <instancia-autorizada>`.
O patch fica em rascunho: revise-o no Estúdio e retome. Só a cena indicada perde seus resultados atuais;
O patch substitui `still` (quadro) ou `action` (vídeo), preservando os demais campos e o texto culpado no histórico;
motivo, texto culpado e patch ficam no histórico, inclusive se o mesmo pedido for repetido.

Estado e checkpoints vivem no histórico SQLite do projeto (`episode_checkpoint`), com revisão otimista,
ids dos pacotes/filas/renderizações e decisões. Não há migração nem novo `ESTADO.json`. A pasta local guarda
mídias de revisão e telemetria, não a fonte de verdade. Créditos somam tentativas que podem ter gasto;
custo lido e teto aparecem na faixa. `confirm_spend` só sai com teto gravado e conferência da fila válida.

Limite de imagens interrompe antes de reenviar: troque conta/projeto na faixa e autorize `allow_copy`.
Troca com gasto possível não repete a geração. Referência ausente só recebe cópia com autorização;
item que não voltou pede procura da mesma tentativa na Fila. Leitura divergente para com motivo.
Toda folha de identidade mostra o aviso **estado inicial, não final**; a verificação é do revisor,
não detecção automática. A CLI devolve o estado e código 3 para esperas; código 0 quando o recorte termina.
Esta implementação não revoga a pausa vigente de geração: use somente instância/execução autorizadas.


Arquivos em `data/alterlife/projects/<id>/flow/` (`exportacoes/` e `resultados/`); tudo entra no histórico.

### Produção: imagens automáticas no Flow (extensão AlterLife Flow)

Complemento da etapa 5, **só para imagens**. O estúdio continua sem abrir o Flow: quem envia é a extensão
**AlterLife Flow** (versão própria do estúdio, derivada da ELTON FLOW 1.5.3), no seu navegador e na sessão do Flow que você já abriu. Nada sai
antes de você clicar em **Iniciar**, e cada envio gasta créditos da sua conta.

1. Instale e vincule a extensão: `scripts\extensao-flow.ps1` e [`extensao/LEIA-ME.md`](../extensao/LEIA-ME.md).
2. Em **Produção → Imagens automáticas no Flow**, marque as cenas e clique em **Conferir referências**: miniaturas,
   nomes e o que impede cada cena (personagem sem imagem aprovada, arquivo ausente; acima de 3 imagens — o limite da geração de imagem — as excedentes
   ficam fora do pedido e aparecem como aviso). O frame do
   vídeo original não é enviado.
3. **Criar fila (não envia)** e depois **Iniciar** (confirme o gasto). **Pausar** e **Parar** a qualquer momento.
4. As imagens chegam em *Resultados gerados* como "a revisar" (`AL-<código>-B<nn>_tentativa<n>.png`). Se um envio
   ficar "incerto", use **Procurar de novo (não gasta)** antes de pedir **Nova tentativa**.

Situação: testado na nuvem só com um Flow simulado; o aceite real é seu (primeiro uma cena, depois duas com
referências diferentes). Detalhes: [`docs/planejamento/integracao-flow-referencias.md`](planejamento/integracao-flow-referencias.md).

### Vez global do Flow: uma fila ativa por vez, entre projetos (F2-29)

A extensão é uma só, numa aba só do Flow. Por isso o estúdio deixa **uma fila de pacote ativa por vez, em todos os
projetos**, na ordem de chegada. Cada projeto pode ter a sua fila aberta (uma por projeto); quem serializa é o estúdio.

- **Iniciar com outra fila ativa** (em andamento, na vez ou com envio ainda sem resultado confirmado, de qualquer
  projeto) não falha: o botão vira **Pedir a vez** e a fila fica **aguardando a vez**, com a posição. A confirmação de
  gasto e o projeto do Flow vão no pedido. Sem a leitura da caixa de agora, iniciar também entra na vez.
- **A vez chega** quando a ativa termina: concluída, parada, ou pausada (por você ou por falha). Envio sem resultado
  confirmado segura a vez: a extensão procura esse resultado antes. Então a extensão **lê a caixa sem enviar**, e só
  essa leitura, feita na vez, decide (a de antes da espera não vale):
  - confere → a fila começa sozinha, com a confirmação dada ao pedir;
  - a extensão está em **outro projeto do Flow** (conta ou projeto trocado) → a fila **pausa com o motivo**, nada
    enviado. Marcando **seguir no projeto aberto** (`allow_copy`) ao pedir, ela segue no projeto aberto e as imagens
    que ainda não estão lá sobem de novo (primeira subida naquele projeto);
  - caixa diferente (modelo, custo, Agente ligado…) → pausa com o motivo.
- **Onde ver:** na **Fila do Flow** de cada projeto e em **Ambiente**, o quadro *Vez do Flow (todos os projetos)*: a
  ativa agora, as que aguardam (posição, projeto, quem pediu — pessoa ou agente) e **Tirar da espera** (não envia
  nada; a fila volta a *pronta* ou *pausada* e, iniciada de novo, entra no fim). O indicador do topo mostra a posição.
- **Agente:** `GET /api/flow-vez` (ou `get_flow_turn` no MCP) lê a vez; `POST /api/filas-pacote/{id}/acao` com
  `start` (confirmação, projeto do Flow e, se quiser, `allow_copy`) devolve `queued` quando há outra à frente, e
  `leave` tira da espera. Quem pediu vem do cabeçalho `X-Alterlife-Agente`. A rotina por cena pede a vez sozinha e
  espera (`vez`); desfechos: `projeto_flow_trocado`, `leitura_divergente`, `vez_retirada`, `vez_esgotada`.
- **Banco:** migração **0039** (estados `queued` e `turn` da fila e o pedido de vez); a tabela das filas é refeita com
  as mesmas linhas.

### Continuar deste vídeo: emendar clipes pelo último quadro (F2-34)

Um clipe do Flow tem no máximo 8 s (Omni 1.1 Flash). Para a cena seguir de onde parou, na tela da cena, em **Vídeo
gerado no Flow**, use **Continuar deste vídeo** no vídeo aprovado (revisão concluída ou uso provisório escolhido pelo
revisor). Nada é gerado nem enviado.

- **O quadro:** o estúdio lê **todos** os quadros dos últimos 0,5 s e escolhe o **mais nítido** (gradiente médio em
  tons de cinza; empate até 5 % fica com o mais perto do fim), para não pegar o borrado do movimento. Ficam
  registrados o instante, a nitidez de cada candidato e o escolhido.
- **A cena que continua:** na obra autoral, por padrão o estúdio cria a cena **logo depois** no roteiro autoral (revisão
  nova, proposta e aprovada pelo mesmo pedido, com o seu nome), com o mesmo elenco, cenário, objetos, aparências,
  câmera e duração, e a **Ação vazia**: escreva no roteiro o que acontece a seguir e aprove. Também dá para escolher
  uma cena existente (no projeto com vídeo, é sempre assim); se ela já tem Quadro A aprovado, só com a troca marcada.
  Com uma revisão do roteiro autoral esperando decisão, a criação é recusada.
- **Quadro A aprovado com a proveniência:** o quadro vira o Quadro A da cena em **uso provisório** (confira a
  identidade lado a lado, como em todo quadro), com o vídeo de origem, o instante e o sha256. O pacote do quadro fica
  no histórico, mas **não vai ao Flow**.
- **Pacote de vídeo:** o quadro vai como imagem 1, e a abertura diz que o vídeo **continua exatamente desta pose, sem
  corte**. Vale em Elementos e em Frames; em Frames o **Quadro B é opcional** (vai se houver um quadro final aprovado).
- **Corrente:** C02 pode continuar de C01, C03 de C02, e assim por diante. O cabeçalho da cena mostra “Corrente:
  continua de C01 → C02 → C03”; o vídeo de A mostra quem continua dele.
- **Montagem:** a cena que continua entra **sem clarão**: corte seco (padrão) ou fusão de 2 a 4 quadros, sem mudar
  nenhuma duração. Se A é mais curto que a cena e ninguém decidiu, o fim congela o último quadro de A (nada de preto
  entre os dois). Em **Emendas de continuação** aparece o **salto** (diferença média de pixels entre o último quadro
  usado de A e o primeiro de B: até 4 % suave, até 10 % visível, acima disso **aviso**), além de avisos se as cenas
  não estiverem vizinhas ou se o vídeo aprovado de A mudou. Quando o quadro saiu antes do fim de A, uma dica mostra
  onde cortar a saída de A (montagem fina) para emendar exatamente na pose.
- **Agente:** `POST /api/flow-results/{id}/continuation` (`expected_revision`; `target_block_id` e `replace`
  opcionais), `GET /api/projects/{id}/continuations`, `GET /api/projects/{id}/continuations/{block_id}`,
  `PUT /api/continuations/{id}/join` (`mode` `cut`|`dissolve`, `frames` 2–4, `expected_timeline_sha256`). No MCP,
  `get_continuations` só lê.
- **Banco:** migração **0041** (`scene_continuations`; só acrescenta).

### Montagem: linha do tempo, prévia e CapCut (etapa 6)

Seção **3. Montagem** da página Produção. O **áudio original inteiro** é a base: a fala nunca é cortada, acelerada
ou esticada. Cada bloco usa o resultado que você aprovou, nos tempos do bloco.

- **Faixa e tabela por bloco:** *pronto*, *mais curto que o bloco*, *sem resultado aprovado* ou *resultado
  desatualizado*, com quanto do clip é usado, quanto falta e quanto sobra (a sobra é cortada no fim do bloco).
- **Pendências:** bloco sem cena, resultado desatualizado, clip que acaba antes de uma fala (**conflito**, a fala não
  é esticada) e clip curto sem fala no fim (**lacuna**). Cada uma traz as saídas possíveis (gerar de novo mais longo,
  ajustar os limites do bloco, aprovar outro resultado). Enquanto houver pendência, toda saída é **prévia incompleta**.
- **Áudio do clip:** mudo por padrão. *Liberado neste bloco* mistura o áudio do vídeo gerado com o original naquele
  trecho; num bloco com fala isso vira conflito de dupla voz.
- **Montar prévia:** um MP4 (FFmpeg) com as cenas sobre o áudio original, para conferir sequência e sincronia. Cena
  faltando aparece cinza; trecho sem imagem, preto. Mostra a duração medida do áudio e do vídeo.
- **Montar pacote CapCut:** zip com a mídia na ordem, o áudio original, `falas.srt`, `tempos.csv`, `manifesto.json`
  e `LEIA-ME.txt`. **Não é um projeto (draft) do CapCut**: monte à mão num projeto **novo**, seguindo o LEIA-ME.
  *Conferir pacote* lê um zip de volta e diz se ainda bate com o projeto.
- **Marcar como final:** só com todos os blocos cobertos, sem conflito e com **todas as falas aprovadas**. Fica no
  histórico.
- **Limpar chiado nas falas VEO (P30):** opção ligada por padrão em **Exportar MP4 final**, inteiro ou trecho.
  API: `clean_veo_audio` (booleano, padrão `true`). Só entra resultado cujo recibo informa modelo VEO e
  `audio_origin=modelo`, com áudio liberado e tempos de fala no roteiro. Modelo sugerido pelo pacote, nome do
  arquivo ou som detectado por energia não comprovam que foi VEO. Sem esses insumos, a saída informa
  **nenhuma fala elegível; áudio sem limpeza**.
  O FFmpeg recorta os intervalos de fala e aplica `highpass=f=80,afftdn=nr=10:nf=-40:gs=5` antes da mistura
  e da normalização de volume; os outros intervalos contornam o filtro. Áudio original, música e efeitos em
  trilhas separadas não recebem essa limpeza. **Não separa fontes**: música/efeitos embutidos na mesma fala
  podem mudar. Confira antes/depois e desligue se houver perda de voz ou ambiente desejado.
  Manifesto/API guardam `audio_cleanup` com pedido, filtro e intervalos relativos ao trecho usado do clipe.
  Mudar modelo/origem no recibo invalida o snapshot; ligado/desligado são tarefas e arquivos diferentes, sem
  sobrescrever uma entrega anterior. As prévias e o pacote CapCut não recebem este tratamento.

**Cartaz com figura da personagem (P28):** na evidência de 02/10, é o objeto diegético da cena (cartaz de procurada),
não a capa da Publicação. No pacote de imagens da Biblioteca, escolha a imagem **aprovada da aparência retratada**
como apoio do objeto. O pacote oficial leva essa imagem, referência, variante e SHA-256; apoio não aprovado é recusado.
Esse vínculo não certifica a fidelidade de um cartaz já gerado nem altera vídeos existentes. Conferência artística do
resultado continua necessária; não há geração automática ou gasto ao exportar.

Arquivos em `data/alterlife/projects/<id>/montagem/` (`previas/` e `capcut/`).

### Edição profissional (F2-27)

Seção **4. Edição profissional (TikTok)** da Produção, logo depois da Montagem. Faz, dentro do estúdio, o que o script
`producao/edicao/editor_pro.py` fazia, pelo método da skill `dramatika-edicao-profissional`: você (ou o agente) monta
e revisa o **plano de edição**, e o estúdio gera um **MP4 editado** a partir do **MP4 final** do projeto. O MP4 final,
a montagem e as aprovações não mudam; **nada é publicado** (só Coletex publica). Uso no computador.

- **Precisa de um MP4 final** exportado na Montagem (inteiro ou de um trecho). Sem ele, a seção pede para exportar.
- **Rascunho automático** preenche o editor (não grava nada): as falas da linha do tempo; **clarões** só nas trocas
  de cenário (variação de cenário de cada cena do roteiro autoral); **etiquetas de nome** na 1ª aparição de cada
  personagem do elenco (duas no mesmo instante: uma de cada lado); o **gancho** = a “Promessa na tela” do roteiro
  autoral (sem emoji, em duas linhas); **zoom curto** no começo de cada fala; e, na cena cujo título ou “o que
  acontece” começa com “Revelação”, o pacote da revelação (silêncio da música 0,5 s antes, subida até 0,1 s antes,
  clarão e zoom 0,16). A caixa *De onde veio o rascunho* diz o que faltou decidir (papéis, chamada final, revelação).
- **Editor:** gancho e chamada final; **batidas** (tempo, tipo, duração, força, efeito sonoro e volume); **falas**
  com *subir legenda* (quando a legenda cobriria a prova ou um rosto); palavras em destaque; etiquetas; clarões;
  trilha, ganho, silêncios e subidas; no *Avançado*, duração, corte inicial, tempos do master ou da edição, volume e
  barra de progresso. O vídeo de origem fica ao lado: um botão leva o vídeo ao tempo da linha, outro usa o tempo do
  vídeo. Os limites da skill valem ao salvar: zoom ≤ 0,16; tremor ≤ 14 e ≤ 0,6 s.
- **Trilha:** só arquivo de áudio do computador, enviado com a origem (sem música de terceiros). A marcada como
  *trilha original da série* é a do rascunho automático; sem trilha, sem música.
- **Salvar plano** grava uma revisão nova (as anteriores ficam). **Gerar MP4 editado** pede a revisão salva
  (tarefa `render_edicao`; o MP4 final e a trilha são conferidos pelo hash). O mesmo plano com a mesma fonte e trilha
  reaproveita a tarefa.
- **Resultado:** o vídeo, a folha de 1 quadro por segundo, a folha de 0–3 s e as medidas (LUFS integrado, pico
  verdadeiro e LRA), além do download do MP4 e das legendas (`.ass`).
- **Revisão de 7 itens** (skill, seção 6): ✔/✘ e nota em cada item; o áudio (−15 a −13 LUFS, pico ≤ −1 dBTP) e a
  duração (não perde fala, ≤ master − corte) também são conferidos sozinhos — item que não passa não pode ser ✔.
  **Pronto para postar** só com os 7 ✔; *Voltar para revisão* desfaz.

Para o agente: `GET /api/projects/{id}/editing/draft`, `PUT /api/projects/{id}/editing/plan` (os mesmos campos do
PLANO do `editor_pro.py`, convertidos para IDs do Estúdio: `fonte_id` e `musica.trilha_id`).
`fonte`, `nome`, `musica.arquivo` e outros campos desconhecidos são recusados, não descartados; veja
[contratos estritos](PROPOSTAS-E-ORCAMENTO-DE-FALA.md). Rotas: `POST /api/projects/{id}/editing/renders` e
`POST /api/edit-renders/{id}/review`. Arquivos em `data/alterlife/projects/<id>/edicao/` (`trilhas/`, `geradas/<tarefa>/`
e os efeitos sonoros sintetizados em `efeitos-v1/`). Pelo MCP, veja [Editar um episódio pelo MCP](#editar-um-episódio-pelo-mcp-agente-f2-28).

### Influencer (F2-26, MVP1)

Aba **Influencer** do projeto, para criar um personagem próprio de posts curtos. Fichas, banco e rascunhos não enviam
  nada; a seção **Trocar a pessoa** executa o simulado grátis, Genjutsu ou Flow Omni após confirmação humana de gasto.
Nenhum resultado é aprovado ou publicado automaticamente. Uso no computador.

- **Ficha:** liga-se a um **personagem da Biblioteca** (uma pessoa adulta fictícia com um traço absurdo-marca). Tem
  persona, faixa adulta, nicho, 3 bordões, dança-assinatura, “coisa maluca” recorrente, limites, voz opcional (com
  origem e consentimento) e os campos da pessoa (rosto, cabelo, barba ou bigode, pele, corpo, traço-marca). A aparência
  **não é copiada**: escolha a aparência, a **imagem-mestra** e as vistas entre as imagens da Biblioteca; a ficha guarda
  a revisão e a aprovação de cada uma. **Gravar revisão** cria uma revisão nova em **rascunho**; **Aprovar** só fica
  disponível com o cadastro e as imagens aprovados na Biblioteca e os campos essenciais preenchidos.
- **Biblioteca mudou** (cadastro, aparência ou imagem): a ficha mostra *precisa de revisão* com o que mudou, e os
  posts que a usam perdem *pronto*. Ficha nova aprovada **não troca o rosto do post sozinha**: o post mostra
  *Usar a revisão N*.
- **Banco de movimentos:** importe um vídeo curto do computador (dança ou gesto) com a origem, quem aparece e os
  direitos: **gravado por nós**, **licenciado** (com a licença), **referência de terceiro** (`third_party`) ou
  **só pesquisa** — este fica visível, mas **nunca vai para post/troca** (o banco também recusa).
  Referência de terceiro entra em post/troca sem aviso ou confirmação extra; registre link, autor e data em **Origem**.
  **Colar link** (YouTube, TikTok, Instagram), acima de “Ou subir arquivo”, no banco e no passo 2 do Novo vídeo: o
  backend chama `vtower.downloader.baixar` no Python do próprio vTower (subprocesso, como o link de projeto), **com os
  cookies do vTower** — o estúdio não passa `cookiefile`, não lê nem copia o arquivo (o link de projeto continua sem
  cookies). O vídeo entra como **referência de terceiro**, com link, autor/canal, data e título na Origem (lidos pelo
  yt-dlp do vTower na mesma passada), e segue o caminho de sempre (original, SHA-256, trecho, miniatura, folha).
  `POST /api/projects/{id}/influencer-motions/link`. Vídeo que não é 9:16 oferece **Recortar em pé**, inclusive na
  prévia da galeria. Cria outro movimento 9:16, conservando o original, os direitos, o trecho escolhido e o áudio
  (sem recodificação do áudio). Centro da pessoa por detector heurístico; sem detecção, usa o centro e registra o
  limite na origem. **Ajustar o centro na pessoa** permite escolher a posição horizontal de 0 a 100%.
  `POST /api/influencer-motions/{id}/vertical?center_x=0.8` fixa o centro em 80%; sem o parâmetro, detecta.
  A cópia pede nova conferência do corpo: o recorte pode tirar cabeça ou pés.
  O estúdio guarda o original (SHA-256), faz o corte inicial de até 10 s, sem áudio até marcar *Manter o áudio*,
  a miniatura e a folha de quadros (2 por segundo) com FFmpeg. O corte escolhido pode ter 3–180 s; Flow o divide
  automaticamente em partes de até 10 s, enquanto simulado/Genjutsu exigem 4–10 s. Mede duração e
  formato (precisa ser 9:16). *Corpo inteiro*, *uma pessoa* e *sem cortes* são conferidos por você; aparar de novo
  refaz os derivados e zera a conferência. Cada alteração é uma revisão.
- **Rascunho de post:** escolha o influencer (só ficha aprovada), a rota (**imagem → vídeo** ou **movimento
  guiado**), o movimento quando for o caso, o **gancho dos 0–2 s**, a legenda e o **rótulo de IA** (vai junto da
  legenda). Na rota guiada, a tela mostra a imagem-mestra, o corpo, o trecho e a folha lado a lado. Post pronto oferece
  o **pacote de entrada** (`manifesto.json`, imagens, `movimento/trecho.mp4` e `roteiro.md`, com revisões, hashes e
  direitos) para uso manual autorizado; baixar o pacote fica no histórico e não envia nada.

Arquivos dos movimentos em `data/alterlife/projects/<id>/influencer/movimentos/<movimento>/` (original e os derivados
de cada revisão).

#### Trocar a pessoa (F2-35/F2-37, banco v44)

1. Crie um **rascunho de post de movimento guiado**. Na seção **Trocar a pessoa**, escolha esse post e o vídeo dele
   no banco: **gravado por nós** (adulto identificado), **licenciado** (licença registrada) ou **referência de terceiro**
   (link/autor em Origem, sem aviso/confirmação extra). **Só pesquisa** é recusado. Simulado/Genjutsu: corte de **4 a 10 s**.
   Flow Omni: **todo o trecho escolhido**, ao menos 4 s,
   até o limite existente de 180 s do banco; dividido em partes de até 10 s. Cortes antigos de 3 s continuam
   válidos no percurso manual anterior, mas não entram na troca.
   **T60 (banco v61):** o Flow Omni exige a conferência **Pessoa anônima (não é figura pública)**; sem ela,
   ou marcada como figura pública, o backend recusa o pedido e o Novo vídeo mostra o motivo. A conferência fica
   no banco de movimentos e pode ser feita no próprio Novo vídeo. A migração **0061** usa a lista inicial T61:
   84 anônimas, 16 riscos de figura pública/marca e 26 dúvidas, estas ainda não conferidas; novas importações
   também ficam não conferidas. A classificação visual não comprova aceitação/recusa do provedor.
2. O primeiro personagem é o influencer do post; pode adicionar mais dois, todos com **ficha aprovada em vigor**,
   sem fontes alteradas. Preencha **quem trocar** para cada um (ex.: “o homem de terno verde”).
   Imagem-mestra e vistas vêm da revisão aprovada; o limite do Genjutsu é **8 imagens no pedido inteiro**, não 8
   por pessoa. Se as três fichas somarem mais de oito, ajuste e aprove as fichas antes de propor.
3. No simulado/Genjutsu, formato **segue o vídeo**, duração **5 ou 10 s**, resolução **480p/720p** e
   **manter áudio original**. Fonte maior é cortada; fonte menor segura o último quadro e completa áudio com silêncio.
   Isso não inventa movimento. Genjutsu segue a duração da fonte preparada e não possui opção nativa de áudio:
   o Estúdio recoloca o áudio original preparado, ou remove áudio do resultado.
4. Configure **teto por projeto**, em centavos USD, e preços USD/s em **Configurar preço e teto**. Os valores iniciais
   de referência (480p `0.318`, 720p `0.681`) estão **não confirmados**; Coletex precisa conferir a tarifa antes do uso
   pago. Estimativa arredondada para cima em centavos, sempre visível; teto inicial **zero** bloqueia gasto.
   A estimativa fica congelada no pedido. Alterar tarifa afeta só pedidos novos. Reservas existentes não são liberadas
   automaticamente, nem após falha: o teto controla exposição máxima, não é saldo auditado do provedor.
5. **Propor pedido** não envia. Estados: **rascunho → aguardando confirmação → enviado → pronto/falhou**.
   **Executar simulado grátis** produz MP4 determinístico com fonte, imagem-mestra de cada influencer sobreposta
   e rótulo **SIMULADO**: não é face swap, não promete qualidade/identidade real.
   Para Genjutsu, humano digita **exatamente o valor USD estimado** antes de confirmar e enviar; o pedido mostra
   **confirmação humana: nome**. O simulado não tem confirmação de gasto: mostra **enviado pelo agente (simulado,
   sem custo)** ou **enviado pela pessoa (simulado, sem custo)**. Registros anteriores a esta mudança, sem o tipo
   gravado, mostram só “enviado por nome”.
   Instância de agente e cabeçalho `X-Alterlife-Agente` são recusados para gasto, orçamento e aprovação.
   **Teto só deste pedido (T43, banco v48):** o **Confirmar e enviar** do Novo vídeo manda `request_ceiling: true` junto
   do valor confirmado. Se o teto do projeto não cobre, o backend grava o valor confirmado como teto **só deste pedido**
   (`request_ceiling`, na unidade do motor) e envia; o teto do projeto não muda e essa reserva não conta contra ele.
   Sem o campo (este cartão de Trocar a pessoa), o teto do projeto continua recusando como antes. A cotação
   `GET /api/projects/{id}/influencer-swaps/quote` (só lê) usa o mesmo cálculo que o pedido grava.
6. Motor Genjutsu fica desativado sem `HIGGSFIELD_API_KEY`, exclusivamente no ambiente do backend, no formato
   **`ID:SECRET`** exigido pela [autenticação oficial](https://docs.higgsfield.ai/docs/authentication).
   Nunca ponha chave no banco, no prompt ou no navegador. O adaptador usa
   [Motion Transfer v1.0](https://docs.higgsfield.ai/docs/models/genjutsu/motion-transfer), uploads presignados,
   consulta e download. Nesta entrega foi testado **somente com HTTP simulado**, sem gasto ou acesso real.
7. Cada intenção tem UUID e corpo imutáveis. O worker existente executa o pedido; reinício/interrupção permite
   **Retomar pedido (mesma intenção)**. URLs e corpo de submissão são persistidos antes do POST, com
   [Idempotency-Key](https://docs.higgsfield.ai/docs/concepts/idempotency) estável: recibo perdido não cria outro
   envio cobrável. Falha ambígua mantém **enviado**, reserva e indicação de retomada; erro definitivo fica **falhou**.
   Não troque UUID para recuperar um recibo perdido. **Refazer** é intenção nova e requer nova confirmação paga.
8. Resultado entra em **vídeos candidatos do post**, sem mexer nas aprovações da ficha/Biblioteca. A tela compara
   **imagens congeladas usadas no envio** e **folha de 1 quadro/s**, lado a lado; vídeo pode ser reproduzido/baixado.
   Confira rosto, cabelo, corpo, roupa e traço-marca; escreva nota humana e escolha **Aprovar candidato** ou **Refazer**.
   Aprovar candidato não publica e não marca “pronto para postar”. Histórico registra proposta, confirmação,
   reserva, retomada, resultado, falha e decisão com autoria.

Arquivos de troca em `data/alterlife/projects/<id>/influencer/trocas/<pedido>/`; tabelas
`influencer_swap_config`, `influencer_swaps` e, desde a **0044**, `influencer_swap_segments`.
Na pausa de gerações/gasto, use **somente simulado**: chave ou confirmação de interface não ampliam autorização.

##### Flow Omni pela extensão .35 (F2-37, tela real e leitura automática do menu)

- Motor **Flow · Omni 1.1 Flash** na mesma seção. Usa ficha aprovada em vigor: imagem-mestra e vistas, ordenadas.
  Prompt congelado, montado de modelo fixo baseado no teste de Jonny: identidade **e corpo** da referência,
  comprimento/formato das mangas, silhueta dos ombros e proporções dos braços **como na referência**, sem acrescentar
  listras/ombros exagerados por frase fixa; final **“Keep everything else the same.”** Campos aprovados permanecem
  literalmente em português, com a pontuação original; nenhum modelo traduz ou parafraseia. Pacote local não envia nem gasta.
- **Configurar preço e teto**: teto Flow em créditos, separado de USD; padrão **zero**. Estimativa inicial
  **número de trechos × 20 créditos**, editável e **não confirmada**. Pedido congela a estimativa;
  novas tarifas só afetam novas intenções. Humano digita o total de créditos, não valor USD.
  Antes do clique, a ponte recusa custo indicado acima do confirmado por trecho. Registros não auditam saldo/débito.
- **Emenda inteligente (T60):** o orçamento mostra os pontos antes da confirmação; pacote/pedido usam o mesmo plano.
  Escolhe todas as emendas juntas no vídeo-fonte, a cada 0,2 s: prefere rosto frontal nítido nos 2 s anteriores,
  depois no quadro imediatamente anterior à emenda, depois nitidez e pontos mais tardios. Trechos antes do último
  ficam entre **7 e 10 s**; o último entre **4 e 10 s**. Exceção inevitável: cortes maiores que 10 e menores que
  11 s não comportam 7 + 4; nesses casos todos ficam entre 4 e 10 s. Mantém o menor número de envios e o preço.
  `emendas.json` registra medidas/candidatos; sem rosto elegível, a emenda fica marcada para revisão humana.
- **Mínimo documentado:** **4 s é o piso conservador do Estúdio**, não um mínimo de edição certificado pelo Flow.
  A [ajuda oficial de edição](https://support.google.com/flow/answer/16935718?hl=en) publica apenas **até 10 s**.
  O [registro local de geração Omni](planejamento/fila-video-flow-proposta-2026-10-03.md#2-o-que-a-investigação-no-flow-real-mostrou-sobre-vídeo-entrega-claude-flow)
  documenta geração de 4 s, não medição do mínimo de edição. Nenhum ensaio pago foi feito na T60; nenhum trecho,
  inclusive o resto final, é enviado abaixo desse piso. Antes, o corte fixo podia deixar restos como 1,24 s.
- Trechos `segment-NNN/source.mp4`, `package.json` e `prompt.txt`, com hashes das fontes/referências. Do 2º em diante,
  acrescenta `continuity.png`: candidato dos **últimos 2 s** do MP4 anterior, amostrados a cada 0,2 s;
  OpenCV Haar frontal detecta rosto e a variância do Laplaciano **no rosto** mede nitidez (mínimo 25).
  Escolhe o mais nítido; empate favorece o mais próximo do fim. Sem rosto frontal nítido, usa o quadro inteiro mais
  nítido e marca **“continuidade sem rosto de frente; confira a emenda”**; sem quadro legível, para sem enviar o próximo.
  Detector é heurístico: não certifica identidade, pessoa correta em multidão, perfil/oclusão ou fidelidade artística.
- Extensão vinculada, mesma vez global: pacotes e trocas não enviam concorrentemente. Na **caixa normal**,
  sobe MP4 e depois **uma imagem por vez**, pelo caminho existente **Adicionar elementos → Enviar mídia**.
  Confirma tipo/id de cada anexo, não a posição: a inspeção de 11/10 mostra vídeo primeiro; a tela pode reordená-los.
  Reutiliza `direto.js` para Omni/720p/×1; duração lida do gatilho deve coincidir com o pacote.
  Não procura nem seleciona opção de duração no menu de edição. Preserva o formato e cola exatamente o texto do pacote.
  No diálogo de direitos do Flow, prefere **Concordo, não mostrar essa mensagem de novo**; senão **Concordo**; nunca Cancelar.
  `sending` persistido **antes** do clique único: retomada só verifica, mesmo sem recibo.
  Recusa de política é estado de trecho **refused**, pedido **falhou**, sem retry automático ou liberação de reserva.
- Só recupera bloco novo com histórico do prompt inteiro e **todos os IDs**, sem duplicados/estranhos.
  A página pode agrupá-los por tipo: após conferir a correspondência exata, a extensão normaliza o recibo
  à ordem lógica do pacote. Download pelo menu **720p Tamanho original**; Estúdio mede tipo/resolução/duração
  do MP4 e costura com FFmpeg.
  `seams.json` e cartão mostram os pontos de emenda escolhidos. Novos resultados usam **crossfade de 6 quadros**
  (0,24 s a 25 qps), centrado na emenda, com 3 quadros congelados por lado para compensar a sobreposição.
  `format=yuv420p` precede o `xfade`; duração e posição dos quadros fora da janela são preservadas.
  Não promete costura invisível nem corrige mudança de identidade. Resultados antigos não são recodificados.
  **Ver de 1 s antes** pula e toca resultado e original juntos; o original inclui o deslocamento do início do corte.
  Áudio final é o da fonte escolhida, quando solicitado, sem deslocamento pela emenda. Resultado permanece **candidato**.
- Compositor/anexos/consentimento e menu/lista conferidos nas inspeções de 10–11/10 feitas **por Coletex**,
  sem abrir Flow nesta entrega. Leitura real da .35: Vídeo, Elementos, 9:16, ×1, Omni 1.1 Flash,
  720p, 10 s pelo gatilho e 20 créditos no link próprio; toggles `button[role=radio][aria-checked]`.
  **Automação ainda não conferida no Flow real**, incluindo restos/fracionários, histórico e download.
  Duração do gatilho ausente/diferente bloqueia; nunca ajusta ou arredonda.
  [Leitura para Coletex, em cinco passos](../extensao/LEIA-ME.md#coletex-inspeção-de-edição-depois-da-revisão-de-claude-5-passos):
  no painel, **Ler configurações do Flow (não envia)** abre gatilho/lista de modelos pelo leitor fresco
  `AL_DIR_SETTINGS`, registra texto interno da família/lista, opções/papéis/estados/classes, nós do custo e conclusão.
  Fecha com Escape, clique no fundo ou próprio gatilho; leitura completa exige conferir menu e lista fechados.
  JSON em `relatorio.configuracoes_flow`, no destino existente de inspeções; erro também é salvo.
  Não escolhe opções, não aceita direitos, não toca no prompt/anexos nem envia; fila deve estar parada.
  **Inspecionar** permanece passivo, com captura vinculada à aba Flow ativa; mudança de aba descarta o PNG.
  Verificação r4: 73 testes da extensão e smoke Omni/painel em JSDOM; nenhum clique de geração no smoke.
  Sem prova visual no Edge/Flow real. Manifesto permanece .35; backend/migração inalterados.

### Área Influencers (T40)

**Influencers**, no menu principal, junta o que estava na 11ª aba de cada projeto. A aba **Influencer** do projeto
continua no mesmo endereço (`#/projeto/<id>/influencer`), com a ficha completa, o banco, os rascunhos e **Trocar a pessoa**.
Uso no computador. Regras da tela: todo botão desligado diz o porquê ao lado; todo estado vazio tem um botão para o
próximo passo; nenhum pré-requisito fica escondido.

- **Lista** (`#/influencers`): cada influencer com **Pronto para vídeos** (ficha aprovada em vigor, sem fontes alteradas)
  ou **Ficha incompleta**, com o primeiro item que falta e um único botão principal, **Ver ficha**, que abre a ficha daquele personagem; o **banco de vídeos de movimento** de todos
  os projetos (**Subir um vídeo** entra no banco do projeto dos influencers, com os direitos); e **Outros personagens que
  podem virar influencer** (**Criar ficha**). Só lê: `GET /api/influencers`.
  Na ficha, **Aprovar ficha (revisão N)** explica o motivo ao lado quando está desabilitado.
  **Ver imagem na Biblioteca** abre a imagem-mestra com foco e rolagem, pronta para conferir e aprovar;
  sem imagem-mestra escolhida, abre o passo de imagens daquele personagem.
- **Criar influencer** (`#/influencers/criar`), sobre a Biblioteca, a ficha e as aprovações que já existem (nenhum
  cadastro paralelo). O passo atual sai do que está salvo: voltar ao mesmo endereço retoma a criação.
  A lista abre a ficha existente, não um assistente novo.
  1. **Nome e conceito** — somente nome e ideia em uma linha (opcional). **Preencher automaticamente** cria o
     personagem e um pedido ao agente, sem ficha vazia nem aprovação. Campos manuais ficam em **Preencher à mão
     (opcional)**; não são pré-requisito para continuar.
  2. **Imagem do personagem** — **Escolher a imagem…** (sobe para a Biblioteca, em rascunho) **ou** gerar no Flow pela
     fila existente, **x1, uma imagem por vez**: **Aprovar a descrição** (o Flow gera pela descrição aprovada) →
     **Preparar no Flow (1 imagem)** monta o pacote → **Gerar no Flow** abre a Fila do Flow com o item marcado (criar não
     envia; só **Iniciar** envia). Volta “a conferir”: **Aprovar esta imagem**. Também vale **Importar a imagem gerada**.
     Ao aprovar a imagem neste passo, abre automaticamente outro pedido para rosto, cabelo, barba, pele e corpo.
  3. **Ficha de 3 painéis** — pacote de 1 imagem com o **texto fixo** (`create a realistic character sheet of this person
     using 3 panels against a studio background: full-body front view with no head, full-body back view with the head
     visible, close-up shot of the face`), sem direção de arte, e a imagem aprovada anexada. As costas e o corpo ajudam a
     acertar roupa e silhueta. No pacote, o item tem `preset: "ficha_3_paineis"`; só sai com exatamente uma imagem
     aprovada do personagem e não conta como “imagem gerada” da aparência.
  4. **Conferir e aprovar** — imagem e ficha lado a lado; marque **rosto**, **gênero** e **traço-marca** e confira a
     proposta do agente (campos continuam editáveis). **Aprovar influencer** aprova o cadastro e a ficha gerada na
     Biblioteca, grava a ficha com a imagem principal e a ficha de 3 painéis e aprova a ficha — só neste clique humano.
- **Pedido ao agente (F2-43)** aparece no criador e na ficha: **aguardando**, **em andamento**, **ficha proposta,
  confira e aprove**, ou **cancelado**. Pedidos ativos oferecem **Cancelar pedido**. A ficha também oferece
  **Preencher automaticamente**; a tela consulta o andamento a cada 2 s e relê a proposta sem apagar edição manual.
  O Estúdio não possui modelo próprio nem inicia Claude/Gemini: um agente conectado consulta o MCP e atende o pedido.
  Sem agente atendendo, permanece aguardando. Responder nunca aprova; as exigências de aprovação continuam valendo.
- **Novo vídeo** (`#/influencers/novo-video`): **1 Quem** (só influencer pronto; o incompleto mostra o que falta e
  **Completar a ficha**) · **2 Vídeo de movimento** (do banco ou **Subir vídeo**, que entra no banco com os direitos; o que
  impede aparece com o ajuste ali mesmo: trecho, conferência visual e direitos) · **3 Motor e gerar** (os motores vêm do
  backend de troca: um motor novo aparece sozinho; desligado diz o porquê). O rascunho de movimento guiado que a troca
  exige é criado sozinho (`POST /api/projects/{id}/influencer-videos`; gancho = nome do vídeo, rótulo de IA = indicação
  da ficha; mesma intenção = mesmo pedido; pedido recusado reaproveita o rascunho na próxima tentativa). **Teste grátis**
  propõe e envia. Motor **pago** (T43): o passo 3 mostra o valor calculado pelo backend — ex.: “Custa 20 créditos do Flow
  (10 s · Omni 1.1 Flash · 720p)” — e um único botão **Confirmar e enviar (20 créditos)**. O clique registra a
  confirmação humana desse valor, autoriza-o como teto só deste pedido quando o do projeto não cobre e põe o pedido na
  fila da extensão; nada é enviado antes. Agente nunca confirma. Se o valor do pedido sair diferente do mostrado,
  nada é enviado e o cartão mostra o valor do pedido para confirmar. Flow: a tela acompanha **na fila → enviando ao
  Flow → gerando → pronto para conferir**, com **Abrir a fila do Flow** (página Flow, `#/flow`) e **Trechos em Trocar a
  pessoa**; extensão desconectada mostra o aviso e **Conectar a extensão** (página Flow). **Trocar a pessoa** continua
  com os detalhes (orçamento, trechos), sem ser passagem obrigatória.
  Depois, **Conferir**: vídeo de movimento, resultado e folha lado a lado; comentário obrigatório para **Aprovar** ou
  **Refazer**. **Agendar na Publicação** fica desligado com o porquê: a Publicação agenda hoje um MP4 por episódio.
- **Jonny:** `python -m alterlife.influencer.importar jonny <imagem> [--projeto <id>] [--data-dir <pasta>]` cadastra o
  personagem, a imagem de referência e a ficha **em rascunho** (nada aprovado; rodar de novo não duplica).
  Para completar persona, nicho, faixa adulta e bordões, use **Preencher automaticamente** na ficha.


### Editar um episódio pelo MCP (agente, F2-28)

Para o agente operador (ex.: Gemini) conectado ao MCP do estúdio ([`MCP.md`](MCP.md)). O agente se identifica em
`agent` em toda gravação; o que ele grava fica com o nome dele. **Ele não marca “pronto para postar”**: isso é do
revisor (Claude ou Coletex). O estúdio precisa estar aberto para o passo 5.

1. `get_edit_plan(project_id)`: confira `sources` (precisa de um MP4 final exportado na Montagem), o plano atual
   (`plan.revision`; `null` = ainda não há) e `problems`.
2. `get_edit_draft(project_id)` mostra o rascunho automático sem gravar; `propose_edit_draft(project_id, agent,
   expected_revision)` grava-o como revisão nova (use a revisão lida no passo 1; 0 se não havia plano).
3. `propose_edit_plan(project_id, agent, expected_revision, changes)` ajusta o plano: mande só as chaves que mudam, com
   as listas inteiras — `falas` (com `alto: true` para subir a legenda), `batidas`, `gancho`, `cta_final`, `nomes`,
   `cortes`, `musica`... `null` tira a chave. Cada chamada é uma revisão nova; se outra entrou antes, nada é gravado
   (releia).
4. Releia `problems` em `get_edit_plan`: plano com problema fica gravado, mas não pode ser gerado.
5. `start_edit_render(project_id, agent, expected_revision)` põe o MP4 editado na fila; acompanhe com `get_job(job_id)`.
6. `get_edit_render(render_id)` (o mesmo id da tarefa): medidas, se o volume está no alvo e `files` com os caminhos
   do vídeo, da folha de 1 quadro/s, da folha 0–3 s e das legendas. Abra as folhas para conferir.
7. `propose_edit_review(render_id, agent, items)`: ✔/✘ e nota em cada um dos 7 itens. Item 5 (áudio) ou 7 (duração)
   reprovados pela conferência automática não aceitam ✔: corrija o plano (passo 3) e gere de novo.
8. Avise o revisor. Ele confere e marca **Pronto para postar** na tela Edição (ou na instância de agente do estúdio);
   depois disso, a conferência do agente não muda mais esse MP4.

No Influencer, o agente lê fichas, movimentos e posts, propõe a ficha (fica em rascunho), importa movimento só de uma
pasta autorizada (`[importacao] movimentos_mcp`) e cria rascunho de post; “só pesquisa” nunca vai para post.

### Aprovar

- Estados: **Precisa revisar** (automático, nunca revisado), **Rascunho** (editado, sem decisão),
  **Aprovado/Rejeitado** (decisão sobre a revisão atual) e **Aprovação desatualizada** (aprovado antes,
  alterado depois). Cada estado tem ícone e texto, não só cor.
- A aprovação vale para a **revisão exata** que você viu. Se outra janela mudou o item, a decisão é recusada
  (conflito) e nada é gravado.
- **Storyboard** e **transcrição** são aprovados separadamente, e só depois de cada bloco/fala estar aprovado.
  O storyboard também precisa cobrir o vídeo inteiro, sem trecho de fora: se faltar algum (ex.: projeto antigo
  ou pacote importado assim), a barra do storyboard lista os trechos e a aprovação fica bloqueada até o ajuste.
  Qualquer mudança posterior deixa a aprovação do conjunto desatualizada.
- Na biblioteca, item, variante e imagem são aprovados separadamente. Um **prompt** é desatualizado também
  quando muda algo que ele usa, mesmo sem revisão nova dele: o cartão diz *"a revisão N foi aprovada, mas algo
  que ela usa mudou depois"*.
- O nome gravado nas decisões é o do usuário do Windows; troque em `alterlife.toml` (`[revisor] nome`).

### Para aprovar: caixa única, busca, grupos e aprovação em lote (T38, T42, U08, UX-S1)

**Para aprovar**, no menu principal, junta o que está parado esperando uma decisão, em todos os projetos. O topo de
todas as páginas mostra o contador **Para aprovar (N)** (ou **Nada para aprovar**), que leva direto à lista e é relido
a cada troca de página. O endereço continua `#/para-aprovar`.

- **Primeira tela:** título, **Buscar por nome** (personagem, projeto ou episódio; sem diferenciar maiúsculas nem
  acentos), **Projeto**, **Quem decide** e as etiquetas por tipo com contagem: **Vídeos · Referências · Fichas ·
  Personagens · Episódios · Outros**. Clicar numa etiqueta filtra; clicar de novo volta a **Todos**. As contagens
  seguem a busca e o projeto escolhidos. **Limpar filtros** volta tudo ao começo.
- **Tipos:** Vídeos = resultado de “Trocar a pessoa” pronto para conferir; Referências = imagens da Biblioteca;
  Fichas = ficha de influencer, cadastro, aparência e fichas do Laboratório; Personagens = candidatos de
  Personagens novos; Episódios = Esteira, Publicação e agenda; Outros = confirmar gasto, simulado, Fila do Flow e
  arquivamento de teste. O tipo vem da origem e da ação registradas, nunca do título.
- **Grupos:** o mesmo personagem/objeto (`entity_id`) e o mesmo tipo ficam juntos, por exemplo
  **Jonny — 5 referências novas**; as pendências de publicação do mesmo projeto formam o grupo do episódio. Item sem
  vínculo (candidato, simulado, fila) fica sozinho; não se agrupa pelo título. Cada grupo aparece recolhido numa linha
  com miniaturas, tipo, projeto, quem decide e data; **Ver** abre o grupo com imagens de 240 × 240 px que ampliam ao
  clicar. Resultado com um grupo só (ex.: a busca achou o Jonny) já abre. São **10 grupos por página**
  (**Anterior** · **Página X de Y** · **Próxima**); mudar busca, tipo, projeto ou quem decide volta à página 1.
- **Ficha e fontes:** cadastro, aparência e ficha nunca entram no lote das referências. As fontes sem decisão vêm antes
  da ficha, que mostra **Aprove antes: …**; campos ausentes, imagem-mestra e fontes trocadas continuam bloqueando a
  ficha, com **Abrir ficha** para completar.
- **Aprovar as N selecionadas:** no grupo aberto, cada item da Biblioteca pronto para aprovar tem **Selecionar**,
  liberado só depois que o cartão apareceu inteiro na janela e a imagem carregou. **Selecionar todas as conferidas (N)**
  marca de uma vez as que já foram vistas. **Aprovar as N selecionadas** pede confirmação
  (“São 5 referências de Jonny, conferidas na tela…”) e chama sequencialmente as rotas individuais existentes com as
  revisões exatas conferidas. Referência nova recebida durante o lote não entra; revisão nova desmarca só aquele item,
  que precisa ser visto de novo. Cada aprovação fica registrada separadamente no histórico; falhas aparecem no cartão
  com o motivo, sem desfazer as demais. Não existe rota de aprovação em lote nem permissão nova para agente.
- **Aprovar/Recusar individual:** continua disponível. Com o cartão ou um botão dele focado por **Tab**,
  **A** aprova e **R** pede confirmação de recusa. Os atalhos não atuam em campos de formulário, diálogos,
  combinações Ctrl/Alt/Meta ou repetição de tecla. Arquivar item de teste mantém sua confirmação específica.
- **Candidatos:** abrir o grupo mostra identidade, estilo, proveniência/licença e todas as vistas grandes.
  Escolha a Biblioteca de destino e confirme a ficha e as vistas carregadas/apresentadas;
  **Aprovar candidato e N vistas** usa a rota humana existente, com decisões individuais do cadastro e de
  cada referência no histórico. **Recusar** pede confirmação. A página de Personagens novos não foi alterada.
- **Demais itens:** **Abrir** leva à tela onde a decisão é tomada (valor de gasto, URL, agenda, Esteira, Fila etc.).
- **← Voltar para Para aprovar:** ao sair daqui para uma ficha, item ou tela da decisão, o alto da página mostra esse
  botão; ele volta com a mesma busca, filtros, página e grupos abertos, já no grupo de onde a pessoa saiu. Ir para
  outro lugar esquece a origem. Nada vai para o endereço: rotas e atalhos dos agentes continuam iguais.
- **Histórico de hoje** (recolhido, abaixo da lista): o que foi aprovado, recusado ou teve a aprovação retirada hoje
  (Brasília), aqui ou em outra tela, com hora, nome claro, projeto e quem decidiu.
- **Ferramentas do agente** (recolhido, no fim): **Pedir avaliação do agente** e **Autonomia do agente**, iguais a
  antes. O link de erro da autonomia (`#agent-delegation`) e o atalho **Mostrar onde** do Início abrem o que estiver
  recolhido; o atalho de **N coisas para aprovar** destaca o primeiro grupo.

Aprovar o cadastro, a aparência ou a imagem que a ficha já aponta (rascunho → aprovada **na mesma revisão**) não
invalida a ficha: a mesma revisão continua aprovável. Revisão nova da fonte, recusa, retirada da aprovação ou exclusão
continuam pedindo uma revisão nova da ficha.

Abrir a caixa não grava nada (nem cria o banco do Laboratório). **Quem decide** separa:

- **Pessoa (Coletex):** decisão humana exigida pelo Estúdio;
- **Revisor (Claude ou Coletex):** paradas da Esteira e Fila do Flow;
- **Pessoa ou agente:** só o envio do **simulado** grátis do “Trocar a pessoa”.

Fontes:

- **Biblioteca:** cadastros, aparências e referências em rascunho, a revisar ou desatualizados, mesmo sem ficha
  de influencer ou com a ficha já aprovada. Fontes listadas pela ficha não são duplicadas. Arquivos de imagem
  indisponíveis ficam explícitos e não entram no lote.
- **Influencer:** fichas de influencer em rascunho (revisão mais nova) e as fontes ainda sem decisão que elas apontam.
- **Personagens novos:** candidatos pendentes, com conferência e decisão humana na própria caixa.
- **Esteira:** a espera do último checkpoint (quadros A, vídeos, pronto para postar, ou outra parada com o motivo),
  inclusive a edição que mudou depois do “pronto para postar”. Abre a Esteira.
- **Publicação:** ficha em rascunho a marcar pronta; post sem URL; post dos últimos 30 dias sem leitura de números há
  **3 dias** ou mais (sem leitura, conta a data do post).
- **Agenda:** vagas planejadas para **hoje e amanhã** que ainda não estão “agendado”, e vaga agendada cuja hora passou
  sem o post registrado. Vagas de depois de amanhã ficam só na agenda.
- **Trocar a pessoa:** pedido aguardando confirmação (motor pago: só a pessoa confirma o gasto; simulado: pessoa ou
  agente) e resultado pronto, ainda candidato, aguardando a conferência humana. Abre o Influencer do projeto.
- **Fila do Flow:** fila pausada (com o motivo), criada e não iniciada (iniciar pede a confirmação de gasto), fila
  esperando a pessoa (aceite de direitos de imagem na conta) e fila de cenas antiga pausada ou não iniciada.
- **Laboratório:** o total de fichas dramáticas propostas e ainda não revisadas, com link para o acervo.

REST: `GET /api/para-aprovar`. MCP: `get_inbox` (só leitura; a decisão na linha é da interface).

### Exportar

Menu **Exportar** no cabeçalho do estúdio (sempre o estado salvo):

| Arquivo | Conteúdo |
|---|---|
| Storyboard JSON | blocos, falas e frames com IDs, tempos em µs e em segundos, estados e decisões; sons anotados numa lista própria |
| Storyboard Markdown | leitura humana com estados, incertezas e referências às falas |
| Transcrição SRT | cada fala uma vez (no piloto recém-importado é idêntico ao SRT original); sem os sons anotados |
| Pacote de revisão (.zip) | JSON, Markdown, SRT, frames e o vídeo de referência |

O SRT com os sons conferidos fica na aba **Sons**; o relatório comparativo, na página **Análise**.

O **pacote para o agente** (prompts) fica na seção *Aprimorar com um agente* da página Prompts; veja
[Aprimorar com um agente](#aprimorar-com-um-agente-pacote-e-proposta).

## 5. Vídeo: HEVC e cópia de compatibilidade

O vídeo do piloto é HEVC (H.265) com áudio HE-AAC. O Chrome/Edge no Windows costuma tocar HEVC quando o
sistema e a placa de vídeo suportam; isso **não foi verificado** no seu computador.

- O estúdio tenta tocar o original. Se o navegador falhar (erro ou só áudio), aparece o painel
  **"O vídeo original não tocou neste navegador"**.
- O painel oferece gerar uma cópia nos formatos que o seu navegador declara tocar: **H.264/AAC (MP4)**
  primeiro; **VP9/Opus (WebM)** se o navegador não tiver H.264. A conversão roda no seu computador com FFmpeg
  (cerca de 10–20 s para o piloto na nuvem) e fica em `data\alterlife\projects\<id>\derived\`, registrada com
  origem, hash, versão do FFmpeg, argumentos e o motivo.
- O original continua sendo a referência e não é alterado. Quando há mais de uma versão que toca, o seletor
  **Fonte do vídeo** alterna entre original e cópia; *Tentar o original de novo* volta ao original.

## 6. Configuração

Copie `alterlife.example.toml` para `alterlife.toml` (na raiz) e ajuste. Também valem variáveis de ambiente:

| Variável | Efeito |
|---|---|
| `ALTERLIFE_PORT`, `ALTERLIFE_HOST` | porta e endereço (padrão 8742 e 127.0.0.1) |
| `ALTERLIFE_DATA_DIR` | pasta de dados |
| `ALTERLIFE_IMPORT_ROOTS` | pastas de pacotes, separadas por `;` no Windows |
| `ALTERLIFE_FFMPEG` | caminho do `ffmpeg.exe` |
| `ALTERLIFE_REVIEWER` | nome gravado nas decisões |
| `ALTERLIFE_CONFIG` | caminho de outro arquivo de configuração |
| `ALTERLIFE_INSPECTION_DIR` | pasta das inspeções da tela do Flow. Sem ela: `pesquisa\inspecao-flow\` ao lado do repositório, **se essa pasta já existir**; senão `inspecao-flow\` dentro da pasta de dados |
| `ALTERLIFE_MOTION_ROOTS` | pastas de onde o agente pode importar movimentos do Influencer pelo MCP, separadas por `;` (o mesmo que `[importacao] movimentos_mcp`; vazio = nenhuma) |
| `ALTERLIFE_FENAKY_DIR` | pasta do conjunto Fenaky (`recipes.json` + `videos\originais` com `manifesto-originais.json`; sem original conferido, `videos\playback`) que a galeria do banco de movimentos importa (o mesmo que `[importacao] fenaky`; sem ela: `producao\referencias-fenaky` ao lado do repositório). Originais baixados em `Downloads\fenaky-original-<id>.mp4` entram com `backend\.venv\Scripts\python scripts\fenaky_originais.py` (`--simular` só confere): copia o que bate com a cópia leve e grava o manifesto; depois, **Conferir conjunto Fenaky** troca a cópia leve pelo original no mesmo movimento (revisão nova). A busca do Pexels lê a chave de `<dados>\segredos\pexels.key` |

Etapa 3, no `alterlife.toml` (todas opcionais; o exemplo comentado está em `alterlife.example.toml`):

| Chave | Efeito |
|---|---|
| `[ferramentas] vtower`, `tvideo` | pasta do vTower e do TVideo (vazio = procurar na Área de Trabalho) |
| `[ferramentas] vtower_python`, `tvideo_python` | Python de cada uma (vazio = `.venv`, `venv` ou `env` dentro da pasta) |
| `[ferramentas] tvideo_modelo` | modelo do perfil básico (padrão `base`); só vale se a função do TVideo receber o modelo — o TVideo instalado usa o da configuração dele |
| `[ferramentas] tvideo_modelo_preciso` | modelo do perfil preciso; precisa já estar no computador (sem ele, o perfil fica indisponível) |
| `[ferramentas] procurar_na_area_de_trabalho` | `false` desliga a busca das pastas na Área de Trabalho (padrão `true`) |
| `[ferramentas] procurar_modelos_nos_caches` | `false` desliga a busca de modelos nos caches do usuário (`%USERPROFILE%\.cache\whisper`, Hugging Face); padrão `true`. Os testes sempre a desligam |
| `[ferramentas] tvideo_pasta_modelos` | pasta extra onde procurar os modelos do Whisper, se não estiverem na pasta do TVideo nem em `%USERPROFILE%\.cache\whisper` ou no cache do Hugging Face |
| `[ferramentas] tempo_limite_download_s`, `tempo_limite_transcricao_s` | tempos limite (padrão 1800 e 3600 s) |
| `[importacao] tamanho_maximo_video_mb` | limite do vídeo enviado pelo computador (padrão 4096) |

Para revisar outros pilotos (ex.: `%USERPROFILE%\Desktop\Dramatika\pilotos\<id>`), acrescente a
pasta-mãe em `[importacao] raizes`: o estúdio lista cada subpasta que tiver `storyboard.json`.

## 7. Dados, backup e restauração

- Tudo fica em `data\alterlife\`: `studio.sqlite3` (projetos, revisões, decisões, histórico, biblioteca e
  prompts), `projects\` (cópias de mídia, cópias de compatibilidade e, em `projects\<id>\library\`, as imagens
  da adaptação, guardadas pelo SHA-256) e `backups\`.
- Antes de cada migração do banco, o estúdio grava um backup automático em
  `data\alterlife\backups\studio-v<versão>-<data>.sqlite3`. Na primeira abertura com a etapa 2, o banco da
  etapa 1 recebe a migração `0002` (biblioteca e prompts) e o backup `studio-v1-…` é gravado antes; projetos,
  revisões e aprovações da etapa 1 continuam como estavam. Na primeira abertura com a etapa 3, a migração `0003`
  (tarefas e análises) **só acrescenta tabelas**, com o backup `studio-v2-…` antes; nada existente é alterado. A
  migração `0004` (anotações de sons) também **só acrescenta tabelas**, com o backup `studio-v3-…` antes. A migração
  `0037` (módulo Influencer: fichas, movimentos e rascunhos de post) também **só acrescenta tabelas**, assim como a
  `0038` (edição profissional: planos, trilhas e MP4 editados).
- A etapa 3 grava, por projeto, o vídeo enviado ou baixado em `projects\<id>\source\` e os frames de cada análise
  em `projects\<id>\analysis\<tarefa>\frames\`. Envios e downloads em andamento ficam em `data\alterlife\tmp\`
  e são apagados ao terminar; o áudio extraído para a análise é apagado ao gravar.
- Backup manual: feche o estúdio e copie a pasta `data\alterlife` inteira. Para restaurar, feche o estúdio
  e coloque a cópia de volta.
- Aprovações, revisões e histórico são imutáveis no banco (gatilhos SQLite impedem alteração).
- Se a Área de Trabalho estiver sincronizada pelo OneDrive, prefira uma pasta de dados fora dela
  (`[dados] diretorio` no `alterlife.toml`): sincronização durante a escrita pode corromper um SQLite.

## 8. Segurança e limites

- O servidor escuta só em `127.0.0.1` (este computador) e não tem login. Não exponha na rede.
- O navegador nunca envia caminhos de arquivo: pacotes são escolhidos por ID entre os que o servidor achou
  nas pastas configuradas; mídia e frames são servidos por ID.
- Pacotes com caminho absoluto, `..`, unidade (`C:`) ou link que sai da pasta são recusados por inteiro.
  Arquivos acima de 100 MB (configurável) também.
- Nenhuma API paga, credencial, CapCut ou geração de mídia é usada pelo estúdio. FFmpeg roda com argumentos
  fixos e tempo limite.
- Fila do Flow: o estúdio não fala com o Google nem guarda cookie ou senha. A extensão vinculada (código de uso
  único → token guardado só como hash, preso à origem `chrome-extension://<id>`) só alcança `/api/ponte/` (próxima
  tarefa, referências da tentativa em andamento, eventos, entrega de imagem); outras origens recebem 403. Envio ao
  Flow só depois de **Iniciar** com confirmação de gasto.
- Etapa 3: o vídeo do computador chega como conteúdo, nunca como caminho. Links só `http`/`https` públicos (sem
  usuário/senha, sem endereços locais ou da rede interna). O vTower sempre recebe um `cookiefile` vazio do estúdio,
  para nunca usar o arquivo padrão de cookies dele (que o estúdio não lê nem altera). Login ou cookies pedidos pela
  plataforma param a tarefa com a explicação; o estúdio não os contorna. vTower e TVideo rodam no ambiente deles, com tempo limite, e a
  transcrição só é chamada com o modelo já no computador (e com o modo offline do Hugging Face ligado).

## 9. Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "a execução de scripts foi desabilitada" | use `scripts\iniciar.cmd` ou `powershell -ExecutionPolicy Bypass -File scripts\start.ps1` |
| "Python 3.11 a 3.14 não encontrado" | instale o Python 3.14; se digitar `python` abrir a Microsoft Store, desative o alias em *Configurações → Aplicativos → Aliases de execução* |
| "Só encontrei o Python 3.15…" (ou mais novo) | instale também o Python 3.14 e abra um terminal novo: as dependências travadas ainda não têm pacotes prontos para a versão mais nova, e as duas podem conviver |
| "Node.js não encontrado" ou "Node.js … é antigo" | instale o Node.js 24 LTS (mínimo 22.13) e abra um terminal novo |
| "A porta 8742 já está em uso" | feche o outro programa ou use `-Porta 8750` |
| Falha ao instalar dependências | confira a internet; rode com `-Reinstalar` |
| Vídeo não toca | use o painel de cópia de compatibilidade; sem FFmpeg instale-o ou configure `[ferramentas] ffmpeg` |
| "Arquivo ausente" | no modo vínculo, o pacote mudou de lugar: reimporte em modo cópia |
| Conflito de revisão | outra janela salvou antes; recarregue (suas alterações não salvas são descartadas) |
| "Proposta recusada: nada foi gravado." | leia a lista de erros (campo desconhecido, prompt de outro projeto, item sem campos…), corrija a `proposta.json` e importe de novo |
| "Aprovar revisão N" desabilitado num prompt | o cartão lista o que falta: aprovar o bloco no storyboard, os itens/variantes/imagens do elenco ou preencher a câmera |
| Imagem recusada | só PNG, JPEG ou WebP até 25 MB; o tipo é lido do conteúdo, não da extensão |
| Página em branco | rode `scripts\start.ps1 -Reinstalar`; confira se `frontend\dist\index.html` existe |
| Interface antiga depois de atualizar | confira se o Node.js está instalado: sem ele o script avisa e usa a interface já compilada |
| "… não aceita um arquivo de cookies (cookiefile)" | a função do vTower mudou: o estúdio não consegue garantir um download sem cookies e não a chama. Baixe o vídeo por conta própria e use *Vídeo do computador* |
| Perfil preciso desabilitado: "o TVideo instalado não recebe o modelo" | esperado com o TVideo atual: ele usa o modelo da própria configuração |
| "TVideo indisponível" / "vTower indisponível" | abra **Ambiente › Ferramentas locais**: o motivo diz o que falta (pasta, `.venv`, função); ajuste `[ferramentas]` no `alterlife.toml` e clique em *Verificar as ferramentas* |
| "O modelo … não está neste computador" | o estúdio não baixa modelos: a mensagem diz onde procurou. Baixe-o pelo próprio TVideo, escolha o perfil básico ou, se o modelo estiver em outra pasta, informe `tvideo_pasta_modelos` |
| "A plataforma pediu login ou cookies" | o estúdio não contorna; baixe o vídeo por conta própria (se tiver direito) e use *Vídeo do computador* |
| Tarefa "Interrompida" | o estúdio foi fechado durante um download: clique em *Retomar* |
| Análise sem falas | a transcrição estava desligada ou indisponível (veja *Limitações* na página Análise); dá para *Analisar de novo* depois de configurar o TVideo |
| O `baixar-ou-atualizar.bat` parou | leia a mensagem: ele explica o motivo e o que fazer (tabela na [seção 1](#atualizar)); nada foi alterado |

## 10. Desenvolvimento

- Backend em modo desenvolvimento: `cd backend`, `$env:PYTHONPATH="src"`, `.venv\Scripts\python -m alterlife`.
- Interface com recarga automática: `cd frontend`, `npm run dev` (abre em `http://127.0.0.1:5173`, com
  `/api` encaminhado para `127.0.0.1:8742`).
- Testes: veja a seção *Testes* do [README](../README.md). OpenAPI da API: `http://127.0.0.1:8742/docs`.

## 11. Publicação por episódio e números manuais (F2-31)

No menu **Publicação**, escolha a série/episódio: fila em ordem, próximo destacado, arquivo (Edição pro se existir,
senão MP4 final), gancho, legenda, cinco tags, horário em Brasília e capa com tempo do quadro em segundos. A mesma
tela é acessível no menu de cada projeto. Projetos sem ficha aparecem no seletor **Preparar rascunho**.

- O rascunho automático usa gancho do plano de edição, título e roteiro disponível; não chama IA nem provedor.
  Horário, tags e capa inicial são sugestões editáveis. Salve as alterações antes de marcar pronto.
- **Pronto para postar** exige confirmação humana e MP4 presente/intacto; congela caminho e hash do arquivo visto.
  Editar uma ficha pronta pelo humano retira pronto e exige nova conferência. Agente só cria/edita rascunho.
- **Copiar legenda**, **Copiar tags** e **Abrir a pasta do arquivo** não publicam nada. A pasta abre no computador
  do servidor; mantenha servidor e interface no mesmo computador. Escute e confira o vídeo inteiro.
- Depois de postar manualmente, registre URL HTTPS do TikTok e data/hora do post (Brasília). Ficha postada não volta
  a rascunho; o humano pode completar/corrigir URL/data, sem colocar o post depois das leituras existentes.
- Em **Números manuais · TikTok Studio**, registre data, views cumulativas, curtidas, comentários, compartilhamentos,
  retenção até o fim (%), tempo médio (s), saída nos primeiros 2 s (%) e seguidores da conta naquele dia. Views e
  data são obrigatórios; branco é desconhecido, não zero. O histórico é preservado; nova leitura na mesma data
  também fica guardada, e a última inserida naquela data prevalece na fila.

### Importação inicial (somente local; idempotente)

No ambiente Python do backend, com `backend/src` no `PYTHONPATH`:

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
python -m alterlife.publicacao importar "C:\...\producao\heranca-seu-abacaxi"
# Ensaio sem tocar o banco configurado:
python -m alterlife.publicacao importar "C:\...\producao\heranca-seu-abacaxi" --data-dir "C:\...\dados-descartaveis"
```

Também aceita a pasta `producao` ou a pasta que a contém. Lê `FILA-DE-EPISODIOS.md`, `epXX/POSTAGEM.md`,
`epXX/ROTEIRO.md` quando disponível e vincula `producao/edicao/epXX/EPXX-edicao-pro.mp4`/MP4 final, sem copiar ou
alterar as mídias. Reutiliza projeto identificado pelo pacote importado ou por nome inequívoco; se não existir,
cria projeto apenas de metadados, **sem cenas**. Correspondência ambígua recusa a transação; fichas já existentes
não são substituídas. A chave pasta/episódio impede duplicação ao repetir o comando. Não apaga nada.

Na série `heranca-seu-abacaxi`, ep. 1 recebe o registro histórico autorizado: **08/10/2026 11:01 Brasília**
(`14:01Z`), 229 views, 9,2% até o fim, 20,9 s de tempo médio. URL/interações/seguidores ausentes ficam desconhecidos;
complete a URL pela tela. Os demais estados “pronto” do Markdown entram como **rascunho**: não substituem decisão
humana no Estúdio. A importação não executa planos Python, geração, Flow ou postagem.

### Metas e limites de interpretação

- Seguidores: último valor não vazio pela data da leitura, de qualquer episódio da mesma conta local.
- Janela de 30 dias: hoje e os 29 dias anteriores, em Brasília. Para cada post, última leitura no período menos
  última leitura anterior à janela; post nascido na janela tem base zero. **Não soma os snapshots de views.**
- Post antigo sem base, sem leitura no período ou com contador diminuindo não contribui; o quadro informa
  parcial/incompleto. Base ou leitura fora das bordas diárias torna a janela aproximada, não uma medida exata.
- Os dados são manuais/cumulativos, não garantem views elegíveis nem monetização. Meta: 10 mil seguidores,
  100 mil views/30 dias e vídeos **com mais de 1 minuto**. Duração desconhecida não é atestado de elegibilidade.
- Instância humana e cabeçalho de agente são a fronteira local de confiança; não há login/autenticação TikTok.
  MCP lê fila/ficha/sugestão e grava rascunho apenas. REST de decisões/números e abertura de pasta recusa agentes.
- Migração **0040_publicacao.sql**, sobre v39: acrescenta `publications` e `publication_readings`; backup automático
  antes de migrar banco existente. Não alterar o banco real sem a integração/conferência autorizada.

### Agenda da semana (T36-R1)

No topo da **Publicação**, **Próximos 7 dias** mostra um cartão por dia (Brasília): posts feitos, vagas e “Livre”.
Também mostra os **dias seguidos com post** e quantos dos 7 dias estão cobertos, além de avisos. Canal único:
`tiktok_studio` (postar e agendar no próprio TikTok Studio). **O Estúdio não envia nada.**

- **Vaga** = data e hora de Brasília de uma ficha, **uma vaga ativa por dia**. Ela fica separada do estado da ficha,
  que continua `rascunho → pronto para postar → postado`.
- Estados da vaga:
  - **planejado**: proposta da pessoa ou do agente;
  - **agendado**: a **pessoa** confirma que agendou no TikTok Studio;
  - **cancelado**: fora da agenda; o dia fica livre.
- **Preencher a semana**: as fichas **prontas** sem vaga ganham os dias livres a partir de hoje, 1 por dia, na ordem
  série/episódio, na hora sugerida da ficha. Dia livre é o dia sem vaga ativa e sem post; se a hora de hoje já passou,
  começa amanhã. O preenchimento só cria vagas planejadas; repetir não duplica nem move nada.
- Na ficha, **Vaga na agenda**: planejar ou replanejar (data e hora futuras), **Agendei no TikTok Studio (humano)** e
  **Cancelar a vaga**.
  - Agendar exige ficha pronta, MP4 congelado intacto e vaga no futuro.
  - Com a vaga agendada, a ficha não é editável: cancele a vaga e o agendamento no TikTok Studio antes.
  - Replanejar uma vaga agendada é só da pessoa e volta a vaga para planejada; confirme de novo depois de mudar o
    TikTok Studio.
  - O agente planeja e cancela só vagas planejadas.
- **Dias seguidos**: dias consecutivos com pelo menos 1 post (data de `posted_at` em Brasília). A contagem termina
  hoje, se já houve post; senão, ontem, porque o dia ainda pode ter post. Um dia sem post zera. Post registrado
  depois, com data antiga, entra no dia dele.
- **Coberto** = dia com post, ou com vaga ativa de ficha pronta/postada. Vaga de ficha em rascunho não cobre e gera
  aviso.
- Outros avisos:
  - até quando a agenda cobre sem buraco;
  - quantos episódios prontos faltam para os 7 dias;
  - fichas prontas sem vaga;
  - vaga agendada cuja hora passou sem post: confirme o post e registre a URL;
  - vaga planejada que venceu sem ser agendada.
- A extensão `extensao/dramatika-tiktok` lê `GET /api/projects/{id}/publicacao/vaga/tiktok-studio`
  que devolve, só para leitura e só de ficha pronta com vaga ativa:
  - o arquivo congelado (caminho, SHA-256, duração);
  - a descrição (legenda + 5 tags);
  - o rótulo de IA (`ai_generated: true`);
  - a data e a hora com `-03:00`;
  - a capa (segundos).

  Com vaga planejada, a extensão usa a data/hora da agenda e trava esses campos no painel.
- REST:
  - `GET /api/publicacao/agenda`;
  - `POST /api/publicacao/agenda/preencher`;
  - `PUT …/publicacao/vaga`;
  - `POST …/vaga/agendado` (recusa agente, 403);
  - `POST …/vaga/cancelar`.
- Migração **0043_agenda_publicacao.sql** (tabela `publication_slots`), integrada após a 0042 real de troca de pessoa.
  Esta rodada não acrescenta migração: o esquema permanece v43.

### Assistente de postagem no TikTok Studio (F2-36)

Extensão **nova e separada** em `extensao/dramatika-tiktok/` (MV3, **Chrome e Edge**, versão 0.1.2).
Não usa API TikTok nem parceiro pago.
Instalação/inspeção: [extensao/LEIA-ME.md](../extensao/LEIA-ME.md#assistente-tiktok-studio--f2-36).
**Coletex escolhe o MP4 exato da ficha, espera Enviado e só então Inspeciona; não clica em Publicar.**
Abra **Exibir mais/See more** para expor IA e escolha só o **radio Programar/Schedule** para expor data/hora,
nunca o botão final de confirmação. Esses campos não estavam todos visíveis no retrato real 2.
**Inspecionar e baixar JSON numerado**. A inspeção real 1 antes do vídeo fica preservada; os retratos corrigidos
começam em 2, seguem 3, 4, … e contêm o número no JSON. O contador persiste na instalação ao reabrir o painel.
Pode inspecionar várias vezes, sem clicar/publicar nem modificar os campos.

O JSON `dramatika.tiktok.inspection/2` preserva texto UI de botões, rótulos, `aria-label`, `placeholder`, `role`,
`data-e2e` e títulos de seção, junto da estrutura sem IDs/classes. Redige conteúdo digitado, nome/@ da conta,
e-mails, números com 7+ dígitos, nome do arquivo e textos acima de 80 caracteres. Não grava cookies/HTML/prints.
Identidade depende de sinais de conta/perfil e @ no DOM, não de adivinhar se um nome isolado é pessoal.
Revise o JSON antes de entregar a Claude. Seletores **`real-1`** usam os contêineres observados no retrato
real 2 (`caption_container`, `aigc_container`, `schedule_container`, `upload_status_container`,
`post_video_button`). Reconhecem **Programar/Schedule** mesmo antes de aparecer data/hora.
Editor interno, EN e campos pós-Programar não foram exercitados no site; testes/smokes são só no simulado.

A ponte exige uma aba aberta do Estúdio local. Escolha ficha/vaga pronta e data/hora de Brasília.
MP4 **manual é o padrão**: confira nome/tamanho do arquivo local e declare upload do arquivo exato no painel.
Com FileList, confere nome/tamanho/SHA-256; sem input após upload, exige nome exato e Enviado/Uploaded visíveis
e confirmação humana, sem alegar conferência de bytes/hash remotos. DataTransfer é opcional, somente com
input disponível, e verifica nome/tamanho após anexar. Não reanexa o arquivo no modo manual.
Legenda/cinco hashtags são texto puro; editor contenteditable recebe edição nativa (`insertText` e
`insertLineBreak`), sem clique em sugestão. Só aciona checkbox IA e radio Programar/Schedule; espera os inputs
de data/hora montarem. Inputs nativos ou textuais identificados por rótulo/placeholder são preenchidos;
ausência, formato desconhecido, readonly ou ambiguidade pede inspeção pós-Programar, não publica.
Não escolhe conta, privacidade, capa ou direitos; Coletex confere essas opções, arquivo e fuso do TikTok.
Só destaca **Publicar/Publish ou Programar/Schedule-confirmar**: nunca clica ou envia Enter/submit final.
Após a confirmação do TikTok, Coletex declara que agendou no painel e registra a vaga `agendado` pela pessoa.
Não marca `postado`, não infere sucesso pelo DOM e não faz envio na hora planejada.

Com a agenda instalada, usa `GET /api/publicacao/agenda`, `PublicationView.slot` e
`GET /api/projects/{id}/publicacao/vaga/tiktok-studio`. Data/hora da vaga planejada são travadas.
Confirmação humana: `POST /api/projects/{id}/publicacao/vaga/agendado` com `expected_revision`.
Ficha sem vaga pode usar data/hora digitada: só após a declaração humana cria a planejada por
`PUT /api/projects/{id}/publicacao/vaga` e registra o agendamento. Prefira reservar a vaga no Estúdio antes,
pois conflito diário/revisão pode impedir o registro local mesmo após agendamento no site.
Sem API da agenda (404), data/hora são digitadas e preencher funciona, mas registrar `agendado` fica
desabilitado porque não existe vaga nesse backend. Outros erros da agenda não são tratados como ausência.

**Rota isolada para integração:** `GET /api/projects/{id}/publicacao/arquivo?expected_revision=N`,
em `publicacao/download.py`, registrada por `publicacao/api.py`. Devolve `video/mp4`/`Cache-Control: no-store`
somente para ficha pronta com revisão atual e arquivo/hash intactos. Não aceita caminho arbitrário do cliente,
não copia mídia nem grava banco, não acrescenta migração. Alteração/revisão inválida é recusada antes da resposta;
a extensão valida novamente os bytes recebidos para não anexar arquivo trocado durante a leitura.
Chamadas vêm da origem da aba do Estúdio, sem ampliar as exceções da ponte Flow/CORS.

Smoke reproduzível: `node extensao/dramatika-tiktok/tests/smoke.cjs` na raiz, com dependências e binários descritos
no LEIA-ME. `F236_BROWSER=edge|chrome` escolhe o navegador. Usa app real com banco/vídeo/perfil temporários e
página TikTok falsa com contêineres/rótulos reais e editor controlado que recusa input sintético. Prova
texto multilinha aceito por eventos nativos, zero sugestões/publicações, DataTransfer e manual sem input.
Não abre o TikTok real nem usa o perfil de Coletex.
O smoke usa a agenda e a rota de arquivo do backend integrado, sem registrar rotas em memória.
Evidências em `resultados/F2-36/retomada-2/{chrome,edge}/`; histórico preservado.

## 12. Conversar com o agente em todo o Estúdio (P37 / A01)

No topo, ao lado de **Ir para…**, abra **Conversar com o agente**. Funciona também sem projeto:
Séries, Influencers, Para aprovar, Personagens novos e demais páginas. Configure modelo e reservas em
**Ajustes → Agentes e cotas**.
Voz, atendente A01 e parecer de vídeo usam `alterlife.agents.router` e o adaptador OMP não interativo
`alterlife.agents.omp`, sem criar conta ou API paga. A reserva muda o modelo somente por limite de cota;
o OMP continua gerenciando as contas de cada serviço. Não há promessa de cota ilimitada.

**Texto:** digite em **Mensagem** e pressione Enter ou **Enviar**. Não precisa de microfone nem Whisper.
A resposta aparece no painel e usa a mesma leitura por voz; **Silenciar** mantém a conversa só em texto.

**Segure para falar e solte para enviar.** Também funciona segurando Espaço ou Enter no botão.
Permita o microfone no Chrome/Edge. Cada fala tem até 60 segundos; fechar o painel ou trocar de tela
interrompe a captura. Ao soltar, o áudio vai apenas ao servidor local: FFmpeg lê o formato do navegador
e o Whisper do TVideo, o mesmo da análise de vídeo, transcreve em português, com modelos já instalados
e em modo offline. Nenhum áudio é enviado ao modelo; apenas texto e contexto da página.

A conversa mostra sua fala e a resposta. A leitura prefere as vozes naturais pt-BR disponíveis
no navegador: **Microsoft Francisca Online (Natural)**, **Microsoft Antonio Online (Natural)**
e **Thalita (Natural)**. Em **Voz**, escolha pelo nome; **Ouvir exemplo** demonstra a seleção.
Gemini e Claude recebem vozes diferentes quando há mais de uma voz natural disponível.
Codex usa o perfil de leitura do Gemini. A escolha de voz de cada perfil fica lembrada neste navegador,
inclusive ao recarregar; o histórico informa o modelo que realmente respondeu.
Sem voz natural, o painel usa a melhor pt-BR disponível e avisa; sem pt-BR, avisa que não pode ler.
Uma escolha temporariamente ausente não é apagada: volta quando o navegador oferecer a voz.
As vozes Online dependem da oferta e conexão do navegador e podem enviar o texto da leitura ao
serviço de voz da Microsoft; isso não muda a transcrição local do áudio nem cria API paga.
**Silenciar** para a leitura e desativa o exemplo; **Ouvir resposta** repete o texto com a voz
do agente que respondeu, sem chamar o modelo. Whisper/TVideo ou modelo indisponível mostra o erro,
sem inventar transcrição/resposta.

O contexto inclui a rota, texto visível, campos da página (inclusive não salvos; senhas são excluídas),
e dados do banco em leitura: projetos, pedidos, candidatos, fichas, galeria, publicação, história,
cena e suas falas, conforme a área aberta. Conteúdo visível tem limite de 12.000 caracteres.
O contexto não entrega os pixels das imagens ao modelo: não é uma inspeção visual.
Pedidos de ficha, aparência e roteiro criam `agent_requests` (`influencer_profile`,
`influencer_appearance`, `episode_script`), nunca aprovam, geram mídia, gastam ou enviam ao Flow.
Aparência exige imagem aprovada do personagem; roteiro exige episódio de uma série na Publicação.
O limite existente da instrução de um pedido é 1.000 caracteres; texto de conversa aceita até 4.000.
O pedido entra aberto; **Para aprovar** recebe a proposta quando o agente responsável responder.
O atendente automático A01 atende ficha/aparência; roteiro continua com o agente de roteiro via
fila MCP e `prepare_new_episode`. Concluir roteiro exige episódio novo com roteiro proposto, não aprovado.

Uma **troca preparada** fica em `awaiting_confirmation`, sem reserva nem envio. O link **Conferir troca
preparada** abre o módulo Influencer do projeto, com a conferência existente; o pedido também fica em
**Orçamento e pedido avançado**. Não abre outro assistente nem cria um segundo pedido.
Uma **ficha Gemini preparada** mostra os prompts existentes, sem criar ficha, candidato ou fila.
O botão **Criar ficha Gemini e iniciar fila** exige confirmação humana explícita: só então usa a rota
existente de criação. Cancelar não gera imagens. Respeite a pausa operacional de novas gerações.
Aprovar, gastar, alterar identidade e excluir retornam “falta o seu clique” e um link; não são
executados pela conversa.

Histórico por página/rota: os últimos **12 turnos**, inclusive após recarregar ou trocar de modelo.
A migração **0062_page_conversation.sql** cria `page_conversation`; conteúdo visível não muda a chave.
Os turnos por projeto também ficam no evento `history.voice_conversation`, limitado aos últimos 12,
sem alterar os outros registros. Os turnos anteriores à A01 continuam acessíveis pela API por projeto.
Áudio temporário é removido após a transcrição.
API global: `GET /api/voice-conversation` consulta por `project_id` opcional, `page`, `area` e `route`;
`POST /api/voice-conversation/text` recebe `{text, place}`; `POST /api/voice-conversation` recebe
`{audio_base64, place}`. `place` identifica página/rota e pode incluir projeto, cena, ficha ou referência.
API por projeto **preservada**: `GET/POST /api/projects/{id}/voice-conversation`; POST recebe áudio
binário e parâmetros `area`, `block_id`, `entity_id`, `reference_id`. Limite de áudio: 8 MiB/60 s.

Ensaios de navegador devem ser **headless e mudos** (`--mute-audio`), sem abrir janelas nem usar
o microfone de Coletex. A configuração base do Playwright aplica esses dois limites. Para provar
a voz, registre a chamada de `speechSynthesis.speak` com o nome escolhido, sem executar a reprodução
nativa; inventários simulados de vozes devem ficar separados das vozes realmente retornadas pelo Edge.

## 13. Personagens novos e pasta Antigravity (G01 / INT12)

No topo, **Personagens novos** recebe candidatos do Colab e do Gemini antes de escolher o projeto.
A página abre em **Para decidir (N)**: cartões com capa e vistas pequenas, **12 por página**, com **Anterior/Próxima**,
busca pelo nome, tipo e **Mais filtros** (origem e estilo). **Conferir** abre as vistas grandes, a licença e as
decisões (Aprovar, Recusar, Pedir variação, Refazer só esta vista, Retirar o que enviei); modelo, seed, referência,
prompts e remetente ficam em **Detalhes de origem**. **Em andamento** reúne a fila do Gemini web e as variações
pedidas; **Histórico** separa Aprovados, Recusados e Retirados. Marque **Comparar** em até 4 cartões, em qualquer página.
Endereços: `#/personagens-novos?candidato={id}` abre a aba, a página e a conferência do candidato (é o destino do
**Abrir** em Para aprovar); `?aba=decidir|andamento|historico` abre a aba. Atalhos internos (`ShowDestination`) com
`#candidate-{id}` ou `#gemini-sheet-{id}` trocam a aba/página antes de destacar.

Para importar, clique em **Importar** no cabeçalho e arraste/escolha o pacote JSON G01 ou C06; para o Antigravity, clique em **Importar pasta** e selecione
a pasta de **um personagem**, contendo `pacote.json` (`antigravity.character-candidate/1`) e os PNGs
nomeados nas vistas. Não selecione a pasta pai com vários personagens. Arquivo citado ausente ou
caminho fora da pasta é recusado; limites: 20 MiB por imagem, 96 MiB por pacote com base64.

A importação preserva nome, estilo, descrição, prompts e manifesto original; origem **Gemini**,
modelo **gerador de imagem do Antigravity**. Referências de estilo externas aparecem como texto,
não como imagens carregadas; seed ou licença ausentes não são inventadas. Confira os termos antes
de usar. Alegria, raiva e susto aparecem como expressões; reenvio do mesmo pacote não duplica.

Compare as vistas; **Aprovar** pede o projeto e cria item/imagens aprovados na Biblioteca.
**Recusar** e **Pedir variação** são decisões humanas. O agente pode enviar candidatos e retirar seu próprio
envio ainda pendente; nenhuma importação gera mídia, envia ao Flow ou aprova sozinha. Pedir variação abre
`candidate_variation` para o agente responsável, não para o atendente A01 de fichas/aparência.

**Retirar o que enviei (U06):** o botão aparece só para o mesmo nome e tipo de remetente, em candidato
`pending`. Motivo obrigatório (1–500 caracteres, sem espaços vazios); o candidato, pacote e imagens ficam
em **Histórico › Retirados**, com autor, horário e motivo. Não é recusa e não desfaz decisões ou variações.
Agente usa `POST /api/candidatos/{id}/retirar`, corpo `{"reason":"motivo"}`, com sua identidade habitual
em `X-Alterlife-Agente`, exatamente o `submitted_by` do envio. A API confere nome **e** tipo na transação;
não pode retirar envio de outro remetente nem candidato aprovado, recusado ou com variação pedida.

### Gerar ficha pelo Gemini web (X02/X03, banco v60)

**Gerar ficha pelo Gemini** pede nome, tipo, estilo, descrição e uma referência externa de estilo **opcional**.
Mostra os **prompts finais antes de pôr na fila**, já sem notas internas de elenco/ficha/lote.
Cria seis pedidos: frente (9:16), **folha 16:9** (frente, 3/4, perfil e costas lado a lado), close, alegria,
raiva e susto. A frente com referência externa explica que a imagem define apenas render, materiais e luz; sem
referência, não menciona anexo. As demais vistas seguem na conversa guardada na ficha, sem reanexar, com o
**ângulo pedido primeiro** ("Agora mostre este mesmo personagem…") e sem "exatamente" nem a descrição repetida.

**Por que a folha (X02 c2, 12/10):** vistas avulsas com a frente anexada saíam iguais à frente; pedidas na
mesma conversa giravam só ~20°. A folha 16:9, testada por Coletex, deu 3/4, perfil e costas de verdade. A
proporção vale pelo **botão Proporção**: escrever "16:9" no texto não muda o formato. O Estúdio recorta a folha
pelas faixas brancas entre as figuras; o candidato recebe a folha inteira e os recortes 3/4, perfil e costas.
A margem horizontal de cada recorte termina, no máximo, no meio do vão até a figura vizinha; sombras ligadas
têm vão zero, sem expandir a caixa para dentro da outra figura. Dividir no vale da sombra exige um corpo em cada
lado, com pelo menos metade da altura das figuras: três corpos ligados pela sombra são recusados (achei 3), não
viram quatro vistas com um “perfil” só de chão.
Vistas avulsas (`views` com `tres-quartos`, `perfil`, `costas`) ficam como reserva. A folha sai no modelo pedido e, em seguida, a extensão faz
**⋯ → Refazer com o Pro** na mesma resposta, depois de conferir a proporção no botão. O Pro não gera do zero no
Gemini web, só refaz um resultado. Coletex comparou os dois: o Pro deu 3/4 com pose própria, perfil limpo e costas
com detalhe. A folha do Pro é a que vale; se a opção faltar ou o Pro bater no limite, fica a original, com o motivo
nos passos.

**Travas ao receber cada imagem:**
- proporção diferente da pedida (pediu 16:9, veio 9:16) → volta à fila contando tentativa;
- folha sem exatamente 4 figuras, ou com um recorte igual à frente → **parado: conferir**;
- vista avulsa igual à frente (semelhança de pose ≥ 0,12; a 3/4 repetida mediu 0,29, a de 20° 0,23, os recortes
  da folha ≤ 0,05) → pede **uma vez** de novo com o ângulo mais forte; na segunda, **parado: conferir**;
- identidade de personagem divergente da frente, inclusive nos quatro recortes da folha → **uma** nova tentativa
  na mesma conversa, com a frente anexada e os traços da descrição reforçados; nova divergência → **parado: conferir**,
  sem criar candidato. Pontuações ficam no pedido, no histórico e na proveniência.
- download que falha depois de gerar → a extensão tenta **só o download** mais uma vez, com o endereço atual da
  imagem; se falhar, **parado: conferir** com a conversa guardada. **Falha de download nunca gera de novo.**

"Parado: conferir" mostra a imagem recebida e o motivo; Coletex revisa o texto e escolhe **Pedir de novo com
este texto**, ou cancela.

**Identidade X03:** correspondências locais SIFT da região superior da figura, sem exigir pose igual.
Limites medidos com Maracujá e Valquíria reais: close/expressão ≥ **0,08** (alegria errada **0,0205**;
controles **0,1342–0,3159**); corpo ≥ **0,01** (controles, incluindo recortes corrigidos, **0,0131–0,1908**).
Distância de cor HSV/Bhattacharyya ≤ **0,45** evita matches acidentais entre personagens (controles ≤ **0,3316**;
folhas Maracujá × Valquíria **0,8316–0,8848**). Sem pontos suficientes, pede recuperação e depois conferência.
É uma heurística calibrada nestas fichas, não prova universal de identidade; costas comparam aparência, não rosto.

**Pré-voo (X02 c1):** todo prompt passa por `library/prevoo.py` ao criar a ficha, ao preparar o envio e ao
revisar o texto. Recusa nota interna (datas dd/mm, "elenco", siglas de tarefa, caminhos, nomes de arquivo),
marcador não preenchido, "personagem original/sem copiar" com a referência do mesmo personagem, "exatamente"
com a frente anexada numa vista e proporção escrita diferente da do botão. A prévia mostra o problema e não
deixa pôr na fila. O estilo é limpo também ao **gravar** candidatos (`limpar_estilo`), não só ao enviar.

Em **Pedir variação** de candidato Gemini web, **Editar na conversa do Gemini** envia só o ajuste,
não um novo lote de oito vistas. O resultado vira candidato novo de uma vista, ligado ao original por
`variation_of`; nenhuma aprovação é herdada. A frente é reanexada quando não é o último resultado
da conversa, para identificar qual imagem editar. Candidatos importados começam a conversa na primeira edição.

**Refazer só esta vista** aparece sob as vistas avulsas de fichas Gemini web, inclusive prontas/aprovadas,
exceto frente e folha. `POST /api/gemini-web/refazer-vista` recebe `candidate_id` e `view`; só a pessoa pode pedir.
Usa a conversa guardada e anexa sempre a frente, sem regenerá-la. Outra refação na mesma conversa aguarda a
atual terminar ou ser cancelada. O resultado é uma **nova ficha completa pendente**, ligada ao original,
com apenas a vista escolhida trocada; outras imagens e prompts são copiados, não gerados. O original,
suas decisões e os itens já aprovados na Biblioteca permanecem intactos; nenhuma aprovação é herdada.

A extensão AlterLife Flow (**.51**, escuta ligada) faz uma imagem por vez no `gemini.google.com`.
Guarda a URL `/u/N/app/<id>` na ficha; continua nela mesmo após reabrir o painel ou trocar a aba.
Contexto novo só para outro personagem, conversa que falhou ou após **12 imagens**; então a frente
recupera a identidade com “A imagem anexada é a frente deste personagem, só para manter a identidade; a pose
e o ângulo pedidos a seguir são outros”.
Na recuperação automática de identidade e em **Refazer só esta vista**, mantém a conversa original mesmo
ao atingir 12 imagens; a frente anexada fornece a âncora. A migração **0060** guarda refação e retentativa.
Modo **Imagens** pelo **+ → Criar imagem**, modelo e nível no seletor
(padrão **3.8 Flash + Máx.**), proporção no botão **Proporção** (9:16 frente; 16:9 folha; 1:1 close/expressões).
Anexa a referência por **+ → Enviar arquivos**; colar e soltar são reservas. Sem confirmação do modo,
modelo, nível ou proporção, não envia. Não escolhe estilo pronto. Confere o prompt, envia pela entrada
confiável e baixa a imagem. O Estúdio confere SHA-256 e dimensões e guarda conta, tempo e escolhas pedidas/lidas.
O **Monitor** mostra passos e erros com horário; a trilha também fica no pedido (`steps`, por tentativa).
O Estúdio impõe **40 s** entre pedidos. Limite de geração devolve o pedido à fila sem gastar tentativa e
a extensão passa à próxima conta (0–4, mesma ordem do Flow); erro conta tentativa (até 3 por vista).
Recusa por política **não** é erro retentável: guarda a resposta, cancela as vistas restantes e marca
**recusado: revisar o texto**. Abra o prompt do pedido, ajuste e escolha **Reenviar texto revisado**.
O backend rejeita texto já recusado, mesmo com espaços diferentes; o histórico preserva prompt e resposta.
Pedidos ainda na fila também permitem **Salvar texto** e **Reanexar a frente para recuperar a identidade**.
O texto efetivo de recuperação é persistido antes do envio e fica no candidato, por vista.
Com todos os pedidos prontos, o lote vira candidato de origem **Gemini web** em Para decidir; aprovar continua só da
pessoa. A fila fica em **Em andamento**, um resumo por personagem ("Jonny · 3 de 3 prontas") com **Ver candidato** e
**Cancelar o que falta**; contas, tempos, tentativas e prompts abrem ao clicar no nome. Recusa do Gemini, vista parada
para conferir e lote que parou aparecem em qualquer aba, na faixa **Gemini web** acima das abas, com **Revisar**.
Não gasta crédito do Flow.

Na página **Flow**, cada vínculo tem **Papel** (Flow/vídeos, Gemini/imagens ou os dois) e **Nome**.
Navegador, contas e atividade aparecem no vínculo e na descrição do indicador do topo. As filas são
independentes: um navegador pode atender o Flow enquanto outro atende o Gemini; cada fila conserva um
envio por vez. Mudar papel não cancela trabalho já reservado. Vínculos existentes começam em **os dois**.

Qualquer agente pode pedir por MCP (`request_gemini_image`) e acompanhar (`get_gemini_image_result`).
Também há `POST /api/gemini-web/fichas` e `GET /api/gemini-web/fichas/{id}`. Modelo e nível são selecionáveis
no pedido API/MCP; `views` escolhe entre `frente` (sempre), `folha`, `tres-quartos`, `perfil`, `costas`,
`close` e `expressao-*`. Sem `views`: frente, folha, close e três expressões. **0056** cria a fila; **0057** a trilha; **0059** acrescenta conversa,
contagem, recusa, histórico, recuperação explícita, `needs_review` e `pose_similarity`, preservando lotes
existentes.
X02 foi exercitado com Gemini simulado, interface compilada, painel real da extensão e banco temporário,
headless e mudo. Não houve prova real, envio ao Google, Flow ou gasto; prova logada cabe a Claude e Coletex.

**Laboratório (INT12):** `/api/laboratorio/referencias/{id_ou_codigo}/ficha` busca número somente
como id da **referência**, nunca id da ficha; texto busca o código da referência.
No caso E03, `/referencias/17/ficha` devolve a ficha **37 da referência 17**, não a ficha 17 da 55.
Não altera fichas ou aprovações; revisões antigas feitas pelo caminho defeituoso precisam ser conferidas
separadamente pela coordenação, sem assumir que este ajuste reavaliou conteúdo.

**Laboratório (E10):** a ficha aparece sempre que existe, com ou sem material de análise. Sem material, a página
mostra só a ficha, com o aviso "sem material de análise salvo; ficha feita a partir do vídeo baixado na hora"
(quadros e transcrição continuam exigindo material). A ficha mostra **papéis** e **cenas** (tempo e o que acontece);
tempo nulo aparece como "sem tempo" com o motivo gravado na cena (`motivo_tempo_nulo`), ou "motivo não registrado".
Filtros da lista: **Sem ficha** e **Origem da ficha** (texto exato de `origem_sessao`; vazio = sem origem).
API: `GET /api/laboratorio/referencias?origem_ficha=<texto>` e `GET /api/laboratorio/fichas/origens`.

### Analisar este link no Laboratório (L20)

- Selecione uma referência **sem ficha** e clique em **Analisar este link**. Abrir a tela não dispara análise.
  O progresso usa a fila durável já existente: download → quadros/Whisper → inspeção/síntese → proposta.
  Recarga preserva o job. Cancelar e retomar usam os controles da tarefa; uma interrupção nunca repete rede sozinha.
- Pré-requisitos: vTower configurado/detectado, `pesquisa/lab-baixar/baixar.py` no workspace com seus proxies
  e cookies, FFmpeg/FFprobe e Python com `faster-whisper`. Configure `[ferramentas] laboratorio_python` se necessário.
  `tvideo_modelo` escolhe o modelo Whisper já presente; execução CPU/int8 e offline, sem baixar modelo.
  Ferramenta, extração ou ASR com erro interrompem o job, sem ficha fictícia.
- Download reutiliza o baixador de pesquisa, o vTower e seus cookies/proxies. Sem navegador.
  Uma chamada por proxy, no máximo três **somente por bloqueio/IP**. Post privado/apagado ou indisponível
  definitivamente ganha de 403/429: negativa persistida em `<dados>/lab-downloads/<hash-da-url>/download-status.json`,
  sem nova tentativa pelo botão **ou** por Retomar. Credenciais não aparecem nos resultados.
- Quadros: primeiro quadro de cada intervalo de **0,2 s**, em resolução original. Segundos vêm do PTS do
  quadro selecionado, relativos ao primeiro quadro; não de `índice × 0,2`. Duração vem do FFprobe.
  ASR considera o início da faixa de áudio relativo ao vídeo; palavras/segmentos continuam sendo estimativas do Whisper.
- O modelo recebe todos os quadros em lotes de folhas numeradas e a transcrição. A rota **Análise de link do
  Laboratório**, em **Agentes**, começa no Codex da assinatura existente (OMP), sem API paga ou troca silenciosa.
  Observações/OCR exigem IDs dos quadros daquele lote. A síntese seleciona IDs existentes, não escreve cenas novas.
  Os segundos e as citações são montados pelo código. Gênero, função dos papéis e mecanismos são `[INFERENCE]`
  com fontes; ASR não identifica aparência nem vira texto na tela. Trecho sem comprovação fica **não confirmado**.
  Lacunas visuais vêm delimitadas pelo intervalo medido de cada lote. Desfecho é a última batida observada,
  mesmo quando não há resolução da relação; não implica final fechado ou consequências posteriores.
- Ficha sempre **proposta**, sem `revisado_por`/`revisado_em`. Ficha existente desabilita o botão e devolve 409
  no servidor; uma proposta que surgir durante a análise também é preservada. Ficha e vínculo com material
  são salvos na mesma transação. `POST /api/laboratorio/fichas/proposta` agora é **somente inserção** (409 se já existe),
  não um caminho para substituir revisões antigas.
- Material e proveniência ficam em `<dados>/leituras/link-<referência>-<job>/`: `quadros.json`, quadros,
  `transcricao.json`, folhas, leituras visuais e `analise.json`. A ficha registra modelo, arquivo e SHA-256.
  Acesso a imagens continua contido nas evidências da referência; nenhum acesso ao banco de outra instalação.
- REST: `POST /api/laboratorio/referencias/{id_ou_codigo}/analisar` → 202/job;
  `GET /api/laboratorio/referencias/{id_ou_codigo}/analise` → job do link/catálogo atual ou null; progresso em `GET /api/jobs/{id}`.
  A rota de material local permanece uma operação separada, sem salvar ficha.

**Limite de qualidade:** citação válida comprova o vínculo temporal, não a veracidade semântica do modelo.
OCR em miniaturas e ASR podem errar. Quadros de 0,2 s não provam detalhes intermediários nem cortes exatos;
cenas são batidas evidenciadas. Compare fontes antes de aceitar qualquer proposta; nenhuma aprovação é automática.

## 14. Biblioteca de vozes (V05)

**Vozes** (ao lado de Biblioteca no topo) guarda as vozes de todos os projetos. Cada cartão traz nome, gênero, idade
aparente, tom, idioma, etiquetas, amostra (player; nada toca sozinho), motor e origem · licença.

- **Motores.** `chatterbox-local` (clonagem a partir de um WAV) e `edge` (vozes naturais da Microsoft, online e sem
  chave) rodam no serviço local `scripts/vozes/servico_voz.py`, num venv isolado em `<dados>\motores\voz`, instalado
  por `scripts\vozes\instalar-motor-voz.ps1 -PastaDados <dados>` (torch 2.7.1 cu128 para RTX 50xx; `-PythonBase`
  reaproveita um Python que já tem esse torch; `-SemGpu` instala o de CPU). Ligar/Desligar fica em Vozes › Motores; o
  serviço escuta só 127.0.0.1 (porta `[vozes] porta_motor`, padrão 8793), usa a GPU quando houver e a CPU se não houver,
  e baixa os pesos (~3,2 GB) na primeira geração. Não toca no ELTON-VOICE original nem no `backend\.venv`.
- **ElevenLabs.** Chave em `ELEVENLABS_API_KEY` ou `<dados>\segredos\elevenlabs.key`; nunca no banco, log ou
  resposta. Sem chave: “não configurado”. Teto mensal de caracteres (padrão 2.000, autorizado por Coletex; 0 desliga):
  o Estúdio recusa a geração que passaria do teto, antes de chamar a API. Mostra o consumo da conta e o do Estúdio no
  mês. No plano grátis, as vozes importadas trazem a licença “Plano grátis do ElevenLabs: uso comercial exige plano
  pago e atribuição.” (o plano grátis não tem clonagem instantânea: só vozes prontas).
- **Voz dos agentes.** Gemini e Claude usam a mesma preferência em Vozes e **Falar com o agente** (`lib/agentVoices`).
  Escolher uma voz a testa com “Olá”, salvo quando silenciada. Erro de síntese ou ausência de início em 3 s marca
  **não funcionou neste navegador**, persiste em `alterlife.voz.saude` no localStorage e tenta a próxima voz.
  Funcionaram primeiro, depois não testadas (naturais priorizadas); falhas em **Não funcionam aqui**, recolhido.
  **Testar as vozes** fala “Olá” em sequência, incluindo as falhas para reavaliá-las. **Silenciar** interrompe a
  sequência/fallback e impede novas falas. Cancelar, fechar ou mudar de projeto não marca a voz como defeituosa.
  São as vozes do navegador, não as referências clonadas da biblioteca.
- **Adicionar voz.** Enviar WAV (2–60 s, com origem e licença/consentimento obrigatórias); importar as vozes do
  ELTON-VOICE (os WAVs são copiados para `<dados>\vozes\referencias\<sha256>.wav`; origem registra a autorização de
  Coletex de 11/10/2026); vozes naturais do Edge; vozes da conta ElevenLabs (lista e importa; a prévia vira amostra).
- **Testar.** Frase + ajustes do motor (Chatterbox: intensidade da emoção e aderência; Edge: velocidade e tom;
  ElevenLabs: estabilidade, estilo, fidelidade) → Gerar. Cada áudio fica em `<dados>\vozes\falas\` com motor,
  parâmetros (inclusive a semente do Chatterbox) e SHA-256.
- **Personagem.** No topo **Vozes → Escolher a voz de um personagem**, escolha personagem e voz; a atribuição
  também continua no cartão da Biblioteca (só a pessoa). O agente propõe pelo MCP (`propose_character_voice`)
  e a pessoa aceita ou recusa no cartão. As falas do roteiro autoral ficam com a voz do personagem
  (`GET /api/projects/{id}/voice-lines`), e a Cena tem “Gerar esta fala” por fala.
  A geração das falas de um episódio inteiro ainda não existe.

### Edge: catálogo e endpoint (P59, 12/10/2026)

A Biblioteca oferece exatamente **Francisca** (`pt-BR-FranciscaNeural`), **Antonio**
(`pt-BR-AntonioNeural`) e **Thalita** (`pt-BR-ThalitaMultilingualNeural`), todas `pt-BR`.
O serviço usa `edge-tts==7.2.8`, fixado no instalador, com o endpoint atual
`api.msedgeservices.com/tts/cognitiveservices/websocket/v1`; o endereço antigo
`speech.platform.bing.com` devolveu 403 para as três, embora o catálogo ainda as liste.
A troca ocorre no transporte de `servico_voz.edge`, não nos nomes, regiões ou áudios prontos.
Não há troca de IP, chave paga, voz substituta nem tentativa adicional do Estúdio.
Ao atualizar o pacote, revisar junto esse endereço:
[incidente upstream #490](https://github.com/rany2/edge-tts/issues/490).

Prova isolada: uma frase em cada voz, **3/3 MP3 válidos**, 24 kHz mono; depois **3/3 pela API
da Biblioteca**, gravados com hash e decodificados com sinal audível. O seletor dos agentes
é outro caminho (`speechSynthesis`): depende do inventário do navegador. No perfil Edge
isolado observado, Daniel e Maria completaram a frase; nenhuma natural foi exposta.
Não se deve confundir sucesso no serviço online com sucesso de uma voz no navegador.

### Diagnóstico local de boca × áudio (protótipo P59)

`scripts/vozes/diagnosticar_lip_sync.py` lê vídeo e áudio, sem banco nem Flow. Requer as
dependências do backend (`numpy`, OpenCV) e FFmpeg/FFprobe. Escolha, no **primeiro quadro**,
a ROI da boca e uma âncora estável do mesmo rosto. Para o C02 da Parte 1:

```powershell
python scripts/vozes/diagnosticar_lip_sync.py "<C02-AL-3df630-B02_tentativa1.mp4>" `
  --mouth 170 550 95 60 --anchor 85 435 180 115 --output "<pasta-de-diagnostico>"
```

Saídas: `sinais.csv`, `boca-detectada.jpg` (ROI + máscara) e `diagnostico.json`.
Mede a altura da cavidade escura rastreada contra o RMS mono por quadro, com suavização
centrada de três quadros e correlação normalizada em sobreposição; sem circularizar sinais.
`--audio <arquivo>` aceita áudio separado, começando em t=0 do vídeo.
`--audio-offset-ms 250` é controle virtual: atrasa o envelope, sem modificar áudio.

Convenção: `mouth_minus_audio_ms > 0` significa boca atrasada; atrasar áudio pelo mesmo
valor. Valor negativo significa adiantar áudio. A proposta só aparece com pico ≥0,5,
margem ≥0,05 frente a picos afastados ≥125 ms, fora do limite de busca, tracking válido
em todos os quadros e deslocamentos das metades concordantes em até dois quadros.
São necessários ≥48 quadros para comparar as metades. **Nada é aplicado automaticamente.**

No C02 (6 s, 144 quadros a 24 fps): **−83,333 ms**, correlação **0,8155**, metades
**−83,333/−83,333 ms**, resolução **41,667 ms**. Proposta: adiantar o áudio **dois quadros**.
Prévia descartável com `atrim=start=0.083333333,asetpts=PTS-STARTPTS,apad,atrim=duration=6`
e vídeo copiado deu pico residual **0 ms** (0,8168); controle +250 ms deu **−333,333 ms**.
Para atraso positivo, usar `adelay` e aparar ao comprimento do vídeo. Sempre gerar outra
prévia: antecipar corta o início do áudio; atrasar corta o fim.

Limites: ROI manual, personagem cartoon com boca escura e vídeo de taxa fixa. Não é
detector universal de rosto/fonemas; não resolve dublagem diferente, deriva temporal,
cortes, oclusão ou múltiplos falantes. Silêncios podem aumentar a correlação, e a boca
pode antecipar naturalmente o som. O valor é **estimativa pelo envelope**, não parecer
fonético; a prévia precisa de revisão humana antes de qualquer aplicação em mídia real.

### Medir e corrigir na Montagem (V06)

Na obra autoral, abra **Produção → Montagem → Ajustar corte e volume** da cena.
Com vídeo aprovado utilizável e **Usar o áudio do clipe**, aparece **Medir sincronia de boca**.
Marque por arrasto a boca e a região estável do rosto no primeiro quadro; os campos em pixels
permitem ajuste preciso e uso pelo teclado. Salve ou descarte rascunhos de corte/volume antes.

O Estúdio usa o mesmo método da CLI V05, agora em `alterlife.timeline.lip_sync_measure`.
Mostra atraso do áudio, correlação, resolução e um MP4 de prévia corrigida.
Correlação **<0,5**, pico ambíguo, limite da busca, tracking inválido ou metades discordantes:
**“não deu para medir”**, sem prévia, proposta ou Aplicar. Correlação alta isolada não basta.
Depois de assistir/ouvir e marcar **Conferi a prévia corrigida**, **Aplicar** cria uma revisão
do ajuste (`timeline_clip_edits.audio_shift_us`, migração 0061 junto à conferência T60), mantendo corte, volume e fonte.
Negativo adianta; positivo atrasa. A correção atua dentro do clipe, **antes do corte**;
preenche silêncio e apara à duração da fonte, sem mover a imagem nem vazar áudio para outra cena.

**Desfazer sincronia** grava outra revisão com deslocamento zero, preservando corte e volume.
**Voltar ao padrão** desfaz todos os ajustes. O histórico e os bytes aprovados não são apagados.
Mudança de montagem/resultado entre medir e aplicar recusa a aplicação; meça de novo.
Prévia e MP4 final usam o deslocamento; o MP4 editado o recebe pela nova montagem.
Saídas e marcações anteriores deixam de ser atuais pelo snapshot. No pacote CapCut, as fontes
continuam intactas: `sincronia_audio_ms` em `tempos.csv` e o LEIA-ME instruem o ajuste manual.
Agente pode medir, mas Aplicar/Desfazer pela REST são ações humanas.

Prova V06 isolada: C02 **83,333 ms atrasado**, correlação **0,8155**; prévia corrigida
**0 ms residual / 0,8116**. C01: **0,5377**, recusado por metades **−250/+750 ms**.
C04: recusado por **75/144 quadros inválidos**. ROI manual e limites do método acima continuam válidos.


## 15. Nada escondido: pedidos, galeria e agente (U06)

- **Decisões no topo**, em Influencers, no projeto e na ficha: **Para conferir agora (N)**, **Em andamento (N)**,
  **Com problema (N)**; depois influencers, galeria/novo vídeo, rascunhos e **Outros personagens que podem virar
  influencer**, recolhido. Seções vazias somem. Cada pedido fica em um grupo, sem duplicação nos cartões.
- **Para conferir agora:** resultado e original em players grandes lado a lado quando couber; **Aprovar** e
  **Refazer** já visíveis, sem abrir detalhes. Nota opcional nas duas decisões; só a pessoa decide.
  `POST /api/influencer-swaps/{id}/review` aceita `{"decision":"approved"}` sem nota. Resultado candidato também
  está em **Para aprovar** e sai da caixa e desta seção após aprovar. Vídeos aprovados ficam nos rascunhos.
  Pedidos que ainda exigem confirmação do gasto também ficam no grupo de decisões; valor exato continua obrigatório.
- **Em andamento:** situação em uma linha, link à página Flow e atualização a cada 3 s. `flow_stage` distingue
  fila, envio, geração e `downloading` (preparo local depois de baixar os trechos).
- **Com problema:** motivo e **Tentar de novo (N créditos)** se a falha foi antes do envio; nos demais casos,
  **Fazer um novo**. Recusa de política nunca libera retry do mesmo pedido. A reserva e a confirmação humana
  existentes continuam valendo; abrir/conferir não envia nem gasta.
- **Galeria:** prévia, filtros e **Recortar em pé** para os formatos não verticais. **Usar no Novo vídeo** abre
  o assistente com projeto e movimento preenchidos, sem enviar. Orçamento/pedido avançado do projeto fica recolhido
  e não repete os resultados; criar o primeiro rascunho continua acessível mesmo com a seção vazia escondida.
- **Agente** no topo abre **Para aprovar**; em **Ferramentas do agente** (recolhido, no fim), selecione **Projeto do
  vídeo** para expor **Pedir avaliação do agente**, ou use **Autonomia do agente** para delegar decisões e prazo. Parecer não aprova, refaz
  ou gera mídia. Cenas continuam disponíveis se a montagem não puder ser lida; esse erro fica explícito.
  O avaliador atual aceita cena e montagem, não resultado de troca de pessoa.
- Erros e requisitos nas jornadas alteradas apontam para ficha, cadastro, galeria, candidato, voz ou
  montagem. **Conferir este candidato** revela a situação atual mesmo se os filtros tiverem mudado.

**Integração INT16 com X01:** U06 **0055**; X01 **0056/0057**. O rebuild da X01 preserva
`withdrawn`, motivo obrigatório, identidade do remetente e as linhas/elos antigos. R01 fica em **0058**.
Banco final **v58**. Extensão **.43** conserva T45–T51 da main e acrescenta Gemini web.
Montagem isolada: aplicação reservada ao Claude; a correção 2 da U06 exige um segundo merge quando entregue.

## 16. Agentes e cotas (R01)

Em **Ajustes → Agentes e cotas**, escolha o padrão e a ordem das reservas de cada tarefa:

| Tarefa | Padrão |
| --- | --- |
| Campos da ficha, aparência pela imagem, cadastro pela imagem | Gemini 3.8 Flash |
| Roteiro do episódio | Claude Opus 5.5 |
| Parecer de vídeo | Gemini 3.8 Flash |
| Conversa por voz | Gemini 3.8 Flash |

A cadeia inicial do Gemini é Gemini → Codex GPT 6.1 → Claude Opus 5.5 → Claude Sonnet 4.6
do Antigravity. Roteiro começa com Claude, seguido por Gemini, Codex e Sonnet compartilhado.
Conversa e roteiro também incluem GPT-OSS 120B compartilhado; ele aceita **somente texto**,
portanto não pode ser escolhido para as quatro tarefas visuais. Claude/GPT compartilhados foram
exercitados pelo provedor `google-antigravity`, sem API paga separada.

**Salvar escolha** persiste o padrão e as reservas no SQLite local. Só a instância humana pode
alterar essa configuração. Na INT16, a migração **0058** cria `agent_routes` e `agent_attempts`,
sem modificar projetos, propostas ou aprovações.

Limite 429, `usage_limit_reached` ou `RESOURCE_EXHAUSTED` registra a tentativa e aguarda
**20 segundos** antes de tentar a próxima reserva. Não volta ao início da cadeia nem repete
um modelo já esgotado nos lotes do mesmo pedido. Cadeia esgotada termina com erro; erros de
autenticação, formato ou serviço não autorizam troca. O retry interno de modelo do OMP é desativado
para esta chamada; o rodízio interno de contas continua pertencendo ao OMP.
Histórico mostra as últimas 30 tentativas com tarefa, pedido, autor, modelo, resultado e próximo modelo.
As regras anteriores de proposta, revisão humana, gasto e Flow não mudam.

O pool lê **`omp usage --json --redact --no-extensions`**, a mesma fonte da ponte OMP.
Mostra conta mascarada, percentual restante por janela, volta e data da leitura de cada conta;
dados desconhecidos não viram “0%”. Claude e GPT do Antigravity compartilham um balde, que não
é somado duas vezes. A fonte pode estar em cache: confira a data da conta. O Estúdio consulta
no máximo uma vez por minuto, e essa consulta não envia prompt a modelo.

**Adicionar conta — dois passos**, no terminal:

1. Execute `omp login google-antigravity` (Google/Gemini/shared), `omp login openai-codex`
   (Codex) ou `omp login anthropic` (Claude). Autentique na página oficial aberta pelo OMP.
2. Confira com `omp usage --json` e clique em **Atualizar cotas e histórico**.

Nenhuma senha, token ou chave é inserida no Estúdio. Use contas próprias e respeite os termos.

### Passagem de coordenação por cota — fora do produto

`entrega-claude/frentes/conversar-auto.ts` prepara passagem da frente Codex apenas quando
a última resposta da sessão contém `usage_limit_reached` e o controlador de origem terminou.
Uso: `bun entrega-claude/frentes/conversar-auto.ts codex-omp "<raiz do worktree>" --watch`.
Sem `--watch`, verifica uma vez. Não liga nem interrompe serviços/agentes.

Escolhe uma frente ClaudeOMP comprovadamente livre e grava mensagem curta, ramo/HEAD,
estado do worktree e patch em `controle/passagens-auto/` da origem. Solicita confirmação
ao coordenador Claude e mantém `sent:false`; **não envia prompt sozinho**.
Após confirmação, o coordenador confere novamente a disponibilidade e usa o lançador existente
com sessão nova (`OMP_SESSION_MODE=new`), dry-run e `messageCount=0`, conforme a regra de sessões.

## 17. Ver imagens dentro do Estúdio (U07)

Clique numa imagem de Personagens novos, Influencers, Biblioteca, capa da galeria de vídeos, quadros do
Laboratório ou Para aprovar para ampliá-la sobre a tela escurecida. Os links de referência em Prompts,
identidade do episódio e quadros do parecer do agente usam o mesmo visualizador.

- Setas na tela ou **← / →** percorrem o grupo daquela imagem (vistas do candidato, referências da aparência,
  quadros ou folhas de contato); ao chegar ao fim, volta ao início. Trocar de imagem restaura zoom e posição.
- Roda do mouse amplia/reduz (1×–8×); duplo clique alterna entre 1× e 2×. Com zoom, arraste para mover.
  **Restaurar** volta ao enquadramento inicial.
- A legenda identifica nome, vista/quadro e origem. **Esc**, o botão de fechar ou clique no fundo fecham.
  O foco fica preso no visualizador e retorna à imagem que o abriu.
- **Abrir em nova aba** continua disponível apenas como opção explícita dentro do visualizador.
- Vídeos mantêm os players embutidos. Na galeria, a capa amplia a imagem; o nome/detalhes abrem a prévia
  de vídeo existente.

## 18. Corpo compatível antes de gastar (T65)

No **Novo vídeo → Vídeo de movimento**, cada trecho recebe triagem relativa ao influencer aprovado:
**Corpo compatível**, **Pessoa mais magra** ou **Corpo não medido**. **Só compatíveis** esconde os dois
últimos, mas limpar o filtro permite escolher qualquer movimento que já cumpra as regras de direitos e formato.
Na galeria fora do assistente, escolha **Comparar o corpo com**. A nota também aparece no orçamento pago.
Ela **não bloqueia envio, não aprova identidade e não substitui a conferência humana**.

A medida é a mediana de **(ombros ÷ tronco) ÷ referência**, limite inclusivo **0,85**, mínimo **4 quadros
válidos**. RT-DETR seleciona a maior pessoa do vídeo; ViTPose mede pontos COCO, com confiança ≥ 0,5 em
orelhas/ombros/quadril e quadril/tronco ≥ 0,30. São 4 amostras/s (aproximadas à cadência do vídeo).
Usa a vista aprovada `corpo_inteiro`, se existir; senão a mestra, procurando um tronco válido na prancha.
Proporções absolutas ficam em `influencer/movimentos/<id>/corpo-r<revisão>.json` e
`influencer/corpos/referencia-<sha>-r<revisão>.json`: outro influencer reaproveita a medição.
Revisão, hash, trecho e versão do algoritmo invalidam o cache. Nenhuma migração de banco é necessária.

Depois do resultado, a mesma medida usa **a referência congelada no pedido**, não uma ficha aprovada depois.
A conferência do Novo vídeo indica sequências de **pelo menos 2 segundos consecutivos** abaixo do limite
(por segundo, mediana dos quadros válidos). Segundo sem medida interrompe a sequência; nunca vira zero.
`corpo-resultado.json` guarda as proporções; `body_result` no snapshot guarda a triagem.
Pedidos antigos são medidos ao abrir o pedido pela API HTTP, contra a primeira imagem do snapshot se não
guardavam ainda qual era a referência corporal. Aprovar/Refazer continuam humanos, com comentário.

### Preparar o runtime local

No diretório `backend`, com **uv** instalado:

```powershell
uv sync --frozen --extra body
uv run --frozen --extra body python -m alterlife.influencer.body --prepare-models
uv run --frozen --extra body python -m alterlife
```

O extra `body` usa PyTorch **CPU** pelo índice oficial do PyTorch e Transformers. O segundo comando
baixa explicitamente RT-DETR e ViTPose, nas revisões travadas no módulo; os dois têm licença Apache-2.0.
A medição no produto só lê os pesos locais: **não baixa modelos sozinha, não chama Flow nem serviço pago**.
Sem runtime/pesos, vídeo/pose/referência mensurável, aparece **não medido**, com motivo; a geração não falha
por isso. Após preparar os pesos, recarregar o pedido pode completar uma medição antes indisponível.
Uma medição válida em cache não roda os modelos de novo.

API aditiva: `GET /api/influencer-motions/{id}/body?entity_id=…`; o orçamento existente aceita `entity_id`
opcional e devolve `body_compatibility`. Pedidos expõem `body_compatibility` e `body_result`; argumentos
dos motores e do MCP, rotas existentes, confirmação de gasto e regras de aprovação não mudam.
Limite provisório calibrado em escadaria/caminhonete, não garantia universal. Perspectiva, roupa, pessoas
múltiplas e pouca cobertura ainda exigem olhar o vídeo; não há rastreamento de identidade entre quadros.

