# STATUS — AlterLife Studio

Fonte da verdade para retomada. Atualizado em 01/10/2026.

## Etapa atual

- **Etapa 0 — concluída.** Entrada e ambiente confirmados (abaixo).
- **Etapa 1 — em andamento.** Primeiro estúdio utilizável: revisar o piloto.
- Etapas 2–6: **não autorizadas**. Não iniciar sem pedido do usuário.

## Etapa 0 — o que foi verificado (comandos executados nesta sessão)

### Pacote

- Lidos: `LEIA-ME.md`, `MENSAGEM-PARA-CLAUDE.md`, especificação (`2026-10-01-alterlife-studio-design.md`),
  plano (`2026-10-01-alterlife-studio-claude.md`), `piloto/relatorio_piloto.md`, `analise-huobao.md`.
- Hashes: os 54 arquivos de `pacote/manifesto-arquivos.json` conferem (SHA-256 e tamanho), nenhum
  ausente; o único arquivo fora do manifesto é o próprio manifesto.
- `ffprobe` em `piloto/referencia.mp4`: contêiner 69,400 s, 5.159.930 bytes; vídeo HEVC Main
  (`hvc1`, level 186), 576×1024, 30 fps, yuv420p; áudio HE-AAC 44,1 kHz estéreo (69,335 s).
  SHA-256 `bd04c89f…4454696` igual ao declarado em `media.json`.
- Conteúdo conferido por script:
  - **12 blocos editoriais aproximados** (`boundary_status = approximate_editorial_group`), contíguos
    de 0 a 69,4 s, nenhum aprovado. Não são contagem de planos nem de imagens-âncora.
  - **31 segmentos de fala automáticos** (Whisper base, inglês, sem revisão auditiva, sem
    diarização). Lacuna de fala entre 14,56 s e 16,56 s; última fala termina em 66,72 s.
  - **35 frames observados** a cada 2 s (0–68 s), 576×1024, extraídos do vídeo final. Não são
    imagens-âncora originais de geração.
  - Os vínculos bloco→fala do `storyboard.json` são exatamente as falas que se sobrepõem ao
    intervalo do bloco (verificado nos 12 blocos). **10 falas atravessam limites** e aparecem em
    dois blocos no JSON; no estúdio cada fala será armazenada uma vez e ligada por ID.
  - Cada frame candidato está dentro do intervalo do seu bloco.

### Capacidades reais do ambiente (nuvem Linux)

| Recurso | Situação verificada |
|---|---|
| Editar arquivos, git, commits e push no branch de trabalho | Sim |
| Python | 3.11.15 (também 3.12 e 3.13); `uv` 0.8.17 |
| Node / npm | Node 22.22.0, npm 10.9.4 |
| PyPI e registro npm | Acessíveis (download testado) |
| FFmpeg / ffprobe | 6.1.1 (Ubuntu), com libx264, libx265, libvpx, libopus |
| Navegador para testes e capturas | Chromium 141 headless (Playwright 1.56.1) |
| Codecs nesse Chromium (`canPlayType`) | **Sem HEVC, sem H.264, sem AAC**; com VP9/Opus (WebM) e AV1 |
| PowerShell | Não instalado; baixado PowerShell 7.4.6 para Linux no scratchpad, só para checar o `start.ps1` |
| Computador Windows do usuário, vTower, TVideo, ELTON-FLOW, CapCut | **Sem acesso.** Nada foi executado lá |

Consequências:

- O vídeo original (HEVC/AAC) **não toca no navegador da nuvem**. Capturas feitas aqui mostrarão
  esse estado ou uma cópia de compatibilidade gerada localmente para teste.
- No Windows, Chrome/Edge costumam tocar H.264/AAC; HEVC depende de suporte do sistema/GPU.
  Isso não foi verificado.
- `scripts/start.ps1` poderá ser checado com PowerShell 7 no Linux, mas **não foi validado no
  Windows PowerShell 5.1 nem no Windows**.

## Decisões de arquitetura (etapa 0)

1. **Stack do plano:** Python ≥ 3.11 + FastAPI + SQLite (`sqlite3` da biblioteca padrão, migrações SQL
   numeradas) + Pydantic; React + TypeScript + Vite. Sem ORM, sem Redis/PostgreSQL/nuvem/Electron.
   Versões fixadas em lockfiles.
2. **Um processo para o usuário:** o backend serve a interface já compilada em
   `http://127.0.0.1:8742` (loopback). Em desenvolvimento, Vite com proxy para a API.
3. **Dados** em `data/alterlife/` (fora do Git), configurável por `ALTERLIFE_DATA_DIR` ou
   `alterlife.toml`.
4. **Importação segura:** o navegador nunca envia caminhos. O servidor descobre pacotes em raízes
   configuradas (padrão: `pacote/piloto` deste repositório) e o usuário escolhe um pela lista.
   Caminhos do JSON são validados (sem absolutos, `..`, unidade Windows ou fuga por link).
   Modo **cópia** (padrão) ou **vínculo somente leitura**, por escolha explícita.
5. **Tempo:** inteiros em microssegundos; segundos do piloto lidos como `Decimal` (sem erro de
   ponto flutuante).
6. **Falas únicas:** segmentos armazenados uma vez; os vínculos bloco→fala são derivados por
   sobreposição de tempo, como no piloto.
7. **Revisão:** estados `needs_review` (automático importado), `draft` (editado e ainda não
   aprovado), `approved`/`rejected` (decisão humana sobre uma revisão exata) e `stale` (aprovado
   antes, alterado depois). Aprovações são registros imutáveis ligados à revisão.
8. **Cópia de compatibilidade:** só é oferecida se o navegador falhar ao tocar o original; gerada
   no computador do usuário com FFmpeg, por clique, com proveniência. Formato preferido H.264/AAC
   (plano). Se o navegador declarar que não toca H.264, usa VP9/Opus (desvio do plano, motivado pelo
   Chromium da nuvem). O original nunca é alterado.
9. **Codecs** lidos da própria estrutura MP4 em Python puro, sem exigir ffprobe no Windows.

## Escopo da etapa 1 (em construção)

Projetos (criar/listar com nome, idioma e proporção); importar o piloto; player; lista de blocos;
frames; painel de detalhes; editor de falas; editar, dividir e unir blocos; histórico; aprovar
blocos, falas, storyboard e transcrição por revisão exata; conflito de revisão (409); exportar
JSON/Markdown/SRT e pacote de revisão; persistência após reinício; `scripts/start.ps1`.

Fora da etapa 1: biblioteca, prompts, jobs, vTower/TVideo, MCP, Flow, CapCut, voz, geração.

## Próxima ação

Construir o backend da etapa 1 (domínio, banco, testes de importação antes da implementação).
