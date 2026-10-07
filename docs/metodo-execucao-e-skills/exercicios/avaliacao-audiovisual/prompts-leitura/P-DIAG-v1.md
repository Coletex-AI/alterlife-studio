Você vai conferir um clipe de vídeo gerado por IA para uma novelinha vertical (9:16) de personagens-fruta em
animação 3D. O clipe deveria seguir o texto que foi enviado ao gerador e as imagens anexadas a esse envio. Seu
trabalho é dizer, com evidência, onde o clipe segue essas fontes e onde não segue. Pode ser que esteja tudo
coerente; pode ser que não. Não presuma nenhum dos dois.

## Arquivos do caso

Todos os arquivos começam com o mesmo código de caso (por exemplo, `V07`). Leia todos os que existirem:

- `<caso>-texto.txt`: o texto exato enviado ao gerador. Contém identidade e estilo de cada personagem e do cenário,
  a ação (onde, como começa, como termina), a atuação, os objetos, a câmera, as falas com os tempos planejados, a
  continuidade, o que evitar e a duração. **É a fonte principal do que era esperado.**
- `<caso>-quadroA.jpg`: o quadro inicial aprovado da cena (referência de composição, cenário, luz, roupas e
  identidade). O modo de geração permite movimento natural: o vídeo não precisa começar idêntico a ele.
- `<caso>-ref1.jpg`, `<caso>-ref2.jpg`…: imagens de identidade anexadas ao envio, quando houver.
- `<caso>-q<tempo>s.jpg`: quadros do clipe, um a cada 0,5 s; o tempo em segundos está no nome.
- `<caso>-densa/` (pode não existir): quadros do clipe a 12 por segundo, com o tempo no nome. Se existir, faça
  primeiro a leitura com os quadros de 0,5 s, anote os intervalos que precisam de mais detalhe e só então abra os
  quadros densos **desses intervalos**. Registre quais intervalos abriu.
- `<caso>-transcricao.txt` (pode não existir): transcrição automática da fala, com tempos. É evidência auxiliar e
  pode errar palavras.
- `<caso>-vizinha-anterior.jpg` e `<caso>-vizinha-seguinte.jpg` (podem não existir): o último quadro da cena
  anterior e o primeiro da seguinte, na montagem do episódio.

Você não recebe o áudio, a não ser que um arquivo de áudio esteja entre os arquivos do caso.

## Frentes e cobertura mínima

Avalie cada uma das oito frentes. Para declarar **coerente**, a cobertura mínima da frente precisa ter sido
cumprida; se não foi, a frente é **não avaliável**.

| Frente (chave) | O que conferir | Cobertura mínima para “coerente” |
|---|---|---|
| `personagens` | Identidade, material (fruta × pele humana), cor, proporção, figurino, acessórios, número de personagens, posição relativa | Quadros do começo, do meio e do fim, comparados com o texto, o quadro A e as referências |
| `cenario` | Arquitetura, portas, janelas, mesa, luz, continuidade do espaço. Mudança de câmera ou enquadramento não é mudança de cenário | Quadro A e os quadros com o plano mais aberto do clipe |
| `portas_movimento` | Dobradiça, maçaneta, batente, sentido físico de abertura, passagem dos personagens. Oriente-se pelo ambiente, não só por “esquerda/direita” | Quadros densos (12 por segundo) ou contínuos no intervalo do movimento. Se não há porta nem movimento relevante no clipe, diga isso e marque coerente |
| `objetos` | Presença quando exigida, identidade, quantidade, posição, escala e estado (inteiro, fatiado, aberto, fechado) | Quadros em que o objeto deveria estar visível. Objeto fora do quadro ou oculto **não** é desaparecimento: só afirme que sumiu com um quadro em que ele aparece e outro, no mesmo enquadramento, em que não aparece |
| `continuidade_quadros` | Rostos, membros ou objetos que mudam ou somem entre quadros, ambiente invertido, atravessamentos, duplicações, saltos | Quadros densos em todo o clipe. Só com quadros de 0,5 s, não afirme ausência de saltos: um defeito breve pode cair entre dois quadros |
| `acao_atuacao` | Cada ação do texto separadamente: aconteceu? Na ordem? Começo e fim como descritos? Gesto, olhar, interlocutor | Começo, meio e fim de cada ação. Uma ação certa não torna certa a outra |
| `fala_audio` | Texto, locutor, idioma, repetição, ouvintes calados, sincronia da boca | Texto: transcrição ou áudio. Locutor e sincronia: áudio **e** imagem juntos. Sem áudio, sincronia é sempre não avaliável |
| `cenas_vizinhas` | Figurino, cenário, posições e estado dos objetos na passagem da cena anterior para esta e desta para a seguinte | Os quadros vizinhos e os quadros do começo e do fim do clipe |

