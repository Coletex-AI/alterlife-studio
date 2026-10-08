"""F2-25 — o texto do pacote numera as imagens pela ordem real dos anexos, e a variante não contradiz a base.

Regressão do quadro A da C03 do ep. 4: o campo Continuidade dizia “Imagem 1 (quadro inicial) …; Imagem 3, a de Limão”
(texto do VÍDEO) e foi para o pacote de QUADRO, em que a imagem 1 é o 1º personagem e a última, o cenário. E a
Identidade juntava a base da sala (“mesa longa…”) com a variante (“nenhuma mesa de jantar ou cadeira”).

Nada fala com o Flow; o quadro aprovado vem por importação manual simulada.
"""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import (
    EntityBlockLink,
    EntityBlocksUpdate,
    EntityCreate,
    EntityKind,
    ReferenceAttach,
    VariantCreate,
)
from alterlife.domain.models import Decision
from alterlife.domain.prompts import CastVersion, PromptDependencies, PromptFieldsPatch
from alterlife.library.service import (
    add_entity_variant,
    attach_reference,
    create_entity,
    set_entity_blocks,
    upload_reference_image,
)
from alterlife.production.package_check import identity_entry
from alterlife.prompts.package_text import INPUTS_PREFIX, VARIANT_OVERRIDES, clean_lines
from alterlife.prompts.service import get_prompt, record_prompt_decision
from alterlife.prompts.template import TemplateBlock, TemplateInput, TemplateMember, draft_fields
from quadro_aprovado import aprovar_quadro
from test_biblioteca import png
from test_flow import BASE, _export
from test_prompts import (  # noqa: F401 - fixture
    _apoio_onde_falta,
    _aprovar_biblioteca,
    _criar,
    _entidade,
    piloto,
)

SALA_BASE = (
    "Sala de jantar de mansão, à noite: mesa longa de madeira escura com toalha de renda branca, cadeiras de espaldar "
    "alto estofadas em vinho, candelabros dourados acesos sobre a mesa. Nenhum texto, letreiro ou logotipo."
)
SALA_COFRE = (
    "Sala de jantar de mansão, à noite: parede com cofre imponente de metal dourado sobre pedestal de madeira escura; "
    "chão livre diante do cofre; nenhuma mesa de jantar ou cadeira no enquadramento. Sem personagens."
)
CONTINUIDADE = (
    "INPUTS: Imagem 1 (quadro inicial) define cenário, enquadramento e posições; Imagem 2 define a identidade do 7 "
    "dourado; Imagem 3, a do 6 verde.\n"
    "PRESERVE: O 6 verde segura a maçaneta. O 7 dourado fica de boca fechada, ouvindo do começo ao fim do clipe."
)


def _sala(db, store, project_id, block_id):
    """Cenário “Sala de jantar da mansão” com a variante “junto ao cofre” (imagem própria) no bloco."""
    sala = create_entity(db, store, project_id, EntityCreate(kind=EntityKind.SETTING, name="Sala de jantar da mansão",
                                                             identity_spec=SALA_BASE), "t")  # fmt: skip
    cofre = add_entity_variant(
        db, store, sala.id, VariantCreate(name="junto ao cofre", variant_spec=SALA_COFRE), "t"
    )
    asset = upload_reference_image(db, store, project_id, png(16, 16, (90, 60, 20))).asset
    attach_reference(
        db, store, sala.id, ReferenceAttach(asset_id=asset.id, caption="cofre", variant_id=cofre.id)
    )
    set_entity_blocks(db, store, sala.id, EntityBlocksUpdate(blocks=[EntityBlockLink(block_id=block_id,
                                                                                     variant_id=cofre.id)]), "t")  # fmt: skip
    return sala


