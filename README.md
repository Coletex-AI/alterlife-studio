<p align="center">
  <img src="frontend/public/dramatika-marca-480.png" alt="Dramatika Studio" width="220">
</p>

<h1 align="center">Dramatika Studio</h1>

<p align="center">
  <strong>Crie a história. Dirija cada detalhe.</strong><br>
  Estúdio pessoal para criar séries curtas e vídeos de influencer com IA — do roteiro ao post — com você no controle
  de cada aprovação.
</p>

<p align="center">
  Windows 10/11 · roda no seu computador (127.0.0.1) · dados locais · repositório privado
</p>

---

## O que é

O Dramatika Studio organiza todo o trabalho de um vídeo feito com IA num lugar só: a história, os personagens, as
cenas, os prompts, as imagens e vídeos gerados no Google Flow, a revisão, a montagem e a publicação. Agentes de IA
ajudam a preparar e a conferir; **quem aprova, gasta créditos e arquiva é sempre a pessoa**. Tudo tem histórico, e
nada é apagado sem volta.

## O que dá para fazer

| Área | Para quê |
|---|---|
| **Séries** | Episódios agrupados por série, com capa, o estado de cada um (roteiro · cenas · pronto · postado) e o próximo passo. Projeto novo a partir de um roteiro próprio, de um vídeo do computador ou de um link público. |
| **Roteiro e Cena** | Roteiro por cena, elenco, falas e direção; cada cena com o que falta para seguir. Análise de vídeo de referência com transcrição, cortes e frames. |
| **Biblioteca** | Personagens, cenários e objetos com aparências e imagens de referência aprovadas — a base que o Flow usa para manter a identidade. |
| **Personagens novos** | Candidatos criados pelo Gemini (folha de 8–9 vistas) ou pelo Colab, para conferir e aprovar direto num projeto. |
| **Influencers** | Fichas de influencer, banco de vídeos de movimento (Fenaky, Pexels, link ou arquivo) e "trocar a pessoa" pelo Flow Omni, com conferência do resultado. |
| **Para aprovar** | A caixa única de decisões: fichas, imagens, envios que gastam crédito, resultados para conferir, publicação. Aprovação individual ou em lote conferido. |
| **Publicação** | Ficha de cada post (gancho, legenda, tags, capa e MP4), agenda da semana e leituras de números. |
| **Laboratório** | Estudo de vídeos de referência: transcrição, mecanismos narrativos e ideias para novos roteiros. |
| **Vozes** | Biblioteca de vozes (Edge, Chatterbox local, ElevenLabs opcional), voz por personagem e testes de fala. |
| **Conversar com o agente** | Janela flutuante em qualquer página: pedir por voz ou texto, com avisos quando algo fica pronto ou para. |
| **Arquivados** | Tudo o que você tirou das listas, de qualquer tipo, com **Restaurar**. |

## Como o trabalho anda

```mermaid
flowchart LR
    A[Ideia, roteiro<br>ou vídeo de referência] --> B[Roteiro e cenas]
    B --> C[Biblioteca<br>personagens e cenários]
    C --> D[Prompts por cena]
    D --> E[Google Flow<br>pela extensão]
    E --> F[Conferir resultados<br>em Para aprovar]
    F --> G[Montagem<br>prévia MP4 / CapCut]
    G --> H[Publicação<br>TikTok]
```

A extensão **AlterLife Flow** (Edge ou Chrome) leva os pedidos aprovados ao Google Flow e traz os resultados de
volta. Cada envio usa a **sua** conta e os **seus** créditos, e só sai com a sua confirmação.

## Instalar num computador novo

O clone traz tudo o que o estúdio precisa, inclusive as ferramentas **TVideo** (transcrição) e **vTower** (download
de links públicos) em [`ferramentas/`](ferramentas/).

