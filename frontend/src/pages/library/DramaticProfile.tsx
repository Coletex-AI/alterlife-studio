// Ficha dramática do personagem (D2 aprovada por Coletex em 04/10/2026). Fica AO LADO do cadastro, no passo
// Conferir: mostra a revisão em vigor (a mais nova; se recusada, a aprovada anterior), quem escreveu e decidiu, e o
// aviso “precisa de revisão” quando uma fonte mudou (identidade, aparência, roteiro de uma cena do personagem, papel
// da adaptação ou sinopse aprovada). Propor envia as versões das fontes que a tela leu; aprovar confere de novo no
// servidor. Não altera identidade, aparências, imagens, roteiros nem pacotes.
import { TriangleAlert, UserRoundPen } from "lucide-react";
import { useCallback, useEffect, useId, useState, type FormEvent } from "react";
import { api, ApiError, errorMessage } from "../../api/client";
import type {
  DramaticProfileView,
  EntityView,
  ProfileFieldKey,
  ProfileFields,
  ProfileRevision,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { cx } from "../../components/ui";
import { useReportDirty, type MarkDirty } from "../../lib/dirty";
import { formatDateTime } from "../../lib/time";
import { pad } from "./model";

export const PROFILE_FIELDS: {
  key: ProfileFieldKey;
  label: string;
  hint: string;
}[] = [
  {
    key: "role",
    label: "Função na história",
    hint: "Obrigatório. O que este personagem faz a história andar.",
  },
  {
    key: "wants",
    label: "O que quer",
    hint: "O desejo que move as cenas dele.",
  },
  {
    key: "fear_secret",
    label: "Medo ou segredo",
    hint: "O que ele esconde ou evita.",
  },
  {
    key: "contradiction",
    label: "Contradição",
    hint: "Onde o que ele diz e o que faz não batem.",
  },
  {
    key: "voice",
    label: "Voz e jeito de falar",
    hint: "Ritmo, palavras e tom das falas.",
  },
  {
    key: "relationships",
    label: "Relações",
    hint: "Quem precisa de quem, quem atrapalha quem.",
  },
  {
    key: "visual_note",
    label: "Como o visual comunica",
    hint: "Opcional. Cita a identidade e as aparências aprovadas; não as altera.",
  },
];

const EMPTY: ProfileFields = {
  role: "",
  wants: "",
  fear_secret: "",
  contradiction: "",
  voice: "",
  relationships: "",
  visual_note: "",
};

function who(name: string | null, kind: string | null) {
  return name ? `${name}${kind === "agent" ? " (agente)" : ""}` : "—";
}

function ProfileStatus({ view }: { view: DramaticProfileView }) {
  const { current, shown } = view;
  if (!current)
    return <span className="ws-badge ws-badge--gray">sem ficha</span>;
  if (!shown)
    return (
      <span className="ws-badge ws-badge--danger">
        revisão {current.revision} recusada · nenhuma aprovada
      </span>
    );
  const label =
    shown.status === "approved"
      ? `aprovada · revisão ${shown.revision}`
      : shown.status === "proposed"
        ? `proposta · revisão ${shown.revision} · aguarda decisão`
        : `revisão ${shown.revision} recusada`;
  if (view.shown_needs_review)
    return (
      <span className="ws-badge ws-badge--warn">
        {label} · precisa de revisão
      </span>
    );
  return (
    <span
      className={cx(
        "ws-badge",
        shown.status === "approved" ? "ws-badge--ok" : "ws-badge--purple",
      )}
    >
      {label}
    </span>
  );
}

export function DramaticProfile({
  entity,
  mark,
}: {
  entity: EntityView;
  mark: MarkDirty;
}) {
  const notify = useToast();
  const titleId = useId();
  const [view, setView] = useState<DramaticProfileView | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [draft, setDraft] = useState<ProfileFields>(EMPTY);
  const [draftNote, setDraftNote] = useState("");
  const [base, setBase] = useState<ProfileFields>(EMPTY);

  const adopt = useCallback((next: DramaticProfileView) => {
    setView(next);
    const fields = next.shown?.fields ?? EMPTY;
    setDraft(fields);
    setBase(fields);
    setDraftNote("");
  }, []);

  const load = useCallback(async () => {
    try {
      adopt(await api.dramaticProfile(entity.id));
      setLoadError(null);
    } catch (failure) {
      setLoadError(errorMessage(failure));
    }
  }, [adopt, entity.id]);

  // Recarrega quando o cadastro muda de revisão (é uma das fontes da ficha).
  useEffect(() => {
    void load();
  }, [load, entity.revision]);

  const dirty =
    PROFILE_FIELDS.some((f) => draft[f.key] !== base[f.key]) ||
    draftNote.trim() !== "";
  useReportDirty(mark, `profile-${entity.id}`, dirty);

  async function run(action: () => Promise<DramaticProfileView>, done: string) {
    setBusy(true);
    setError(null);
    try {
      adopt(await action());
      notify(done, "success");
      setNote("");
    } catch (failure) {
      setError(errorMessage(failure));
      // Fonte mudou ou revisão andou: relê para mostrar o estado de agora (o texto em edição é preservado).
      if (
        failure instanceof ApiError &&
        (failure.code === "profile_sources_changed" || failure.status === 409)
      ) {
        try {
          const fresh = await api.dramaticProfile(entity.id);
          setView(fresh);
        } catch {
          /* o erro original já está na tela */
        }
      }
    } finally {
      setBusy(false);
    }
  }

  function propose(
    fields: ProfileFields,
    proposeNote: string | null,
    done: string,
  ) {
    if (!view) return;
    const shown: ProfileRevision | null = view.shown;
    void run(
      () =>
        api.proposeDramaticProfile(entity.id, {
          expected_revision: view.current?.revision ?? 0,
          fields,
          sources_read: view.current_sources.map((s) => ({
            kind: s.kind,
            ref_id: s.ref_id,
            revision: s.revision,
            state: s.state,
            decision_id: s.decision_id,
          })),
          field_sources: shown?.field_sources ?? [],
          note: proposeNote,
        }),
      done,
    );
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!draft.role.trim()) {
      setError("Diga a função do personagem na história.");
      return;
    }
    const fields = Object.fromEntries(
      PROFILE_FIELDS.map((f) => [f.key, draft[f.key].trim()]),
    ) as ProfileFields;
    propose(
      fields,
      draftNote.trim() || null,
      "Ficha proposta. Ela fica aguardando a sua decisão.",
    );
  }

  if (loadError)
    return (
      <p className="field-error" data-testid="dramatic-profile-error">
        Ficha dramática: {loadError}
      </p>
    );
  if (!view)
    return <p className="muted small">Carregando a ficha dramática…</p>;

  const { current, shown } = view;
  const olderShown =
    !!shown && !!current && shown.revision !== current.revision;
  const decidable = current?.status === "proposed";

  return (
    <section
      className="ws-card dramatic-profile"
      aria-labelledby={titleId}
      data-testid="dramatic-profile"
    >
      <h3 className="ws-card__title" id={titleId}>
        <span>
          <UserRoundPen aria-hidden="true" size={16} /> Ficha dramática
        </span>
        <ProfileStatus view={view} />
      </h3>
      <p className="ws-meta-note">
        O que muda a escrita deste personagem. Fica ao lado do cadastro: não
        altera a identidade, as aparências, as imagens nem os roteiros.
      </p>

      {shown ? (
        <div data-testid="dramatic-profile-shown">
          <dl className="dramatic-profile__fields">
            {PROFILE_FIELDS.map((f) => (
              <div key={f.key} className="dramatic-profile__field">
                <dt className="ws-label">{f.label}</dt>
                <dd
                  className={cx("ws-content", !shown.fields[f.key] && "muted")}
                >
                  {shown.fields[f.key] || "não informado"}
                </dd>
              </div>
            ))}
          </dl>
          <p className="ws-meta-note" data-testid="dramatic-profile-meta">
            Revisão {shown.revision} · escrita por{" "}
            {who(shown.author, shown.author_kind)} em{" "}
            {formatDateTime(shown.created_at)} a partir de{" "}
            {shown.sources.length} fontes
            {shown.status === "approved" &&
              ` · aprovada por ${who(shown.decided_by, shown.decided_kind)} em ${formatDateTime(shown.decided_at!)}`}
            {shown.decision_note ? ` · nota: ${shown.decision_note}` : ""}
          </p>
          {olderShown && current && (
            <p
              className="ws-meta-note pipeline-warn"
              data-testid="dramatic-profile-older"
            >
              Mostrando a revisão {shown.revision} ({shown.status_label}). A
              revisão {current.revision}, mais nova, foi {current.status_label}
              {current.decided_by
                ? ` por ${who(current.decided_by, current.decided_kind)}`
                : ""}
              {current.decision_note ? ` (nota: ${current.decision_note})` : ""}{" "}
              — o texto dela fica no histórico.
            </p>
          )}
        </div>
      ) : (
        <p className="ws-hint" data-testid="dramatic-profile-empty">
          {current?.status === "rejected"
            ? "A última revisão da ficha foi recusada e não há outra aprovada."
            : "Ainda não há ficha dramática."}{" "}
          Escreva abaixo ou peça ao agente (pelo MCP, ele só propõe).
        </p>
      )}

      {view.shown_needs_review && shown && (
        <div
          className="ws-refs__warning"
          role="alert"
          data-testid="dramatic-profile-changes"
        >
          <TriangleAlert aria-hidden="true" size={13} />{" "}
          <strong>A revisão {shown.revision} precisa de revisão:</strong> fontes
          usadas por ela mudaram depois.
          <ul style={{ margin: "4px 0 4px 18px" }}>
            {view.shown_changes.map((c) => (
              <li key={`${c.kind}:${c.source_kind}:${c.ref_id}`}>
                {c.message}
              </li>
            ))}
          </ul>
          <button
            type="button"
            className="ws-btn ws-btn--outline ws-btn--sm"
            disabled={busy}
            onClick={() =>
              propose(
                shown.fields,
                `Mesmo texto da revisão ${shown.revision}, conferido com as fontes atuais.`,
                "Revisão nova registrada com as fontes atuais (aguarda decisão).",
              )
            }
          >
            Registrar revisão nova com as fontes atuais (texto da revisão{" "}
            {shown.revision})
          </button>{" "}
          <span className="ws-meta-note">
            Se o texto precisar mudar, ajuste-o abaixo e proponha.
          </span>
        </div>
      )}

      {decidable && current && (
        <div
          className="ws-inset"
          style={{ margin: "8px 0", fontSize: 12 }}
          data-testid="dramatic-profile-decide"
        >
          <label className="field">
            <span>Nota da decisão (opcional)</span>
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={1000}
            />
          </label>
          <div className="ws-media__actions" style={{ marginTop: 6 }}>
            {!view.needs_review && (
              <button
                type="button"
                className="ws-btn ws-btn--primary ws-btn--sm"
                disabled={busy}
                onClick={() =>
                  void run(
                    () =>
                      api.decideDramaticProfile(entity.id, {
                        expected_revision: current.revision,
                        decision: "approved",
                        note: note.trim() || null,
                      }),
                    "Ficha aprovada.",
                  )
                }
              >
                Aprovar a ficha (revisão {current.revision})
              </button>
            )}
            <button
              type="button"
              className="ws-btn ws-btn--outline ws-btn--sm"
              disabled={busy}
              onClick={() =>
                void run(
                  () =>
                    api.decideDramaticProfile(entity.id, {
                      expected_revision: current.revision,
                      decision: "rejected",
                      note: note.trim() || null,
                    }),
                  "Revisão da ficha recusada.",
                )
              }
            >
              Recusar
            </button>
          </div>
          {view.needs_review && (
            <p className="ws-meta-note">
              Aprovar fica disponível depois de registrar a revisão com as
              fontes atuais.
            </p>
          )}
        </div>
      )}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}

      <details
        className="ws-fold"
        open={!shown || dirty || undefined}
        data-testid="dramatic-profile-form"
      >
        <summary>
          <span>
            {shown
              ? "Ajustar a ficha (propõe uma revisão nova)"
              : "Escrever a ficha"}
          </span>
        </summary>
        <form
          className="ws-fold__content dramatic-profile__form"
          onSubmit={submit}
        >
          {PROFILE_FIELDS.map((f) => (
            <div key={f.key} className="field">
              <label className="field__label" htmlFor={`${titleId}-${f.key}`}>
                {f.label}
              </label>
              <textarea
                id={`${titleId}-${f.key}`}
                aria-describedby={`${titleId}-${f.key}-hint`}
                value={draft[f.key]}
                onChange={(e) =>
                  setDraft({ ...draft, [f.key]: e.target.value })
                }
                rows={2}
                maxLength={f.key === "role" ? 600 : 1000}
                required={f.key === "role"}
              />
              <small
                className="field__hint small"
                id={`${titleId}-${f.key}-hint`}
              >
                {f.hint}
              </small>
            </div>
          ))}
          <label className="field">
            <span>Nota de quem escreve (opcional)</span>
            <input
              value={draftNote}
              onChange={(e) => setDraftNote(e.target.value)}
              maxLength={1000}
            />
          </label>
          <p className="ws-meta-note">
            Propor não aprova: a revisão fica proposta até a decisão. A tela
            envia as versões das fontes que leu; se alguma mudou, nada é gravado
            e a ficha é relida.
          </p>
          <button
            type="submit"
            className="ws-btn ws-btn--primary ws-btn--sm"
            disabled={busy}
          >
            Propor esta revisão
          </button>
        </form>
      </details>

      <details className="ws-fold" data-testid="dramatic-profile-sources">
        <summary>
          <span>
            {shown
              ? `Fontes da revisão ${shown.revision} (versões conferidas)`
              : "Fontes de agora"}
          </span>
          <span className="ws-badge ws-badge--gray">
            {(shown?.sources ?? view.current_sources).length} fontes
          </span>
        </summary>
        <div className="ws-fold__content">
          {shown && shown.field_sources.length > 0 && (
            <table className="ws-mini-table" style={{ marginBottom: 10 }}>
              <thead>
                <tr>
                  <th>Campo</th>
                  <th>Cenas</th>
                  <th>Nota</th>
                </tr>
              </thead>
              <tbody>
                {shown.field_sources.map((s, i) => (
                  <tr key={`${s.field}-${i}`}>
                    <td className="dramatic-profile__field-name">
                      {PROFILE_FIELDS.find((f) => f.key === s.field)?.label ??
                        s.field}
                    </td>
                    <td className="mono">
                      {s.positions.map(pad).join(", ") || "—"}
                    </td>
                    <td>{s.note ?? ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <ul className="ws-list dramatic-profile__sources">
            {(shown?.sources ?? view.current_sources).map((s) => (
              <li key={`${s.kind}:${s.ref_id}`} className="ws-meta-note">
                {s.label} · rev. {s.revision} ·{" "}
                <span
                  className={cx(
                    s.state &&
                      !["approved", "synopsis_ok", "registrado"].includes(
                        s.state,
                      ) &&
                      "pipeline-warn",
                  )}
                >
                  {s.state_label ?? "estado não registrado"}
                </span>
              </li>
            ))}
          </ul>
          {shown?.note && (
            <p className="ws-meta-note">Nota de quem escreveu: {shown.note}</p>
          )}
        </div>
      </details>

      {view.revisions.length > 0 && (
        <details className="ws-fold" data-testid="dramatic-profile-history">
          <summary>
            <span>Histórico da ficha ({view.revisions.length})</span>
          </summary>
          <div className="ws-fold__content">
            <ol className="ws-list">
              {view.revisions.map((r) => (
                <li
                  key={r.revision}
                  className={cx(
                    "ws-rev",
                    r.status === "approved" && "ws-rev--current",
                  )}
                >
                  <div className="ws-rev__head">
                    <span>
                      Revisão {r.revision} · {r.status_label}
                      {r.status === "proposed" &&
                        current &&
                        r.revision < current.revision &&
                        ` (sem decisão; substituída pela revisão ${current.revision})`}
                    </span>
                    <span className="ws-meta-note">
                      {formatDateTime(r.created_at)}
                    </span>
                  </div>
                  <div className="ws-meta-note">
                    Escrita por {who(r.author, r.author_kind)}
                    {r.decided_by
                      ? ` · decidida por ${who(r.decided_by, r.decided_kind)} em ${formatDateTime(r.decided_at!)}`
                      : ""}
                    {r.decision_note ? ` · nota: ${r.decision_note}` : ""}
                  </div>
                  <div className="ws-meta-note">Função: {r.fields.role}</div>
                </li>
              ))}
            </ol>
          </div>
        </details>
      )}
    </section>
  );
}
