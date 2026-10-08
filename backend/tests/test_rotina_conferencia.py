"""Conferência do pacote da rotina (zip sintético): texto exato, modo, quadro A, só-texto, duração com a tolerância de
40 ms da linha do tempo e linhas obrigatórias."""

from __future__ import annotations

import io
import json
import zipfile

from alterlife.routine.package_check import check_package

TEXT = (
    "Bloco 03 — O casal encontra as bebês\nCâmera: Plano médio da porta aberta.\nDuração planejada: 10,03 s"
)


def _zip(planned_us=10_030_000, max_us=10_000_000, fits=False, mode="Elementos", ref_mode="parcial", frame=True,
         text=TEXT, file_text=None) -> bytes:  # fmt: skip
    item = {"code": "B03", "file_prefix": "AL-abc123-B03", "block_id": "blk3", "text": text, "prompt_revision": 6,
            "planned_duration_us": planned_us, "reference_mode": ref_mode, "identity_gaps": [],
            "duration_fit": {"fits": fits, "status": "cabe" if fits else "nao_cabe", "planned_us": planned_us,
                             "max_clip_us": max_us, "message": "não cabe num clipe"}}  # fmt: skip
    manifest = {"export_id": "exp", "export_code": "abc123", "media_kind": "video", "video_mode": mode,
                "flow_model": {"key": "video-omni"}, "items": [item]}  # fmt: skip
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("manifesto.json", json.dumps(manifest))
        z.writestr("prompts/AL-abc123-B03.txt", (file_text if file_text is not None else text) + "\n")
        if frame:
            z.writestr("referencias/B03/00-quadro-inicial-aprovado.jpg", b"x")
        z.writestr("referencias/B03/1-personagem-pai.jpg", b"y")
    return buf.getvalue()


def test_tolerancia_de_40ms_vira_nota_e_acima_disso_e_problema() -> None:
    ok = check_package(_zip(planned_us=10_030_000), "blk3")
    assert not ok.problems and any("tolerância de 40 ms" in n for n in ok.notes)
    edge = check_package(_zip(planned_us=10_040_000), "blk3")
    assert not edge.problems
    bad = check_package(_zip(planned_us=10_041_000), "blk3")
    assert any("duração não cabe" in p for p in bad.problems)


def test_divergencias_classicas() -> None:
    assert (
        check_package(_zip(fits=True), "blk3", required_lines=("Plano médio da porta aberta.",)).problems
        == []
    )
    assert any(
        "linha obrigatória" in p
        for p in check_package(_zip(fits=True), "blk3", required_lines=("Sem legendas",)).problems
    )
    assert any(
        "Frames ≠ Elementos" in p for p in check_package(_zip(fits=True, mode="Frames"), "blk3").problems
    )
    assert any("quadro inicial" in p for p in check_package(_zip(fits=True, frame=False), "blk3").problems)
    assert any(
        "só pelo texto" in p for p in check_package(_zip(fits=True, ref_mode="texto"), "blk3").problems
    )
    assert any(
        "difere do texto" in p for p in check_package(_zip(fits=True, file_text="outro"), "blk3").problems
    )
