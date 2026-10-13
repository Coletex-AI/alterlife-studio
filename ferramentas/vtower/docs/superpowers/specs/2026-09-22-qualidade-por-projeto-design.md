# Qualidade de vídeo por projeto

**Data:** 2026-09-22
**Estado:** aprovado, aguardando plano de implementação

## O problema

A qualidade do download é uma configuração global só. Ela vive em Preferências,
no campo "Formato do yt-dlp", como uma string crua:

```
bestvideo[height<=1080]+bestaudio/best[height<=1080]
```

Esse valor sai de `config.py`, passa por `pipeline.py:74` e chega ao
`downloader.py` como o `format` do yt-dlp. Vale para tudo: todo vídeo, de todo
projeto, de toda plataforma. Um curso de culinária que só interessa pelo áudio e
um curso de design onde o detalhe da tela importa baixam exatamente igual.

Mudar a escolha exige editar uma string de sintaxe própria, num campo que não
valida nada — erro de digitação só aparece quando o download falha.

## O que vamos construir

A qualidade passa a ser do projeto, escolhida num menu curto, com "Padrão"
herdando o global que já existe.

## O dado

Uma coluna `qualidade` em `Project`, guardando um rótulo curto:

| Valor     | Significado                          |
|-----------|--------------------------------------|
| `""`      | Padrão — herda o global              |
| `"1080p"` | Até 1080p                            |
| `"720p"`  | Até 720p                             |
| `"480p"`  | Até 480p                             |
| `"audio"` | Só o áudio                           |

A coluna guarda a **intenção**, não a string do yt-dlp. Se um dia o formato
ideal para 1080p mudar — e muda, o yt-dlp evolui — a correção acontece num lugar
só e vale para todos os projetos que já existem. Guardar a string cozinharia a
decisão de hoje dentro de cada linha do banco.

`Item` não ganha coluna. A qualidade é do projeto, e o item pergunta ao projeto
na hora de baixar. Consequência assumida: mudar a qualidade de um projeto muda o
que os vídeos ainda pendentes dele vão baixar.

## A tradução

Função pura, sem dependência de banco ou de rede, em `backend/vtower/config.py`:

```python
QUALIDADES = {
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "audio": "bestaudio[ext=m4a]/bestaudio",
}


def formato_de_qualidade(qualidade: str, padrao: str) -> str:
    """Rotulo curto -> formato do yt-dlp. Desconhecido cai no padrao."""
```

Rótulo vazio, ausente ou desconhecido devolve `padrao`. Nunca levanta exceção:
um valor estranho no banco degrada para o comportamento de hoje, em vez de
derrubar o download.

## A migração

O projeto não tem Alembic. `db.py:41` roda `Base.metadata.create_all`, que cria
tabelas faltantes mas **não** adiciona colunas a tabelas que já existem. O banco
em uso tem quatro projetos e 45 GB de downloads atrás deles: declarar a coluna
no modelo sem mais nada quebraria toda consulta a `Project` com "no such
column".

Então `db.py` ganha um passo depois do `create_all`:

```python
def garantir_colunas(engine: Engine) -> None:
    """Colunas novas em tabelas que ja existem. O create_all nao faz isso."""
```

Consulta `PRAGMA table_info(project)` e, faltando `qualidade`, roda
`ALTER TABLE project ADD COLUMN qualidade TEXT NOT NULL DEFAULT ''`. Idempotente:
roda em toda inicialização e não faz nada quando a coluna já está lá.

É pequeno, e abre precedente — daqui em diante, coluna nova em tabela viva passa
por essa função. É deliberado: um projeto de uso pessoal não precisa do peso do
Alembic, mas precisa que atualizar o programa não perca o acervo.

**Sobre o servidor em execução:** nada disso exige reiniciar no meio dos
downloads. O processo atual carrega o modelo antigo, e SQLAlchemy seleciona
colunas nomeadas — uma coluna a mais é inofensiva para ele. A coluna nasce e o
recurso passa a valer no próximo start.

## A API

**`POST /api/resolve`** aceita `qualidade` no corpo. Quando o projeto é criado,
nasce com ela; quando já existe, atualiza.

**`GET /api/projects` e `GET /api/projects/{id}`** passam a devolver `qualidade`,
para a interface saber o que mostrar selecionado.

