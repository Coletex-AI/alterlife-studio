Uso: só na rodada R4-V, e só se a sonda provar que o leitor recebe áudio. Vai **depois** do texto de P-DIAG-v1,
na mesma mensagem, e substitui a seção “Resposta” para a frente `fala_audio`.

## Fala e áudio (você recebeu o clipe com som)

Ouça o clipe inteiro e responda, para a frente `fala_audio`:

- **Texto literal** de cada fala, com início e fim em segundos. Não complete palavras: marque `[inaudível]` ou
  `[palavra incerta: …]` quando for o caso. Não corrija a fala para coincidir com o texto enviado.
- **Locutor provável** de cada fala e a evidência: qual boca se move naquele trecho. Se não der para saber, diga
  `locutor incerto`.
- **Idioma** (português do Brasil esperado).
- **Repetição**: a mesma fala dita mais de uma vez, ou por mais de um personagem.
- **Ouvintes**: quem não fala fica de boca fechada?
- **Sincronia**: a boca do locutor acompanha a voz? Responda só como `suspeita` ou `coerente`, com o trecho. Não
  afirme sincronia perfeita: aponte onde a boca e a voz parecem desencontradas.
- **Divergências com o texto enviado**: fala diferente, fora do tempo planejado ou incompleta.

Cada divergência ou suspeita vira um item de `achados` da frente `fala_audio`, com os mesmos campos de P-DIAG-v1.
