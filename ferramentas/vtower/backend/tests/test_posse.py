"""O mapa de posse do frontend precisa cobrir a maquina de estados do backend.

Sem build step nao ha test runner de JS, entao o que se testa aqui e o
contrato: nenhum estado pode ficar sem mapeamento, e as regras que importam
estao declaradas explicitamente.
"""

import json
import re
from pathlib import Path

import pytest

from vtower.states import Estado

POSSE_JS = Path(__file__).resolve().parents[2] / "web" / "js" / "posse.js"


def mapa() -> dict[str, dict[str, bool]]:
    texto = POSSE_JS.read_text(encoding="utf-8")
    bruto = re.search(r"const MAPA = (\{.*?\});", texto, re.S)
    assert bruto, "MAPA nao encontrado em posse.js"
    return json.loads(bruto.group(1).replace("'", '"'))


def test_todo_estado_do_backend_esta_mapeado():
    faltando = {str(e) for e in Estado} - set(mapa())
    assert not faltando, f"estados sem posse definida: {sorted(faltando)}"


def test_nenhum_estado_inventado():
    sobrando = set(mapa()) - {str(e) for e in Estado}
    assert not sobrando, f"posse definida para estado inexistente: {sorted(sobrando)}"


@pytest.mark.parametrize(
    "estado,disco,nuvem",
    [
        ("pending", False, False),
        ("downloading", False, False),
        ("downloaded", True, False),
        ("uploading", True, False),
        ("archived", True, True),
        ("archived_remoto", False, True),
        ("failed", False, False),
    ],
)
def test_posse_por_estado(estado, disco, nuvem):
    assert mapa()[estado] == {"disco": disco, "nuvem": nuvem}


def test_uploading_nao_reivindica_a_nuvem():
    """A celula afirma posse VERIFICADA; upload so vale apos tamanho e hash."""
    assert mapa()["uploading"]["nuvem"] is False


def test_archived_remoto_nao_reivindica_o_disco():
    assert mapa()["archived_remoto"]["disco"] is False


def test_so_archived_tem_as_duas_celulas():
    """Espelha `elegivel_para_limpeza`: so archived tem as duas copias."""
    ambos = [e for e, p in mapa().items() if p["disco"] and p["nuvem"]]
    assert ambos == ["archived"]
