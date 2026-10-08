"""Conferência do pacote de vídeo de UMA cena, pelo zip exportado (o mesmo que a fila usa).

Ponto de chamada da F2-21 (conferência do pacote no produto, em outro ramo): enquanto ela não existir, a rotina confere
aqui e registra a lacuna. O que é conferido:
- o item da cena existe no manifesto, com o mesmo texto do arquivo ``prompts/<prefixo>.txt`` (o texto exato);
- vídeo, no modo pedido (Elementos por padrão) e, em Elementos, o quadro inicial aprovado na posição 1 das imagens;
- pacote "só pelo texto" numa cena com personagens (Elementos sem nenhuma imagem do elenco) é divergência: foi o que
  deixou a cena sem o remédio contra a humanização no piloto;
- a duração planejada cabe no modelo;
- cada linha obrigatória pedida pelo agente aparece EXATAMENTE no texto (o grep que dependia de memória)."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from dataclasses import dataclass, field

TOLERANCE_US = 40_000  # mesma tolerância da linha do tempo (timeline.service.TOLERANCE_US)
LACUNA_F221 = "F2-21 (conferência do pacote no produto) ainda não integrada: conferência local da rotina"


@dataclass
class PackageReport:
    export_id: str
    export_code: str
    item_code: str
    file_prefix: str
    text: str
    text_sha256: str
    prompt_revision: int | None
    planned_duration_us: int | None
    reference_mode: str | None
    flow_model_key: str | None
    video_mode: str | None
    references: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "export_id": self.export_id, "export_code": self.export_code, "item_code": self.item_code,
            "text_sha256": self.text_sha256, "prompt_revision": self.prompt_revision,
            "planned_duration_us": self.planned_duration_us, "reference_mode": self.reference_mode,
            "video_mode": self.video_mode, "references": self.references, "problems": self.problems,
            "notes": self.notes,
        }  # fmt: skip


def check_package(
    zip_bytes: bytes, block_id: str, *, video_mode: str = "Elementos", required_lines: tuple[str, ...] = ()
) -> PackageReport:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read("manifesto.json"))
        items = [i for i in manifest.get("items", []) if i.get("block_id") == block_id]
        if len(items) != 1:
            raise ValueError(
                f"o pacote {manifest.get('export_code')} tem {len(items)} item(ns) do bloco {block_id}"
            )
        item = items[0]
        prefix = item["file_prefix"]
        text_name = f"prompts/{prefix}.txt"
        file_text = archive.read(text_name).decode("utf-8") if text_name in names else None
    text = item.get("text") or ""
    report = PackageReport(
        export_id=manifest.get("export_id", ""), export_code=manifest.get("export_code", ""),
        item_code=item.get("code", ""), file_prefix=prefix, text=text,
        text_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(), prompt_revision=item.get("prompt_revision"),
        planned_duration_us=item.get("planned_duration_us"), reference_mode=item.get("reference_mode"),
        flow_model_key=(manifest.get("flow_model") or {}).get("key"), video_mode=manifest.get("video_mode"),
        references=sorted(n for n in names if n.startswith(f"referencias/{item.get('code')}/")),
    )  # fmt: skip
    report.notes.append(LACUNA_F221)
    if manifest.get("media_kind") != "video" or manifest.get("frame"):
        report.problems.append(f"pacote não é de vídeo da cena (media_kind={manifest.get('media_kind')})")
    if manifest.get("video_mode") != video_mode:
        report.problems.append(f"modo do pacote {manifest.get('video_mode')} ≠ {video_mode} pedido")
    if file_text is None:
        report.problems.append(f"falta {text_name} no pacote")
    elif file_text.rstrip("\n") != text:
        report.problems.append(f"{text_name} difere do texto do manifesto")
    if video_mode == "Elementos" and not any("/00-quadro-inicial-aprovado" in n for n in report.references):
        report.problems.append("Elementos sem o quadro inicial aprovado na posição 1")
    if report.reference_mode == "texto":
        report.problems.append(
            "pacote só pelo texto numa cena com personagens: nenhuma imagem do elenco vai anexada (escolha as imagens "
            "do vídeo da cena)"
        )
    fit = item.get("duration_fit") or {}
    if fit and not fit.get("fits", fit.get("status") == "cabe"):
        over = (fit.get("planned_us") or 0) - (fit.get("max_clip_us") or 0)
        if fit.get("max_clip_us") and 0 < over <= TOLERANCE_US:
            # O pacote diz "não cabe" sem a tolerância; a linha do tempo aceita clipe até 0,04 s mais curto que o
            # bloco (o que a Parte 1 fez em 10,03 s e 10,04 s). Fica registrado, não bloqueia.
            report.notes.append(
                f"duração {over / 1000:.0f} ms acima do máximo do modelo: cabe pela tolerância de 40 ms"
            )
        else:
            report.problems.append(f"duração não cabe no modelo: {fit.get('message', '')}".strip())
    for line in required_lines:
        if line not in text:
            report.problems.append(f"linha obrigatória ausente do texto exato: {line!r}")
    for gap in item.get("identity_gaps") or []:
        report.notes.append(f"lacuna de identidade (do pacote): {gap}")
    return report
