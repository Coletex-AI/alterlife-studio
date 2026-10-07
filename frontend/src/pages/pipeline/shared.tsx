// Peças comuns da Esteira e da tela da cena: escolhas da próxima ação, decisão por aparência, tentativa de imagem e a
// importação do que voltou da geração externa. Os mesmos serviços, aprovações e execução da Esteira.
import { Pencil, Upload } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type {
  AppearanceChoice,
  AppearanceDecision,
  CriteriaBody,
  ImageResult,
  PipelineChoice,
  PipelineScene,
  PipelineStage,
  PipelineView,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { ConcludeReview, ResultStagesPanel, ReviewDecision, withCriteria } from "../../components/ResultStages";
import { Button } from "../../components/ui";
import { useMutationGuard } from "../../lib/mutationGuard";
import { formatDateTime } from "../../lib/time";
import { paths } from "../../navigation";

type Unlinked = { file: File; kind: "image" | "video"; target: string };

export const STATUS: Record<PipelineStage["status"], string> = {
  ok: "em dia",
  pronto: "pronto para executar",
  escolha: "falta escolher",
  bloqueado: "bloqueado",
  externo: "fora do estúdio",
  espera: "aguarda a etapa anterior",
};
export const PRODUCTION: Record<PipelineScene["production"], string> = {
  sem_pacote: "Sem pacote para o Flow",
  pacote_pronto: "Pacote pronto para gerar",
  pacote_desatualizado: "Pacote antigo desatualizado (o prompt mudou depois)",
  aguarda_quadro: "Aguarda o quadro inicial aprovado (o pacote de vídeo parte dele)",
  video_em_revisao: "Vídeo gerado, aguardando a revisão audiovisual",
  video_provisorio: "Vídeo em uso provisório (revisão audiovisual não concluída)",
  video_validado: "Vídeo gerado e validado (revisão audiovisual concluída)",
};
export const pad = (n: number) => String(n).padStart(2, "0");
export type Answers = Record<string, Record<string, { value: string; note: string }>>;

export function areaLink(projectId: string, area?: string | null, blockId?: string): string | null {
  if (area === "historia") return paths.story(projectId);
  if (area === "biblioteca") return paths.library(projectId);
  if (area === "prompts") return paths.prompts(projectId, blockId);
  if (area === "producao") return paths.production(projectId);
  if (area === "roteiro") return paths.script(projectId);
  return null;
}

/** A cena entra no lote quando a próxima ação não pede escolha, ou quando as escolhas necessárias foram feitas. */
export function ready(scene: PipelineScene, answers: Answers): boolean {
  if (!scene.next) return false;
  if (!scene.next.needs_choice) return true;
  const given = answers[scene.block_id] ?? {};
  if (scene.next.kind === "aplicar_biblioteca") {
    return scene.choices.filter((c) => c.kind === "biblioteca").every((c) => given[c.key]?.value);
  }
  if (scene.next.kind === "decidir_referencias") {
    return scene.choices.filter((c) => c.kind === "referencia").every((c) => given[c.key]?.value);
  }
  return scene.choices.some((c) => c.kind !== "biblioteca" && given[c.key]?.value.trim());
}

export function answerLabel(choice: PipelineChoice, value: string): string {
  return choice.options.find((o) => o.value === value)?.label ?? value;
}

export function ChoiceBox({
  scene,
  choice,
  answer,
  onChange,
}: {
  scene: PipelineScene;
  choice: PipelineChoice;
  answer?: { value: string; note: string };
  onChange: (value: string, note: string) => void;
}) {
  const name = `escolha-${scene.block_id}-${choice.key}`;
  return (
    <fieldset className="pipeline-choice" data-testid="pipeline-choice">
      <legend>
        <strong>{choice.label}</strong> — {choice.question}
      </legend>
      {choice.context.length > 0 && (
        <ul className="small pipeline-choice__context">
          {choice.context.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
      )}
      {choice.options.length > 0 ? (
        <div className="pipeline-choice__options">
          {choice.options.map((o) => (
            <label key={o.value} className="check small">
              <input type="radio" name={name} checked={answer?.value === o.value} onChange={() => onChange(o.value, answer?.note ?? "")} /> {o.label}
            </label>
          ))}
        </div>
      ) : (
        <label className="field small">
          <span>{choice.kind === "nota" ? "Nota (obrigatória)" : choice.suggestion ? "Valor (sugestão já preenchida; edite se precisar)" : "Valor"}</span>
          <textarea rows={2} aria-label={`${choice.label} da cena ${pad(scene.position)}`} value={answer?.value ?? ""} onChange={(e) => onChange(e.target.value, answer?.note ?? "")} />
        </label>
      )}
      {(choice.kind === "duvida" || choice.kind === "referencia") && (
        <label className="field small">
          <span>Nota da decisão (opcional)</span>
          <input
            aria-label={choice.kind === "duvida" ? `Nota da dúvida da cena ${pad(scene.position)}` : `Nota da decisão: ${choice.label}`}
            value={answer?.note ?? ""}
            onChange={(e) => onChange(answer?.value ?? "", e.target.value)}
          />
        </label>
      )}
      {choice.kind === "referencia" && (
        <p className="small muted">Uma decisão por aparência: vale para todas as cenas que a usam. Nenhuma opção valida a consistência visual.</p>
      )}
    </fieldset>
  );
}

/** Rever a decisão sobre a imagem principal de uma aparência: a escolha atual, as cenas e o que a mudança desatualiza. */
export function AppearanceDecisions({
  projectId,
  items,
  onChanged,
  inline = false,
}: {
  projectId: string;
  items: AppearanceDecision[];
  onChanged: () => void;
  /** Na tela da cena: só a decisão, dentro do cartão do personagem (sem o título e a explicação da seção). */
  inline?: boolean;
}) {
  const notify = useToast();
  const [open, setOpen] = useState<string | null>(null);
  const [choice, setChoice] = useState<AppearanceChoice | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const { guard, blocked } = useMutationGuard();
  const [error, setError] = useState<string | null>(null);

  function start(d: AppearanceDecision) {
    setOpen(d.key);
    setChoice(null);
    setNote("");
    setError(null);
  }

  async function confirm(d: AppearanceDecision) {
    if (!choice || choice === d.decision) return;
    setBusy(true);
    setError(null);
    try {
      await guard("decideAppearanceReference", [], () =>
        api.decideAppearanceReference(projectId, { entity_id: d.entity_id, variant_id: d.variant_id, decision: choice, note: note.trim() || null }),
      );
      notify(`Decisão de “${d.variant_name}” revista: ${d.options.find((o) => o.value === choice)?.label ?? choice}. A anterior fica no histórico.`, "success");
      setOpen(null);
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      className={inline ? "small pipeline-decisions pipeline-decisions--inline" : "card small pipeline-decisions"}
      data-testid="pipeline-appearance-decisions"
      aria-labelledby={inline ? undefined : "pipeline-decisions-title"}
    >
      {!inline && <h2 id="pipeline-decisions-title">Imagem principal por aparência (decisões)</h2>}
      <p className="muted" hidden={inline}>
        Aparências sem imagem própria: a decisão vale para todas as cenas que usam a aparência. Mudar desatualiza os prompts e os pacotes que levam a
        imagem principal; a Esteira atualiza, pede a aprovação e exporta de novo. Nada é apagado: a decisão anterior fica no histórico e o pacote antigo,
        marcado como substituído. Nenhuma opção valida a consistência visual.
      </p>
      <ul className="pipeline-decisions__list">
        {items.map((d) => (
          <li key={d.key} data-testid="appearance-decision">
            <strong>
              {d.entity_name} — aparência “{d.variant_name}”
            </strong>
            <div data-testid="appearance-decision-current">
              Escolha atual: <strong>{d.decision_label}</strong> · {d.actor} ({d.actor_kind === "agent" ? "agente" : "usuário"}), {formatDateTime(d.at)}
              {d.note && ` — “${d.note}”`}
            </div>
            <div className="muted">Imagem avaliada (aparência principal): {d.images.join(", ")}</div>
            <div data-testid="appearance-decision-scenes">Cenas que usam esta aparência: {d.scenes.length ? d.scenes.map(pad).join(", ") : "nenhuma"}</div>
            {d.history.length > 0 && (
              <details>
                <summary>Decisões anteriores ({d.history.length})</summary>
                <ul>
                  {d.history.map((h) => (
                    <li key={`${h.at}-${h.decision}`}>
                      {formatDateTime(h.at)} · {h.label} · {h.actor}
                      {h.note && ` — “${h.note}”`}
                    </li>
                  ))}
                </ul>
              </details>
            )}
            {open !== d.key ? (
              <div className="button-row">
                <Button size="sm" variant="secondary" icon={Pencil} onClick={() => start(d)}>
                  Rever decisão
                </Button>
              </div>
            ) : (
              <fieldset className="pipeline-choice" data-testid="appearance-decision-form">
                <legend>
                  Rever a decisão: {d.entity_name} — “{d.variant_name}”
                </legend>
                <div className="pipeline-choice__options">
                  {d.options.map((o) => (
                    <label key={o.value} className="check small">
                      <input type="radio" name={`rever-${d.key}`} checked={choice === o.value} onChange={() => setChoice(o.value)} /> {o.label}
                      {o.value === d.decision && <span className="muted"> (escolha atual)</span>}
                    </label>
                  ))}
                </div>
                <label className="field small">
                  <span>Nota da decisão (opcional)</span>
                  <input aria-label={`Nota da nova decisão: ${d.variant_name}`} value={note} onChange={(e) => setNote(e.target.value)} />
                </label>
                {choice && choice !== d.decision && (
                  <div data-testid="appearance-decision-preview">
                    <strong>Ao confirmar:</strong>
                    <ul>
                      <li>{d.effects[choice]}</li>
                      {d.affected.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {error && <p className="field-error">{error}</p>}
                <div className="button-row">
                  <Button size="sm" variant="primary" disabled={busy || blocked() || !choice || choice === d.decision} onClick={() => void confirm(d)}>
                    Confirmar a mudança
                  </Button>
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => setOpen(null)}>
                    Cancelar
                  </Button>
                </div>
              </fieldset>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Uma tentativa de imagem gerada fora: os três estados, o recibo e a revisão audiovisual (usuário ou agente). */
export function ImageAttempt({ result, onChanged, compact = false }: { result: ImageResult; onChanged: () => void; compact?: boolean }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const { guard, blocked } = useMutationGuard();
  const off = busy || blocked();
  const [error, setError] = useState<string | null>(null);
  const [criteria, setCriteria] = useState<CriteriaBody>({});
  const review = result.stages.review;

  async function act(action: () => Promise<unknown>, done: string): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      await guard("reviewAssetResult", [], action);
      notify(done, "success");
      onChanged();
      return true;
    } catch (failure) {
      setError(errorMessage(failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  function decide(decision: "approved" | "provisional" | "rejected", note: string) {
    const marked = withCriteria(criteria, {});
    return act(
      () => api.reviewAssetResult(result.id, { expected_revision: result.reference_revision!, decision, criteria: marked?.criteria, note: note.trim() || null }),
      { approved: "Imagem aprovada: revisão concluída.", provisional: "Uso provisório autorizado (revisão não concluída).", rejected: "Imagem rejeitada (continua no histórico)." }[decision],
    );
  }
  const [concluding, setConcluding] = useState(false);
  const provisional = review.status === "provisorio";
  const open = review.status === "pendente" || (provisional && concluding);

  return (
    <li className="card pipeline-attempt" data-testid="image-attempt">
      <div className="pipeline-attempt__head">
        <img src={urls.asset(result.asset_id)} alt={`Tentativa ${result.attempt ?? "sem número"}: ${result.label}`} loading="lazy" />
        <span>
          <strong>Tentativa {result.attempt ?? "(número desconhecido)"}</strong> · {formatDateTime(result.created_at)} · {review.status_label}
        </span>
      </div>
      <ResultStagesPanel
        stages={result.stages}
        mediaKind="image"
        busy={off}
        onReceipt={(body) => act(() => api.setAssetReceipt(result.id, body), "Recibo gravado (o recibo não aprova).")}
        criteria={criteria}
        onCriteria={open ? setCriteria : undefined}
        compact={compact}
      />
      {provisional && !concluding && result.reference_revision != null && <ConcludeReview busy={off} onOpen={() => setConcluding(true)} />}
      {open && result.reference_revision != null && (
        <ReviewDecision stages={result.stages} criteria={criteria} busy={off} noun={result.label} onDecide={(decision, note) => void decide(decision, note)} />
      )}
      {result.stages.technical.status === "bloqueada" && open && (
        <p className="small result-card__warn" data-testid="attempt-blocked">
          Não aprova: {result.stages.technical.blocking.join("; ")}
        </p>
      )}
      {error && <p className="field-error">{error}</p>}
    </li>
  );
}

/** Importar o que voltou da geração externa (imagens, vídeos e recibos em JSON), pelo prefixo do item; sem prefixo,
 * a pessoa escolhe o item. Usado na Esteira (todos os itens) e na tela da cena (só os itens da cena). */
export function ResultImport({
  projectId,
  data,
  onChanged,
  label = "Importar resultados (imagens, vídeos, recibos .json)",
  only,
}: {
  projectId: string;
  data: PipelineView;
  onChanged: () => void;
  label?: string;
  /** Na tela da cena: só os itens desta cena na ligação manual. */
  only?: { blockId?: string; entityIds?: string[] };
}) {
  const [importing, setImporting] = useState(false);
  const { guard, blocked } = useMutationGuard();
  const [imported, setImported] = useState<string[]>([]);
  const [unlinked, setUnlinked] = useState<Unlinked[]>([]);

  async function importFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setImporting(true);
    try {
      // Um lote de importação adquire a trava da Cena uma vez e libera depois do último arquivo (sem provedor, só roda).
      await guard("importResult", ["exports"], () => importBatch(files));
      onChanged();
    } catch (failure) {
      setImported([`✗ ${errorMessage(failure)}`]);
    } finally {
      setImporting(false);
    }
  }

  async function importBatch(files: FileList) {
    const lines: string[] = [];
    const all = Array.from(files);
    const receipts = all.filter((f) => /\.json$/i.test(f.name));
    const pending: Unlinked[] = [];
    // Primeiro a mídia (imagens e vídeos), depois os recibos em JSON, que se ligam ao arquivo pelo SHA-256.
    for (const file of all.filter((f) => !receipts.includes(f))) {
      const kind = file.type.startsWith("video/") || /\.(mp4|mov|webm)$/i.test(file.name) ? "video" : "image";
      const prefix = /AL-[0-9a-z]{6}-([RB])\d{2,3}/i.exec(file.name);
      if (!prefix) {
        pending.push({ file, kind, target: "" });
        lines.push(`… ${file.name}: sem o prefixo do item — escolha abaixo a qual item ele pertence`);
        continue;
      }
      try {
        if (prefix[1]!.toUpperCase() === "R") {
          const out = await api.importAssetResult(projectId, file);
          lines.push(`✓ ${file.name}: ${out.message}`);
        } else {
          const out = await api.importResult(projectId, file);
          const where = out.result.block_position ? ` para o bloco ${pad(out.result.block_position)}` : "";
          lines.push(`✓ ${file.name}: vídeo ${out.created ? "recebido" : "já estava no estúdio"}${where}; revise na tela da cena (ou em Produção).`);
        }
      } catch (failure) {
        lines.push(`✗ ${file.name}: ${errorMessage(failure)}`);
      }
    }
    for (const file of receipts) {
      try {
        const out = await api.applyReceiptDocument(projectId, file);
        lines.push(`✓ ${file.name}: ${out.message} O recibo não aprova.`);
      } catch (failure) {
        lines.push(`✗ ${file.name}: ${errorMessage(failure)}`);
      }
    }
    setImported(lines);
    setUnlinked((current) => [...current, ...pending]);
  }

  async function importLinked(entry: Unlinked) {
    const [first, item] = entry.target.split("|");
    try {
      await guard("importResult", ["exports"], async () => {
        if (entry.kind === "image") {
          const out = await api.importAssetResult(projectId, entry.file, undefined, { package: first!, item: item! });
          setImported((lines) => [...lines, `✓ ${entry.file.name}: ${out.message}`]);
        } else {
          const out = await api.importResult(projectId, entry.file, { exportId: first!, item: item! });
          setImported((lines) => [...lines, `✓ ${entry.file.name}: vídeo ligado à mão ao item ${out.result.item_code}; revise na tela da cena (ou em Produção).`]);
        }
      });
      setUnlinked((current) => current.filter((u) => u !== entry));
      onChanged();
    } catch (failure) {
      setImported((lines) => [...lines, `✗ ${entry.file.name}: ${errorMessage(failure)}`]);
    }
  }

  return (
    <div className="result-import">
          <label className="btn btn--secondary btn--sm">
            <Upload aria-hidden="true" size={14} /> {importing ? "Importando…" : label}
            <input
              type="file"
              accept="image/*,video/*,.json,application/json"
              multiple
              hidden
              aria-label="Importar resultados gerados"
              disabled={importing || blocked(["exports"])}
              onChange={(e) => void importFiles(e.target.files)}
            />
          </label>
          {unlinked.length > 0 && (
            <ul data-testid="pipeline-unlinked">
              {unlinked.map((u, n) => {
                const options =
                  u.kind === "image"
                    ? (data.image_packages ?? [])
                        .filter((x) => !x.superseded_by_code)
                        .flatMap((x) =>
                          x.items
                            .filter((it) => !it.stale_reason && (!only?.entityIds || only.entityIds.includes(it.entity_id ?? "")))
                            .map((it) => ({ value: `${x.code}|${it.code}`, label: `${x.code} · ${it.code} · ${it.label}` })),
                        )
                    : data.scenes
                        .filter((s) => s.package && (!only?.blockId || s.block_id === only.blockId))
                        .map((s) => ({ value: `${s.package!.export_id}|${s.package!.item_code}`, label: `${s.package!.code} · ${s.package!.item_code} · Cena ${pad(s.position)} — ${s.production_title ?? s.title}` }));
                return (
                  <li key={`${u.file.name}-${n}`}>
                    <span className="mono">{u.file.name}</span> ({u.kind === "image" ? "imagem" : "vídeo"}, sem prefixo){" "}
                    <select
                      aria-label={`Item de ${u.file.name}`}
                      value={u.target}
                      onChange={(e) => setUnlinked((current) => current.map((c) => (c === u ? { ...c, target: e.target.value } : c)))}
                    >
                      <option value="">Escolha o item…</option>
                      {options.map((o) => (
                        <option key={o.value} value={o.value}>
                          {o.label}
                        </option>
                      ))}
                    </select>{" "}
                    <Button size="sm" disabled={!u.target || blocked(["exports"])} onClick={() => void importLinked(u)}>
                      Importar ligado a este item
                    </Button>
                  </li>
                );
              })}
            </ul>
          )}
          {imported.length > 0 && (
            <ul data-testid="pipeline-image-import">
              {imported.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
    </div>
  );
}
