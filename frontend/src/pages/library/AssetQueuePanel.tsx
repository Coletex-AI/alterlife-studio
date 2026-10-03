// Biblioteca: fila no Flow a partir de um pacote de imagens, no MODO DIRETO do Flow (caixa da grade, Agente desligado),
// pela extensão AlterLife Flow no Edge. Criar não envia. Antes de iniciar, a extensão LÊ a caixa (modo, modelo,
// formato, quantidade, Agente e o custo indicado) e a leitura aparece aqui; só “Iniciar” (com a leitura conferindo, a
// confirmação de gasto e o projeto do Flow) deixa a extensão enviar, um item por vez. Nada é alterado no Flow:
// diferente do esperado → a fila não inicia ou pausa. Os resultados viram tentativas do item, “a revisar” na tela da
// cena, com editor, arquivo, SHA-256 e tempos registrados.
import { ListOrdered, Pause, Play, Square } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AssetAttemptView, AssetExportView, AssetRunView, BridgeStatus, FlowSeen, FlowSettings } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, cx } from "../../components/ui";

const ASPECTS: FlowSettings["aspect"][] = ["9:16", "3:4", "1:1", "4:3", "16:9"];
const MODELS = ["Nano Banana Pro", "Nano Banana 2", "Nano Banana 2 Lite"];
const ACTIONS = { retry: "Nova tentativa (gasta crédito)", verify: "Procurar de novo (não gasta)", skip: "Pular", not_sent: "Nada foi enviado (confirmo)", sent_by_hand: "Foi enviado à mão (procurar o resultado)" } as const;
const AGAIN = "Tentar de novo (nada foi gasto)";
const PROBLEM = ["error", "failed", "uncertain", "abandoned", "not_accepted"];
const TIMINGS = { clique: "clique", aceitacao: "aceito", primeiro_resultado: "1º bloco novo", fim: "conferido", download: "baixado" } as const;

/** O que a leitura da caixa difere do esperado (só para mostrar; quem decide é o estúdio). */
export function seenDifferences(expected: FlowSettings, seen: FlowSeen | null): string[] {
  if (!seen) return [];
  if (seen.agent_on) return ["o Agente está ligado (desligue na caixa)"];
  const s = seen.settings;
  if (!s) return ["não deu para ler as configurações"];
  const out: string[] = [];
  if ((s.mode ?? "Imagem") !== "Imagem") out.push(`modo ${s.mode}`);
  if (s.aspect !== expected.aspect) out.push(`formato ${s.aspect ?? "?"}`);
  if (s.count !== expected.count) out.push(`quantidade x${s.count ?? "?"}`);
  if ((s.model ?? "").toLowerCase() !== expected.model.toLowerCase()) out.push(`modelo ${s.model ?? "?"}`);
  return out;
}

const clock = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleTimeString("pt-BR") : null);
const delivered = (run: AssetRunView | null) =>
  run ? run.items.flatMap((i) => i.attempts.flatMap((a) => a.results.filter((r) => r.file_name))).length : 0;

/** Rótulo da ação no item: refazer o que parou antes do envio não gasta crédito. */
const actionLabel = (action: keyof typeof ACTIONS, last: AssetAttemptView | undefined) =>
  action === "retry" && last && !last.may_have_spent ? AGAIN : ACTIONS[action];