1. **Baixar.** Entre no GitHub com a conta que tem acesso, abra
   [`baixar-ou-atualizar.bat`](https://github.com/Coletex-AI/alterlife-studio/blob/main/baixar-ou-atualizar.bat),
   clique em **Download raw file**, salve na pasta onde o projeto deve ficar e dê dois cliques. (Ou:
   `git clone https://github.com/Coletex-AI/alterlife-studio.git`.)
2. **Instalar tudo.** Dentro da pasta baixada, dê dois cliques em **`instalar-tudo.bat`**. Ele instala só o que
   faltar e pode ser rodado de novo sem estragar nada:
   - pelo `winget`: Git, Python 3.13 e 3.11, Node.js LTS e FFmpeg;
   - os ambientes do TVideo e do vTower, nas versões travadas e testadas;
   - o modelo de transcrição Whisper `base`;
   - a **galeria de referência** do banco de movimentos (126 vídeos-base do Fenaky, ~1,1 GB; veja
     [Vídeos de referência e os 100 influencers](#vídeos-de-referência-e-os-100-influencers-do-fenaky));
   - o motor de voz local (com placa NVIDIA, usa a GPU);
   - o próprio estúdio (backend e interface).
3. **Abrir.** Dois cliques em **`scripts\iniciar.cmd`**. O navegador abre em <http://127.0.0.1:8742>.
4. **Extensão.** Em `edge://extensions`, ligue o *Modo de desenvolvedor*, clique em *Carregar descompactada* e escolha
   `extensao\alterlife-flow`; depois vincule pelo código de 4 letras ([`extensao/LEIA-ME.md`](extensao/LEIA-ME.md)).

Precisa de internet na instalação e de uns **8 GB livres**. Detalhes, instalação à mão e solução de problemas:
[`docs/INSTALACAO.md`](docs/INSTALACAO.md).

**Atualizar:** feche o estúdio e dê dois cliques no `baixar-ou-atualizar.bat` de dentro da pasta. Ele só avança
(fast-forward), preserva os seus dados e o `alterlife.toml`, e depois o `scripts\iniciar.cmd` recompila o que mudou.

## Vídeos de referência e os 100 influencers do Fenaky

Os vídeos são grandes demais para o Git, então ficam no
[**Release `galeria-fenaky`**](https://github.com/Coletex-AI/alterlife-studio/releases/tag/galeria-fenaky) deste
repositório:

| Pacote | O que tem | Vai para |
|---|---|---|
| `galeria-fenaky.zip` (1,05 GB) | **Galeria de referência**: 126 vídeos-base com as receitas (originais em alta, cópias leves, capas) | `referencias\fenaky` |
| `influencers-fenaky.zip` (243 MB) | **Os 100 influencers do Fenaky**: retrato, folha e metadados de cada um | `referencias\influencers-fenaky` |

**Para baixar os dois (dois cliques):**

1. Na pasta do projeto, dê dois cliques em **`baixar-galeria-e-influencers.bat`**.
2. Ele usa o mesmo login do GitHub com que você baixou o projeto, confere cada arquivo e extrai nas pastas acima.
   O que já estiver baixado não baixa de novo.
3. No estúdio, abra **Influencers → Galeria de vídeos de movimento → Importar conjunto Fenaky**. Os 126 vídeos
   entram no banco de movimentos, prontos para "Usar no Novo vídeo".
4. Os 100 influencers ficam em `referencias\influencers-fenaky\influencers` (uma pasta por influencer), para
   consultar e usar como referência ao criar os seus.

O `instalar-tudo.bat` já baixa a galeria sozinho; os influencers vêm pelo `baixar-galeria-e-influencers.bat`.
**À mão:** abra o [Release](https://github.com/Coletex-AI/alterlife-studio/releases/tag/galeria-fenaky), baixe os
dois `.zip` e extraia cada um na pasta indicada na tabela.

## O que vem junto e o que fica com você

| Vem no repositório | Fica só no seu computador |
|---|---|
| Código do estúdio, extensões, scripts e documentação | Banco, projetos, mídias e backups (`data\alterlife\`) |
| TVideo e vTower (só o código) com as versões travadas | Ambientes Python (`.venv`), modelos e caches, gerados na instalação |
| Exemplo de configuração (`alterlife.example.toml`) | A sua configuração (`alterlife.toml`), chaves e segredos |
| Piloto de exemplo (`pacote/piloto`) | Contas e sessões (Google Flow, Gemini, TikTok, agentes) |
| No [Release `galeria-fenaky`](https://github.com/Coletex-AI/alterlife-studio/releases/tag/galeria-fenaky): a galeria de referência e os 100 influencers do Fenaky | Os seus vídeos gerados, personagens, influencers e projetos |

Nada pessoal é versionado: o `.gitignore` deixa de fora dados, bancos, segredos e ambientes, e a entrega foi
conferida contra chaves, tokens e senhas no histórico.

## Princípios

- **Você decide.** Agentes propõem e preparam; aprovar, confirmar gasto, arquivar e publicar são decisões humanas.
- **Revisão exata.** Toda alteração vira uma revisão; aprovar vale para aquela revisão, e mudar depois deixa a
  aprovação desatualizada, com o que mudou.
- **Nada some.** Arquivar só tira das listas; Restaurar devolve. Remover da biblioteca guarda o histórico.
- **Local e privado.** O servidor escuta só em `127.0.0.1`; nenhuma API paga é configurada sem você.

## Documentação

| Documento | Conteúdo |
|---|---|
| [`docs/INSTALACAO.md`](docs/INSTALACAO.md) | Instalação completa e à mão, requisitos, o que não vem incluído |
| [`docs/OPERACAO.md`](docs/OPERACAO.md) | Uso do dia a dia, configuração e solução de problemas |
| [`docs/MCP.md`](docs/MCP.md) | Conectar agentes (Claude Code e outros) pelo MCP |
| [`extensao/LEIA-ME.md`](extensao/LEIA-ME.md) | Extensão AlterLife Flow: instalar, vincular e usar |
| [`docs/STATUS.md`](docs/STATUS.md) | Estado detalhado, testes executados e próximas ações |
| [`docs/HISTORICO-DAS-ETAPAS.md`](docs/HISTORICO-DAS-ETAPAS.md) | O que cada etapa do projeto trouxe |

## Estrutura

```text
instalar-tudo.bat        instala tudo num Windows novo (dois cliques)
baixar-galeria-e-influencers.bat  baixa os vídeos de referência e os 100 influencers do Fenaky (dois cliques)
baixar-ou-atualizar.bat  baixa (primeira vez) ou atualiza a cópia (dois cliques)
backend/                 API FastAPI, domínio, SQLite, mídia, agentes e MCP (Python)
frontend/                interface React + TypeScript + Vite; tests/ (Vitest), e2e/ (Playwright)
extensao/                extensão AlterLife Flow (Google Flow) e extensão do TikTok
ferramentas/             TVideo (transcrição) e vTower (download de links públicos)
scripts/                 iniciar.cmd, start.ps1, instalar-tudo.ps1, ligar-tudo.ps1, motor de voz, MCP
docs/                    instalação, operação, MCP, status, planejamento e design
pacote/                  briefing, especificação e piloto originais (somente leitura)
data/alterlife/          seus dados locais (criado na primeira execução, fora do Git)
referencias/             galeria e influencers do Fenaky baixados do Release (fora do Git)
```

Os nomes internos continuam `alterlife` (pasta `alterlife-studio`, pacote `alterlife`, `alterlife.toml`, extensão
"AlterLife Flow"); o produto é o **Dramatika Studio**.

## Testes

```bash
# backend (pytest): vTower e TVideo SIMULADOS nos testes (nunca os seus); com FFmpeg, análises reais de vídeo
cd backend
python -m venv .venv && .venv/Scripts/python -m pip install --require-hashes -r requirements-dev.lock
.venv/Scripts/python -m pytest
.venv/Scripts/ruff check src tests

# interface (Vitest + typecheck + build)
cd frontend
npm ci
npm run check

# ponta a ponta (Playwright, servidor real e piloto real)
npm run build
npx playwright install chromium
npx playwright test
```

No Linux ou macOS, troque `.venv/Scripts` por `.venv/bin`; o estúdio também abre com `scripts/start.sh`.

## Créditos

A extensão AlterLife Flow é derivada da ELTON FLOW 1.5.3; o crédito ao original está em
[`extensao/LEIA-ME.md`](extensao/LEIA-ME.md). TVideo e vTower são ferramentas próprias, incluídas aqui para a
instalação completa.