def _cena_com_sala(settings, db, store, piloto):  # noqa: F811
    """Bloco 01 do piloto: 6 verde (só a imagem principal), 7 dourado (imagem da aparência “Roupas rústicas”) e o
    cartaz com imagem, a sala junto ao cofre, e a Continuidade com a numeração escrita à mão para o vídeo (como nos
    eps. 2–4). Roteiro aprovado."""
    from test_prompts import _blocos

    block = _blocos(db, store, piloto)[0]
    for name in ("6 verde", "7 dourado", "Cartaz WANTED"):
        entity = _entidade(db, store, piloto, name)
        look = next((v.id for v in entity.variants if v.name == "Roupas rústicas"), None)
        asset = upload_reference_image(db, store, piloto, png(16, 16, (len(name) * 9 % 255, 40, 90))).asset
        attach_reference(db, store, entity.id, ReferenceAttach(asset_id=asset.id, caption=f"{name} frente",
                                                               variant_id=look))  # fmt: skip
    _sala(db, store, piloto, block.id)
    _aprovar_biblioteca(db, store, piloto)
    _apoio_onde_falta(db, piloto)
    prompt = _criar(db, store, piloto, 1, fields=PromptFieldsPatch(
        camera="Plano médio, câmera parada.", style="Animação 3D.", continuity=CONTINUIDADE))  # fmt: skip
    record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, "Coletex")
    return TestClient(create_app(settings), base_url=BASE), get_prompt(db, prompt.id)


def _zip_refs(client, export_id: str, code: str) -> list[str]:
    content = client.get(f"/api/flow-exports/{export_id}/package.zip").content
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return sorted(n for n in archive.namelist() if n.startswith(f"referencias/{code}/"))


def _entries(check: dict) -> dict:
    return {e["key"]: e for e in check["items"][0]["entries"]}


def _inputs(text: str) -> str:
    return next(line for line in text.split("\n") if line.startswith(INPUTS_PREFIX))


# ------------------------------------------------------------------ Identidade: variante × base


def test_cenario_com_variante_usa_so_a_variante_e_personagem_vem_marcado():
    block = TemplateBlock(position=3, title="O aviso", start_us=0, end_us=5_000_000, observed_visual="")
    members = (
        TemplateMember(kind=EntityKind.SETTING, name="Sala de jantar da mansão", identity_spec=SALA_BASE, style_spec="",
                       variant_name="junto ao cofre", variant_spec=SALA_COFRE),
        TemplateMember(kind=EntityKind.CHARACTER, name="Morango", identity_spec="Cabeça de morango vermelho-vivo.",
                       style_spec="", variant_name="Pintado", variant_spec="Rosto pintado de roxo."),
        TemplateMember(kind=EntityKind.SETTING, name="Jardim", identity_spec="Jardim com fonte.", style_spec="",
                       variant_name="Vazio", variant_spec=""),
    )  # fmt: skip
    identity = draft_fields(TemplateInput(block=block, aspect_ratio="9:16", members=members)).identity
    lines = identity.split("\n")
    assert "mesa longa" not in identity and "candelabros" not in identity
    assert f"• Sala de jantar da mansão (cenário), variante “junto ao cofre”: {SALA_COFRE}" in lines
    assert (
        f"• Morango (personagem): Cabeça de morango vermelho-vivo. Variante “Pintado” ({VARIANT_OVERRIDES}): Rosto "
        "pintado de roxo." in lines
    )
    # Cenário com variante SEM descrição fica com a base (nada a contradizer); a conferência avisa.
    assert (
        "• Jardim (cenário): Jardim com fonte. Variante “Vazio” (a variante substitui o que contradiz a base)."
        in lines
    )


def _cast(kind, name, variant="v1"):
    return CastVersion(entity_id=name, entity_revision=1, entity_kind=kind, entity_name=name, variant_id=variant,
                       variant_revision=1, variant_name="junto ao cofre" if variant else None)  # fmt: skip


