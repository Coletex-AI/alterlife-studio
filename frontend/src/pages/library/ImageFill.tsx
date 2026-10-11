// P12: “Enviar imagem e preencher”. A imagem vira um item em rascunho e um pedido ao agente, que propõe nome, descrição
// física, traços, roupa e papel olhando a imagem. Nada é aprovado: a pessoa confere e aprova no percurso do item.
import { ImagePlus, Wand2 } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AgentRequest } from "../../api/agentRequests";
import type { EntityKind } from "../../api/types";
import { Button, Callout, cx } from "../../components/ui";
import { ENTITY_KIND_ORDER, ENTITY_KINDS } from "../../lib/labels";
import { paths, useNavigation } from "../../navigation";
import { checkImage, IMAGE_TYPES } from "./parts";

const LABELS: Record<AgentRequest["state"], string> = {
  aberto: "aguardando o agente",
  em_andamento: "o agente está preenchendo",
  respondido: "campos propostos — confira e aprove",
  cancelado: "cancelado",
};

export function ImageFillChoice({ projectId, onCreated }: { projectId: string; onCreated: () => Promise<void> }) {
  const { navigate } = useNavigation();
  const input = useRef<HTMLInputElement>(null);
  const inputId = useId();
  const [kind, setKind] = useState<EntityKind>("character");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send(file: File | undefined) {
    if (!file) return;
    const problem = checkImage(file);
    setError(problem);
    if (problem) return;
    setBusy(true);
    try {
      const uploaded = await api.uploadImage(projectId, file, file.name);
      const created = await api.createEntityFromImage(projectId, { asset_id: uploaded.asset.id, kind });
      await onCreated();
      await navigate(paths.libraryItem(projectId, created.entity.id));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      if (input.current) input.current.value = "";
      setBusy(false);
    }
  }

  return (
    <div className="start-choice">
      <span className="start-choice__icon" aria-hidden="true">
        <Wand2 size={20} strokeWidth={1.75} />
      </span>
      <div className="start-choice__body">
        <strong>Enviar imagem e preencher</strong>
        <span>O agente olha a imagem e propõe nome, descrição física, traços, roupa e papel. Fica em rascunho para você conferir.</span>
        <div className="start-choice__actions">
          <label className="field">
            <span className="field__label">Tipo</span>
            <select value={kind} onChange={(e) => setKind(e.target.value as EntityKind)} disabled={busy}>
              {ENTITY_KIND_ORDER.map((option) => (
                <option key={option} value={option}>
                  {ENTITY_KINDS[option].label}
                </option>
              ))}
            </select>
          </label>
          <input
            ref={input}
            id={inputId}
            type="file"
            accept={IMAGE_TYPES.join(",")}
            className="sr-only"
            onChange={(event) => void send(event.target.files?.[0])}
            disabled={busy}
          />
          <label htmlFor={inputId} className={cx("btn", "btn--secondary", busy && "is-disabled")} aria-disabled={busy}>
            <ImagePlus aria-hidden="true" size={16} strokeWidth={2} />
            <span>{busy ? "Enviando…" : "Enviar imagem e preencher"}</span>
          </label>
        </div>
        {error && (
          <Callout tone="error" role="alert" className="callout--compact">
            <p>{error}</p>
          </Callout>
        )}
      </div>
    </div>
  );
}

/** Situação do pedido “preencher pela imagem” deste item; some quando não há pedido. */
export function ImageFillStatus({ entityId, onProposed }: { entityId: string; onProposed: () => Promise<void> }) {
  const [request, setRequest] = useState<AgentRequest | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const proposed = useRef(onProposed);
  proposed.current = onProposed;

  useEffect(() => {
    let disposed = false;
    let timer: number | undefined;
    async function poll(first: boolean) {
      try {
        const all = await api.agentRequests(entityId);
        if (disposed) return;
        const latest = all.filter((r) => r.type === "entity_from_image").sort((a, b) => b.created_at.localeCompare(a.created_at))[0] ?? null;
        setRequest(latest);
        setError(null);
        const active = latest?.state === "aberto" || latest?.state === "em_andamento";
        if (active) timer = window.setTimeout(() => void poll(false), 2000);
        else if (!first && latest?.state === "respondido") await proposed.current();
      } catch (failure) {
        if (!disposed) setError(errorMessage(failure));
      }
    }
    void poll(true);
    return () => {
      disposed = true;
      window.clearTimeout(timer);
    };
  }, [entityId]);

  if (!request && !error) return null;
  const active = request?.state === "aberto" || request?.state === "em_andamento";
  async function cancel() {
    if (!request) return;
    setBusy(true);
    try {
      setRequest(await api.cancelAgentRequest(request.id));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="ws-inset" aria-label="Preencher pela imagem">
      {request && (
        <p role="status">
          Preencher pela imagem · {LABELS[request.state]}
          {active && " (pode sair desta página; os campos aparecem aqui quando chegarem)"}
        </p>
      )}
      {active && (
        <Button size="sm" disabled={busy} onClick={() => void cancel()}>
          Cancelar pedido
        </Button>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