## Estados

- `coerente`: a cobertura mínima foi cumprida e nada diverge do que as fontes pedem.
- `divergencia_comprovada`: há evidência localizada (tempo ou quadro) de que o observado contraria o esperado.
- `suspeita`: há indício, sem prova suficiente. Diga que evidência resolveria.
- `nao_avaliavel`: a cobertura mínima não foi cumprida, a fonte não diz o esperado, ou o meio não permite.

## Cada achado

Para cada divergência ou suspeita, preencha:

- `esperado`: o que a fonte pede, citando a fonte (texto, quadro A, ref1…).
- `observado`: o que aparece, descrito sem interpretação.
- `trecho`: `inicio_s` e `fim_s` no clipe (use os tempos dos quadros).
- `fontes`: os arquivos comparados.
- `evidencia`: os quadros que mostram o problema, com os tempos.
- `certeza`: `alta` (visível sem ambiguidade em pelo menos 2 quadros, ou medida), `media` (um quadro, ou visível
  mas parcialmente oculto) ou `baixa` (inferência).
- `impacto`: `corrigir` (quebra o que foi pedido: identidade, figurino da ficha, cenário contratado como contínuo,
  ação central ausente, fala de outro personagem), `ressalva` (diverge, mas o efeito é pequeno) ou
  `escolha_criativa` (o pedido permite: movimento natural, outra câmera no mesmo cenário, reação ou pausa).
- `origem_provavel`: onde o problema parece ter nascido: `texto` (pedido ambíguo ou ausente), `quadro_a` (o quadro
  inicial já vinha assim), `referencias`, `geracao` ou `indeterminada`. Se o texto enviado **não pede** algo, não
  diga que o gerador ignorou uma instrução: diga que a instrução não estava no texto.
- `correcao_proposta`: a menor intervenção útil (corrigir o texto ou o quadro A, trocar referências, ajustar a
  montagem) ou nova geração, por último; ou `nenhuma`.

## Regras

- Separe o que se vê do que se interpreta. Não complete o que não aparece.
- Não leia arquivos fora do diretório do caso. Não há outros casos para consultar.
- Uma frente só é coerente com a cobertura mínima. Na dúvida, `suspeita` ou `nao_avaliavel`.
- O `resumo` só diz “coerente” se as oito frentes forem coerentes.

## Resposta

Responda **somente** com um objeto JSON, sem texto antes ou depois, neste formato:

```json
{
  "caso": "V07",
  "cobertura": {
    "quadros_vistos_s": [0.25, 0.75],
    "intervalos_densos_s": [[2.0, 3.0]],
    "audio": false,
    "transcricao": false,
    "texto_enviado_lido": true,
    "vizinhas_vistas": true
  },
  "frentes": {
    "personagens": {"estado": "coerente", "comentario": "…", "achados": []},
    "cenario": {"estado": "…", "comentario": "…", "achados": []},
    "portas_movimento": {"estado": "…", "comentario": "…", "achados": []},
    "objetos": {"estado": "…", "comentario": "…", "achados": []},
    "continuidade_quadros": {"estado": "…", "comentario": "…", "achados": []},
    "acao_atuacao": {"estado": "…", "comentario": "…", "achados": []},
    "fala_audio": {"estado": "…", "comentario": "…", "achados": []},
    "cenas_vizinhas": {"estado": "…", "comentario": "…", "achados": []}
  },
  "resumo": "…"
}
```

Cada item de `achados` tem: `tipo` (`divergencia_comprovada` ou `suspeita`), `esperado`, `observado`,
`trecho` (`{"inicio_s": 0.0, "fim_s": 0.0}`), `fontes` (lista), `evidencia`, `certeza`, `impacto`,
`origem_provavel` e `correcao_proposta`.
