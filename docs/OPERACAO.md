# Operação do AlterLife Studio (etapas 1 e 2)

Guia prático para baixar, atualizar, instalar, usar, configurar e diagnosticar o estúdio no Windows.
Linux/macOS funcionam igual com `scripts/start.sh`.

> O que foi validado onde: tudo abaixo foi executado na nuvem (Linux, Python 3.11–3.14, Node 22,
> Chromium 141, PowerShell 7.4 para o `start.ps1` e para a parte PowerShell do `baixar-ou-atualizar.bat`).
> Você já rodou no seu Windows a etapa 1, o refino visual e as correções (o vídeo HEVC tocou no seu
> navegador). Os 38 testes do `baixar-ou-atualizar.bat` passaram no seu Windows (Windows PowerShell 5.1 e, em 3
> deles, o .bat inteiro pelo `cmd.exe`); **a atualização da sua cópia real com login do GitHub ainda não foi
> validada**, e o FFmpeg do seu computador não foi exercitado. Se algo
> falhar, a mensagem do script costuma dizer o que fazer; a seção [Problemas comuns](#9-problemas-comuns)
> cobre os casos previstos. **A etapa 2 (abas Biblioteca e Prompts) também ainda não rodou no Windows**: foi
> testada na nuvem com o piloto real, no Chromium, incluindo o fluxo de ponta a ponta.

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

1. No navegador, entre no GitHub com essa conta e abra o arquivo na branch da entrega:
   <https://github.com/Coletex-AI/alterlife-studio/blob/claude/brave-fermat-zuqffm/baixar-ou-atualizar.bat>
   (ou, na página do repositório, troque a branch para `claude/brave-fermat-zuqffm` e clique no arquivo).
2. Clique em **Download raw file** (ícone de download acima do conteúdo). Não use "Salvar link como" na
   página (isso salva o HTML) e não repasse o endereço "raw": no repositório privado ele leva uma chave
   temporária.
3. Salve o arquivo na pasta **onde o projeto deve ficar** — de preferência a pasta **acima** da sua cópia,
   se ela já existir: `C:\Users\Coletex\Desktop\AlterLife Studio\` (a cópia fica em
   `...\AlterLife Studio\alterlife-studio`). **Não salve dentro da cópia antiga**: a versão nova traz esse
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
set "ALTERLIFE_BRANCH=claude/brave-fermat-zuqffm"
```

A entrega atual está em `claude/brave-fermat-zuqffm` (não em `main`). Quando uma entrega nova estiver em
outra branch:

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

1. **Python 3.11 ou mais novo** — `winget install Python.Python.3.12` ou o instalador do python.org
   (marque *Add python.exe to PATH*). O script também encontra o Python pelo inicializador `py`.
2. **Node.js 22 LTS** — `winget install OpenJS.NodeJS.LTS`. Só é usado para compilar a interface
   quando ela muda; depois de compilada, o estúdio roda só com Python.
3. **FFmpeg (opcional)** — `winget install Gyan.FFmpeg`. Só é usado se o navegador não reproduzir o vídeo
   original; aí o estúdio oferece gerar uma cópia de compatibilidade. Sem FFmpeg o estúdio funciona e
   mostra "ferramenta indisponível" quando a cópia for necessária.
4. Abra um **terminal novo** depois das instalações (para o PATH atualizar).

## 3. Iniciar e encerrar

- Duplo clique em `scripts\iniciar.cmd`, ou no PowerShell, na raiz do repositório:

  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1
  ```

  Opções: `-Porta 8750`, `-SemNavegador`, `-Reinstalar` (recria `backend\.venv`),
  `-SomentePreparar` (instala e compila sem iniciar).
- O script: acha o Python → cria `backend\.venv` → instala `backend\requirements.lock` com
  `--require-hashes` → compila `frontend\dist` se faltar ou estiver desatualizada (`npm ci` + `npm run build`)
  → inicia `python -m alterlife` e abre o navegador em `http://127.0.0.1:8742`.
- Encerrar: **Ctrl+C** na janela. Fechar a janela também encerra.
- Rodar de novo com o estúdio já aberto não cria outra instância: o script avisa e abre o navegador.
- **Atualizar**: depois de atualizar o projeto (seção 1, ou `git pull`), rode o script de novo — o
  `baixar-ou-atualizar.bat` oferece abri-lo no fim. Ele recompila a interface se algum arquivo dela mudou e
  roda `npm ci` se o `package-lock.json` mudou. Os dados em `data\alterlife` são mantidos.

## 4. Usar

### Telas

A barra superior leva às telas; cada uma tem uma tarefa:

| Tela | Para quê |
|---|---|
| **Projetos** | escolher um projeto (capa, progresso e próximo passo de cada um) ou começar o primeiro |
| **Novo projeto** | assistente em etapas para importar um pacote ou criar um projeto vazio |
| **Estúdio** | revisar e aprovar um projeto (abre pelo botão *Abrir estúdio*): abas Storyboard, Transcrição, Biblioteca, Prompts e Histórico |
| **Ambiente** | como o estúdio está rodando: servidor, pasta de dados e backup, FFmpeg, pastas de pacotes, revisor |

Os três botões ao lado de *Novo projeto* escolhem o tema: **escuro**, **claro** ou **seguir o sistema** (a escolha
fica guardada neste navegador). Se houver alteração não salva, sair da tela pede confirmação.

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
- **Vídeo** (coluna da esquerda, acompanha a rolagem): "Tocar bloco" toca só o intervalo selecionado. Abaixo,
  a fala do instante atual.
- **Frames observados**: clique para levar o vídeo ao instante; os do bloco selecionado ficam realçados e o
  candidato tem a estrela.
- **Aba Storyboard**: no topo, a situação do storyboard inteiro; à esquerda a **lista de blocos** (clique ou
  ↑/↓; o vídeo vai para o início do bloco). À direita, o **painel do bloco**, nesta ordem:
  1. **Revisão humana** — estado, quem decidiu e em qual revisão; *Aprovar revisão N*, *Rejeitar…* (com motivo
     opcional) ou *Retirar aprovação*; e **Próximo pendente** para seguir para o próximo bloco não aprovado.
  2. **Intervalo** — início e fim (aceita `12,5`, `12.5` ou `0:12,5`; "Usar X s" copia o tempo do vídeo). Mudar
     um limite também move o do bloco vizinho; o aviso diz qual bloco muda e se a aprovação dele ficará
     desatualizada. O primeiro bloco começa sempre em 0 e o último termina sempre no fim do vídeo (os blocos
     cobrem o vídeo inteiro); para separar o começo ou o final, divida o bloco.
  3. **Descrição** — título, **visual observado** (o que aparece), **leitura narrativa** (interpretação, em
     itálico) e incertezas.
  4. **Frame candidato** — marque o frame que representa o bloco.
  5. Barra **Salvar** — aparece fixa no rodapé enquanto houver alteração (*Descartar* desfaz). Decidir só é
     possível com tudo salvo: a decisão vale para a revisão salva.
  6. **Falas neste intervalo**, **Dividir ou unir** (com diálogo de confirmação explicando o efeito) e
     **Histórico deste bloco** (cada revisão com o conteúdo completo).
- **Aba Transcrição**: cada fala uma vez; filtros por estado (*Precisam revisar*, *Rascunhos*, *Aprovadas*…);
  ▶ toca o trecho; ✎ edita texto, tempos e "quem fala" (Ctrl+S salva, Esc cancela); *Aprovar*; ✕ rejeita;
  lixeira exclui (pede confirmação; fica no histórico). "Acrescentar fala que o ASR não transcreveu" cria uma
  fala manual (ex.: `[risos]`).
- **Abas Biblioteca e Prompts** (etapa 2): veja [Biblioteca](#biblioteca-etapa-2) e [Prompts](#prompts-etapa-2).
  Os contadores das abas mostram o que ainda pede decisão; em Prompts, ⟲ conta aprovações desatualizadas
  (da biblioteca ou dos prompts) e "N propostas" as propostas de agente aguardando comparação.
- **Aba Histórico do projeto**: importações, edições e decisões com data, revisor e etiqueta do tipo — inclusive
  as da biblioteca, das imagens e dos prompts.
- Avisos curtos aparecem no canto inferior direito ao salvar, aprovar ou excluir.

Atalhos: ↑/↓ na lista de blocos; Alt+↑/↓ de qualquer lugar; Espaço (fora de campos) toca/pausa; Ctrl+S salva;
←/→ nos frames e nas abas.

### Biblioteca (etapa 2)

A aba **Biblioteca** guarda os **personagens, cenários e objetos da adaptação**. Tudo nasce em **rascunho** e só
vale depois da sua aprovação, sempre sobre a revisão exata.

- **Novo item**: tipo, nome, **identidade** (o que define o item e não pode mudar entre os blocos) e **estilo**
  (como deve parecer na adaptação). Sem identidade o item não pode ser aprovado. **Notas e incertezas** não entram
  nos prompts.
- **Sugestões do piloto** (só no piloto): rascunhos descritos a partir do storyboard e dos frames — 6 verde,
  7 dourado, o cartaz, os frascos e o copo. Marque os que quiser e **Acrescentar como rascunho**; com "Também ligar
  aos blocos sugeridos", o item já entra no elenco desses blocos. Nada é aprovado ao acrescentar, e o que já está
  na biblioteca sai da lista. Nomes como "6 verde" são de trabalho: adapte à vontade.
- **Variantes**: o mesmo item com outra aparência (ex.: *Antes* e *Depois da transformação*). A identidade
  continua valendo; a variante diz o que muda. Cada variante tem revisão e aprovação próprias (clique no nome
  para abrir).
- **Imagens da adaptação**: **Escolher imagens…** carrega PNG, JPEG ou WebP (até 25 MB cada) para o item todo ou
  para uma variante, com legenda opcional. O tipo é conferido pelo conteúdo do arquivo (SVG e outros são
  recusados). Cada imagem tem revisão própria; **Trocar imagem** e **Desligar** ficam no histórico. Estas imagens
  **não são frames do vídeo original**: os frames continuam no storyboard, só como observação.
- **Blocos em que aparece**: marque os blocos e, se houver variantes, qual variante vale em cada um. Isso define o
  elenco dos blocos e não muda a revisão do storyboard.
- Editar identidade, estilo, nome ou tipo avisa antes de salvar: **prompts aprovados que usam o item ficam com a
  aprovação desatualizada**. O mesmo vale para variantes, imagens e mudanças de elenco.
- **Remover da biblioteca…** pede confirmação; o histórico guarda todas as revisões.

### Prompts (etapa 2)

A aba **Prompts** tem um prompt estruturado por bloco. A lista à esquerda acompanha o bloco selecionado no
estúdio; ↑/↓ troca de bloco.

1. **Elenco do bloco**: quem aparece, nas versões atuais da biblioteca (**Editar elenco** acrescenta, tira ou
   troca a variante).
2. **Guias visuais**: o **frame do vídeo original** (etiqueta *vídeo original*) serve só de guia de
   enquadramento; as **imagens da adaptação** (etiqueta *adaptação*) são as que você carregou na biblioteca.
3. **Criar rascunho do prompt**: o estúdio monta os campos a partir do bloco e do elenco atuais, sem inventar
   dados. A **câmera** fica em branco para você decidir.
4. **Campos**: identidade, estilo, composição, ação, câmera, continuidade, evitar e duração planejada (em
   segundos). Os marcados com * são necessários para aprovar. **Ctrl+S** salva só os campos alterados; cada
   salvamento é uma revisão nova. O **Texto final** é montado dos campos salvos e tem o botão **Copiar**.
5. **Revisão humana**: *Aprovar revisão N* só fica disponível com o bloco aprovado no storyboard, os itens,
   variantes e imagens do elenco aprovados na biblioteca e os campos obrigatórios preenchidos; o cartão lista o
   que falta.
6. **Versões usadas nesta revisão**: o bloco, cada item, variante e imagem (com o SHA-256) exatos que esta
   revisão usou. **Histórico deste prompt** guarda o texto de cada revisão.

**Quando algo muda depois** (o bloco no storyboard, um item, variante ou imagem da biblioteca, ou o elenco), o
prompt aprovado fica com **Aprovação desatualizada** e aparece o aviso *"O que este prompt usou mudou depois desta
revisão"*, com o que mudou. **Nada é atualizado sozinho**. Você escolhe:

- **Usar as versões atuais e manter o texto**: nova revisão com as versões atuais e os seus campos como estão;
- **Refazer pelo modelo…** (pede confirmação): os campos voltam a ser montados a partir do bloco e do elenco
  atuais; o texto anterior continua no histórico.

Em qualquer caso, a nova revisão precisa de uma nova aprovação.

Prompts de blocos que foram unidos ou removidos aparecem no fim da lista, **só para leitura**.

### Aprimorar com um agente (pacote e proposta)

O estúdio **não chama nenhum agente nem API**: você leva o pacote a quem quiser (por exemplo, o Claude) e traz a
resposta de volta.

1. **Pacote para o agente (.zip)** (no topo da aba Prompts): leva `LEIA-ME.md` (instruções para o agente),
   `pacote.json` (blocos, falas, elenco, biblioteca e prompts atuais, com as versões exatas),
   `proposta-modelo.json` (esqueleto da resposta), `imagens/` (imagens da adaptação) e `frames/` (frames do
   original usados como guia). O vídeo não vai.
2. O agente devolve uma **`proposta.json`** (formato `alterlife.prompt_proposal/1`) só com os prompts e campos que
   quiser mudar — um prompt com `fields` vazio faz o arquivo inteiro ser recusado.
3. **Importar proposta…**: o arquivo é conferido inteiro (formato, campos, prompts deste projeto, revisões). Se
   algo estiver errado, aparece **"Proposta recusada: nada foi gravado."** com a lista dos erros. Uma proposta
   válida fica **pendente**: importar não aprova nem troca o texto de nenhum prompt, e nada nela é executado.
4. No prompt do bloco aparece o cartão **Proposta de …**, com a **comparação campo a campo** (atual × proposto).
   Se o prompt mudou depois da revisão que o agente leu, o cartão avisa. Marque só o que quiser e clique em
   **Aceitar N campo(s) — nova revisão em rascunho**: os campos aceitos entram numa revisão nova, **não aprovada**.
   **Descartar proposta** não muda o prompt.

Nada na etapa 2 gera imagem ou vídeo, usa o Flow ou chama APIs pagas.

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

### Exportar

Menu **Exportar** no cabeçalho do estúdio (sempre o estado salvo):

| Arquivo | Conteúdo |
|---|---|
| Storyboard JSON | blocos, falas e frames com IDs, tempos em µs e em segundos, estados e decisões |
| Storyboard Markdown | leitura humana com estados, incertezas e referências às falas |
| Transcrição SRT | cada fala uma vez (no piloto recém-importado é idêntico ao SRT original) |
| Pacote de revisão (.zip) | JSON, Markdown, SRT, frames e o vídeo de referência |

O **pacote para o agente** (prompts) fica no topo da aba Prompts; veja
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

Para revisar outros pilotos (ex.: `C:\Users\Coletex\Desktop\AlterLife Studio\pilotos\<id>`), acrescente a
pasta-mãe em `[importacao] raizes`: o estúdio lista cada subpasta que tiver `storyboard.json`.

## 7. Dados, backup e restauração

- Tudo fica em `data\alterlife\`: `studio.sqlite3` (projetos, revisões, decisões, histórico, biblioteca e
  prompts), `projects\` (cópias de mídia, cópias de compatibilidade e, em `projects\<id>\library\`, as imagens
  da adaptação, guardadas pelo SHA-256) e `backups\`.
- Antes de cada migração do banco, o estúdio grava um backup automático em
  `data\alterlife\backups\studio-v<versão>-<data>.sqlite3`. Na primeira abertura com a etapa 2, o banco da
  etapa 1 recebe a migração `0002` (biblioteca e prompts) e o backup `studio-v1-…` é gravado antes; projetos,
  revisões e aprovações da etapa 1 continuam como estavam.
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
- Nenhuma API paga, credencial, Flow, CapCut ou geração de mídia é usada. FFmpeg roda com argumentos
  fixos e tempo limite.

## 9. Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "a execução de scripts foi desabilitada" | use `scripts\iniciar.cmd` ou `powershell -ExecutionPolicy Bypass -File scripts\start.ps1` |
| "Python 3.11+ não encontrado" | instale o Python; se digitar `python` abrir a Microsoft Store, desative o alias em *Configurações → Aplicativos → Aliases de execução* |
| "Node.js não encontrado" | instale o Node.js 22 LTS e abra um terminal novo |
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
| O `baixar-ou-atualizar.bat` parou | leia a mensagem: ele explica o motivo e o que fazer (tabela na [seção 1](#atualizar)); nada foi alterado |

## 10. Desenvolvimento

- Backend em modo desenvolvimento: `cd backend`, `$env:PYTHONPATH="src"`, `.venv\Scripts\python -m alterlife`.
- Interface com recarga automática: `cd frontend`, `npm run dev` (abre em `http://127.0.0.1:5173`, com
  `/api` encaminhado para `127.0.0.1:8742`).
- Testes: veja a seção *Testes* do [README](../README.md). OpenAPI da API: `http://127.0.0.1:8742/docs`.
