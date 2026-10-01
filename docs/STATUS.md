# STATUS — AlterLife Studio

Fonte da verdade para retomada. Atualizado em 01/10/2026, ao fim da etapa 1.

## Etapa atual

- **Etapa 0 — concluída.**
- **Etapa 1 — concluída na nuvem; aguardando o usuário experimentar no Windows.**
- Etapas 2–6: **não autorizadas.** Não iniciar sem pedido explícito.

## Próxima ação

1. Usuário: rodar `scripts\iniciar.cmd` no Windows, importar o piloto e revisar (ver `docs/OPERACAO.md`).
   Anotar: o vídeo HEVC tocou no Chrome/Edge? O FFmpeg foi encontrado? Algum erro do `start.ps1`?
2. Com o retorno, corrigir o que falhar no Windows **antes** de iniciar a etapa 2.
3. Etapa 2 (biblioteca de personagens e prompts revisáveis) só quando o usuário pedir.

## Distinção: entregue × testado × não validado

| Item | Situação |
|---|---|
| Backend, interface, scripts, docs, lockfiles, migração | **Entregue** (commits no branch `claude/brave-fermat-zuqffm`) |
| 127 testes pytest (Python 3.11.15) + ruff | **Executado na nuvem, passou** |
| Mesma suíte pytest em Python 3.12.3, 3.13.14 e 3.14.7 | **Executado na nuvem, passou** (127 em cada) |
| 34 testes Vitest + `tsc` + build Vite | **Executado na nuvem, passou** |
| 2 testes Playwright ponta a ponta (servidor real, piloto real, Chromium 141 headless) | **Executado na nuvem, passou** |
| Conversões reais H.264/AAC e VP9/Opus com FFmpeg 6.1.1 | **Executado na nuvem, passou** (11 s e 15 s) |
| `start.ps1 -SomentePreparar` e partida do servidor via `start.ps1` em clone limpo, pasta com espaço | **Executado com PowerShell 7.4.6 no Linux, passou** |
| `start.sh` (com `--reinstalar`) em clone limpo | **Executado na nuvem, passou** |
| Windows PowerShell 5.1, `iniciar.cmd`, Windows 10/11 | **Não validado** (sem acesso a Windows) |
| Reprodução do HEVC original no Chrome/Edge do usuário | **Não validado** (o Chromium da nuvem não toca HEVC, H.264 nem AAC) |
| FFmpeg do computador do usuário | **Não validado** |
| vTower, TVideo, ELTON-FLOW, CapCut, MCP | **Fora da etapa 1**; nada foi executado nem configurado |

Comandos usados (todos na nuvem):

```bash
cd backend && .venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests
cd backend && .venv/bin/python -m pytest -q -W error::UserWarning          # 127 passed
cd frontend && npm run check                                              # tsc + 34 passed + build
cd frontend && npx playwright test                                        # 2 passed
cd frontend && ALTERLIFE_CAPTURAS=../docs/capturas npx playwright test     # gera as capturas
pwsh -NoProfile -File scripts/start.ps1 -SomentePreparar                   # clone limpo
```

## Critérios de aceite da etapa 1

