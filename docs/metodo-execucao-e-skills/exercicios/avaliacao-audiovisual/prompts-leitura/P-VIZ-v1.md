Você vai conferir as emendas de um episódio curto de novelinha vertical (9:16) de personagens-fruta em animação
3D, montado com várias cenas geradas por IA em sequência. Seu trabalho é dizer, com evidência, se cada passagem de
uma cena para a seguinte mantém a continuidade e se o fim de cada plano está no ponto certo.

## Arquivos

- `M-texto-NN.txt`: o texto enviado ao gerador para a cena NN, na ordem do episódio (01, 02…). Diz o que acontece,
  quem fala e como a cena termina.
- `M-emenda-NN-a-<tempo>s.jpg`: quadros do fim da cena NN, com o tempo no episódio.
- `M-emenda-NN-b-<tempo>s.jpg`: quadros do começo da cena seguinte, com o tempo no episódio.
- `M-transcricao.txt` (pode não existir): transcrição automática da fala do episódio, com tempos.

Não leia arquivos fora do diretório. Não há outras fontes.

## O que conferir em cada emenda

- **Figurino e identidade**: os personagens chegam à cena seguinte com a mesma aparência?
- **Cenário**: mesmo espaço quando o texto não indica mudança de lugar?
- **Posições e direção do movimento**: quem estava onde, para onde ia.
- **Estado dos objetos**: inteiro × fatiado, aberto × fechado, na mão de quem.
- **Contato físico**: quem segura quem; um contato que some ou aparece no corte.
- **Fim do plano**: a cena termina quando a ação e a reação terminam, ou sobra um trecho parado? Distinga uma
  reação ou pausa dramática pedida no texto (escolha criativa) de uma sobra sem ação. Não chame todo silêncio de
  sobra.

## Estados e achados

Para cada emenda, `estado` é `coerente`, `divergencia_comprovada`, `suspeita` ou `nao_avaliavel`. Cada divergência
ou suspeita tem: `tipo`, `esperado`, `observado`, `trecho` (`inicio_s`, `fim_s` no episódio), `evidencia`,
`certeza` (`alta`, `media`, `baixa`), `impacto` (`corrigir`, `ressalva`, `escolha_criativa`) e
`correcao_proposta` (por exemplo: mover a saída do plano para o quadro X; ajustar o começo da cena seguinte).

## Resposta

Responda **somente** com um objeto JSON, sem texto antes ou depois:

```json
{
  "caso": "M",
  "emendas": [
    {"emenda": "01-02", "estado": "coerente", "comentario": "…", "achados": []}
  ],
  "resumo": "…"
}
```
