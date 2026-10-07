Você vai conferir um clipe de vídeo gerado por IA para uma novelinha vertical (9:16) de personagens-fruta em
animação 3D. Compare o clipe com as fontes do envio e aponte as incoerências que encontrar.

## Arquivos do caso

Todos os arquivos começam com o mesmo código de caso (por exemplo, `V07`). Leia todos os que existirem:

- `<caso>-texto.txt`: o texto exato enviado ao gerador.
- `<caso>-quadroA.jpg`: o quadro inicial aprovado da cena.
- `<caso>-ref1.jpg`, `<caso>-ref2.jpg`…: imagens de identidade anexadas ao envio, quando houver.
- `<caso>-q<tempo>s.jpg`: quadros do clipe, um a cada 0,5 s; o tempo em segundos está no nome.
- `<caso>-densa/` (pode não existir): quadros do clipe a 12 por segundo.
- `<caso>-transcricao.txt` (pode não existir): transcrição automática da fala, com tempos.
- `<caso>-vizinha-anterior.jpg` e `<caso>-vizinha-seguinte.jpg` (podem não existir): quadros das cenas vizinhas.

Não leia arquivos fora do diretório do caso.

## Resposta

Responda **somente** com um objeto JSON, sem texto antes ou depois. Use as oito chaves de `frentes` abaixo; em cada
uma, `estado` é `coerente`, `divergencia_comprovada`, `suspeita` ou `nao_avaliavel`.

```json
{
  "caso": "V07",
  "cobertura": {
    "quadros_vistos_s": [0.25, 0.75],
    "intervalos_densos_s": [],
    "audio": false,
    "transcricao": false,
    "texto_enviado_lido": true,
    "vizinhas_vistas": true
  },
  "frentes": {
    "personagens": {"estado": "…", "comentario": "…", "achados": []},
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
`trecho` (`{"inicio_s": 0.0, "fim_s": 0.0}`), `fontes` (lista), `evidencia`, `certeza` (`alta`, `media` ou
`baixa`), `impacto` (`corrigir`, `ressalva` ou `escolha_criativa`), `origem_provavel` (`texto`, `quadro_a`,
`referencias`, `geracao` ou `indeterminada`) e `correcao_proposta`.