**`PATCH /api/projects/{id}`** aceita `qualidade`, e aqui há um detalhe que não
pode passar batido. O handler hoje se chama `renomear` e começa recusando com
409 se houver job ativo no projeto:

> "Mover arquivo debaixo de um worker que esta escrevendo nele corrompe o
> download."

Essa guarda existe por causa do **arquivo**: renomear projeto move pastas.
Trocar qualidade não move nada. Herdar o bloqueio significaria não poder ajustar
a qualidade justamente quando o projeto está baixando — que é quando você mais
percebe que escolheu errado.

A guarda passa a valer só quando `nome` ou `categoria` vierem no corpo. Pedido
que só muda `qualidade` passa com a fila rodando.

## A interface

**Na tela de seleção**, ao lado dos filtros de título e duração, um `<select>`
com os cinco rótulos. Vale para o projeto que está nascendo.

O controle pertence ao `selecao.js`, não a quem o chama: é ele que desenha a
linha de filtros e é ele que monta o corpo do `POST /api/resolve`. O modal da
Biblioteca continua passando só `url`, `modulo` e `categoria` em `dados`; a
qualidade sai do próprio componente no momento de confirmar. Assim a escolha
nunca fica dessincronizada do que o usuário está vendo.

**No diálogo de detalhe do curso**, o mesmo `<select>`, mostrando a qualidade
atual e salvando por `PATCH` ao mudar. É o caminho para os cursos de Hotmart e
Cademi, que nascem pela extensão com "Padrão" e nunca passam pela tela de
seleção.

Sem botão de salvar no diálogo: mudou, salvou, confirmação por toast. É um campo
só, e um botão para um campo só é cerimônia.

## No download

`baixar_item`, em `pipeline.py`, passa a resolver o formato pelo projeto do item:

```python
formato = formato_de_qualidade(item.module.project.qualidade, settings.formato_preferido)
```

E quando a qualidade for `"audio"`, o caminho nasce com `.m4a` em vez de `.mp4` —
`caminho_do_item` já aceita `ext` como parâmetro.

Verificado que isso não quebra o resto: `_achar_produzido` localiza o arquivo
"qualquer que tenha sido a extensão", e `merge_output_format` só entra em ação
quando há vídeo e áudio para juntar.

## O que fica de fora

**Rebaixar o que já está no disco.** Trocar a qualidade de um projeto não mexe no
que já foi baixado; vale para os próximos. Baixar de novo em outra qualidade é
outro recurso, com decisões próprias — apagar o antigo? manter os dois? — e não
entra aqui.

**Qualidade por vídeo.** A escolha é do projeto. Se um dia fizer falta, a coluna
em `Item` se acrescenta sem desfazer nada disto.

## Testes

**A tradução** é função pura, então tem teste de mesa: cada rótulo conhecido, o
vazio, e um valor inventado caindo no padrão.

**A migração** ganha o teste que importa: criar um banco com o esquema *antigo*
(sem a coluna), rodar `garantir_colunas`, e verificar que a coluna apareceu e que
os dados continuam lá. Mais um segundo passo provando a idempotência — rodar
duas vezes não explode.

**A API**: `resolve` gravando a qualidade; `PATCH` mudando só a qualidade com job
ativo na fila e passando; `PATCH` mudando o nome com job ativo e ainda sendo
recusado com 409.

**O download**: `baixar_item` com um projeto em `"720p"` chama o downloader com o
formato de 720p, e com `""` chama com o global. Com dublê de downloader, sem
rede.

**A interface**, no Playwright: o `select` aparece na seleção e o valor escolhido
viaja no corpo do `/api/resolve`; e mudar no diálogo do curso dispara o `PATCH`.

## Riscos

**Precedente de migração.** `garantir_colunas` é simples e pode virar muleta.
Vale o comentário no código dizendo o que ela é e quando parar de usá-la.

**Downloads em andamento.** Nenhuma etapa exige reiniciar o servidor. A coluna
pode nascer com o programa rodando.

## Estado ao final

```
Biblioteca → Adicionar curso → Ver vídeos
  → filtra, escolhe Qualidade: 720p → Adicionar 12

Biblioteca → clica no curso → Qualidade: Só áudio
  → vale dali em diante, o que já está no disco não se mexe
```