function AttemptDetails({ attempt }: { attempt: AssetAttemptView }) {
  const times = Object.entries(TIMINGS).filter(([k]) => attempt.timings?.[k]);
  return (
    <>
      {attempt.attached?.length > 0 && (
        <div className="small" data-testid="asset-queue-attached">
          Anexos: {attempt.attached.map((a) => `${a.name ?? "?"} — ${a.metodo ?? "?"}`).join("; ")}
        </div>
      )}
      {attempt.results.length > 0 && (
        <ul className="small" data-testid="asset-queue-results">
          {attempt.results.map((r, n) => (
            <li key={r.file_id ?? n}>
              {r.file_name ?? "a baixar"}
              {r.width ? ` · ${r.mime ?? ""} ${r.width}×${r.height}` : ""} · editor <span className="mono">{(r.edit_id ?? "?").slice(0, 8)}</span> · arquivo{" "}
              <span className="mono">{(r.file_id ?? "?").slice(0, 8)}</span>
              {r.sha256 ? (
                <>
                  {" "}
                  · SHA-256 <span className="mono">{r.sha256.slice(0, 12)}…</span>
                </>
              ) : null}{" "}
              · histórico {r.history_check ?? "?"}
            </li>
          ))}
        </ul>
      )}
      {times.length > 0 && (
        <div className="muted small" data-testid="asset-queue-timings">
          Tempos: {times.map(([k, label]) => `${label} ${clock(attempt.timings[k])}`).join(" · ")}
        </div>
      )}
    </>
  );
}

