"""P64 — abertura da Cena no computador: as otimizações do backend não mudam resultado.

- `original_traces` e `adapt_text` são memorizadas: devem devolver exatamente o mesmo que a implementação anterior
  (copiada abaixo como referência) e o resultado memorizado não pode ser alterado por quem o recebe;
- a Esteira calcula o painel de prompts uma vez só (antes eram duas chamadas seguidas com o mesmo argumento);
- `prompt_view_shared` dá o mesmo que `prompt_view_in`.
A igualdade byte a byte das rotas da abertura em dados reais está na medição da cópia descartável
(pesquisa/p64-abertura-cena-2026-10-07).
"""

from __future__ import annotations

import re

from alterlife.adaptation import service as adaptation
from alterlife.adaptation.service import Adaptation, adapt_text, norm, original_traces
from alterlife.imports.pilot import import_pilot
from alterlife.pipeline import service as pipeline_service
from alterlife.prompts import service as prompts_service


def _pattern(term: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE)


def _adapt_text_referencia(text: str, glossary: list[tuple[str, str]]) -> str:
    for original, replacement in sorted(glossary, key=lambda g: -len(g[0])):
        if not replacement:
            continue

        def sub(m: re.Match, replacement: str = replacement) -> str:
            first = m.group(0)[:1]
            return replacement[:1].upper() + replacement[1:] if first.isupper() else replacement

        text = _pattern(original).sub(sub, text)
    return text


def _original_traces_referencia(text: str, a: Adaptation) -> list[tuple[str, str]]:
    for own in sorted({*a.names.values(), *(r for _t, r in a.watch if r)}, key=len, reverse=True):
        text = _pattern(own).sub(" ", text)
    found: dict[str, tuple[str, str]] = {}
    for term, replacement in sorted(a.watch, key=lambda w: -len(w[0])):
        if term and norm(term) not in found and _pattern(term).search(text):
            found[norm(term)] = (term, replacement)
            text = _pattern(term).sub(" ", text)
    return list(found.values())


ADAPTACAO = Adaptation(
    names={"character:maria": "Melancia", "setting:cozinha": "Salão de doces"},
    glossary=[("vassoura", "vassoura de palha"), ("bolo", "torta"), ("Maria", ""), ("forno", "fogão")],
    watch=[("Maria", "Melancia"), ("cozinha", "Salão de doces"), ("vassoura", "vassoura de palha"), ("bolo", "torta"),
           ("Maria", ""), ("forno", "fogão")],
)  # fmt: skip
TEXTOS = [
    "Maria entra na cozinha com a vassoura e olha o bolo no forno.",
    "A vassoura de palha encosta na parede; Melancia sorri no Salão de doces.",
    "BOLO, Bolo e bolo-de-rolo; mariazinha não é Maria.",
    "",
    "Nada do original aqui.",
]


def test_adapt_text_memorizado_igual_a_referencia():
    for texto in TEXTOS:
        for _ in range(2):  # a segunda chamada vem da memória
            assert adapt_text(texto, ADAPTACAO.glossary) == _adapt_text_referencia(texto, ADAPTACAO.glossary)
    assert adapt_text("o bolo", [["bolo", "torta"]]) == "o torta"  # glossário vindo do banco como lista


def test_original_traces_memorizado_igual_a_referencia_e_protegido():
    for texto in TEXTOS:
        for _ in range(2):
            assert original_traces(texto, ADAPTACAO) == _original_traces_referencia(texto, ADAPTACAO)
    primeiro = original_traces(TEXTOS[0], ADAPTACAO)
    primeiro.append(("intruso", "x"))  # quem recebe pode alterar a própria lista sem afetar a memória
    assert original_traces(TEXTOS[0], ADAPTACAO) == _original_traces_referencia(TEXTOS[0], ADAPTACAO)


def test_original_traces_chave_inclui_a_adaptacao():
    outra = Adaptation(names={}, glossary=[], watch=[("forno", "fogão")])
    assert original_traces(TEXTOS[0], outra) == [("forno", "fogão")]
    assert original_traces(TEXTOS[0], ADAPTACAO) != original_traces(TEXTOS[0], outra)


def test_esteira_calcula_o_painel_de_prompts_uma_vez(db, store, mini_package, monkeypatch):
    pid = import_pilot(db, store, mini_package.root, mode="link").project_id
    chamadas = []
    original = prompts_service.prompts_board

    def contar(db_, project_id):
        chamadas.append(project_id)
        return original(db_, project_id)

    monkeypatch.setattr(pipeline_service.prompts, "prompts_board", contar)
    pipeline_service.build_pipeline(db, store, pid)
    assert chamadas == [pid]


def test_prompt_view_shared_igual_a_prompt_view_in(db, store, mini_package):
    pid = import_pilot(db, store, mini_package.root, mode="link").project_id
    with db.read() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM prompts WHERE project_id = ?", (pid,))]
        contextos: dict = {}
        for prompt_id in ids:
            assert prompts_service.prompt_view_shared(
                conn, prompt_id, contextos
            ) == prompts_service.prompt_view_in(conn, prompt_id)
        assert set(contextos) <= {pid}
    assert adaptation._original_traces.cache_info().maxsize == 1024
