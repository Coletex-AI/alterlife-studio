# A seleção de vídeos no caminho principal

**Data:** 2026-09-22
**Estado:** aprovado, aguardando plano de implementação

## O problema

A seleção de vídeos está pronta, testada e funcionando — e praticamente ninguém
vai encontrá-la.

Ela mora numa seção de Preferências. O caminho que a pessoa usa de verdade é o
botão "Adicionar curso" da Biblioteca, e esse botão manda o link direto para
`/api/resolve`, catalogando tudo sem perguntar nada. Cole o link de um canal com
194 vídeos e você fica com 194 vídeos na fila.

O segundo problema é a distância entre onde você está e onde o link precisa
chegar. Você está num canal do YouTube, no navegador. Para catalogá-lo, precisa
copiar a URL, trocar de janela, abrir o vTower, achar o botão, colar. A extensão
já resolve exatamente isso para Hotmart e Cademi — só nunca aprendeu YouTube.

## O que vamos construir

Três movimentos, nesta ordem de dependência:

1. `montarSelecao` sai de `ajustes.js` e vira um módulo próprio, sem amarras
   com a tela em que é usada.
2. O modal "Adicionar curso" da Biblioteca ganha a seleção. A seção duplicada
   some de Preferências.
3. A extensão aprende a reconhecer YouTube e entrega o link ao dashboard, que
   abre já na seleção.

## 1. Extrair `selecao.js`

Hoje `montarSelecao` está presa à tela onde nasceu: recebe uma `secao` para
pendurar avisos com `avisar()` e um `aoTerminar` que remonta Preferências. A
Biblioteca não tem como reaproveitá-la desse jeito.

Novo módulo `web/js/selecao.js`:

```js
export async function buscarPrevia(url, modulo)
// POST /api/preview -> { plataforma, projeto_nome, origem_url, itens[] }

export function montarSelecao(destino, previa, opcoes)
// opcoes: {
//   dados:      { url, modulo, categoria, projeto },
//   aoConcluir: (resultado) => void,   // resolve devolveu { nome, criados, ... }
//   aoFalhar:   (mensagem) => void
// }
```

O módulo desenha a lista, os filtros e o rodapé, e chama `/api/resolve` com os
itens marcados. Ele não sabe o que é um toast, um modal ou uma seção — quem
chama decide como reportar sucesso e erro. É o que permite a mesma peça servir
ao modal e a qualquer outro lugar.

`projeto` continua opcional: quando vazio, vale `previa.projeto_nome`.

Efeito colateral bem-vindo: `ajustes.js` sai de 377 linhas para perto de 150,
voltando a ser só a tela de configuração.

## 2. O modal da Biblioteca

**Primeiro estado** — os campos que já existem (link, módulo, categoria) e dois
botões no rodapé:

- `Ver vídeos` (primário) — busca a prévia
- `Catalogar tudo` (secundário) — comportamento de hoje, `/api/resolve` sem
  lista de itens

**Segundo estado** — o corpo do modal dá lugar à seleção: nome do projeto,
contagem, filtro de título, filtro de duração mínima, a lista com tudo marcado,
e o rodapé com `Desmarcar todos` e `Adicionar N`.

Módulo e categoria ficam congelados no valor que tinham quando você clicou em
Ver vídeos. Não há botão de voltar: o X do modal fecha e recomeça. A lista já
rola sozinha em `max-height: 340px`, então 194 itens cabem sem mudança de CSS.

Ao confirmar: toast com o resultado, modal fecha, biblioteca recarrega.

**Erros** não fecham o modal. A prévia que falha mostra a mensagem do backend e
devolve o botão ao estado normal. Link sem vídeos mostra "Este link não tem
vídeos."

Preferências perde a seção "Adicionar curso" inteira — formulário, botões e
caixa de seleção — e fica com Preferências, Token da extensão e Ferramentas.

## 3. A extensão aprende YouTube

### Por que a URL, e não o DOM

A extensão captura Hotmart e Cademi raspando o que a página carregou. Para o
YouTube isso seria a decisão errada: a página só tem uns 30 vídeos no DOM até
alguém rolar até o fim, a marcação é ofuscada e muda sem aviso, e as durações
vivem dentro de `aria-label`. Os 194 vídeos do canal de teste nunca apareceriam
inteiros.