| Critério do plano | Como foi verificado |
|---|---|
| Importar o piloto mostra 69,4 s, 12 blocos e 31 falas | pytest (`test_piloto_tem_duracao_blocos_falas_e_frames`), API e E2E |
| Fala que cruza limite continua única no SRT | pytest: SRT do piloto recém-importado é **idêntico byte a byte** ao original; após dividir um bloco no meio de uma fala ela continua única; E2E confere o SRT |
| Editar bloco aprovado o torna `stale` | pytest, Vitest e E2E (badge “Aprovação desatualizada”) |
| Busca do player chega ao intervalo | E2E: clicar no bloco 06 leva o vídeo a 31,00 s (dentro de 31,00–36,70 s); ↓ leva ao bloco 07 em 36,70 s |
| Reiniciar preserva texto editado | pytest (novo app sobre o mesmo banco) e E2E (recarregar a página) |
| Pacote com caminho externo é recusado | pytest: `../`, absoluto, `C:\`, `C:`, UNC, link simbólico — nada é gravado |
| Testes de importação escritos antes | commit `654a6af` (testes falhando) antes do `463399a` (importador) |
| Conflito de `expected_revision` → 409 sem sobrescrita | pytest (serviço e API) e Vitest |
| Interfaces `import_pilot`, `get_project`, `update_block`, `approve_subject` no OpenAPI | pytest (`operationId` conferidos) |
| Visual desktop/notebook/celular, teclado, estados | 10 capturas reais em `docs/capturas/` (1920×1080, 1366×768, 390×844, foco de teclado, codec); estados carregando/erro/vazio/arquivo ausente/codec/ferramenta indisponível/transcrição pendente/não salvo cobertos por Vitest (não capturados em imagem) |

## O que existe (etapa 1)

- **Backend** (`backend/src/alterlife`): domínio em µs (`domain/`), SQLite com migração `0001` e backup
  antes de migrar (`storage/`), importador do piloto (`imports/pilot.py`), edição/aprovação/histórico
  (`storyboard/`), projetos/workspace (`projects/`), exportações (`exports/storyboard.py`), leitor MP4 e
  cópia de compatibilidade (`media/`), API FastAPI (`api/`), `python -m alterlife`.
- **Interface** (`frontend/src`): páginas Projetos e Workbench; player, linha do tempo, frames, blocos,
  detalhes, transcrição, histórico, decisões, exportações.
- **Scripts**: `scripts/start.ps1`, `scripts/iniciar.cmd`, `scripts/start.sh`. **Config**: `alterlife.example.toml`.
- **Docs**: `README.md`, `docs/OPERACAO.md`, `docs/capturas/`, este arquivo.

## Versões fixadas

Backend (`backend/requirements.lock`, hashes, universal Windows/Linux/macOS, Python ≥ 3.11): FastAPI
0.142.2, Starlette 1.7.0, Uvicorn 0.54.0, Pydantic 2.13.5. Dev: pytest 9.1.1, httpx2 2.13.1, ruff 0.16.9.
Interface (`frontend/package-lock.json`): React 19.3.0, Vite 8.3.2, @vitejs/plugin-react 6.1.1,
TypeScript 6.0.3, Vitest 5.0.3, jsdom 29.1.1, Testing Library 16.3.3, @playwright/test 1.56.1.
O lockfile inclui os binários nativos de Windows (rolldown e lightningcss win32-x64); os hashes dos wheels
Windows do pydantic-core (3.12 e 3.14) foram conferidos no lock. Node ≥ 20.19 para compilar; ≥ 22.13 para os testes.

## Decisões e desvios do plano (com motivo)

1. **Nomes de arquivo adaptados**: além dos previstos, `domain/errors.py`, `domain/timecode.py`,
   `storyboard/queries.py`, `media/mp4.py`, `media/ffmpeg.py`, `media/compat.py`, `exports/storyboard.py`.
   `domain/revisions.py` (previsto para a etapa 2) foi criado já, porque a aprovação por revisão é da etapa 1.
   Componentes extras: `player.tsx`, `RevisionHistory.tsx`, `PackageImport.tsx`.
2. **Cópia VP9/Opus além de H.264/AAC**: o plano pede H.264/AAC; o Chromium da nuvem não toca H.264, então
   o estúdio oferece apenas os formatos que o navegador declara tocar (H.264 primeiro). Sem isso não seria
   possível validar o player na nuvem.
3. **Vínculos bloco→fala derivados por sobreposição** (verificado: no piloto eles são exatamente as
   sobreposições). Assim, mover limites nunca deixa referência inconsistente.
4. **Blocos formam partição contínua**: mover um limite ajusta o vizinho e desatualiza a aprovação dele.
   Pacotes com blocos sobrepostos ou com lacunas são recusados.
5. **Importação por pastas configuradas** (`[importacao] raizes`): o navegador escolhe um ID; nunca envia caminho.
6. **Asset sem `review_state`** nesta etapa (frames são observações, não aprovados); entra com a biblioteca.
7. **Quem fala** é texto livre (`speaker_label`); ligação a personagens (`speaker_id`) fica para a etapa 2.
8. **Sem jobs** (etapa 3): a cópia de compatibilidade roda na requisição, com tempo limite e arquivo
   temporário; se o servidor cair no meio, nada é registrado. O estado “job interrompido” ainda não existe.
9. **Dev**: `httpx2` em vez de `httpx` (o TestClient do Starlette 1.7 marca `httpx` como obsoleto).
10. **Dados de exemplo**: o piloto fica em `pacote/` (somente leitura); testes copiam para pastas temporárias.
    Um gancho do pytest confere os 54 hashes do manifesto ao fim de cada sessão.

## Observações sobre o piloto (para a revisão humana)

- O SHA-256 do vídeo confere; HEVC Main nível 186 + HE-AAC 44,1 kHz; 69,4 s.
- Aos 16,5 s (início do bloco 03) o vídeo ainda mostra o 7 rindo, com “hahaha” na legenda queimada; a loja de
  frascos aparece por volta de 17 s. O limite 02/03 parece cedo — bom candidato a ajuste na revisão.
- As legendas queimadas mostram risos que o Whisper não transcreveu (ex.: “hahaha”); dá para acrescentar
  como fala manual.

## Limitações conhecidas

- Uso pessoal, sem login: o servidor só escuta em 127.0.0.1.
- Sem desfazer/restaurar revisão antiga pela interface (o histórico mostra o conteúdo de cada revisão).
- Excluir projeto não existe na interface (dados ficam em `data/alterlife`).
- Reimportar o pacote exportado (.zip) ainda não é suportado.
- Waveform não implementada (o plano a pede “somente se necessária”).

## Ambiente da nuvem (etapa 0, resumido)

Python 3.11/3.12/3.13 (+3.14.7 instalado via uv para teste), Node 22.22.0, FFmpeg 6.1.1, Chromium 141
headless (Playwright 1.56.1; sem HEVC/H.264/AAC), PowerShell 7.4.6 baixado só para checar o `start.ps1`.
Sem acesso ao Windows do usuário. Pacote: 54/54 hashes conferem.
