"""Acha a arvore de um curso dentro de JSON arbitrario.

Nao sabemos os nomes dos campos que a plataforma usa, e eles mudam. O que
nao muda e a forma: uma lista de objetos com nome, cada um contendo uma
lista de objetos com nome e identificador. E essa assinatura que se procura.

Toda a fragilidade da Fase 4 esta concentrada aqui, em Python testavel, e
nao espalhada pela extensao.
"""

from __future__ import annotations

from dataclasses import dataclass

from vtower.captura import AulaCapturada, ModuloCapturado

NOMES = ("name", "title", "nome", "titulo", "label", "displayName")
FILHOS = ("pages", "lessons", "aulas", "items", "videos", "children", "contents", "episodes")
IDENTIFICADORES = ("hash", "id", "slug", "url", "pageHash", "contentId", "uuid", "code")

PROFUNDIDADE_MAXIMA = 40
MIN_AULAS = 1

#: Campos que dizem a unidade no proprio nome. Quando existem, mandam.
#: `mediaDurationInSeconds` e o da Hotmart Club, visto numa captura real.
DURACAO_EM_SEGUNDOS = (
    "mediaDurationInSeconds",
    "durationInSeconds",
    "duracao_s",
    "durationSeconds",
    "seconds",
)
DURACAO_EM_MILIS = ("durationInMillis", "durationMs", "duration_ms", "millis")
DURACAO_AMBIGUA = ("duration", "duracao", "length", "time")

#: Acima disso, e milissegundo. Quatro horas e o teto pratico de uma aula
#: unica; do outro lado, 14400 ms sao 14 segundos, que tambem nao existe
#: como aula. O limiar cai num vao onde os dois lados sao implausiveis.
#:
#: Este numero ja estava errado uma vez: com 24h, uma aula de 68000 ms
#: aparecia como 18 horas em vez de 1:08.
LIMITE_SEGUNDOS = 4 * 60 * 60


@dataclass(frozen=True)
class Candidata:
    modulos: tuple[ModuloCapturado, ...]
    pontos: int
    caminho: str


def _texto(obj: dict, chaves: tuple[str, ...]) -> str | None:
    for chave in chaves:
        valor = obj.get(chave)
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return None


def _identificador(obj: dict) -> str | None:
    for chave in IDENTIFICADORES:
        valor = obj.get(chave)
        if isinstance(valor, (str, int)) and str(valor).strip():
            return str(valor).strip()
    return None


def _numero(obj: dict, chaves: tuple[str, ...]) -> int | None:
    for chave in chaves:
        valor = obj.get(chave)
        if isinstance(valor, (int, float)) and valor > 0:
            return int(valor)
    return None


def _duracao(obj: dict) -> int | None:
    """Duracao em segundos, resolvendo a unidade pelo nome ou pela magnitude."""
    explicito = _numero(obj, DURACAO_EM_SEGUNDOS)
    if explicito is not None:
        return explicito

    milis = _numero(obj, DURACAO_EM_MILIS)
    if milis is not None:
        return milis // 1000

    ambiguo = _numero(obj, DURACAO_AMBIGUA)
    if ambiguo is None:
        return None
    return ambiguo // 1000 if ambiguo > LIMITE_SEGUNDOS else ambiguo


def _baixavel(obj: dict) -> bool:
    """Descarta o que nunca daria certo baixar.

    Visto na Hotmart Club: `locked` marca aula bloqueada pela plataforma, e
    `hasPlayerMedia` distingue aula com video de aviso ou live sem gravacao.
    Enfileirar essas seria fabricar falha — 3 em 276 num curso real.

    Ausencia do campo nao e motivo para descartar: so o valor explicito.
    """
    if obj.get("locked") is True:
        return False
    if obj.get("hasPlayerMedia") is False:
        return False
    return True


def _lista_de_objetos(valor: object) -> list[dict] | None:
    if not isinstance(valor, list) or not valor:
        return None
    itens = [v for v in valor if isinstance(v, dict)]
    return itens if len(itens) == len(valor) else None


def _aulas(obj: dict) -> tuple[AulaCapturada, ...]:
    """As aulas de um modulo, se este objeto parecer um modulo."""
    for chave in FILHOS:
        filhos = _lista_de_objetos(obj.get(chave))
        if filhos is None:
            continue

        aulas: list[AulaCapturada] = []
        descartar = False
        for filho in filhos:
            if not _baixavel(filho):
                continue
            ident = _identificador(filho)
            if ident is None:
                # Sem identificador nao da para baixar: esta lista nao e de
                # aulas. Segue para a proxima chave — um objeto pode ter
                # menu E aulas.
                descartar = True
                break
            aulas.append(
                AulaCapturada(
                    ordem=len(aulas) + 1,
                    titulo=_texto(filho, NOMES) or f"Aula {len(aulas) + 1}",
                    url=ident,
                    duracao_s=_duracao(filho),
                )
            )
        if descartar:
            continue
        if len(aulas) >= MIN_AULAS:
            return tuple(aulas)
    return ()


def _como_modulos(valor: object) -> tuple[ModuloCapturado, ...]:
    itens = _lista_de_objetos(valor)
    if itens is None:
        return ()

    modulos: list[ModuloCapturado] = []
    for item in itens:
        nome = _texto(item, NOMES)
        if nome is None:
            continue
        aulas = _aulas(item)
        if not aulas:
            continue
        modulos.append(ModuloCapturado(ordem=len(modulos) + 1, nome=nome, aulas=aulas))
    return tuple(modulos)


def _pontuar(modulos: tuple[ModuloCapturado, ...]) -> int:
    # Aulas pesam mais que modulos: um menu tem varios modulos com uma
    # entrada cada; um curso, o inverso.
    return sum(len(m.aulas) for m in modulos) * 10 + len(modulos)


def procurar_arvores(dados: object) -> tuple[Candidata, ...]:
    """Varre o JSON inteiro e devolve o que parece curso, do melhor ao pior."""
    achadas: list[Candidata] = []

    def visitar(no: object, caminho: str, profundidade: int) -> None:
        if profundidade > PROFUNDIDADE_MAXIMA:
            return

        if isinstance(no, dict):
            for chave, valor in no.items():
                sub = f"{caminho}.{chave}" if caminho else chave
                modulos = _como_modulos(valor)
                if modulos:
                    achadas.append(Candidata(modulos, _pontuar(modulos), sub))
                visitar(valor, sub, profundidade + 1)

        elif isinstance(no, list):
            modulos = _como_modulos(no)
            if modulos:
                achadas.append(Candidata(modulos, _pontuar(modulos), caminho or "(raiz)"))
            for i, item in enumerate(no[:50]):
                visitar(item, f"{caminho}[{i}]", profundidade + 1)

    visitar(dados, "", 0)
    return tuple(sorted(achadas, key=lambda c: c.pontos, reverse=True))


def melhor_arvore(capturas: list[object]) -> tuple[ModuloCapturado, ...] | None:
    """A arvore mais convincente entre todas as capturas."""
    melhor: Candidata | None = None
    for captura in capturas:
        for candidata in procurar_arvores(captura):
            if melhor is None or candidata.pontos > melhor.pontos:
                melhor = candidata
    return melhor.modulos if melhor else None
