// Regras de leitura da tela da cena (sem decidir nada: só leem o que já está decidido na Esteira, na Biblioteca e nos
// pacotes). Saíram de ScenePage.tsx sem mudança de comportamento quando a tela ganhou o layout do Antigravity.
import type { CastMember, FlowExport, FrameSlot, ImageResult, PipelineScene, PipelineView } from "../../api/types";

/** A imagem que vai à geração para este item NESTA cena, e por quê (sem decidir nada: só lê o que já está decidido). */
export function imageFor(member: CastMember, scene: PipelineScene, data: PipelineView, results: ImageResult[]) {
  const key = member.variant_id ? `${member.entity_id}:${member.variant_id}` : member.entity_id;
  const usable = member.references.filter((r) => r.state !== "rejected");
  const own = usable.filter((r) => (r.variant_id ?? null) === (member.variant_id ?? null));
  const principal = member.variant_id ? usable.filter((r) => !r.variant_id) : [];
  const decision = (data.appearance_decisions ?? []).find((d) => d.key === key) ?? null;
  const pending = scene.choices.find((c) => c.kind === "referencia" && c.key === key) ?? null;
  const ref = own.find((r) => r.state === "approved") ?? own[0] ?? principal.find((r) => r.state === "approved") ?? principal[0] ?? null;
  const attempt = ref ? results.find((r) => r.reference_id === ref.id) : undefined;
  let role: string;
  let tone: "ok" | "warn" | "muted" = "ok";
  if (own.length) {
    role = own[0]!.state === "approved" ? "imagem desta aparência" : "imagem desta aparência, ainda não aprovada";
    if (own[0]!.state !== "approved") tone = "warn";
  } else if (principal.length && decision) {
    role = { apoio: "imagem principal só como apoio de identidade (rosto, cores, acabamento)", remover: "imagem principal retirada: vai só pelo texto", preparar: "aguarda a imagem certa desta aparência (o vídeo espera)" }[decision.decision];
    tone = decision.decision === "apoio" ? "ok" : "warn";
  } else if (principal.length && pending) {
    role = "só há a imagem principal: decida o uso no próximo passo";
    tone = "warn";
  } else if (principal.length) {
    role =
      principal[0]!.state === "approved"
        ? "só há a imagem principal (outra aparência)"
        : "só há a imagem principal (outra aparência), ainda não aprovada; aprovada, decide-se o uso nesta aparência";
    tone = "warn";
  } else if (usable.length) {
    role = usable[0]!.state === "approved" ? "imagem do item" : "imagem do item, ainda não aprovada";
    if (usable[0]!.state !== "approved") tone = "warn";
  } else {
    role = "sem imagem — vai só pelo texto (referência ausente)";
    tone = "muted";
  }
  const provisional = attempt && attempt.stages.review.status === "provisorio";
  return { key, ref: own.length || decision?.decision !== "remover" ? ref : null, role, tone, decision, pending, provisional, attempt };
}

/** Para onde levar a pessoa quando a cena não tem ação executável agora (o motivo vem da Esteira). */
export function targetFor(scene: PipelineScene): { label: string; anchor: string } | null {
  const stage = (k: string) => scene.stages.find((s) => s.key === k);
  if (stage("leitura")?.status !== "ok") return null;
  const production = stage("producao");
  const images = stage("imagens");
  // A imagem que trava (ex.: tentativa reprovada na verificação técnica) vem antes do vídeo: é o que o bloqueio diz.
  if (images && images.status !== "ok" && images.blocking !== false) return { label: "Ver as imagens desta cena", anchor: "cena-elenco" };
  if (scene.production === "video_em_revisao") return { label: "Revisar o vídeo desta cena", anchor: "cena-video" };
  if (scene.production === "video_provisorio") return { label: "Concluir a revisão audiovisual do vídeo", anchor: "cena-video" };
  if (production?.summary.startsWith("Aguarda a imagem certa")) return { label: "Importar e revisar a imagem que falta", anchor: "cena-elenco" };
  if (scene.production === "pacote_pronto") return { label: "Baixar o pacote e importar o vídeo gerado", anchor: "cena-video" };
  if (scene.production === "aguarda_quadro") return { label: "Ver o Quadro A desta cena", anchor: "cena-quadro" };
  if (images && images.status !== "ok") return { label: "Ver as imagens desta cena", anchor: "cena-elenco" };
  return null;
}

/** Pacote único do trecho: as cenas vizinhas, sem interrupção, que também estão prontas para exportar (ou já têm pacote
 * atual, ou esperam a imagem certa) podem ir no mesmo pacote — como no lote da Esteira. */
export function packMates(scenes: PipelineScene[], index: number): PipelineScene[] {
  const fits = (s: PipelineScene | undefined) =>
    !!s &&
    s.stages[0]?.status === "ok" &&
    (s.next?.kind === "exportar" ? !s.next.needs_choice : !s.next && (s.production === "pacote_pronto" || !!s.stages.find((st) => st.key === "producao")?.summary.startsWith("Aguarda a imagem certa")));
  const out: PipelineScene[] = [];
  for (let i = index - 1; fits(scenes[i]); i--) out.unshift(scenes[i]!);
  for (let i = index + 1; fits(scenes[i]); i++) out.push(scenes[i]!);
  return out;
}

/** O pacote atual (não substituído) desta cena e o item dela, sem estar desatualizado. O pacote do quadro de
 * continuação (F2-34) não conta: ele não vai ao Flow. */
export function currentPack(exports: FlowExport[], blockId: string, kind: "image" | "video", frame: FrameSlot | null) {
  for (const pack of [...exports].reverse()) {
    if (pack.media_kind !== kind || pack.superseded_by || pack.continuation || (pack.frame ?? null) !== frame) continue;
    const item = pack.items.find((i) => i.block_id === blockId && !i.stale_reason);
    if (item) return { pack, item };
  }
  return null;
}

/** Todos os pacotes (atuais e históricos) que levam esta cena, do mais novo para o mais antigo. */
export function scenePacks(exports: FlowExport[], blockId: string) {
  return [...exports]
    .reverse()
    .flatMap((pack) => pack.items.filter((i) => i.block_id === blockId).map((item) => ({ pack, item })));
}
