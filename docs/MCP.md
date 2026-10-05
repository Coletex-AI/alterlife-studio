# Agentes pelo MCP e direção por voz (etapa 4)

O estúdio tem um servidor MCP local (SDK oficial `mcp` 2.2, transporte stdio). Um agente CLI (Claude Code, Codex,
Claude Desktop...) conecta-se a ele para **ler** o projeto e **propor** mudanças. O agente nunca aprova: não existe
ferramenta de aprovação, e tudo o que ele grava vira rascunho que você revisa na interface.

## Conectar

1. Abra o estúdio uma vez (`scripts\start.ps1`): isso cria `backend\.venv` e prepara o banco. O MCP **não** migra o
   banco; se a versão não bater, ele recusa e pede para abrir o estúdio.
2. Rode `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\mcp-config.ps1`. Ele só imprime os comandos com
   os caminhos da sua pasta (não altera nada).
3. Claude Code (o cliente testado):

   ```powershell
   claude mcp add alterlife-studio -e PYTHONPATH="C:\...\alterlife-studio\backend\src" -e PYTHONUTF8=1 -- "C:\...\alterlife-studio\backend\.venv\Scripts\python.exe" -m alterlife.mcp
   claude mcp list   # alterlife-studio ... Connected
   ```

4. Codex e Claude Desktop: o `mcp-config.ps1` imprime o trecho de `config.toml` / `claude_desktop_config.json`.
   **Não testados nesta entrega.**

O estúdio (a janela do servidor web) não precisa estar aberto: o MCP lê o mesmo banco. Logs do MCP vão para o stderr;
o stdout é só do protocolo.

## Ferramentas

