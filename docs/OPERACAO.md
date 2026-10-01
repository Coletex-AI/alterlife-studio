# Operação do AlterLife Studio (etapa 1)

Guia prático para instalar, usar, configurar e diagnosticar o estúdio no Windows. Linux/macOS funcionam
igual com `scripts/start.sh`.

> O que foi validado onde: tudo abaixo foi executado na nuvem (Linux, Python 3.11–3.14, Node 22,
> Chromium 141, PowerShell 7.4 para o `start.ps1`). Você já rodou a etapa 1 no seu Windows e o vídeo HEVC
> tocou no seu navegador. **O refino visual ainda não foi experimentado no seu Windows, e o FFmpeg do seu
> computador não foi exercitado.** Se algo falhar, a mensagem de erro do script costuma dizer o que fazer;
> a seção [Problemas comuns](#problemas-comuns) cobre os casos previstos.

## 1. Instalação (uma vez)

1. **Python 3.11 ou mais novo** — `winget install Python.Python.3.12` ou o instalador do python.org
   (marque *Add python.exe to PATH*). O script também encontra o Python pelo inicializador `py`.
2. **Node.js 22 LTS** — `winget install OpenJS.NodeJS.LTS`. Só é usado para compilar a interface
   quando ela muda; depois de compilada, o estúdio roda só com Python.
3. **FFmpeg (opcional)** — `winget install Gyan.FFmpeg`. Só é usado se o navegador não reproduzir o vídeo
   original; aí o estúdio oferece gerar uma cópia de compatibilidade. Sem FFmpeg o estúdio funciona e
   mostra "ferramenta indisponível" quando a cópia for necessária.
4. Abra um **terminal novo** depois das instalações (para o PATH atualizar).

## 2. Iniciar e encerrar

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
- **Atualizar**: depois de `git pull`, rode o script de novo. Ele recompila a interface se algum arquivo dela
  mudou e roda `npm ci` se o `package-lock.json` mudou. Os dados em `data\alterlife` são mantidos.

## 3. Usar

### Telas

A barra superior leva às telas; cada uma tem uma tarefa:

| Tela | Para quê |
|---|---|
| **Projetos** | escolher um projeto (capa, progresso e próximo passo de cada um) ou começar o primeiro |
| **Novo projeto** | assistente em etapas para importar um pacote ou criar um projeto vazio |
| **Estúdio** | revisar e aprovar um projeto (abre pelo botão *Abrir estúdio*) |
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
- **Aba Histórico do projeto**: importações, edições e decisões com data, revisor e etiqueta do tipo.
- Avisos curtos aparecem no canto inferior direito ao salvar, aprovar ou excluir.

Atalhos: ↑/↓ na lista de blocos; Alt+↑/↓ de qualquer lugar; Espaço (fora de campos) toca/pausa; Ctrl+S salva;
←/→ nos frames e nas abas.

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
- O nome gravado nas decisões é o do usuário do Windows; troque em `alterlife.toml` (`[revisor] nome`).

### Exportar

Menu **Exportar** no cabeçalho do estúdio (sempre o estado salvo):

| Arquivo | Conteúdo |
|---|---|
| Storyboard JSON | blocos, falas e frames com IDs, tempos em µs e em segundos, estados e decisões |
| Storyboard Markdown | leitura humana com estados, incertezas e referências às falas |
| Transcrição SRT | cada fala uma vez (no piloto recém-importado é idêntico ao SRT original) |
| Pacote de revisão (.zip) | JSON, Markdown, SRT, frames e o vídeo de referência |

## 4. Vídeo: HEVC e cópia de compatibilidade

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

## 5. Configuração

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

## 6. Dados, backup e restauração

- Tudo fica em `data\alterlife\`: `studio.sqlite3` (projetos, revisões, decisões, histórico), `projects\`
  (cópias de mídia e cópias de compatibilidade) e `backups\`.
- Antes de qualquer migração futura do banco, o estúdio grava um backup automático em
  `data\alterlife\backups\studio-v<versão>-<data>.sqlite3`.
- Backup manual: feche o estúdio e copie a pasta `data\alterlife` inteira. Para restaurar, feche o estúdio
  e coloque a cópia de volta.
- Aprovações, revisões e histórico são imutáveis no banco (gatilhos SQLite impedem alteração).
- Se a Área de Trabalho estiver sincronizada pelo OneDrive, prefira uma pasta de dados fora dela
  (`[dados] diretorio` no `alterlife.toml`): sincronização durante a escrita pode corromper um SQLite.

## 7. Segurança e limites

- O servidor escuta só em `127.0.0.1` (este computador) e não tem login. Não exponha na rede.
- O navegador nunca envia caminhos de arquivo: pacotes são escolhidos por ID entre os que o servidor achou
  nas pastas configuradas; mídia e frames são servidos por ID.
- Pacotes com caminho absoluto, `..`, unidade (`C:`) ou link que sai da pasta são recusados por inteiro.
  Arquivos acima de 100 MB (configurável) também.
- Nenhuma API paga, credencial, Flow, CapCut ou geração de mídia é usada. FFmpeg roda com argumentos
  fixos e tempo limite.

## 8. Problemas comuns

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
| Página em branco | rode `scripts\start.ps1 -Reinstalar`; confira se `frontend\dist\index.html` existe |
| Interface antiga depois de `git pull` | confira se o Node.js está instalado: sem ele o script avisa e usa a interface já compilada |

## 9. Desenvolvimento

- Backend em modo desenvolvimento: `cd backend`, `$env:PYTHONPATH="src"`, `.venv\Scripts\python -m alterlife`.
- Interface com recarga automática: `cd frontend`, `npm run dev` (abre em `http://127.0.0.1:5173`, com
  `/api` encaminhado para `127.0.0.1:8742`).
- Testes: veja a seção *Testes* do [README](../README.md). OpenAPI da API: `http://127.0.0.1:8742/docs`.
