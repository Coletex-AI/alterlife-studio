// Histórico de versões da cena (Antigravity rev. 4): as revisões reais do roteiro de produção (quem, quando, o tipo de
// mudança, os campos e a nota) e os pacotes exportados com esta cena. <dialog> nativo: o foco fica dentro, Esc fecha e
// o foco volta ao botão que abriu.
import { History, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { FlowExport, PromptRevisionEntry } from "../../api/types";
import { CHANGE_KINDS, FIELD_LABELS, PROMPT_CHANGE_KINDS } from "../../lib/labels";
import { formatDateTime } from "../../lib/time";
import { cx } from "../../components/ui";
import { scenePacks } from "./sceneLogic";

export function RevisionsDialog({
  promptId,
  revision,
  title,
  blockId,
  exports,
  onClose,
}: {
  promptId: string;
  revision: number;
  title: string;
  blockId: string;
  exports: FlowExport[];
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  // O botão que abriu: o foco volta para ele ao fechar (mesmo que o navegador não devolva sozinho).
  const opener = useRef<HTMLElement | null>(document.activeElement as HTMLElement | null);
  const [entries, setEntries] = useState<PromptRevisionEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const packs = scenePacks(exports, blockId);

  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
    let alive = true;
    api
      .promptRevisions(promptId)
      .then((list) => alive && setEntries(list))
      .catch((failure) => alive && setError(errorMessage(failure)));
    return () => {
      alive = false;
    };
  }, [promptId]);

  const close = () => {
    if (dialog.current?.open) dialog.current.close();
    onClose();
    opener.current?.focus();
  };

  return (
    <dialog
      ref={dialog}
      className="ws-dialog ws"
      aria-labelledby="cena-historico-titulo"
      data-testid="scene-history-dialog"
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
      onClick={(event) => {
        if (event.target === dialog.current) close();
      }}
      onKeyDown={(event) => {
        // Foco contido: o <dialog> do navegador deixa o Tab sair para a barra do navegador; aqui ele dá a volta.
        if (event.key !== "Tab" || !dialog.current) return;
        const items = Array.from(dialog.current.querySelectorAll<HTMLElement>("button:not([disabled]), [href], input:not([disabled]), select, textarea, [tabindex]:not([tabindex='-1'])"));
        if (!items.length) return;
        const first = items[0]!;
        const last = items[items.length - 1]!;
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }}
    >
      <div className="ws-dialog__head">
        <h2 className="ws-dialog__title" id="cena-historico-titulo">
          <History aria-hidden="true" size={15} /> Histórico de versões e revisões da cena
        </h2>
        <button type="button" className="ws-btn ws-btn--outline ws-btn--sm" aria-label="Fechar o histórico" onClick={close}>
          <X aria-hidden="true" size={14} />
        </button>
      </div>
      <div className="ws-dialog__body">
        <p className="ws-hint">
          Revisões reais do roteiro de produção de <strong>{title}</strong> (prompt <code>{promptId.slice(0, 8)}</code>):
          {entries && <span className="ws-badge ws-badge--purple" style={{ marginLeft: 6 }}>{entries.length} revisões</span>}
        </p>
        {error && <p className="field-error">{error}</p>}
        {!entries && !error && <p className="ws-hint">Carregando as revisões…</p>}
        {entries && (
          <ol className="ws-list" data-testid="scene-history-revisions">
            {[...entries].reverse().map((r) => (
              <li key={r.revision} className={cx("ws-rev", r.revision === revision && "ws-rev--current")}>
                <div className="ws-rev__head">
                  <span>
                    Revisão {r.revision} {r.revision === revision ? "(atual)" : ""} · {PROMPT_CHANGE_KINDS[r.change_kind] ?? CHANGE_KINDS[r.change_kind] ?? r.change_kind}
                  </span>
                  <span className="ws-meta-note">{formatDateTime(r.created_at)}</span>
                </div>
                <div className="ws-meta-note" style={{ fontSize: 11.5 }}>
                  Por {r.actor}
                  {r.note ? ` · nota: “${r.note}”` : ""}
                </div>
                <div className="ws-meta-note">
                  Campos alterados: {r.changed_fields.length ? r.changed_fields.map((f) => FIELD_LABELS[f] ?? f).join(", ") : "nenhum campo específico registrado"}
                </div>
              </li>
            ))}
          </ol>
        )}
        <h3 className="ws-dialog__title" style={{ fontSize: 12.5, margin: "14px 0 6px" }}>
          Pacotes exportados com esta cena ({packs.length})
        </h3>
        {packs.length ? (
          <ul className="ws-list">
            {packs.map(({ pack, item }) => (
              <li key={`${pack.id}:${item.code}`} className="ws-rev" style={{ padding: "6px 10px" }}>
                <div className="ws-rev__head" style={{ fontWeight: 500 }}>
                  <span>
                    <strong className="mono">
                      {pack.code}/{item.code}
                    </strong>{" "}
                    ({pack.media_kind === "video" ? `vídeo${pack.video_mode ? `, ${pack.video_mode}` : ""}` : pack.frame === "inicio" ? "quadro A" : pack.frame === "fim" ? "quadro B" : "imagem"}) · roteiro rev.{" "}
                    {item.prompt_revision}
                    {pack.superseded_by ? " · substituído" : item.stale_reason ? " · desatualizado" : ""}
                  </span>
                  <span className="ws-meta-note">{formatDateTime(pack.created_at)}</span>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="ws-hint">Nenhum pacote exportado com esta cena.</p>
        )}
      </div>
      <div className="ws-dialog__foot">
        <button type="button" className="ws-btn ws-btn--outline" onClick={close} autoFocus>
          Fechar
        </button>
      </div>
    </dialog>
  );
}