def test_conferencia_base_x_variante():
    deps = PromptDependencies(block_id="b", block_revision=1, block_position=3, block_title="C03", block_start_us=0,
                              block_end_us=1, cast=[_cast(EntityKind.SETTING, "Sala")])  # fmt: skip
    specs = {"Sala": (SALA_BASE, SALA_COFRE)}
    # Texto antigo (o pacote real da C03): base + variante do cenário — opostas na mesa e nas cadeiras.
    old = [f"• Sala (cenário): {SALA_BASE} Variante “junto ao cofre”: {SALA_COFRE}"]
    entry = identity_entry(deps, old, specs)
    assert entry.status == "diverge" and "junta a base e a variante" in entry.detail
    assert "A variante nega mesa, cadeira, que a base afirma." in entry.detail
    new = [f"• Sala (cenário), variante “junto ao cofre”: {SALA_COFRE}"]
    assert identity_entry(deps, new, specs).status == "ok"
    empty = identity_entry(
        deps, [f"• Sala (cenário): {SALA_BASE} Variante “junto ao cofre”."], {"Sala": (SALA_BASE, "")}
    )
    assert empty.status == "falta" and "não tem descrição" in empty.detail
    # Personagem: sem a marca, a negação que contradiz a base diverge; a oposição de cor não se detecta (falta).
    person = deps.model_copy(update={"cast": [_cast(EntityKind.CHARACTER, "Abacaxi")]})
    base = "Cabeça de abacaxi dourado com coroa de folhas verde-escuras."
    crowned = {"Abacaxi": (base, "Sem coroa de folhas: cabeça raspada.")}
    plain = [
        f"• Abacaxi (personagem): {base} Variante “junto ao cofre”: Sem coroa de folhas: cabeça raspada."
    ]
    assert identity_entry(person, plain, crowned).status == "diverge"
    painted = {"Abacaxi": (base, "Rosto pintado de roxo.")}
    plain = [f"• Abacaxi (personagem): {base} Variante “junto ao cofre”: Rosto pintado de roxo."]
    assert identity_entry(person, plain, painted).status == "falta"
    marked = [
        f"• Abacaxi (personagem): {base} Variante “junto ao cofre” ({VARIANT_OVERRIDES}): Rosto pintado de roxo."
    ]
    assert identity_entry(person, marked, painted).status == "ok"
    no_variant = person.model_copy(update={"cast": [_cast(EntityKind.CHARACTER, "Abacaxi", variant=None)]})
    assert identity_entry(no_variant, plain, painted).detail == "Nenhum item com variante nesta cena."


def test_limpeza_tira_numeracao_a_mao_e_texto_de_clipe_so_na_imagem():
    lines = ["Continuidade:", *CONTINUIDADE.split("\n"), "Ação: O Limão (imagem 2) entra. Ele sorri."]
    still, numbers, clip = clean_lines(lines, still=True)
    assert still == [
        "Continuidade:",
        "PRESERVE: O 6 verde segura a maçaneta. O 7 dourado fica de boca fechada, ouvindo.",
        "Ação: Ele sorri.",
    ]
    assert (
        len(numbers) == 2
        and numbers[0].startswith("INPUTS: Imagem 1")
        and clip == ["do começo ao fim do clipe"]
    )
    video, _, clip = clean_lines(lines, still=False)
    assert video[1].endswith("ouvindo do começo ao fim do clipe.") and clip == []
    untouched = ["Continuidade: a primeira cena do dia.", "• 6 verde: sem rosto humano."]
    assert clean_lines(untouched, still=True)[0] == untouched  # linha sem nada a retirar fica idêntica


# ------------------------------------------------------------------ pacotes de quadro e de vídeo


def test_pacote_de_quadro_numera_pelos_anexos_e_a_conferencia_confere(settings, db, store, piloto):  # noqa: F811
    client, prompt = _cena_com_sala(settings, db, store, piloto)
    export = _export(client, piloto, media_kind="image", frame="inicio", block_ids=[prompt.block_id])
    item = export["items"][0]
    text = item["text"]
    # A linha INPUTS é a do Estúdio, pela ordem real dos anexos deste pacote (personagens, cenário, objeto). O 6 verde
    # está noutra aparência e só tem a imagem principal: vai como apoio de identidade.
    assert _inputs(text) == (
        f"{INPUTS_PREFIX} Imagem 1: apoio de identidade de 6 verde (imagem da aparência principal, não da aparência "
        "“Antes da transformação”: use só rosto, cores e acabamento); Imagem 2: identidade de 7 dourado (aparência "
        "“Roupas rústicas”); Imagem 3: cenário Sala de jantar da mansão — variante “junto ao cofre”; Imagem 4: objeto "
        "Cartaz WANTED."
    )
    assert text.split("\n")[1] == _inputs(text)  # logo depois do título
    files = _zip_refs(client, export["id"], "B01")
    assert [f.split("/")[-1].split("-", 1)[0] for f in files] == ["1", "2", "3", "4"]
    assert "cenario-sala-de-jantar-da-mansao" in files[2] and "cartaz" in files[3]
    # Nada da numeração escrita para o vídeo, nem texto de clipe numa imagem parada, nem a mesa da base.
    assert "Imagem 1 (quadro inicial)" not in text and "Imagem 3, a do 6 verde" not in text
    assert "do começo ao fim do clipe" not in text and "ouvindo." in text
    assert "mesa longa" not in text and SALA_COFRE in text
    assert any("numera imagens à mão" in w for w in item["reference_warnings"])
    assert any(c.startswith("Retirada (numeração de imagens escrita à mão") for c in item["text_changes"])
    assert "Retirado (texto de clipe numa imagem parada): “do começo ao fim do clipe”" in item["text_changes"]
    # O texto aprovado do roteiro não muda (auditoria): só o do pacote.
    assert "Imagem 1 (quadro inicial)" in get_prompt(db, prompt.id).fields.continuity
    check = client.get(f"/api/flow-exports/{export['id']}/check").json()
    entries = _entries(check)
    assert check["status"] == "ok", [e for e in entries.values() if e["status"] != "ok"]
    assert entries["inputs:ordem"]["found"] == _inputs(text)
    assert entries["identidade:contradicao"]["found"] == (
        "6 verde — “Antes da transformação”; 7 dourado — “Roupas rústicas”; Sala de jantar da mansão — “junto ao cofre”"
    )
    assert entries["campo:continuity"]["status"] == "ok" and "campo:camera" not in entries


