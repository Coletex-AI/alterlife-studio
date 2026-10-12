"""Pré-voo (X02 c1): todo prompt que o Estúdio manda para um gerador externo passa por aqui ANTES de virar pedido.

Recusa, com motivo claro, os defeitos que já causaram recusa ou imagem errada em 12/10:
- anotação interna vazando ("(elenco 02/10)", siglas de tarefa, caminhos e nomes de arquivo);
- contradição entre a referência anexada e o texto (referência = mesmo personagem + "personagem original, sem copiar");
- ordem de cópia ("mantenha exatamente…") junto com a imagem anexada nas vistas, que faz o gerador repetir a pose;
- campos vazios ou marcadores de modelo ("{nome}", "<descrição>", "TODO");
- proporção escrita no texto diferente da escolhida no botão.
"""

from __future__ import annotations

import re
from typing import Literal

from ..domain.errors import InvalidOperation

Referencia = Literal["nenhuma", "estilo", "mesmo-personagem"]

_INTERNAS = (
    (
        re.compile(r"\b(?:elenco|lote|ficha)\s+\d{1,2}/\d{1,2}\b", re.IGNORECASE),
        "anotação interna de elenco/lote",
    ),
    # dd/mm com dois dígitos: "3/4" (a vista) passa; "02/10" (data de elenco) não.
    (re.compile(r"(?<![\d/:])\d{2}/\d{2}(?:/\d{2,4})?(?![\d/:])"), "data solta (anotação interna)"),
    (re.compile(r"\b(?:INT|T|E|C|F2-|X|R|U|P)\d{2,3}\b"), "sigla de tarefa interna"),
    (re.compile(r"[A-Za-z]:\\|(?:^|\s)/(?:[\w.-]+/)+[\w.-]+"), "caminho de arquivo"),
    (re.compile(r"\b[\w-]+\.(?:png|jpe?g|webp|json|md|mp4|py|ts)\b", re.IGNORECASE), "nome de arquivo"),
)
_MARCADORES = re.compile(r"\{[a-z_]+\}|<[a-zçãéíóú _-]+>|\bTODO\b|\bXXX\b|\bnull\b|\bNone\b|\bundefined\b")
_ORIGINAL = re.compile(r"personagem original|crie um personagem original|sem copiar|não copie", re.IGNORECASE)
_EXATAMENTE = re.compile(r"\bexatamente\b", re.IGNORECASE)
_PROPORCAO = re.compile(r"\b(9:16|16:9|1:1)\b")


_NOTA_ENTRE_PARENTESES = re.compile(
    r"[\(\[]\s*(?:elenco|ficha|lote|interno|nota interna|produção|producao)\b[^\)\]]*[\)\]]", re.IGNORECASE
)


def limpar_estilo(estilo: str) -> str:
    """Estilo = só descrição visual. Usado ao GRAVAR (candidatos, receitas, fichas), não só ao enviar.
    Retira notas de produção entre parênteses e preserva qualificadores visuais como '(vinil fosco)'."""
    return " ".join(_NOTA_ENTRE_PARENTESES.sub("", estilo or "").split()).strip(" .;,")


def problemas(
    prompt: str, *, referencia: Referencia = "nenhuma", proporcao: str | None = None, vista: str | None = None
) -> list[str]:
    texto = " ".join((prompt or "").split())
    saida: list[str] = []
    if len(texto) < 20:
        saida.append("prompt vazio ou curto demais")
    for padrao, motivo in _INTERNAS:
        achado = padrao.search(texto)
        if achado:
            saida.append(f"{motivo}: “{achado.group(0).strip()}”")
    marcador = _MARCADORES.search(texto)
    if marcador:
        saida.append(f"campo não preenchido: “{marcador.group(0)}”")
    if referencia == "mesmo-personagem" and _ORIGINAL.search(texto):
        saida.append(
            "a imagem anexada é o MESMO personagem, mas o texto pede um personagem original/sem copiar"
        )
    if referencia == "mesmo-personagem" and vista not in (None, "frente") and _EXATAMENTE.search(texto):
        saida.append(
            "“exatamente” com a frente anexada faz o gerador repetir a mesma pose; peça o ângulo novo"
        )
    if proporcao:
        escritas = set(_PROPORCAO.findall(texto))
        if escritas - {proporcao}:
            saida.append(
                f"o texto fala em {', '.join(sorted(escritas))}, mas o botão Proporção vai em {proporcao}; "
                "quem manda é o botão"
            )
    return saida


def validar(
    prompt: str, *, referencia: Referencia = "nenhuma", proporcao: str | None = None, vista: str | None = None
) -> str:
    """Devolve o prompt se estiver limpo; senão ``InvalidOperation`` com todos os motivos (nada é enviado)."""
    erros = problemas(prompt, referencia=referencia, proporcao=proporcao, vista=vista)
    if erros:
        raise InvalidOperation(
            "Prompt recusado antes do envio (pré-voo): " + "; ".join(erros) + ".", code="prompt_prevoo"
        )
    return prompt
