// Ficha do influencer (F2-26, MVP1). Pessoa adulta fictícia com traço absurdo-marca, ligada a um personagem da
// Biblioteca. A aparência NÃO é copiada: a ficha aponta a aparência (variante), a imagem-mestra e as vistas
// aprovadas da Biblioteca, e o servidor guarda a revisão/estado de cada uma. Gravar cria uma revisão em rascunho;
// aprovar exige as fontes iguais e aprovadas e os campos essenciais. Nada é gerado nem enviado.
import { CircleCheck, ExternalLink, TriangleAlert, UserRoundCheck } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState, type FormEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type {
  InfluencerFields,
  InfluencerLook,
  InfluencerProfileView,
  InfluencerReferenceOption,
  InfluencerViewKind,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/time";
import { NavLink, paths, useLeaveGuard } from "../../navigation";
import { LibraryImage, ProfileBadge, VIEW_LABELS, who } from "./shared";
import { AgentProfileRequest } from "./AgentProfileRequest";

type TextKey = Exclude<keyof InfluencerFields, "catchphrases">;

const GROUPS: { title: string; hint?: string; fields: { key: TextKey; label: string; hint?: string; long?: boolean; required?: boolean }[] }[] = [
  {
    title: "Persona",
    fields: [
      { key: "handle", label: "@ do perfil" },
      { key: "adult_age", label: "Faixa adulta declarada", hint: "ex.: uns 35 anos", required: true },
      { key: "persona", label: "Quem é (personalidade em poucos traços)", long: true, required: true },
      { key: "niche", label: "Nicho", required: true },
      { key: "language", label: "Idioma e sotaque" },
      { key: "limits", label: "Limites do personagem", hint: "o que ele nunca faz", long: true },
      { key: "disclosure", label: "Indicação de personagem virtual (IA)", required: true },
    ],
  },
  {
    title: "Assinaturas",
    fields: [
      { key: "signature_dance", label: "Dança-assinatura", long: true },
      { key: "recurring_bit", label: "“Coisa maluca” recorrente", long: true },
    ],
  },
  {
    title: "Pessoa",
    hint: "O que conferir em cada resultado. Quem vai à geração continua sendo a identidade e as imagens aprovadas da Biblioteca.",
    fields: [
      { key: "signature_trait", label: "Traço absurdo-marca", hint: "reconhecível em meio segundo", required: true },
      { key: "face", label: "Rosto", required: true },
      { key: "hair", label: "Cabelo", required: true },
      { key: "beard", label: "Barba ou bigode" },
      { key: "skin", label: "Pele", required: true },
      { key: "body", label: "Corpo", required: true },
    ],
  },
  {
    title: "Voz (opcional)",
    hint: "Sem voz aprovada, post sem fala continua valendo. Não clonar voz sem direito.",
    fields: [
      { key: "voice", label: "Voz", hint: "descrição ou preset" },
      { key: "voice_rights", label: "Origem e consentimento da voz" },
    ],
  },
];

const EMPTY: InfluencerFields = {
  handle: "", adult_age: "", persona: "", niche: "", language: "português do Brasil", catchphrases: [],
  signature_dance: "", recurring_bit: "", limits: "", face: "", hair: "", beard: "", skin: "", body: "",
  signature_trait: "", voice: "", voice_rights: "", disclosure: "Personagem virtual criado com IA.",
}; // prettier-ignore
const EMPTY_LOOK: InfluencerLook = { variant_id: null, master_reference_id: null, views: [] };
const VIEW_CHOICES: InfluencerViewKind[] = ["frente", "tres_quartos", "perfil", "corpo_inteiro", "outra"];

/** `onView`: a página acompanha a ficha lida/gravada (o cabeçalho mostra o status sem pedir de novo ao servidor). */
export function InfluencerProfile({ projectId, entityId, onView }: { projectId: string; entityId: string; onView?: (view: InfluencerProfileView) => void }) {
  const notify = useToast();
  const titleId = useId();
  const [view, setView] = useState<InfluencerProfileView | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fields, setFields] = useState<InfluencerFields>(EMPTY);
  const [lines, setLines] = useState<[string, string, string]>(["", "", ""]);
  const [look, setLook] = useState<InfluencerLook>(EMPTY_LOOK);
  const [base, setBase] = useState<{ fields: InfluencerFields; look: InfluencerLook }>({ fields: EMPTY, look: EMPTY_LOOK });
  const [decisionNote, setDecisionNote] = useState("");

  const adopt = useCallback((next: InfluencerProfileView) => {
    setView(next);
    const shown = next.shown ?? next.current;
    const nextFields = shown?.fields ?? EMPTY;
    const nextLook = shown?.look ?? EMPTY_LOOK;
    setFields(nextFields);
    setLines([nextFields.catchphrases[0] ?? "", nextFields.catchphrases[1] ?? "", nextFields.catchphrases[2] ?? ""]);
    setLook(nextLook);
    setBase({ fields: nextFields, look: nextLook });
  }, []);

  const load = useCallback(async () => {
    try {
      adopt(await api.influencerProfile(entityId));
      setLoadError(null);
    } catch (failure) {
      setLoadError(errorMessage(failure));
    }
  }, [adopt, entityId]);

  useEffect(() => {
    void load();
  }, [load]);
  const reportView = useRef(onView);
  reportView.current = onView;
  useEffect(() => {
    if (view) reportView.current?.(view);
  }, [view]);

  const draftFields: InfluencerFields = { ...fields, catchphrases: lines.map((l) => l.trim()).filter(Boolean) };
  // Mesma ordem de chaves (o rascunho parte da revisão lida): a comparação por JSON basta.
  const dirty = !!view && (JSON.stringify(draftFields) !== JSON.stringify(base.fields) || JSON.stringify(look) !== JSON.stringify(base.look));
  useLeaveGuard(dirty);

  async function run(action: () => Promise<InfluencerProfileView>, done: string) {
    setBusy(true);
    setError(null);
    try {
      adopt(await action());
      setDecisionNote("");
      notify(done, "success");
    } catch (failure) {
      setError(errorMessage(failure));
      if (failure instanceof ApiError && (failure.code === "profile_sources_changed" || failure.status === 409)) {
        try {
          setView(await api.influencerProfile(entityId)); // relê a Biblioteca; o texto em edição fica
        } catch {
          /* o erro original já está na tela */
        }
      }
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!view) return;
    const o = view.options;
    void run(
      () =>
        api.saveInfluencerProfile(entityId, {
          expected_revision: view.current?.revision ?? 0,
          fields: draftFields,
          look,
          sources_read: [
            { kind: "identidade", ref_id: entityId, revision: o.entity_revision, state: o.entity_state, decision_id: o.entity_decision_id },
            ...o.variants.map((v) => ({ kind: "aparencia" as const, ref_id: v.id, revision: v.revision, state: v.state, decision_id: v.decision_id })),
            ...o.references.map((r) => ({ kind: "imagem" as const, ref_id: r.id, revision: r.revision, state: r.state, decision_id: r.decision_id })),
          ],
        }),
      "Revisão gravada em rascunho. Ela vale para posts depois de aprovada.",
    );
  }

  if (loadError)
    return (
      <Callout tone="error" title="Não foi possível abrir a ficha." role="alert">
        <p>{loadError} — <NavLink to={paths.libraryItem(projectId, entityId)}>Conferir cadastro na Biblioteca</NavLink>.</p>
      </Callout>
    );
  if (!view) return <p className="page-loading">Carregando a ficha…</p>;

  const { current, shown, options } = view;
  const approvalReason = busy ? "Aguarde a operação em andamento." : dirty ? "Grave as alterações antes de aprovar a ficha." : view.approval_blockers.join(" ");
  const refs = options.references.filter((r) => (r.variant_id ?? null) === (look.variant_id ?? null));
  const byId = new Map(options.references.map((r) => [r.id, r]));
  const referenceImages = refs.filter(r => r.asset.availability === "available").map(r => ({ src: urls.asset(r.asset.id), alt: r.caption || `Imagem de ${view.entity_name}`, caption: `${view.entity_name} · ${r.caption || "referência"} · Biblioteca` }));
  const shownImages = shown ? [shown.look.master_reference_id, ...shown.look.views.map(v => v.reference_id)].flatMap((refId, index) => {
    const ref = refId ? byId.get(refId) : null;
    if (!ref || ref.asset.availability !== "available") return [];
    const label = index === 0 ? "Imagem-mestra" : VIEW_LABELS[shown.look.views[index - 1]!.view];
    return [{ src: urls.asset(ref.asset.id), alt: label, caption: `${view.entity_name} · ${label} · ficha rev. ${shown.revision}` }];
  }) : [];
  const pickView = (ref: InfluencerReferenceOption, kind: InfluencerViewKind | "") => {
    const rest = look.views.filter((v) => v.reference_id !== ref.id);
    setLook({ ...look, views: kind ? [...rest, { reference_id: ref.id, view: kind }] : rest });
  };

  return (
    <section className="card influencer-profile" aria-labelledby={titleId} data-testid="influencer-profile">
      <header className="influencer-profile__head">
        <h2 id={titleId}>
          <UserRoundCheck aria-hidden="true" size={18} /> Ficha de {view.entity_name}
        </h2>
        <ProfileBadge view={view} />
        <NavLink to={paths.libraryImage(projectId, entityId, look.master_reference_id)} className="btn btn--secondary btn--sm">
          Ver imagem na Biblioteca
        </NavLink>
      </header>
      <AgentProfileRequest entityId={entityId} onProposed={() => {
        if (dirty) {
          void api.influencerProfile(entityId).then(setView).catch((failure: unknown) => setError(errorMessage(failure)));
        } else {
          void load();
        }
      }} />

      {view.shown_needs_review && shown && (
        <div className="ws-refs__warning" role="alert" data-testid="influencer-profile-changes">
          <TriangleAlert aria-hidden="true" size={13} /> <strong>A revisão {shown.revision} precisa de revisão:</strong> a Biblioteca mudou
          depois dela. Os posts que a usam deixam de estar prontos; nenhum rosto é trocado sozinho.
          <ul>
            {view.shown_changes.map((c) => (
              <li key={`${c.source_kind}:${c.ref_id}`}>{c.message}</li>
            ))}
          </ul>
          Grave uma revisão nova (abaixo) com a Biblioteca de agora.
        </div>
      )}

      {current?.status === "approved" && (
        <p className="influencer-approved" data-testid="influencer-profile-approved">
          <CircleCheck aria-hidden="true" size={16} /> Revisão {current.revision} aprovada
          {current.decided_by ? ` por ${who(current.decided_by, current.decided_kind)}` : ""}
          {current.decided_at ? ` em ${formatDateTime(current.decided_at)}` : ""}. Os posts e vídeos novos usam esta revisão.
        </p>
      )}
      {current?.status === "draft" && (
        <div className="ws-inset influencer-decide" data-testid="influencer-profile-decide">
          <p className="ws-meta-note">
            Revisão {current.revision} em rascunho, gravada por {who(current.author, current.author_kind)} em {formatDateTime(current.created_at)}.
          </p>
          {view.approval_blockers.length > 0 ? (
            <div data-testid="influencer-profile-blockers">
              <strong>Para aprovar falta:</strong>
              <ul>
                {view.approval_blockers.map((b) => (
                  <li key={b}>{b}</li>
                ))}
              </ul>
            <p><NavLink to={paths.libraryItem(projectId, entityId)}>Conferir cadastro e imagens na Biblioteca</NavLink>; complete os campos da ficha abaixo antes de gravar.</p>
            </div>
          ) : (
            <p className="ws-meta-note">Fontes conferidas e aprovadas na Biblioteca; campos essenciais preenchidos.</p>
          )}
          <label className="field">
            <span className="field__label">Nota da decisão (opcional)</span>
            <input value={decisionNote} onChange={(e) => setDecisionNote(e.target.value)} maxLength={1000} />
          </label>
          <div className="button-row">
            <Button
              variant="approve"
              size="sm"
              disabled={busy || view.approval_blockers.length > 0 || dirty}
              aria-describedby={approvalReason ? `${titleId}-approval-reason` : undefined}
              onClick={() =>
                void run(
                  () => api.decideInfluencerProfile(entityId, { expected_revision: current.revision, decision: "approved", note: decisionNote.trim() || null }),
                  "Ficha aprovada: os posts podem usar esta revisão.",
                )
              }
            >
              Aprovar ficha (revisão {current.revision})
            </Button>
            {approvalReason && <span id={`${titleId}-approval-reason`} className="field__hint">{approvalReason}</span>}
            <Button
              variant="ghost"
              size="sm"
              disabled={busy}
              onClick={() =>
                void run(
                  () => api.decideInfluencerProfile(entityId, { expected_revision: current.revision, decision: "rejected", note: decisionNote.trim() || null }),
                  "Revisão recusada.",
                )
              }
            >
              Recusar
            </Button>
          </div>
          {dirty && <p className="ws-meta-note">Há alterações não gravadas: grave a revisão antes de aprovar.</p>}
        </div>
      )}
      {error && (
        <p className="field-error" role="alert">
          {error} — <NavLink to={paths.libraryItem(projectId, entityId)}>Conferir fontes na Biblioteca</NavLink> ou corrija os campos abaixo e grave a revisão.
        </p>
      )}

      <form className="influencer-profile__form" onSubmit={submit}>
        <fieldset className="influencer-look" aria-describedby={`${titleId}-look`}>
          <legend>Aparência travada</legend>
          <p className="field__hint small" id={`${titleId}-look`}>
            Imagens da Biblioteca deste personagem (revisão {options.entity_revision} do cadastro, {options.entity_state_label}). Escolha a
            imagem-mestra e marque as vistas. Para trocar ou aprovar imagens, use a{" "}
            <NavLink to={paths.libraryItem(projectId, entityId, "imagens")}>
              Biblioteca <ExternalLink aria-hidden="true" size={12} />
            </NavLink>
            .
          </p>
          <label className="field field--narrow">
            <span className="field__label">Aparência</span>
            <select
              value={look.variant_id ?? ""}
              onChange={(e) => setLook({ variant_id: e.target.value || null, master_reference_id: null, views: [] })}
            >
              <option value="">Principal</option>
              {options.variants.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name} ({v.state_label})
                </option>
              ))}
            </select>
          </label>
          {refs.length === 0 ? (
            <p className="ws-hint" data-testid="influencer-look-empty">
              Esta aparência ainda não tem imagens na Biblioteca. <NavLink to={paths.libraryItem(projectId, entityId, "imagens")}>Adicionar imagens</NavLink>.
            </p>
          ) : (
            <ul className="influencer-refs" data-testid="influencer-look-refs">
              {refs.map((r) => (
                <li key={r.id} className={cx("influencer-ref", look.master_reference_id === r.id && "is-master")}>
                  <LibraryImage asset={r.asset} alt={r.caption || "Imagem do personagem"} images={referenceImages} />
                  <span className="influencer-ref__caption">{r.caption || "sem legenda"}</span>
                  <span className={cx("ws-badge", r.state === "approved" ? "ws-badge--ok" : "ws-badge--warn")}>{r.state_label}</span>
                  <label className="influencer-ref__choice">
                    <input
                      type="radio"
                      name={`${titleId}-master`}
                      checked={look.master_reference_id === r.id}
                      onChange={() => setLook({ ...look, master_reference_id: r.id })}
                    />{" "}
                    Imagem-mestra
                  </label>
                  <label className="influencer-ref__choice">
                    <select
                      aria-label={`Vista de ${r.caption || "imagem"}`}
                      value={look.views.find((v) => v.reference_id === r.id)?.view ?? ""}
                      onChange={(e) => pickView(r, e.target.value as InfluencerViewKind | "")}
                    >
                      <option value="">sem vista</option>
                      {VIEW_CHOICES.map((k) => (
                        <option key={k} value={k}>
                          {VIEW_LABELS[k]}
                        </option>
                      ))}
                    </select>
                  </label>
                </li>
              ))}
            </ul>
          )}
        </fieldset>

        <div className="influencer-profile__fields">
          {GROUPS.map((group) => (
            <fieldset key={group.title} className="influencer-group">
              <legend>{group.title}</legend>
              {group.hint && <p className="field__hint small">{group.hint}</p>}
              {group.fields.map((f) => (
                <label key={f.key} className="field">
                  <span className="field__label">
                    {f.label}
                    {f.required && <span className="field__hint"> · para aprovar</span>}
                  </span>
                  {f.long ? (
                    <textarea rows={2} value={fields[f.key]} maxLength={1500} onChange={(e) => setFields({ ...fields, [f.key]: e.target.value })} />
                  ) : (
                    <input value={fields[f.key]} maxLength={600} onChange={(e) => setFields({ ...fields, [f.key]: e.target.value })} />
                  )}
                  {f.hint && <small className="field__hint small">{f.hint}</small>}
                </label>
              ))}
              {group.title === "Persona" && (
                <div className="influencer-phrases">
                  <span className="field__label">
                    3 bordões <span className="field__hint"> · para aprovar</span>
                  </span>
                  {lines.map((line, i) => (
                    <input
                      key={i}
                      aria-label={`Bordão ${i + 1}`}
                      value={line}
                      maxLength={200}
                      onChange={(e) => {
                        const next = [...lines] as [string, string, string];
                        next[i] = e.target.value;
                        setLines(next);
                      }}
                    />
                  ))}
                </div>
              )}
            </fieldset>
          ))}
          <p className="ws-meta-note">
            Gravar cria uma revisão nova em rascunho (a anterior fica no histórico). A tela envia as versões da Biblioteca que leu; se algo
            mudou, nada é gravado e a ficha é relida.
          </p>
          <div className="button-row">
            {/* Sem edição, gravar só faz sentido para registrar a Biblioteca de agora (fonte mudou). */}
            <Button type="submit" variant="primary" disabled={busy || (!dirty && !view.needs_review)}>
              Gravar revisão (rascunho)
            </Button>
          </div>
        </div>
      </form>

      {shown && (
        <div className="influencer-grid" data-testid="influencer-profile-grid">
          <h3>Grade da revisão {shown.revision}</h3>
          <ul className="influencer-refs influencer-refs--compact">
            {[
              ...(shown.look.master_reference_id ? [{ id: shown.look.master_reference_id, label: "Imagem-mestra" }] : []),
              ...shown.look.views.map((v) => ({ id: v.reference_id, label: VIEW_LABELS[v.view] })),
            ].map((item) => (
              <li key={`${item.label}-${item.id}`} className="influencer-ref">
                <LibraryImage asset={byId.get(item.id)?.asset} alt={item.label} images={shownImages} />
                <span className="influencer-ref__caption">{item.label}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {view.revisions.length > 0 && (
        <details className="ws-fold" data-testid="influencer-profile-history">
          <summary>
            <span>Histórico da ficha ({view.revisions.length})</span>
          </summary>
          <div className="ws-fold__content">
            <ol className="ws-list">
              {view.revisions.map((r) => (
                <li key={r.revision} className={cx("ws-rev", r.status === "approved" && "ws-rev--current")}>
                  <div className="ws-rev__head">
                    <span>
                      Revisão {r.revision} · {r.status_label}
                    </span>
                    <span className="ws-meta-note">{formatDateTime(r.created_at)}</span>
                  </div>
                  <div className="ws-meta-note">
                    Gravada por {who(r.author, r.author_kind)}
                    {r.decided_by ? ` · decidida por ${who(r.decided_by, r.decided_kind)} em ${formatDateTime(r.decided_at!)}` : ""}
                    {r.decision_note ? ` · nota: ${r.decision_note}` : ""}
                  </div>
                  <div className="ws-meta-note">
                    Fontes: {r.sources.map((s) => `${s.label} rev. ${s.revision} (${s.state_label ?? "—"})`).join(" · ")}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </details>
      )}
    </section>
  );
}