def test_pacote_de_video_numera_o_quadro_a_primeiro(settings, db, store, piloto):  # noqa: F811
    client, prompt = _cena_com_sala(settings, db, store, piloto)
    seven = next(c for c in prompt.dependencies.cast if c.entity_name == "7 dourado")
    sala = next(c for c in prompt.dependencies.cast if c.entity_name == "Sala de jantar da mansão")
    chosen = client.put(f"/api/prompts/{prompt.id}/video-references", json={
        "expected_revision": prompt.revision,
        "reference_ids": [seven.references[0].reference_id, sala.references[0].reference_id]}).json()  # fmt: skip
    record_prompt_decision(db, prompt.id, chosen["revision"], Decision.APPROVED, "Coletex")
    aprovar_quadro(client, piloto, prompt.block_id)
    export = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    text = export["items"][0]["text"]
    lines = text.split("\n")
    assert (
        lines[2]
        == _inputs(text)
        == (
            f"{INPUTS_PREFIX} Imagem 1: quadro inicial (cenário, enquadramento e posições); Imagem 2: identidade de 7 "
            "dourado (aparência “Roupas rústicas”); Imagem 3: cenário Sala de jantar da mansão — variante “junto ao cofre”."
        )
    )
    assert "Imagem 2 define a identidade" not in text
    assert "ouvindo do começo ao fim do clipe." in text  # vídeo: o texto de clipe fica
    entries = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())
    assert entries["inputs:ordem"]["status"] == "ok" and entries["campo:continuity"]["status"] == "ok"
    assert entries["identidade:contradicao"]["status"] == "ok" and entries["modo"]["status"] == "ok"


def test_conferencia_aponta_inputs_trocado_ou_ausente(settings, db, store, piloto):  # noqa: F811
    from alterlife.production.flow import flow_export_file
    from test_qualidade_pacote import _adulterar

    client, prompt = _cena_com_sala(settings, db, store, piloto)
    export = _export(client, piloto, media_kind="image", frame="inicio", block_ids=[prompt.block_id])
    expected = _inputs(export["items"][0]["text"])
    path, _ = flow_export_file(db, store, export["id"])
    swapped = expected.replace("Imagem 1: apoio", "Imagem 1: identidade de 7 dourado; Imagem 9: apoio")
    _adulterar(path, lambda t: t.replace(expected, swapped), swap_reference=False)
    entry = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())["inputs:ordem"]
    assert entry["status"] == "diverge" and entry["expected"] == expected and entry["found"] == swapped
    # Linha certa, mas outra numeração escrita no texto: o gerador recebe duas numerações.
    _adulterar(
        path, lambda t: t.replace(swapped, expected) + "\nNota: a imagem 2 é o Limão.", swap_reference=False
    )
    entry = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())["inputs:ordem"]
    assert entry["status"] == "diverge" and entry["found"] == "Nota: a imagem 2 é o Limão."
    _adulterar(path, lambda t: "\n".join(x for x in t.split("\n") if not x.startswith(INPUTS_PREFIX)),
               swap_reference=False)  # fmt: skip
    entry = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())["inputs:ordem"]
    assert entry["status"] == "falta" and entry["expected"] == expected
