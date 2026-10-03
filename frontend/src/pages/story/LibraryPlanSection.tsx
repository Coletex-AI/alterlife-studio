// História → Biblioteca: prévia do que a leitura aceita cria, reaproveita e vincula, com a escolha por item, e
// aplicação em lote. Fichas existentes não são alteradas; itens novos entram em rascunho; emoções ficam na leitura.
import { ArrowRight, Library } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { EntityView, LibraryApplyResult, LibraryPlanItem, LibraryPlanOccurrence, PlanAction } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

const KIND = { character: "Personagem", setting: "Cenário", prop: "Objeto" } as const;
type Choice = { action: PlanAction; entityId: string | null };

function choiceValue(choice: Choice): string {
  return choice.action === "reuse" ? `reuse:${choice.entityId ?? ""}` : choice.action;
}

export function LibraryPlanSection({ projectId, version }: { projectId: string; version: string }) {
  const notify = useToast();
  const plan = useResource(() => api.libraryPlan(projectId), `${projectId}:library-plan:${version}`);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:library:${version}`);
  const [choices, setChoices] = useState<Record<string, Choice>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<LibraryApplyResult | null>(null);
  const data = plan.data;
  useEffect(() => {
    if (!data) return;
    setChoices(Object.fromEntries(data.items.map((i) => [i.key, { action: i.action, entityId: i.entity_id ?? null }])));
  }, [data]);
  if (!data || data.items.length === 0) return null;
  const entities = library.data?.entities ?? [];
  const counts = { create: 0, reuse: 0, skip: 0, decide: 0 };
  for (const item of data.items) counts[(choices[item.key] ?? { action: item.action }).action] += 1;

  async function apply() {
    setBusy(true);
    setError(null);
    try {
      const out = await api.applyLibraryPlan(projectId, {
        reading_version: data!.reading_version,
        choices: data!.items.map((i) => {
          const c = choices[i.key] ?? { action: i.action, entityId: i.entity_id ?? null };
          return { key: i.key, action: c.action, entity_id: c.action === "reuse" ? c.entityId : null };
        }),
      });
      setResult(out);
      notify(out.message, out.errors.length ? "info" : "success");
      await plan.reload();
      await library.reload();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card library-plan" aria-labelledby="library-plan-title" data-testid="library-plan">
      <h2 id="library-plan-title">Levar para a Biblioteca</h2>
      <p className="muted small">
        Prévia do que a leitura aceita cria, reaproveita e vincula. Nada muda até você aplicar. Itens novos entram em rascunho para revisar na Biblioteca.
      </p>
      <ul className="small library-plan__rules">
        {data.rules.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ul>
      {data.last_application && (
        <p className="small muted" data-testid="library-plan-last">
          Última aplicação: {formatDateTime(data.last_application.created_at)} por {data.last_application.actor} (
          {data.last_application.actor_kind === "agent" ? "agente" : "usuário"}).
        </p>
      )}
      <ul className="library-plan__items">
        {data.items.map((item) => (
          <PlanRow
            key={item.key}
            item={item}
            entities={entities.filter((e) => e.kind === item.kind)}
            choice={choices[item.key] ?? { action: item.action, entityId: item.entity_id ?? null }}
            onChoice={(c) => setChoices({ ...choices, [item.key]: c })}
            disabled={busy}
          />
        ))}
      </ul>
      {data.left_out.length > 0 && (
        <details className="small">
          <summary>Citados na leitura, mas fora da Biblioteca ({data.left_out.length})</summary>
          <ul>
            {data.left_out.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </details>
      )}
      <div className="button-row">
        {counts.decide > 0 && (
          <p className="small library-plan__warn" data-testid="library-plan-decide">
            {counts.decide} item(ns) com nome parecido aguardam escolha: nome parecido não prova que é o mesmo personagem.
          </p>
        )}
        <Button variant="primary" icon={Library} disabled={busy || counts.decide > 0 || counts.create + counts.reuse === 0} onClick={() => void apply()}>
          Aplicar: criar {counts.create}, reaproveitar {counts.reuse}
          {counts.skip ? `, ignorar ${counts.skip}` : ""}
        </Button>
        <NavLink to={paths.library(projectId)} className="btn btn--ghost btn--sm">
          Abrir a Biblioteca <ArrowRight aria-hidden="true" size={14} />
        </NavLink>
      </div>
      {result && (
        <Callout tone={result.errors.length ? "warning" : "success"} testId="library-plan-result">
          <p>{result.message}</p>
          {result.errors.length > 0 && (
            <ul className="small">
              {result.errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          )}
        </Callout>
      )}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}

const pad = (n: number) => String(n).padStart(2, "0");

/** “Alba (rosa imperial branca)” · cena 06 · aparência “Menina” · 2 frame(s) */
function occurrenceText(o: LibraryPlanOccurrence): string {
  const scenes = `${o.positions.length === 1 ? "cena" : "cenas"} ${o.positions.map(pad).join(", ")}`;
  const labels = o.variants.map((v) => `“${v.label}”`);
  const looks = labels.length === 0 ? "sem rótulo de aparência" : `${labels.length === 1 ? "aparência" : "aparências"} ${labels.join(", ")}`;
  const frames = new Set(o.variants.flatMap((v) => v.evidence)).size;
  return `“${o.name}” · ${scenes} · ${looks} · ${frames} frame(s)`;
}

function PlanRow({
  item,
  entities,
  choice,
  onChoice,
  disabled,
}: {
  item: LibraryPlanItem;
  entities: EntityView[];
  choice: Choice;
  onChoice: (c: Choice) => void;
  disabled: boolean;
}) {
  const suggested = new Set(item.suggestions.map((s) => s.entity_id));
  const others = entities.filter((e) => !suggested.has(e.id));
  const reuseTarget = entities.find((e) => e.id === choice.entityId);
  return (
    <li className={cx("library-plan__item", item.stale.length > 0 && "library-plan__item--stale")} data-testid="plan-item" data-name={item.name}>
      <div className="library-plan__head">
        <span className="small muted">{KIND[item.kind]}</span>
        <strong>{item.name}</strong>
        <select
          value={choiceValue(choice)}
          disabled={disabled}
          aria-label={`O que fazer com ${item.name}`}
          onChange={(e) => {
            const v = e.target.value;
            if (v === "create" || v === "skip" || v === "decide") onChoice({ action: v, entityId: v === "decide" ? choice.entityId : null });
            else onChoice({ action: "reuse", entityId: v.slice(6) });
          }}
        >
          {choice.action === "decide" && <option value="decide">Escolha…</option>}
          <option value="create">Criar novo (rascunho)</option>
          {item.suggestions.map((s) => (
            <option key={s.entity_id} value={`reuse:${s.entity_id}`}>
              Usar existente: {s.name} ({Math.round(s.score * 100)}% parecido)
            </option>
          ))}
          {others.map((e) => (
            <option key={e.id} value={`reuse:${e.id}`}>
              Usar existente: {e.name}
            </option>
          ))}
          <option value="skip">Ignorar</option>
        </select>
        {item.remembered && <span className="small muted">já ligado numa aplicação anterior</span>}
        {item.link_reason === "linked_scenes" && (
          <span className="small muted" data-testid="plan-linked">
            vínculo já confirmado nesta cena
          </span>
        )}
        {item.preselected && choice.action === "reuse" && choice.entityId === item.entity_id && (
          <span className="small library-plan__warn" data-testid="plan-preselected">
            pré-selecionado — confira
          </span>
        )}
      </div>
      {(item.occurrences?.length ?? 0) > 1 && (
        <div className="small library-plan__aliases" data-testid="plan-aliases">
          <p>Lida como {item.occurrences!.length} grafias — a mesma ficha, cada uma com o que a leitura disse:</p>
          <ul className="library-plan__list">
            {item.occurrences!.map((o) => (
              <li key={o.key}>{occurrenceText(o)}</li>
            ))}
          </ul>
        </div>
      )}
      {(item.differences?.length ?? 0) > 0 && choice.action !== "create" && (
        <div className="small library-plan__warn library-plan__differences" data-testid="plan-differences">
          <p>
            <strong>Diferença para decidir:</strong>
          </p>
          <ul className="library-plan__list">
            {item.differences!.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </div>
      )}
      {choice.action === "create" && item.identity && <p className="small">Identidade: {item.identity}</p>}
      {choice.action === "reuse" && (
        <p className="small muted">
          Usa “{reuseTarget?.name ?? item.entity_name}” sem mudar a ficha.{item.identity_note ? ` ${item.identity_note}` : ""}
        </p>
      )}
      {choice.action !== "skip" && item.variants.length > 0 && (
        <ul className="small library-plan__list">
          {item.variants.map((v) => (
            <li key={v.label}>
              Aparência “{v.label}” — {v.action === "reuse" && choice.entityId === item.entity_id ? "já existe" : "nova"} · cenas{" "}
              {v.blocks.map((b) => String(b).padStart(2, "0")).join(", ")}
              {v.spec ? `: ${v.spec}` : ""}
            </li>
          ))}
        </ul>
      )}
      {choice.action !== "skip" && item.links.length > 0 && (
        <p className="small">
          Cenas:{" "}
          {item.links.map((l) => `${String(l.position).padStart(2, "0")}${l.action === "exists" && choice.entityId === item.entity_id ? " (já vinculada)" : ""}`).join(", ")}
        </p>
      )}
      {[...item.stale, ...item.warnings].map((w) => (
        <p key={w} className="small library-plan__warn">
          {w}
        </p>
      ))}
    </li>
  );
}