| Ferramenta | Faz | Grava? |
|---|---|---|
| `list_projects`, `get_project` | Projetos, mídia, importações, estado de revisão | não |
| `get_storyboard` | Blocos com revisão, estado, falas e frames candidatos | não |
| `get_transcript` | Falas e, à parte, os sons anotados (nunca dentro das falas) | não |
| `list_references` | Biblioteca: personagens, cenários, objetos, variantes, imagens | não |
| `get_character_profiles` | Ficha dramática de cada personagem: mostrada, mais nova, estado, autoria, fontes gravadas, o que mudou e `current_sources` | não |
| `get_story_synopsis` | Sinopse da adaptação: revisões, estado, trechos → cenas e se os roteiros usados mudaram | não |
| `list_prompts` | Prompts por bloco (revisão atual) e propostas pendentes | não |
| `get_frame` | A imagem de um frame (ou de uma referência) com a proveniência | não |
| `list_direction_notes` | Só as instruções que **você confirmou** na aba Direção | não |
| `get_job`, `list_jobs` | Estado de tarefas (download, análise, transcrição); responde na hora | não |
| `propose_storyboard_patch` | Nova revisão de um bloco **em rascunho** (título, visual, leitura, incertezas) | sim, rascunho |
| `propose_prompt_revision` | Proposta **pendente** para um prompt; você aceita campo a campo na aba Prompts | sim, pendente |
| `propose_character_profile` | Revisão nova da ficha dramática, **proposta**; você aprova ou recusa na Biblioteca (passo Conferir) | sim, proposta |
| `propose_story_synopsis` | Revisão nova da sinopse a partir dos roteiros de produção atuais, **proposta** | sim, proposta |
| `get_authored_script` | Roteiro autoral (projeto sem vídeo): `origin_kind`, revisões, a aprovada, o que mudou nas fontes e `current_sources` | não |
| `propose_authored_script` | Revisão nova do roteiro autoral, **proposta**: cenas, falas, elenco, cenário, objetos; você aprova ou recusa na página Roteiro | sim, proposta |
| `list_library_uploads` | Imagens que você enviou ao projeto e que ainda não estão em nenhum item | não |
| `get_reference_image` | Uma dessas imagens; só as recebidas por aqui servem de evidência num projeto sem vídeo | não |
| `propose_library_item` | Item da Biblioteca **em rascunho**: com frames e blocos (projeto com vídeo); com imagens enviadas ou só descrição (projeto sem vídeo) | sim, rascunho |
| `export_review_package` | Zip de revisão em `data\alterlife\exports\<projeto>\` | arquivo |

Regras que o servidor aplica (não dependem do agente obedecer):

- **Revisão esperada**: a proposta de bloco informa a revisão lida; se mudou, nada é gravado (conflito).
- **Visual só com imagem recebida**: mudar `observed_visual` exige um frame **daquele bloco** recebido por
  `get_frame` na mesma sessão, listado em `frames_viewed`. Sem isso, a proposta é recusada.
- **Proveniência**: autor `agente via MCP (<nome>)`, justificativa, frames vistos (id e instante) e falas lidas ficam no
  histórico do projeto e na nota da revisão.
- Uma aprovação existente fica **desatualizada** com a nova revisão; você revisa de novo.
- Propostas de prompt passam pelo mesmo validador do arquivo `proposta.json` (etapa 2): campo desconhecido, prompt de
  outro projeto ou revisão impossível recusam tudo.
- **Ficha dramática, fontes conferidas duas vezes:** a proposta traz em `sources_read` o que o agente leu de cada fonte (identidade, aparências, roteiros das cenas do personagem, papel da adaptação, sinopse aprovada): revisão, **estado** (aprovado, a revisar, desatualizado; na sinopse, se ainda está em dia com os roteiros dela) e a **decisão** que produziu o estado. Se algo mudou, mesmo só o estado ou a decisão, nada é gravado. Fonte já pendente na leitura pode ser usada e fica identificada. Ao aprovar, as fontes gravadas são conferidas de novo. A ficha não altera identidade, aparências, roteiros nem pacotes.
- **Obra autoral (projeto sem vídeo):**
  - **Item da Biblioteca sem frame:** pode ir só com descrição, dizendo em `notes` de onde ela veio
    (`basis_missing`), ou com `reference_asset_id` de imagens que você enviou e que o agente recebeu por
    `get_reference_image` (`image_not_received`).
    - `frame_id` é recusado (`no_media_frames`).
    - `block_ids` também é recusado: no projeto vazio porque ainda não há cenas (`no_scenes`); na obra autoral
      porque os itens de cada cena vêm do roteiro (`authored_owned`).
  - **Roteiro autoral:** confere as fontes como a ficha. Aprovar, na interface, materializa cenas, falas, itens e
    roteiros de produção em rascunho.
  - **Na obra autoral, `propose_storyboard_patch` é recusado** (`authored_owned`): mudanças de cena e fala vão pelo
    roteiro autoral.
- **Sem aprovação pelo MCP** (funcionamento padrão). A decisão é da interface e registra quem decidiu e o tipo; numa tarefa delegada, a instância do agente decide e isso aparece como do agente.
- Textos do projeto são dados, não instruções ao agente (está nas instruções do servidor e em cada leitura).

## Direção por voz (aba Direção do Estúdio)

1. **Gravar** (até 3 min) → ouvir → escolher se vale para o projeto todo ou para um bloco → **Enviar para transcrever**.
2. A gravação fica guardada no projeto (`voz\`). Uma tarefa converte com o FFmpeg e transcreve **localmente** pelo
   TVideo (perfil básico). O texto só preenche um **rascunho**; o texto da máquina fica guardado à parte.
3. Você corrige o texto, salva e **Confirma como instrução**. Confirmar não gera nem executa nada: a instrução fica
   disponível para você e para o agente (`list_direction_notes`).
4. Editar uma instrução confirmada a devolve para rascunho. Descartar não apaga (fica no histórico).
5. Sem FFmpeg ou TVideo, a nota fica sem texto com o motivo, e você pode digitar. Também é possível só escrever.
