// Roteiro autoral (obra sem vídeo): a fonte da verdade da história (D-P3). Escrever a história e as cenas, propor a
// revisão (com as fontes lidas da Biblioteca), aprovar ou recusar. Aprovar materializa cenas, falas, itens e roteiros
// de produção em rascunho; a aprovação decide as cenas e as falas daquela revisão (D-P2), não a Biblioteca, os
// roteiros de produção, a geração nem os resultados. Dividir e unir cenas acontecem aqui, como rascunho de revisão.
import {
  BookOpenText,
  Check,
  ChevronDown,
  ChevronUp,
  Plus,
  RefreshCw,
  Scissors,
  Send,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type {
  AuthoredItemRef,
  AuthoredLine,
  AuthoredScene,
  AuthoredScriptView,
  AuthoredStory,
  EntityView,
} from "../../api/types";
import { Button, Callout, cx } from "../../components/ui";
import {
  formatDateTime,
  formatSeconds,
  formatSecondsInput,
  parseTimeToUs,
} from "../../lib/time";
import { speechBudget } from "../../lib/speechBudget";
import {
  S,
  emptyScene,
  emptyStory,
  mergeWithNext,
  type MergeChoice,
  type MergeConflict,
  sceneLabel,
  splitScene,
  totalUs,
  validateDraft,
} from "./authoredDraft";

interface Props {
  projectId: string;
  /** Cena a dividir, quando o Estúdio manda para cá (“Dividir no Roteiro autoral”). */
  splitKey?: string;
  onMaterialized?: () => void;
  onSpeechRateSaved?: () => void;
}

const STATUS_TONE: Record<string, string> = {
  proposed: "purple",
  approved: "ok",
  rejected: "danger",
};

function fromRevision(view: AuthoredScriptView | null): {
  story: AuthoredStory;
  scenes: AuthoredScene[];
} {
  // A mostrada (a mais nova, ou a aprovada quando a mais nova foi recusada); sem nenhuma aprovada, a recusada mesmo,
  // para a pessoa ajustar e propor de novo sem redigitar tudo.
  const base = view?.shown ?? view?.current ?? null;
  if (!base) return { story: emptyStory(), scenes: [] };
  // derived_from só vale na revisão em que a cena nasceu de outra: não é carregado para a próxima.
  return {
    story: base.story,
    scenes: base.scenes.map((s) => ({ ...s, derived_from: [] })),
  };
}

function TimeField({
  label,
  value,
  onChange,
  testId,
}: {
  label: string;
  value: number;
  onChange: (us: number) => void;
  testId?: string;
}) {
  const [text, setText] = useState(formatSecondsInput(value));
  useEffect(() => setText(formatSecondsInput(value)), [value]);
  return (
    <label className="field field--compact">
      <span>{label}</span>
      <input
        value={text}
        inputMode="decimal"
        data-testid={testId}
        onChange={(event) => setText(event.target.value)}
        onBlur={() => {
          const us = parseTimeToUs(text);
          if (us === null) setText(formatSecondsInput(value));
          else onChange(us);
        }}
      />
    </label>
  );
}

function ItemPicker({
  label,
  entities,
  value,
  onChange,
}: {
  label: string;
  entities: EntityView[];
  value: AuthoredItemRef[];
  onChange: (v: AuthoredItemRef[]) => void;
}) {
  const chosen = new Map(value.map((v) => [v.entity_id, v.variant_id ?? null]));
  return (
    <fieldset className="authored-picker">
      <legend>{label}</legend>
      {entities.length === 0 && (
        <p className="ws-hint">Nenhum item deste tipo na Biblioteca ainda.</p>
      )}
      {entities.map((e) => (
        <div key={e.id} className="authored-picker__row">
          <label>
            <input
              type="checkbox"
              checked={chosen.has(e.id)}
              onChange={(event) =>
                onChange(
                  event.target.checked
                    ? [...value, { entity_id: e.id, variant_id: null }]
                    : value.filter((v) => v.entity_id !== e.id),
                )
              }
            />{" "}
            {e.name}
            {e.review.state !== "approved" && (
              <span className="ws-table__sub"> (rascunho na Biblioteca)</span>
            )}
          </label>
          {chosen.has(e.id) && e.variants.length > 0 && (
            <select
              aria-label={`Aparência de ${e.name}`}
              value={chosen.get(e.id) ?? ""}
              onChange={(event) =>
                onChange(
                  value.map((v) =>
                    v.entity_id === e.id
                      ? { ...v, variant_id: event.target.value || null }
                      : v,
                  ),
                )
              }
            >
              <option value="">Aparência principal</option>
              {e.variants.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name}
                </option>
              ))}
            </select>
          )}
        </div>
      ))}
    </fieldset>
  );
}