O dashboard já lê canal e playlist pelo yt-dlp: lista completa, com duração, em
2,1 segundos, por código coberto por testes. Então a extensão não raspa nada —
ela reconhece onde você está e passa o link adiante.

### O mecanismo

No popup, antes de tentar coletar DOM, a extensão checa a aba ativa. Sendo
YouTube (`youtube.com`, `m.youtube.com`, `youtu.be`), ela mostra o nome da
página e um botão `Ver vídeos no vTower`, em vez do fluxo de captura de curso.

O clique abre uma aba em:

```
http://127.0.0.1:8765/?adicionar=<url codificada>
```

Sem endpoint novo. O servidor serve o `index.html` normalmente e ignora o
parâmetro; quem o lê é o front.

Em `app.js`, na inicialização: havendo `adicionar` em `location.search`, navega
para a Biblioteca, abre o modal com o link preenchido e dispara a prévia
automaticamente. Depois limpa o parâmetro da URL com `history.replaceState`,
para que um F5 não repita a ação.

O endereço do servidor vem da configuração que a extensão já guarda, não fixo no
código.

### Cookies ficam de fora

Escolha explícita. Canal público não precisa deles, e o desenho de hoje guarda
cookie por projeto — que só existe depois de catalogar. Vídeo de membro de canal
pago é problema separado, para outra conversa.

## Conserto que entra junto

`backend/vtower/extrator.py:31` diz, para quem cola um link da Hotmart:

> "cursos da Hotmart precisam da extensao do navegador, que ainda nao existe."

A extensão existe e é o que está baixando a Hotmart hoje. A frase é da Fase 4,
quando ela ainda era um plano. Os dois botões do modal passam por esse mesmo
caminho, então a mensagem passa a aparecer no fluxo novo. Trocar por algo
verdadeiro: cursos da Hotmart entram pela extensão, abra o curso e capture por
lá.

Só o texto muda. O comportamento continua certo como está.

## Testes

**Reapontar:** os sete testes de seleção em `test_ui.py` entram hoje por
Preferências, via `_pedir_previa`. Passam a entrar pelo modal da Biblioteca.

**Novos:**

- `Catalogar tudo` chama `/api/resolve` sem a chave `itens`
- Preferências não tem mais seção de adicionar curso
- `?adicionar=<url>` abre o modal com o link preenchido e a prévia carregada
- prévia que falha mostra o erro e mantém o modal aberto

**Extensão.** Não há test runner de JavaScript no projeto — `test_extensao.py`
verifica *contrato*: lê o manifesto e procura padrões no fonte. A lógica nova
segue essa mesma filosofia, com duas asserções de contrato: que `popup.js`
reconhece os domínios do YouTube, e que monta o link de adicionar a partir do
servidor configurado, sem endereço fixo no código.

O que realmente prova o comportamento é o lado do dashboard, e esse tem teste
de verdade: `?adicionar=<url>` no Playwright, abrindo o modal com a prévia
carregada. É a metade que pode quebrar em silêncio, e é a que fica coberta.

## Riscos

**Arquivos disputados.** Mexe em `biblioteca.js` e `ajustes.js`. Se outro agente
estiver editando, colide. Verificar `git status` antes de começar.

**Downloads em andamento.** Há downloads da Hotmart rodando. Nada aqui exige
reiniciar o servidor: mudança de front é recarregar a página, e a de
`extrator.py` é texto, que só vale no próximo start. Não reiniciar por causa
dela.

## Estado ao final

```
No navegador, num canal do YouTube → clica na extensão → Ver vídeos no vTower
  → o vTower abre na seleção, 194 vídeos listados
  → filtra, desmarca, Adicionar 12
  → Biblioteca → Baixar

Ou, direto no vTower: Biblioteca → Adicionar curso → cola o link
  → Ver vídeos → escolhe → Adicionar 12
```

`Catalogar tudo` continua existindo para link de vídeo único. Nada que já
funcionava deixa de funcionar.
