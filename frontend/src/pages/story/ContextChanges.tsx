// O que aceitar o contexto de uma leitura faria no contexto aceito da história, mudança por mudança. O contexto vale
// para a história inteira: o que a leitura não informa fica como está; acréscimos começam marcados; substituir ou
// apagar começa desmarcado e mostra o atual e o proposto lado a lado. Nada é aplicado sem "Aceitar".
import type { NarrativeContextChange, NarrativeContextPlan } from "../../api/types";
import { cx } from "../../components/ui";

const KIND: Record<NarrativeContextChange["kind"], string> = {
  add: "acrescenta",
  replace: "substitui o aceito",
  remove: "apaga do aceito",
};

export function defaultContextChoice(plan: NarrativeContextPlan): Set<string> {
  return new Set(plan.changes.filter((c) => c.default).map((c) => c.key));
}

export function ContextChanges({
  plan,
  chosen,
  onToggle,
  decide,
  onDecideChange,
}: {
  plan: NarrativeContextPlan;
  chosen: Set<string>;
  onToggle: (key: string) => void;
  decide: boolean;
  onDecideChange: (value: boolean) => void;
}) {
  const replacing = plan.changes.filter((c) => c.kind !== "add" && chosen.has(c.key)).length;
  return (
    <fieldset className="context-changes" data-testid="context-changes">
      <legend className="small">Contexto da história: o que esta leitura mudaria</legend>
      {plan.notes.map((n) => (
        <p key={n} className={cx("small", n.startsWith("Leitura parcial") && "story-proposal__warn")}>
          {n}
        </p>
      ))}
      <label className="check small">
        <input type="checkbox" checked={decide} onChange={(e) => onDecideChange(e.target.checked)} data-testid="context-decide" /> Decidir o contexto
        junto com as cenas (desmarque para deixar o contexto desta leitura para depois)
      </label>
      {decide && plan.changes.length > 0 && (
        <ul className="context-changes__list">
          {plan.changes.map((c) => (
            <li key={c.key} className={cx("context-change", `context-change--${c.kind}`)} data-testid="context-change">
              <label className="check small">
                <input type="checkbox" checked={chosen.has(c.key)} onChange={() => onToggle(c.key)} />{" "}
                <strong>{c.label}</strong> <span className="context-change__kind">{KIND[c.kind]}</span>
              </label>
              {c.kind === "add" ? (
                <p className="small context-change__text">{c.proposed}</p>
              ) : (
                <dl className="context-change__diff small">
                  <dt>Aceito hoje</dt>
                  <dd>{c.current}</dd>
                  <dt>{c.kind === "remove" ? "Proposto" : "Proposto no lugar"}</dt>
                  <dd>{c.kind === "remove" ? "apagar (pedido explícito da leitura)" : c.proposed}</dd>
                </dl>
              )}
            </li>
          ))}
        </ul>
      )}
      {decide && replacing > 0 && (
        <p className="small story-proposal__warn" data-testid="context-replacing">
          Você marcou {replacing} substituição(ões) ou remoção(ões): o texto aceito hoje sai do contexto (continua no histórico).
        </p>
      )}
    </fieldset>
  );
}