export function AssetQueuePanel({
  projectId,
  exports,
  onChanged,
  initialExportId,
  initialCodes,
}: {
  projectId: string;
  exports: AssetExportView[];
  onChanged: () => void;
  /** “Gerar no Flow”: pacote e itens já escolhidos (os desatualizados ficam de fora). */
  initialExportId?: string;
  initialCodes?: string[];
}) {
  const notify = useToast();
  const [run, setRun] = useState<AssetRunView | null>(null);
  const [bridge, setBridge] = useState<BridgeStatus | null>(null);
  const [exportId, setExportId] = useState("");
  const [codes, setCodes] = useState<Set<string>>(new Set());
  const [preset, setPreset] = useState(false);
  useEffect(() => {
    // Abre com o pacote e os itens de “Gerar no Flow” assim que os pacotes chegam (uma vez).
    if (preset || !initialExportId) return;
    const pack = exports.find((x) => x.id === initialExportId && !x.superseded_by);
    if (!pack) return;
    const usable = pack.items.filter((i) => !i.stale_reason && (!initialCodes?.length || initialCodes.includes(i.code)));
    setExportId(pack.id);
    setCodes(new Set(usable.map((i) => i.code)));
    setPreset(true);
  }, [exports, initialExportId, initialCodes, preset]);
  const [expected, setExpected] = useState<FlowSettings>({ aspect: "9:16", count: 1, model: "Nano Banana Pro" });
  const [maxAttempts, setMaxAttempts] = useState(1);
  const [spend, setSpend] = useState(false);
  const [project, setProject] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [current, status] = await Promise.all([api.assetQueueCurrent(projectId), api.bridgeStatus().catch(() => null)]);
      setRun((before) => {
        if (before && current && delivered(before) !== delivered(current)) onChanged();
        return current;
      });
      setBridge(status);
    } catch {
      /* a próxima volta tenta de novo */
    }
  }, [projectId, onChanged]);
  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const open = run && ["ready", "running", "paused"].includes(run.status);
  const usable = exports.filter((x) => !x.superseded_by);
  const pack = usable.find((x) => x.id === exportId) ?? null;
  const projects = Array.from(new Set((bridge?.links ?? []).filter((l) => l.online && l.flow_project).map((l) => l.flow_project as string)));
  const seen = run?.flow_seen ?? null;
  const differs = run ? seenDifferences(run.expected, seen) : [];

  async function act(work: () => Promise<AssetRunView>, done: string) {
    setBusy(true);
    setError(null);
    try {
      setRun(await work());
      notify(done, "success");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card asset-queue" data-testid="asset-queue" aria-labelledby="asset-queue-title">
      <h3 id="asset-queue-title">
        <ListOrdered aria-hidden="true" size={16} /> Fila no Flow a partir de um pacote
      </h3>
      <p className="small muted">
        Pela extensão AlterLife Flow no Edge, no modo direto do Flow (Agente desligado), um item por vez: confere a caixa (só lê), anexa as imagens de
        apoio, cola o texto do item, avisa o estúdio e clica uma vez em “Iniciar geração”. Os resultados voltam como tentativas do item, a revisar na tela
        da cena. Criar não envia; nada anda sem você iniciar.
      </p>

      {run && (
        <div className="asset-queue__run" data-testid="asset-queue-run">
          <p>
            Pacote <span className="mono">{run.export_code}</span> · <strong>{run.status_label}</strong> · esperado no Flow: Imagem, {run.expected.model},{" "}
            {run.expected.aspect}, x{run.expected.count} · até {run.max_attempts} envio(s) por item
            {run.flow_project ? <> · projeto do Flow <span className="mono">{run.flow_project.slice(0, 8)}…</span></> : null}
          </p>
          {run.pause_reason && (
            <Callout tone="warning" title={run.pause_reason}>
              {run.items
                .map((i) => ({ item: i, last: i.attempts[i.attempts.length - 1] }))
                .filter(({ last }) => last && PROBLEM.includes(last.state) && last.message)
                .map(({ item, last }) => (
                  <p key={item.id} className="small" data-testid="asset-queue-problem">
                    <span className="mono">{item.item_code}</span> ({last!.state_label}): {last!.message}
                  </p>
                ))}
            </Callout>
          )}
          {open && run.status !== "running" && (
            <div className="small" data-testid="asset-queue-seen">
              {seen ? (
                <>
                  Lido no Flow (sem enviar) às {clock(run.flow_seen_at)}: {seen.settings?.mode ?? "?"}, <strong>{seen.settings?.model ?? "?"}</strong>,{" "}
                  {seen.settings?.aspect ?? "?"}, x{seen.settings?.count ?? "?"}, Agente {seen.agent_on ? "ligado" : seen.agent_on === false ? "desligado" : "?"} ·
                  custo indicado: <strong>{seen.cost_text ?? "não indicado"}</strong> por envio
                  {seen.flow_project ? <> · projeto <span className="mono">{seen.flow_project.slice(0, 8)}…</span></> : null}
                  {seen.message ? <div className="muted">{seen.message}</div> : null}
                  {differs.length > 0 && <div className="pipeline-warn">Não confere: {differs.join("; ")}. Ajuste no Flow e espere a nova leitura.</div>}
                </>
              ) : (
                <span className="muted">Esperando a extensão ler a caixa do Flow (abra o projeto no Flow com a escuta da fila ligada).</span>
              )}
            </div>
          )}
          <ul className="small">
            {run.items.map((item) => {
              const last = item.attempts[item.attempts.length - 1];
              return (
                <li key={item.id} data-testid="asset-queue-item">
                  <span className="mono">{item.file_prefix}</span> · {item.label} · <strong>{item.status_label}</strong>
                  {item.blocked_reason && <span className="pipeline-warn"> — {item.blocked_reason}</span>}
                  {last?.message && (
                    <div className={PROBLEM.includes(last.state) ? "field-error" : "muted"} data-testid="asset-queue-item-message">
                      {last.message}
                    </div>
                  )}
                  {last && <AttemptDetails attempt={last} />}
                  {item.actions.map((a) => (
                    <Button key={a} size="sm" variant="ghost" disabled={busy}
                      onClick={() =>
                        void act(
                          () => api.assetQueueItemAction(run.id, item.id, { action: a, expected_revision: run.revision }),
                          a === "retry" && last && !last.may_have_spent ? "O item volta para a fila. Clique em Iniciar." : ACTIONS[a],
                        )
                      }>
                      {actionLabel(a, last)}
                    </Button>
                  ))}
                </li>
              );
            })}
          </ul>
          {open && (
            <div className="button-row">
              {run.status !== "running" && (
                <>
                  <label className="field field--inline small">
                    <span>Projeto do Flow</span>
                    <select aria-label="Projeto do Flow" value={project} onChange={(e) => setProject(e.target.value)}>
                      <option value="">{projects.length ? "Escolha…" : "Abra o projeto no Flow com a extensão ligada"}</option>
                      {projects.map((p) => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </select>
                  </label>
                  <label className="check small">
                    <input type="checkbox" checked={spend} onChange={(e) => setSpend(e.target.checked)} /> A fila pode gastar créditos do Flow (cada envio gera
                    {seen?.cost_text ? `; o Flow indica ${seen.cost_text}` : ""})
                  </label>
                  <Button icon={Play} variant="primary" disabled={busy || !spend || !project || !seen || differs.length > 0}
                    onClick={() => void act(() => api.assetQueueAction(run.id, { action: "start", expected_revision: run.revision, confirm_spend: true, flow_project: project }), "Fila iniciada.")}>
                    Iniciar
                  </Button>
                </>
              )}
              {run.status === "running" && (
                <Button icon={Pause} disabled={busy} onClick={() => void act(() => api.assetQueueAction(run.id, { action: "pause", expected_revision: run.revision }), "Fila pausada.")}>
                  Pausar
                </Button>
              )}
              <Button icon={Square} variant="ghost" disabled={busy} onClick={() => void act(() => api.assetQueueAction(run.id, { action: "stop", expected_revision: run.revision }), "Fila parada.")}>
                Parar
              </Button>
            </div>
          )}
        </div>
      )}

      {!open && (
        <div className="asset-queue__new" data-testid="asset-queue-new">
          <label className="field field--inline small">
            <span>Pacote</span>
            <select aria-label="Pacote da fila" value={exportId} onChange={(e) => { setExportId(e.target.value); setCodes(new Set()); }}>
              <option value="">Escolha…</option>
              {usable.map((x) => (
                <option key={x.id} value={x.id}>{x.code} · {x.items.length} item(ns)</option>
              ))}
            </select>
          </label>
          {pack && (
            <ul className="small">
              {pack.items.map((i) => (
                <li key={i.code}>
                  <label className={cx("check", i.stale_reason && "muted")}>
                    <input type="checkbox" disabled={!!i.stale_reason} checked={codes.has(i.code)}
                      onChange={(e) => setCodes((now) => { const next = new Set(now); if (e.target.checked) next.add(i.code); else next.delete(i.code); return next; })} />{" "}
                    <span className="mono">{i.file_prefix}</span> · {i.label}
                    {i.stale_reason && <span className="pipeline-warn"> — {i.stale_reason}</span>}
                  </label>
                </li>
              ))}
            </ul>
          )}
          <div className="button-row small">
            <label className="field field--inline">
              <span>Modelo esperado</span>
              <select aria-label="Modelo esperado" value={expected.model} onChange={(e) => setExpected({ ...expected, model: e.target.value })}>
                {MODELS.map((m) => <option key={m}>{m}</option>)}
              </select>
            </label>
            <label className="field field--inline">
              <span>Formato esperado</span>
              <select aria-label="Formato esperado" value={expected.aspect} onChange={(e) => setExpected({ ...expected, aspect: e.target.value as FlowSettings["aspect"] })}>
                {ASPECTS.map((a) => <option key={a}>{a}</option>)}
              </select>
            </label>
            <label className="field field--inline">
              <span>Quantidade esperada</span>
              <select aria-label="Quantidade esperada" value={expected.count} onChange={(e) => setExpected({ ...expected, count: Number(e.target.value) })}>
                {[1, 2, 3, 4].map((n) => <option key={n} value={n}>x{n}</option>)}
              </select>
            </label>
            <label className="field field--inline">
              <span>Envios por item</span>
              <select aria-label="Envios por item" value={maxAttempts} onChange={(e) => setMaxAttempts(Number(e.target.value))}>
                {[1, 2, 3].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          </div>
          <Button variant="secondary" disabled={busy || !pack || codes.size === 0}
            onClick={() => void act(() => api.assetQueueCreate(projectId, { export_id: exportId, item_codes: [...codes], max_attempts: maxAttempts, expected }), "Fila criada. Nada foi enviado.")}>
            Criar fila ({codes.size}) — não envia
          </Button>
        </div>
      )}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}