const CHOICE_LABEL: Record<MergeChoice, string> = {
  a: "Manter o da cena de cima",
  b: "Manter o da cena de baixo",
  ambos: "Manter os dois, em sequência",
};

/** Conflitos da união (AF2): cada um exige uma escolha explícita; nada vem escolhido. As duas cenas continuam como
 * estão até “Confirmar a união”. */
function MergePanel({
  conflicts,
  choices,
  describe,
  onChoose,
  onCancel,
  onConfirm,
}: {
  conflicts: MergeConflict[];
  choices: Record<string, MergeChoice>;
  describe: (value: string) => string;
  onChoose: (id: string, choice: MergeChoice) => void;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const shown = (c: MergeConflict, value: string) =>
    c.kind === "cenario" || c.kind === "aparencia" ? describe(value) : value;
  const missing = conflicts.filter((c) => !choices[c.id]).length;
  return (
    <div
      className="authored-merge"
      role="group"
      aria-label="Decidir a união das cenas"
      data-testid="authored-merge"
    >
      <p>
        <strong>Unir estas cenas pede {conflicts.length} decisão(ões).</strong>{" "}
        O que é compatível já fica: textos somados, a passagem do meio, elenco e
        objetos unidos, falas deslocadas. As duas cenas continuam como estão até
        você confirmar.
      </p>
      {conflicts.map((c) => (
        <fieldset
          key={c.id}
          className="authored-picker"
          data-testid="authored-merge-conflict"
        >
          <legend>
            {c.label}
            {c.entity_id && c.kind === "atuacao"
              ? ` de ${describe(`${c.entity_id}|`).replace(/ \(aparência principal\)$/, "")}`
              : ""}
          </legend>
          <p className="ws-hint">
            De cima: “{shown(c, c.a)}” · De baixo: “{shown(c, c.b)}”
          </p>
          {c.options.map((option) => (
            <label key={option} className="authored-picker__row">
              <input
                type="radio"
                name={`uniao-${c.id}`}
                checked={choices[c.id] === option}
                onChange={() => onChoose(c.id, option)}
              />{" "}
              {CHOICE_LABEL[option]}
            </label>
          ))}
        </fieldset>
      ))}
      <div className="authored-scene__tools">
        <Button
          size="sm"
          variant="primary"
          disabled={missing > 0}
          onClick={onConfirm}
        >
          Confirmar a união{missing > 0 ? ` (faltam ${missing})` : ""}
        </Button>
        <Button size="sm" onClick={onCancel}>
          Cancelar
        </Button>
      </div>
    </div>
  );
}

export function AuthoredScript({ projectId, splitKey, onMaterialized, onSpeechRateSaved }: Props) {
  const [view, setView] = useState<AuthoredScriptView | null>(null);
  const [entities, setEntities] = useState<EntityView[]>([]);
  const [story, setStory] = useState<AuthoredStory>(emptyStory());
  const [scenes, setScenes] = useState<AuthoredScene[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  const [crossing, setCrossing] = useState<{
    scene: number;
    lines: number[];
  } | null>(null);
  const [splitAt, setSplitAt] = useState<Record<number, number>>({});
  // União com conflitos (AF2): as duas cenas ficam como estão até a pessoa escolher cada conflito. As escolhas valem
  // só para o par e o conteúdo apresentados (AF2-F): `pair` guarda o par como estava ao abrir o painel.
  const [merging, setMerging] = useState<{
    index: number;
    pair: string;
    conflicts: MergeConflict[];
    choices: Record<string, MergeChoice>;
  } | null>(null);
  const [mergeCancelled, setMergeCancelled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [rateInput, setRateInput] = useState("2.5");
  const [savingRate, setSavingRate] = useState(false);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.all([api.authoredScript(projectId), api.getLibrary(projectId)])
      .then(([script, library]) => {
        if (!alive) return;
        setView(script);
        setRateInput(String(script.speech_rate));
        setEntities(library.entities);
        const draft = fromRevision(script);
        setStory(draft.story);
        setScenes(draft.scenes);
        const index = splitKey
          ? draft.scenes.findIndex((s) => s.key === splitKey)
          : -1;
        if (index >= 0) setOpen(index);
      })
      .catch((failure) => alive && setError(errorMessage(failure)));
    return () => {
      alive = false;
    };
  }, [projectId, splitKey]);

  const characters = entities.filter((e) => e.kind === "character");
  const settings = entities.filter((e) => e.kind === "setting");
  const props = entities.filter((e) => e.kind === "prop");
  const names = useMemo(
    () => new Map(entities.map((e) => [e.id, e.name])),
    [entities],
  );
  /** "item|aparência" → “Nome (aparência)”, para mostrar os conflitos da união. */
  const describeRef = (value: string) => {
    const [entityId, variantId] = value.split("|");
    const entity = entities.find((e) => e.id === entityId);
    const variant = entity?.variants.find((v) => v.id === variantId);
    return `${entity?.name ?? entityId} (${variant?.name ?? "aparência principal"})`;
  };
  const problems = useMemo(() => validateDraft(story, scenes), [story, scenes]);
  const total = totalUs(scenes);
  const current = view?.current ?? null;
  const pending = current?.status === "proposed";
  // AF1: a revisão MOSTRADA (a mais nova, ou a aprovada anterior quando a mais nova foi recusada) tem validade própria,
  // conferida pelas fontes dela; a mais nova, pelas dela. Sem mostrada (nenhuma aprovada e a mais nova recusada), vale
  // a mais nova.
  const shown = view?.shown ?? current;
  const shownIsCurrent =
    !view?.shown || view.shown.revision === current?.revision;
  const shownStale = shownIsCurrent
    ? !!view?.needs_review
    : !!view?.shown_needs_review;
  const shownChanges =
    (shownIsCurrent ? view?.changes : view?.shown_changes) ?? [];
  // EA1: aprovação atualizada (mesma revisão, agora aprovada) é aviso; não pede revisão nem renovação.
  const shownUpdates =
    (shownIsCurrent ? view?.approval_updates : view?.shown_approval_updates) ??
    [];
  // Item ou aparência retirados: renovar com o mesmo texto seria recusado (o item não existe mais).
  const shownRemoved = shownChanges.some((c) => c.kind === "retirado");
  // A revisão aprovada (a que a Esteira segue), quando não é a mostrada.
  const followed =
    view?.approved && view.approved.revision !== shown?.revision
      ? view.approved
      : null;
  const followedStale = !!followed && !!view?.approved_needs_review;
  const citing = (refId: string) =>
    (shown?.scenes ?? [])
      .filter((s) =>
        [...s.cast, ...s.props, ...(s.setting ? [s.setting] : [])].some(
          (r) => r.entity_id === refId || r.variant_id === refId,
        ),
      )
      .map((s) => s.key)
      .filter((k): k is string => !!k);

  const pairOf = (list: AuthoredScene[], index: number) =>
    JSON.stringify([list[index] ?? null, list[index + 1] ?? null]);
  const edit = (next: AuthoredScene[]) => {
    setScenes(next);
    setDirty(true);
    // AF2-F: qualquer mudança nas cenas (editar, mover, tirar, dividir, acrescentar) cancela a união pendente. As
    // escolhas foram feitas sobre o conteúdo apresentado; a pessoa reabre e decide sobre o conteúdo atual.
    if (merging) {
      setMerging(null);
      setMergeCancelled(true);
    }
  };
  const openMerge = (index: number) => {
    const result = mergeWithNext(scenes, index);
    setCrossing(null);
    setMergeCancelled(false);
    if (result.pending.length) {
      setMerging({
        index,
        pair: pairOf(scenes, index),
        conflicts: result.pending,
        choices: {},
      });
    } else {
      setMerging(null);
      edit(result.scenes);
    }
  };
  const confirmMerge = () => {
    if (!merging) return;
    // Defesa extra: o par atual precisa ser exatamente o apresentado; senão, nada é unido.
    if (pairOf(scenes, merging.index) !== merging.pair) {
      setMerging(null);
      setMergeCancelled(true);
      return;
    }
    const result = mergeWithNext(scenes, merging.index, merging.choices);
    if (result.pending.length) return; // não acontece com o mesmo par: a confirmação fica bloqueada até escolher tudo
    setMerging(null);
    setScenes(result.scenes);
    setDirty(true);
  };
  const editScene = (index: number, patch: Partial<AuthoredScene>) =>
    edit(scenes.map((s, i) => (i === index ? { ...s, ...patch } : s)));
  const editLine = (index: number, j: number, patch: Partial<AuthoredLine>) =>
    editScene(index, {
      lines: (scenes[index]?.lines ?? []).map((l, k) =>
        k === j ? { ...l, ...patch } : l,
      ),
    });
  const move = (index: number, delta: -1 | 1) => {
    const target = index + delta;
    if (target < 0 || target >= scenes.length) return;
    const next = [...scenes];
    [next[index], next[target]] = [next[target]!, next[index]!];
    edit(next);
  };

  async function propose() {
    setBusy(true);
    setError(null);
    try {
      const next = await api.proposeAuthoredScript(projectId, {
        expected_revision: current?.revision ?? 0,
        story,
        scenes,
        sources_read: view?.current_sources ?? [],
        note: note.trim() || null,
      });
      setView(next);
      setDirty(false);
      setNote("");
      const draft = fromRevision(next);
      setStory(draft.story);
      setScenes(draft.scenes);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function decide(decision: "approved" | "rejected") {
    if (!current) return;
    setBusy(true);
    setError(null);
    try {
      const next = await api.decideAuthoredScript(projectId, {
        expected_revision: current.revision,
        decision,
        note: note.trim() || null,
      });
      setView(next);
      setNote("");
      const draft = fromRevision(next);
      setStory(draft.story);
      setScenes(draft.scenes);
      setDirty(false);
      if (decision === "approved") onMaterialized?.();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  async function saveRate() {
    if (!view) return;
    setSavingRate(true);
    try {
      const project = await api.updateProject(projectId, view.project_revision, { speech_rate: Number(rateInput) });
      setView(current => current ? { ...current, project_revision: project.revision, speech_rate: project.speech_rate } : current);
      onSpeechRateSaved?.();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setSavingRate(false);
    }
  }

  if (!view) {
    return error ? (
      <Callout
        tone="error"
        title="Não foi possível abrir o roteiro autoral."
        role="alert"
      >
        <p>{error}</p>
      </Callout>
    ) : (
      <p className="page-loading" role="status">
        Carregando o roteiro autoral…
      </p>
    );
  }

  return (
    <section
      className="ws-card authored"
      aria-labelledby="roteiro-autoral"
      data-testid="authored-script"
    >
      <h2 className="ws-card__title" id="roteiro-autoral">
        <span>
          <BookOpenText aria-hidden="true" size={16} /> Roteiro autoral
        </span>
        <span className="authored__badges">
          {current ? (
            <span
              className={cx(
                "ws-badge",
                `ws-badge--${STATUS_TONE[current.status] ?? "gray"}`,
              )}
              data-testid="authored-status"
            >
              Revisão {current.revision} {current.status_label}
            </span>
          ) : (
            <span
              className="ws-badge ws-badge--gray"
              data-testid="authored-status"
            >
              Ainda sem revisão
            </span>
          )}
          {shown && !shownIsCurrent && (
            <span
              className={cx(
                "ws-badge",
                `ws-badge--${STATUS_TONE[shown.status] ?? "gray"}`,
              )}
              data-testid="authored-shown-status"
            >
              Mostrada: revisão {shown.revision} {shown.status_label}
            </span>
          )}
          {shownStale && (
            <span
              className="ws-badge ws-badge--warn"
              data-testid="authored-stale"
            >
              {shownIsCurrent
                ? "Precisa de revisão"
                : `A revisão ${shown?.revision} precisa de revisão`}
            </span>
          )}
          {!shownStale && shownUpdates.length > 0 && (
            <span
              className="ws-badge ws-badge--gray"
              data-testid="authored-approval-updated"
            >
              Aprovação atualizada em {shownUpdates.length} fonte
              {shownUpdates.length > 1 ? "s" : ""}
            </span>
          )}
          {dirty && (
            <span className="ws-badge ws-badge--gray">
              Rascunho não enviado
            </span>
          )}
        </span>
      </h2>
      <div className="authored-scene__tools">
        <label className="field">
          <span>Ritmo estimado de fala (palavras/s)</span>
          <input type="number" min="0.01" max="10" step="0.01" value={rateInput} onChange={e => setRateInput(e.target.value)} />
        </label>
        <Button disabled={savingRate || !Number.isFinite(Number(rateInput)) || Number(rateInput) <= 0 || Number(rateInput) > 10} onClick={() => void saveRate()}>Salvar ritmo do projeto</Button>
        <p className="ws-hint">Estimativa editorial; não mede o áudio. O aviso não impede editar ou aprovar o roteiro.</p>
      </div>
      <p className="ws-hint">
        Esta obra não tem vídeo de origem: a história, as cenas, as falas e os
        itens de cada cena vêm daqui. Aprovar cria ou atualiza as cenas, as
        falas e os roteiros de produção em rascunho. A Biblioteca, os roteiros
        de produção e a geração continuam com aprovação própria.
      </p>

      {current?.status === "rejected" && (
        <Callout
          tone="info"
          title={`A revisão ${current.revision} foi recusada.`}
          testId="authored-rejected"
        >
          <p>
            {view.approved
              ? `O rascunho abaixo parte da aprovada (revisão ${view.approved.revision}).`
              : "Ainda não há revisão aprovada: o rascunho abaixo parte da recusada, para você ajustar e propor de novo."}
          </p>
        </Callout>
      )}

      <fieldset className="authored-story">
        <legend>História</legend>
        <label className="field">
          <span>Título</span>
          <input
            value={story.title}
            maxLength={160}
            onChange={(e) => (
              setStory({ ...story, title: e.target.value }),
              setDirty(true)
            )}
          />
        </label>
        <label className="field">
          <span>Em uma frase</span>
          <input
            value={story.logline}
            maxLength={600}
            onChange={(e) => (
              setStory({ ...story, logline: e.target.value }),
              setDirty(true)
            )}
          />
        </label>
        <label className="field">
          <span>Sinopse</span>
          <textarea
            rows={3}
            value={story.synopsis}
            maxLength={6000}
            onChange={(e) => (
              setStory({ ...story, synopsis: e.target.value }),
              setDirty(true)
            )}
          />
        </label>
        <ItemPicker
          label="Elenco da história"
          entities={characters}
          value={story.cast}
          onChange={(cast) => (setStory({ ...story, cast }), setDirty(true))}
        />
      </fieldset>

      <p
        className="authored-total"
        data-testid="authored-total"
        aria-live="polite"
      >
        Total planejado: <strong>{formatSeconds(total)} s</strong> de 180 s ·{" "}
        {scenes.length} cena(s)
      </p>

      {mergeCancelled && (
        <Callout
          tone="warning"
          title="A união pendente foi cancelada."
          testId="authored-merge-cancelled"
        >
          <p>
            As cenas mudaram depois das escolhas, e elas valiam só para o
            conteúdo mostrado. Nada foi unido. Abra “Unir com a seguinte” de
            novo para decidir sobre o conteúdo atual.
          </p>
        </Callout>
      )}
      <ol className="authored-scenes">
        {scenes.map((scene, index) => {
          const expanded = open === index;
          const budgetWarning = speechBudget(scene, view.speech_rate, index + 1);
          const marked =
            crossing?.scene === index
              ? new Set(crossing.lines)
              : new Set<number>();
          return (
            <li
              key={`${scene.key ?? "nova"}-${index}`}
              className="authored-scene"
              data-testid="authored-scene"
            >
              <div className="authored-scene__head">
                <button
                  type="button"
                  className="authored-scene__toggle"
                  aria-expanded={expanded}
                  onClick={() => setOpen(expanded ? null : index)}
                >
                  <strong>{sceneLabel(scenes, index)}</strong> ·{" "}
                  {scene.title || "(sem título)"} ·{" "}
                  {formatSeconds(scene.planned_duration_us)} s
                  {scene.derived_from.length > 0 && (
                    <span className="ws-table__sub">
                      {" "}
                      (de {scene.derived_from.join(" + ")})
                    </span>
                  )}
                </button>
                <span className="authored-scene__actions">
                  <Button
                    size="sm"
                    icon={ChevronUp}
                    aria-label={`Subir ${sceneLabel(scenes, index)}`}
                    disabled={index === 0}
                    onClick={() => move(index, -1)}
                  />
                  <Button
                    size="sm"
                    icon={ChevronDown}
                    aria-label={`Descer ${sceneLabel(scenes, index)}`}
                    disabled={index === scenes.length - 1}
                    onClick={() => move(index, 1)}
                  />
                  <Button
                    size="sm"
                    icon={Trash2}
                    aria-label={`Tirar ${sceneLabel(scenes, index)}`}
                    onClick={() => (
                      edit(scenes.filter((_, i) => i !== index)),
                      setOpen(null)
                    )}
                  />
                </span>
              </div>
              {budgetWarning && <Callout tone="warning" title="Encurte as falas" testId="speech-budget-warning"><p>{budgetWarning}</p></Callout>}
              {expanded && (
                <div className="authored-scene__body">
                  <label className="field">
                    <span>Título</span>
                    <input
                      value={scene.title}
                      maxLength={160}
                      onChange={(e) =>
                        editScene(index, { title: e.target.value })
                      }
                    />
                  </label>
                  <TimeField
                    label="Duração (1 a 20 s)"
                    value={scene.planned_duration_us}
                    onChange={(us) =>
                      editScene(index, { planned_duration_us: us })
                    }
                    testId="authored-duration"
                  />
                  {(
                    [
                      "where",
                      "what",
                      "starts",
                      "ends",
                      "objects",
                      "camera",
                    ] as const
                  ).map((field) => (
                    <label key={field} className="field">
                      <span>
                        {
                          {
                            where: "Onde",
                            what: "O que acontece",
                            starts: "Começa",
                            ends: "Termina",
                            objects: "Objetos",
                            camera: "Câmera",
                          }[field]
                        }
                      </span>
                      <input
                        value={scene[field]}
                        maxLength={field === "what" ? 1500 : 600}
                        onChange={(e) =>
                          editScene(index, { [field]: e.target.value })
                        }
                      />
                    </label>
                  ))}
                  <ItemPicker
                    label="Personagens da cena"
                    entities={characters}
                    value={scene.cast}
                    onChange={(cast) =>
                      editScene(index, {
                        cast,
                        acting: scene.acting.filter((a) =>
                          cast.some((c) => c.entity_id === a.entity_id),
                        ),
                      })
                    }
                  />
                  <label className="field">
                    <span>Cenário</span>
                    <select
                      aria-label="Cenário"
                      value={scene.setting?.entity_id ?? ""}
                      onChange={(e) =>
                        editScene(index, {
                          setting: e.target.value
                            ? { entity_id: e.target.value, variant_id: null }
                            : null,
                        })
                      }
                    >
                      <option value="">Sem cenário da Biblioteca</option>
                      {settings.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  {scene.setting &&
                    (settings.find((s) => s.id === scene.setting?.entity_id)
                      ?.variants.length ?? 0) > 0 && (
                      <label className="field">
                        <span>Aparência do cenário</span>
                        <select
                          aria-label="Aparência do cenário"
                          value={scene.setting.variant_id ?? ""}
                          onChange={(e) =>
                            editScene(index, {
                              setting: {
                                ...scene.setting!,
                                variant_id: e.target.value || null,
                              },
                            })
                          }
                        >
                          <option value="">Aparência principal</option>
                          {settings
                            .find((s) => s.id === scene.setting?.entity_id)
                            ?.variants.map((v) => (
                              <option key={v.id} value={v.id}>
                                {v.name}
                              </option>
                            ))}
                        </select>
                      </label>
                    )}
                  <ItemPicker
                    label="Objetos da cena (até 6)"
                    entities={props}
                    value={scene.props}
                    onChange={(p) => editScene(index, { props: p.slice(0, 6) })}
                  />
                  <fieldset className="authored-picker">
                    <legend>Atuação por personagem</legend>
                    {scene.cast.map((c) => {
                      const acting = scene.acting.find(
                        (a) => a.entity_id === c.entity_id,
                      ) ?? { entity_id: c.entity_id, visible: "", emotion: "" };
                      const set = (patch: Partial<typeof acting>) =>
                        editScene(index, {
                          acting: [
                            ...scene.acting.filter(
                              (a) => a.entity_id !== c.entity_id,
                            ),
                            { ...acting, ...patch },
                          ],
                        });
                      return (
                        <div key={c.entity_id} className="field-row">
                          <label className="field">
                            <span>{names.get(c.entity_id)}: o que se vê</span>
                            <input
                              value={acting.visible}
                              maxLength={600}
                              onChange={(e) => set({ visible: e.target.value })}
                            />
                          </label>
                          <label className="field">
                            <span>Emoção</span>
                            <input
                              value={acting.emotion}
                              maxLength={200}
                              onChange={(e) => set({ emotion: e.target.value })}
                            />
                          </label>
                        </div>
                      );
                    })}
                    {scene.cast.length === 0 && (
                      <p className="ws-hint">
                        Escolha os personagens da cena para descrever a atuação.
                      </p>
                    )}
                  </fieldset>
                  <table
                    className="ws-table authored-lines"
                    aria-label={`Falas da ${sceneLabel(scenes, index)}`}
                  >
                    <thead>
                      <tr>
                        <th>Quem fala</th>
                        <th>Texto</th>
                        <th style={{ width: 90 }}>Início</th>
                        <th style={{ width: 90 }}>Fim</th>
                        <th style={{ width: 40 }} />
                      </tr>
                    </thead>
                    <tbody>
                      {scene.lines.map((line, j) => (
                        <tr
                          key={`${line.key ?? "nova"}-${j}`}
                          data-testid="authored-line"
                          className={cx(
                            marked.has(j) && "authored-line--crossing",
                          )}
                        >
                          <td>
                            <select
                              aria-label="Quem fala"
                              value={
                                line.speaker_entity_id ??
                                (line.speaker_label !== null ? "__rotulo" : "")
                              }
                              onChange={(e) =>
                                editLine(
                                  index,
                                  j,
                                  e.target.value === "__rotulo"
                                    ? {
                                        speaker_entity_id: null,
                                        speaker_label:
                                          line.speaker_label ?? "Narrador",
                                      }
                                    : {
                                        speaker_entity_id:
                                          e.target.value || null,
                                        speaker_label: null,
                                      },
                                )
                              }
                            >
                              <option value="">Escolha…</option>
                              {scene.cast.map((c) => (
                                <option key={c.entity_id} value={c.entity_id}>
                                  {names.get(c.entity_id)}
                                </option>
                              ))}
                              <option value="__rotulo">Voz, narrador…</option>
                            </select>
                            {line.speaker_entity_id === null &&
                              line.speaker_label !== null && (
                                <input
                                  aria-label="Rótulo de quem fala"
                                  value={line.speaker_label}
                                  maxLength={80}
                                  onChange={(e) =>
                                    editLine(index, j, {
                                      speaker_label: e.target.value,
                                    })
                                  }
                                />
                              )}
                            {marked.has(j) && (
                              <span className="ws-table__sub">
                                Atravessa o ponto da divisão: decida em que cena
                                ela fica.
                              </span>
                            )}
                          </td>
                          <td>
                            <input
                              aria-label="Texto da fala"
                              value={line.text}
                              maxLength={600}
                              onChange={(e) =>
                                editLine(index, j, { text: e.target.value })
                              }
                            />
                          </td>
                          <td>
                            <TimeField
                              label="Início"
                              value={line.start_us}
                              onChange={(us) =>
                                editLine(index, j, { start_us: us })
                              }
                            />
                          </td>
                          <td>
                            <TimeField
                              label="Fim"
                              value={line.end_us}
                              onChange={(us) =>
                                editLine(index, j, { end_us: us })
                              }
                            />
                          </td>
                          <td>
                            <Button
                              size="sm"
                              icon={X}
                              aria-label="Tirar a fala"
                              onClick={() =>
                                editScene(index, {
                                  lines: scene.lines.filter((_, k) => k !== j),
                                })
                              }
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="authored-scene__tools">
                    <Button
                      size="sm"
                      icon={Plus}
                      onClick={() =>
                        editScene(index, {
                          lines: [
                            ...scene.lines,
                            {
                              key: null,
                              speaker_entity_id:
                                scene.cast[0]?.entity_id ?? null,
                              speaker_label: scene.cast.length
                                ? null
                                : "Narrador",
                              text: "",
                              start_us: 0,
                              end_us: Math.min(
                                2 * S,
                                scene.planned_duration_us,
                              ),
                            },
                          ],
                        })
                      }
                    >
                      Acrescentar fala
                    </Button>
                    <TimeField
                      label="Dividir em"
                      value={
                        splitAt[index] ??
                        Math.round(scene.planned_duration_us / 2)
                      }
                      onChange={(us) => setSplitAt({ ...splitAt, [index]: us })}
                      testId="authored-split-at"
                    />
                    <Button
                      size="sm"
                      icon={Scissors}
                      onClick={() => {
                        const result = splitScene(
                          scenes,
                          index,
                          splitAt[index] ??
                            Math.round(scene.planned_duration_us / 2),
                        );
                        edit(result.scenes);
                        setCrossing(
                          result.crossing.length
                            ? { scene: index, lines: result.crossing }
                            : null,
                        );
                      }}
                    >
                      Dividir aqui
                    </Button>
                    <Button
                      size="sm"
                      disabled={index === scenes.length - 1}
                      onClick={() => openMerge(index)}
                    >
                      Unir com a seguinte
                    </Button>
                  </div>
                  {merging?.index === index && (
                    <MergePanel
                      conflicts={merging.conflicts}
                      choices={merging.choices}
                      describe={describeRef}
                      onChoose={(id, choice) =>
                        setMerging({
                          ...merging,
                          choices: { ...merging.choices, [id]: choice },
                        })
                      }
                      onCancel={() => setMerging(null)}
                      onConfirm={confirmMerge}
                    />
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ol>
      <Button
        icon={Plus}
        onClick={() => (
          edit([...scenes, emptyScene()]),
          setOpen(scenes.length)
        )}
      >
        Acrescentar cena
      </Button>

      {problems.length > 0 && (dirty || !current) && (
        <Callout
          tone="warning"
          title="Antes de propor:"
          testId="authored-problems"
        >
          <ul>
            {problems.map((p, i) => (
              <li key={i}>{p.message}</li>
            ))}
          </ul>
        </Callout>
      )}
      {error && (
        <Callout tone="error" title="Nada foi gravado." role="alert">
          <p>{error}</p>
        </Callout>
      )}
      <label className="field">
        <span>Nota (opcional)</span>
        <input
          value={note}
          maxLength={1000}
          onChange={(e) => setNote(e.target.value)}
        />
      </label>
      <div className="authored__actions">
        <Button
          variant={dirty || !current ? "primary" : "secondary"}
          icon={Send}
          disabled={busy || problems.length > 0 || (!dirty && !!current)}
          onClick={() => void propose()}
        >
          Propor esta revisão
        </Button>
        {pending && !view.needs_review && !dirty && (
          <>
            <Button
              variant="primary"
              icon={Check}
              disabled={busy}
              onClick={() => void decide("approved")}
            >
              Aprovar a revisão {current.revision}
            </Button>
            <Button
              icon={X}
              disabled={busy}
              onClick={() => void decide("rejected")}
            >
              Recusar
            </Button>
          </>
        )}
        {pending && view.needs_review && (
          <Button
            icon={X}
            disabled={busy}
            onClick={() => void decide("rejected")}
          >
            Recusar
          </Button>
        )}
        {shownStale && !dirty && !shownRemoved && (
          <Button
            icon={RefreshCw}
            disabled={busy || problems.length > 0}
            onClick={() => void propose()}
            data-testid="authored-renew"
          >
            Renovar as fontes (mesmo texto)
          </Button>
        )}
      </div>
      {shownStale && (
        <Callout
          tone="warning"
          title={`As fontes mudaram depois da revisão ${shown?.revision} (${shown?.status_label}).`}
          testId="authored-needs-review"
        >
          <ul>
            {shownChanges.map((c) => {
              const keys = citing(c.ref_id);
              return (
                <li key={`${c.source_kind}-${c.ref_id}`}>
                  {c.message}
                  {keys.length > 0
                    ? ` — cenas ${keys.join(", ")}`
                    : " — não citado em nenhuma cena"}
                </li>
              );
            })}
          </ul>
          <p>
            {shownRemoved
              ? "Item ou aparência retirado da Biblioteca: tire-o da cena ou escolha outro antes de propor. Renovar com o mesmo texto seria recusado."
              : shown?.status === "proposed"
                ? "Esta proposta não pode ser aprovada assim: renove as fontes (fica uma revisão nova, proposta, com o mesmo texto) ou recuse esta."
                : "O texto mostrado foi escrito sobre as versões acima. Para registrá-lo sobre as versões de agora, renove as fontes: fica uma revisão nova, proposta, com o mesmo texto. Nada é aprovado sozinho."}
          </p>
        </Callout>
      )}
      {!shownStale && shownUpdates.length > 0 && (
        <Callout
          tone="info"
          title="Itens aprovados depois da leitura (mesma revisão)"
          testId="authored-approval-updates"
        >
          <ul>
            {shownUpdates.map((c) => (
              <li key={`${c.source_kind}-${c.ref_id}`}>{c.message}</li>
            ))}
          </ul>
          <p>
            As fontes gravadas continuam como foram lidas. Não há nada a
            renovar: aprovar o item não muda o texto do roteiro.
          </p>
        </Callout>
      )}
      {followedStale && followed && (
        <Callout
          tone="warning"
          title={`A revisão aprovada ${followed.revision}, que a Esteira segue, tem fontes alteradas`}
          testId="authored-approved-stale"
        >
          <ul>
            {(view?.approved_changes ?? []).map((c) => (
              <li key={`${c.source_kind}-${c.ref_id}`}>{c.message}</li>
            ))}
          </ul>
          <p>
            {pending && !view?.needs_review
              ? `Aprovar a revisão ${current?.revision} proposta resolve: ela foi escrita sobre as fontes atuais.`
              : "Na Esteira, as cenas que citam essas fontes ficam travadas até uma revisão nova ser aprovada."}
          </p>
        </Callout>
      )}

      {shown && (
        <details
          className="authored__more"
          data-testid="authored-recorded-sources"
        >
          <summary>
            Fontes gravadas na revisão {shown.revision} ({shown.sources.length})
          </summary>
          <p className="ws-hint">
            As versões da Biblioteca que esta revisão leu, como ficaram
            gravadas.
          </p>
          <ul>
            {shown.sources.map((s) => (
              <li key={`${s.kind}-${s.ref_id}`}>
                {s.label} · revisão {s.revision} · {s.state_label ?? s.state}
              </li>
            ))}
          </ul>
        </details>
      )}
      <details
        className="authored__more"
        data-testid="authored-current-sources"
      >
        <summary>
          Fontes de agora na Biblioteca ({view.current_sources.length})
        </summary>
        <p className="ws-hint">
          As versões de agora. Ao propor, o estúdio grava as dos itens que a
          revisão cita.
        </p>
        <ul>
          {view.current_sources.map((s) => (
            <li key={`${s.kind}-${s.ref_id}`}>
              {s.label} · revisão {s.revision} · {s.state_label ?? s.state}
            </li>
          ))}
        </ul>
      </details>
      <details className="authored__more">
        <summary>Histórico do roteiro ({view.revisions.length})</summary>
        <ul>
          {view.revisions.map((r) => (
            <li key={r.revision}>
              Revisão {r.revision}: {r.status_label} · {r.scenes.length} cenas,{" "}
              {formatSeconds(r.total_us)} s · por {r.author} (
              {r.author_kind === "agent" ? "agente" : "pessoa"})
              {r.decided_by &&
                ` · decidida por ${r.decided_by} (${r.decided_kind === "agent" ? "agente" : "pessoa"}) em ${formatDateTime(r.decided_at ?? "")}`}
            </li>
          ))}
        </ul>
      </details>
    </section>
  );
}
