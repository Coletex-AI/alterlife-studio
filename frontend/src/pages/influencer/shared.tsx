// Peças comuns do módulo Influencer (F2-26): rótulos, selo de estado da ficha e imagem da Biblioteca por ID.
import { ImageOff } from "lucide-react";
import { urls } from "../../api/client";
import type { ImageAsset, InfluencerProfileView, InfluencerViewKind, MotionRights } from "../../api/types";
import { cx } from "../../components/ui";
import { ImagePreview, type ViewerImage } from "../../components/ImageViewer";

export const VIEW_LABELS: Record<InfluencerViewKind, string> = {
  frente: "Frente",
  tres_quartos: "Três-quartos",
  perfil: "Perfil",
  corpo_inteiro: "Corpo inteiro",
  outra: "Outra vista",
};

export const RIGHTS_OPTIONS: { value: MotionRights; label: string; hint: string }[] = [
  { value: "own", label: "Gravado por nós", hint: "performer adulto que autorizou o uso" },
  { value: "licensed", label: "Licenciado", hint: "registre a licença e o que ela permite" },
  { value: "third_party", label: "Referência de terceiro", hint: "" },
  { value: "research_only", label: "Só pesquisa", hint: "fica no banco para estudo; nunca vai para um post" },
];

export const DEFAULT_AI_LABEL = "Conteúdo criado com IA · personagem virtual.";

export function who(name: string | null, kind: string | null): string {
  return name ? `${name}${kind === "agent" ? " (agente)" : ""}` : "—";
}

/** Estado da ficha que vale para os posts: a mais nova; se recusada, a aprovada anterior. */
export function ProfileBadge({ view }: { view: InfluencerProfileView }) {
  const { current, shown } = view;
  if (!current) return <span className="ws-badge ws-badge--gray">sem ficha</span>;
  if (!shown) return <span className="ws-badge ws-badge--danger">revisão {current.revision} recusada · nenhuma aprovada</span>;
  const label =
    shown.status === "approved"
      ? `aprovada · revisão ${shown.revision}`
      : shown.status === "draft"
        ? `rascunho · revisão ${shown.revision}`
        : `revisão ${shown.revision} recusada`;
  if (view.shown_needs_review) return <span className="ws-badge ws-badge--warn">{label} · precisa de revisão</span>;
  return <span className={cx("ws-badge", shown.status === "approved" ? "ws-badge--ok" : "ws-badge--purple")}>{label}</span>;
}

export function LibraryImage({ asset, alt, className, images, caption }: { asset: ImageAsset | null | undefined; alt: string; className?: string; images?: ViewerImage[]; caption?: string }) {
  if (!asset || asset.availability !== "available")
    return (
      <span className={cx("influencer-image influencer-image--missing", className)}>
        <ImageOff aria-hidden="true" size={18} /> {asset ? "arquivo ausente" : "sem imagem"}
      </span>
    );
  return <ImagePreview className={cx("influencer-image", className)} src={urls.asset(asset.id)} alt={alt} caption={caption ?? `${alt} · Biblioteca`} images={images} />;
}
