// Biblioteca: fila no Flow a partir de um pacote de imagens (tela de conversa do Flow, pela extensão AlterLife Flow
// no Edge). Criar não envia; só “Iniciar” (com a confirmação de gasto e o projeto do Flow) deixa a extensão enviar, um
// item por vez. As configurações do agente no Flow só são conferidas (nunca alteradas): diferentes → a fila pausa.
// As opções que voltam viram tentativas do item, “a revisar” na tela da cena — a escolha e a revisão são suas.
import { Copy, ListOrdered, Pause, Play, Square } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AgentSettings, AssetExportView, AssetRunView, BridgeStatus } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, cx } from "../../components/ui";

const ASPECTS: AgentSettings["aspect"][] = ["9:16", "3:4", "1:1", "4:3", "16:9"];
const MODELS = ["Nano Banana Pro", "Nano Banana 2", "Nano Banana 2 Lite"];
const ACTIONS = { retry: "Nova tentativa (gasta crédito)", verify: "Procurar de novo (não gasta)", skip: "Pular" } as const;

/** Instrução fixa para o agente do Flow (a pessoa cadastra à mão em “Instruções para o agente”). Reforço da regra. */
export const AGENT_INSTRUCTION =
  "Quando eu enviar um texto que começa com “Imagem de referência —” ou “Edição de imagem —”, use esse texto exatamente " +
  "como está como o comando de geração de imagem: não reescreva, não resuma, não traduza e não acrescente nada. Use as " +
  "imagens anexadas só como o texto disser. Gere direto, no formato, na quantidade e com o modelo das configurações, sem " +
  "perguntar nada antes e sem criar personagens, cenas, coleções ou storyboards.";

export function AssetQueuePanel({ projectId, exports, onChanged }: { projectId: string; exports: AssetExportView[]; onChanged: () => void }) {
  const notify = useToast();
  const [run, setRun] = useState<AssetRunView | null>(null);
  const [bridge, setBridge] = useState<BridgeStatus | null>(null);
  const [exportId, setExportId] = useState("");
  const [codes, setCodes] = useState<Set<string>>(new Set());
  const [expected, setExpected] = useState<AgentSettings>({ aspect: "9:16", count: 2, model: "Nano Banana Pro" });
  const [maxAttempts, setMaxAttempts] = useState(1);
  const [spend, setSpend] = useState(false);
  const [project, setProject] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [current, status] = await Promise.all([api.assetQueueCurrent(projectId), api.bridgeStatus().catch(() => null)]);
      setRun((before) => {
        if (before && current && before.items.flatMap((i) => i.attempts.flatMap((a) => a.files)).length !== current.items.flatMap((i) => i.attempts.flatMap((a) => a.files)).length) onChanged();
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
        Pela extensão AlterLife Flow no Edge, um item por vez: confere as configurações do agente (só lê), anexa as imagens de apoio, cola o texto do item,
        avisa o estúdio e envia. As opções voltam como tentativas do item, a revisar na tela da cena. Criar não envia; nada anda sem você iniciar.
      </p>
      <details className="small">
        <summary>Instrução fixa para o agente do Flow (cadastre à mão em “Instruções para o agente”)</summary>
        <p className="mono" data-testid="agent-instruction">{AGENT_INSTRUCTION}</p>
        <Button size="sm" variant="ghost" icon={Copy} onClick={() => void navigator.clipboard?.writeText(AGENT_INSTRUCTION).then(() => notify("Instrução copiada.", "success"))}>
          Copiar
        </Button>
      </details>

      {run && (
        <div className="asset-queue__run" data-testid="asset-queue-run">
          <p>
            Pacote <span className="mono">{run.export_code}</span> · <strong>{run.status_label}</strong> · esperado no Flow: {run.expected.aspect}, x
            {run.expected.count}, {run.expected.model} · até {run.max_attempts} envio(s) por item
            {run.flow_project ? <> · projeto do Flow <span className="mono">{run.flow_project.slice(0, 8)}…</span></> : null}
          </p>
          {run.pause_reason && <Callout tone="warning" title={run.pause_reason} />}
          <ul className="small">
            {run.items.map((item) => {
              const last = item.attempts[item.attempts.length - 1];
              return (
                <li key={item.id} data-testid="asset-queue-item">
                  <span className="mono">{item.file_prefix}</span> · {item.label} · <strong>{item.status_label}</strong>
                  {item.blocked_reason && <span className="pipeline-warn"> — {item.blocked_reason}</span>}
                  {last?.message && <div className="muted">{last.message}</div>}
                  {last && last.files.length > 0 && <div>Chegaram: {last.files.join(", ")}</div>}
                  {item.actions.map((a) => (
                    <Button key={a} size="sm" variant="ghost" disabled={busy}
                      onClick={() => void act(() => api.assetQueueItemAction(run.id, item.id, { action: a, expected_revision: run.revision }), ACTIONS[a])}>
                      {ACTIONS[a]}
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
                    <input type="checkbox" checked={spend} onChange={(e) => setSpend(e.target.checked)} /> A fila pode gastar créditos do Flow (cada envio gera)
                  </label>
                  <Button icon={Play} variant="primary" disabled={busy || !spend || !project}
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
              <span>Formato esperado</span>
              <select aria-label="Formato esperado" value={expected.aspect} onChange={(e) => setExpected({ ...expected, aspect: e.target.value as AgentSettings["aspect"] })}>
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
              <span>Modelo esperado</span>
              <select aria-label="Modelo esperado" value={expected.model} onChange={(e) => setExpected({ ...expected, model: e.target.value })}>
                {MODELS.map((m) => <option key={m}>{m}</option>)}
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
