// Conferência de identidade do quadro (F2-24): o quadro e a referência APROVADA de cada personagem do elenco, lado a
// lado. Ao decidir, ok/falha + nota de cada personagem — obrigatório para aprovar ou usar em provisório (o servidor
// recusa sem isso). Por quê: no ep. 4 um quadro A foi aprovado com o Seu Abacaxi de cabeça fina, sem comparar.
import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { IdentityCheckBody, IdentitySheet } from "../../api/types";
import { cx } from "../../components/ui";

export type IdentityDraft = Record<string, { status: "" | "ok" | "falha"; note: string }>;

/** A folha de identidade do resultado (recarrega quando a revisão do resultado muda). */
export function useIdentitySheet(resultId: string, revision: number, enabled: boolean) {
  const [sheet, setSheet] = useState<IdentitySheet | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    setError(null);
    api.resultIdentity(resultId).then(
      (value) => alive && setSheet(value),
      (failure) => alive && setError(errorMessage(failure)),
    );
    return () => {
      alive = false;
    };
  }, [resultId, revision, enabled]);
  return { sheet: enabled ? sheet : null, error: enabled ? error : null };
}

/** Personagens ainda sem ok/falha e nota (null = a folha ainda não chegou). */
export function identityMissing(sheet: IdentitySheet | null, draft: IdentityDraft): string[] | null {
  if (!sheet) return null;
  return sheet.characters.filter((c) => !draft[c.entity_id]?.status || !draft[c.entity_id]?.note.trim()).map((c) => c.entity_name);
}

/** O que vai na decisão: só os personagens preenchidos (o servidor confere o resto). */
export function identityBody(sheet: IdentitySheet | null, draft: IdentityDraft): IdentityCheckBody[] {
  return (sheet?.characters ?? []).flatMap((c) => {
    const value = draft[c.entity_id];
    return value?.status && value.note.trim() ? [{ entity_id: c.entity_id, status: value.status, note: value.note.trim() }] : [];
  });
}

export function IdentityCompare({
  sheet,
  error,
  draft,
  onDraft,
}: {
  sheet: IdentitySheet | null;
  error?: string | null;
  draft?: IdentityDraft;
  /** Com ``onDraft``, a conferência é editável (decisão aberta); sem, mostra a registrada. */
  onDraft?: (next: IdentityDraft) => void;
}) {
  if (error) {
    return (
      <p className="small result-card__warn" data-testid="identity-compare-error">
        Folha de identidade indisponível: {error}
      </p>
    );
  }
  if (!sheet) return <p className="small muted">Carregando a folha de identidade…</p>;
  if (!sheet.required) return null;
  const editable = Boolean(onDraft && draft);
  return (
    <section className="identity-compare" data-testid="identity-compare" aria-label="Conferência de identidade">
      <p className="small identity-compare__title">
        <strong>Identidade lado a lado</strong> — o quadro e a referência aprovada de cada personagem
        {!sheet.approved_now && sheet.problem ? <span className="result-card__warn"> · não aprovado agora: {sheet.problem}</span> : null}
      </p>
      <div className="identity-compare__row">
        <figure className="identity-compare__cell identity-compare__cell--frame">
          <img src={sheet.result_url} alt="Quadro gerado" loading="lazy" />
          <figcaption>Quadro</figcaption>
        </figure>
        {sheet.characters.map((c) => {
          const value = draft?.[c.entity_id] ?? { status: "" as const, note: "" };
          const recorded = c.check;
          return (
            <figure key={c.entity_id} className={cx("identity-compare__cell", recorded?.status === "falha" && "identity-compare__cell--fail")} data-testid="identity-character">
              {c.references.length ? (
                c.references.map((r) => (
                  <img key={r.reference_id} src={r.url} alt={`Referência aprovada de ${c.entity_name}`} title={r.in_package ? "Foi ao pacote do quadro" : "Da revisão do roteiro (não foi ao pacote)"} loading="lazy" />
                ))
              ) : (
                <div className="identity-compare__none">Sem imagem aprovada: confira pela ficha.</div>
              )}
              <figcaption>
                {c.entity_name}
                {c.variant_name ? <span className="muted"> · {c.variant_name}</span> : null}
              </figcaption>
              {editable ? (
                <div className="identity-compare__check">
                  <select
                    aria-label={`Identidade de ${c.entity_name}`}
                    value={value.status}
                    onChange={(e) => onDraft!({ ...draft, [c.entity_id]: { ...value, status: e.target.value as "" | "ok" | "falha" } })}
                  >
                    <option value="">conferir…</option>
                    <option value="ok">ok — igual à referência</option>
                    <option value="falha">falha — diferente</option>
                  </select>
                  <input
                    aria-label={`Nota da identidade de ${c.entity_name}`}
                    placeholder="cabeça, rosto, cor, roupa"
                    value={value.note}
                    onChange={(e) => onDraft!({ ...draft, [c.entity_id]: { ...value, note: e.target.value } })}
                  />
                </div>
              ) : (
                <p className={cx("small", recorded?.status === "falha" ? "result-card__warn" : recorded ? undefined : "muted")} data-testid="identity-recorded">
                  {recorded ? `${recorded.status === "ok" ? "✔ ok" : "✘ falha"} — ${recorded.note}` : "sem conferência registrada"}
                </p>
              )}
            </figure>
          );
        })}
      </div>
      {editable && <p className="small muted">{sheet.checklist}</p>}
    </section>
  );
}
