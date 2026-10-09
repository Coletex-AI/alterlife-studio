// P64 — recarga da Área da Cena: trava comum das mutações e desatualização calculada no render (contrato F2-15 +
// complemento F215-P1/P2, critérios 1–13). Harness adaptado do controle F2-15 (aceito): só a API é substituída, com
// respostas sintéticas retidas, liberadas ou recusadas por regra; ScenePage, useResource, useFlowStatus e os filhos são
// os de produção.
import { act, fireEvent, renderHook, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Profiler, useEffect, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { PipelineScene, PipelineView, PromptView } from "../src/api/types";
import { useFlowStatus } from "../src/lib/useFlowStatus";
import { ScenePage } from "../src/pages/scene/ScenePage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const TAG: Record<string, string> = { [A]: "A", [B]: "B" };
const N = 4;
const READS = ["getProject", "pipeline", "promptsBoard", "narrative", "getLibrary", "listResults", "listFlowExports", "getTimeline", "listAssetExports", "flowOccurrences", "sceneContinuation"];

const STAGES = ["leitura", "titulo", "biblioteca", "prompt", "aprovacao", "producao"].map((key) => ({
  key, label: key, status: "ok", summary: `Etapa ${key}`, details: [], warnings: [],
})); // prettier-ignore

function dataFor(pid: string) {
  const t = TAG[pid]!;
  const low = t.toLowerCase();
  const ids = Array.from({ length: N }, (_, i) => i + 1);
  const scene = (n: number) =>
    ({
      block_id: `${low}${n}`, position: n, title: `${t} cena ${n}`, production_title: `${t} · Título ${n}`,
      start_us: (n - 1) * 5_000_000, end_us: n * 5_000_000, stages: STAGES, blocker: null, choices: [], production: "pacote_pronto", package: null,
      next: { kind: "aprovar_conjunto", stage: "aprovacao", label: "Aprovar em conjunto (só o pendente)", summary: [`Item ${t}${n}`], needs_choice: false },
    }) as unknown as PipelineScene; // prettier-ignore
  const prompt = (n: number) =>
    ({
      id: `${low}p${n}`, revision: 3, text: `Texto ${t}${n}`, review: { state: "approved" },
      fields: { action: `Ação ${t}${n}.`, camera: "Plano médio.", composition: "9:16.", dialogue: `Fala ${t}${n}`, planned_duration_us: 5_000_000 },
      dependencies: { video_reference_ids: [], cast: [{ entity_id: "pai", entity_name: "Pai", variant_name: null, references: [{ reference_id: `ref-${low}${n}`, caption: "Pai", scope: "aparencia" }] }] },
      video_reference_problems: [],
    }) as unknown as PromptView; // prettier-ignore
  const w = workspace();
  return {
    getProject: { ...w, project: { ...w.project, id: pid, name: `Projeto ${t}` } },
    pipeline: { project_id: pid, reading_version: "v", scenes: ids.map(scene), export_defaults: { model: null, mode: "reconstruction" }, counts: {}, image_results: [], appearance_decisions: [], image_packages: [] } as unknown as PipelineView,
    promptsBoard: {
      project_id: pid, counts: {}, without_prompt: 0, pending_proposals: 0, orphans: [],
      entries: ids.map((i) => ({ block_id: `${low}${i}`, position: i, revision: 1, prompt: prompt(i),
        cast: [{ entity_id: "pai", kind: "character", name: "Pai", entity_revision: 1, entity_state: "approved", references: [] }] })),
    },
    narrative: {
      project_id: pid, coverage: {}, proposals: [],
      blocks: ids.map((i) => ({ block_id: `${low}${i}`, position: i, current_title: `${t} ${i}`, start_us: 0, end_us: 1, pending_proposals: 0, versions: 1,
        reading: { block_id: `${low}${i}`, title: `${t} ${i}`, setting_name: "Sala", characters: [{ name: "pai", behavior: [] }], objects: [], dialogue: [], uncertainties: [] } })),
    },
    getLibrary: { project_id: pid, counts: {}, suggestions_available: false, entities: [] },
    // Cena 1 com quadro inicial aprovado (habilita as caixas de referência do vídeo); as outras, sem.
    listResults: [{ id: `r-${low}1`, block_id: `${low}1`, frame: "inicio", status: "approved", sha256: "a".repeat(64), original_name: "quadro.png", stages: null, revision: 1 }],
    listFlowExports: [], getTimeline: { clips: [] }, listAssetExports: [],
    flowOccurrences: { project_id: pid, last: [], history: [] },
    sceneContinuation: { continues_from: null, continued_by: [], chain: null },
    assetQueueCurrent: { id: `fila-${t}`, project_id: pid, status: "ready", status_label: `fila de ${t}`, items: [] },
    runPipeline: { run_id: `r${t}`, steps: [], skipped: [], message: `feito no ${t}` },
    createFlowExport: { id: `pk-${low}`, code: `pk${low}`, items: [] },
  } as Record<string, unknown>; // prettier-ignore
}
const CAPS = [{ key: "video-omni", operation: "video", label: "Vídeo — Omni", confirmed_references: 4, flow_label: "Omni 1.1 Flash", durations_s: [4], costs_720p: { "4": 7 } }];
const SHARED: Record<string, unknown> = { flowCapabilities: CAPS, bridgeStatus: { links: [] } };

type Decision = "hold" | "auto" | { fail: string };
interface Call { seq: number; name: string; pid: string | null; estado: "ok" | "erro" | "retida" | "pendente"; deliver: () => void; refuse: (e: Error) => void }
type Policy = (name: string, pid: string | null) => Decision;

function control(initial: Policy) {
  let policy = initial;
  const calls: Call[] = [];
  const unexpected: string[] = [];
  const target = api as unknown as Record<string, (...args: unknown[]) => unknown>;
  for (const key of Object.keys(target)) {
    if (typeof target[key] !== "function") continue;
    vi.spyOn(target, key).mockImplementation(((...args: unknown[]) => {
      const pid = typeof args[0] === "string" && TAG[args[0]] ? (args[0] as string) : null;
      const values = pid ? dataFor(pid) : SHARED;
      if (!(key in values)) {
        unexpected.push(key);
        return Promise.reject(new Error(`chamada inesperada: ${key}`));
      }
      let resolve: (v: unknown) => void = () => undefined;
      let reject: (e: Error) => void = () => undefined;
      const promise = new Promise<unknown>((ok, fail) => {
        resolve = ok;
        reject = fail;
      });
      const call: Call = {
        seq: calls.length + 1, name: key, pid, estado: "pendente",
        deliver: () => { call.estado = "ok"; resolve(values[key]); },
        refuse: (e) => { call.estado = "erro"; reject(e); },
      }; // prettier-ignore
      calls.push(call);
      const d = policy(key, pid);
      if (d === "auto") call.deliver();
      else if (d === "hold") call.estado = "retida";
      else call.refuse(new Error(d.fail));
      return promise;
    }) as never);
  }
  return {
    calls,
    unexpected,
    setPolicy: (p: Policy) => void (policy = p),
    held: (f: (c: Call) => boolean = () => true) => calls.filter((c) => c.estado === "retida" && f(c)),
    releaseAll: async (f: (c: Call) => boolean = () => true) => {
      for (let round = 0; round < 6; round++) {
        const now = calls.filter((c) => c.estado === "retida" && f(c));
        if (!now.length) break;
        await act(async () => now.forEach((c) => c.deliver()));
        await act(async () => {});
      }
    },
    names: (from: number) => calls.slice(from).map((c) => c.name),
  };
}

const auto: Policy = () => "auto";
const q = (s: string) => document.querySelector(s);
const button = (text: string) => Array.from(document.querySelectorAll(".scene-page button")).find((b) => b.textContent?.includes(text)) as HTMLButtonElement | undefined;
const main = () => button("Aprovar em conjunto");
const frameA = () => button("Montar o pacote do quadro inicial");
const frameB = () => button("Montar o pacote do quadro final");
const importInput = () => screen.queryByLabelText("Importar resultados gerados") as HTMLInputElement | null;
const flush = () => act(async () => {});

interface Snap {
  titulo: boolean;
  carregando: boolean;
  atualizando: boolean;
  principal: "disponível" | "indisponível" | "ausente";
}
const snap = (): Snap => {
  const m = main();
  return {
    titulo: !!q('[data-testid="scene-title"]'),
    carregando: !!screen.queryByText("Carregando…"),
    atualizando: !!q('[data-testid="scene-updating"]'),
    principal: m ? (m.disabled ? "indisponível" : "disponível") : "ausente",
  };
};
function Observed({ log, children }: { log: Snap[]; children: React.ReactNode }) {
  return (
    <Profiler id="cena" onRender={() => void log.push(snap())}>
      {children}
    </Profiler>
  );
}

/** Como o App: a página tem key = projeto e recebe o bloco da rota (hash); trocar de cena não desmonta. */
function Routed({ projectId, initial }: { projectId: string; initial: string }) {
  const [blockId, setBlockId] = useState(initial);
  useEffect(() => {
    const onHash = () => {
      const m = /\/cena\/([^/?]+)/.exec(window.location.hash);
      if (m) setBlockId(m[1]!);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  return <ScenePage key={projectId} projectId={projectId} blockId={blockId} />;
}

/** Troca de projeto como o App (outra key), mantendo os provedores do renderApp. */
let switchProject: (pid: string) => void = () => undefined;
function ProjectSwitch({ initial }: { initial: string }) {
  const [pid, setPid] = useState(initial);
  switchProject = setPid;
  return <ScenePage key={pid} projectId={pid} blockId={`${TAG[pid]!.toLowerCase()}1`} />;
}

/** Chama o onClick do React diretamente, contornando o disabled (o React não despacha clique em botão disabled). */
function callHandler(el: HTMLElement) {
  const key = Object.keys(el).find((k) => k.startsWith("__reactProps$"))!;
  (el as unknown as Record<string, { onClick: () => void }>)[key]!.onClick();
}

let consoleErrors: string[] = [];
beforeEach(() => {
  sessionStorage.clear();
  consoleErrors = [];
  vi.stubGlobal("fetch", (() => Promise.reject(new Error("rede bloqueada no teste P64"))) as never);
  vi.spyOn(console, "error").mockImplementation((...args: unknown[]) => void consoleErrors.push(String(args[0]).slice(0, 200)));
});
afterEach(() => vi.unstubAllGlobals());

async function open(policy: Policy, blockId = "a2", log: Snap[] = []) {
  const ctl = control(policy);
  window.location.hash = `#/projeto/${A}/cena/${blockId}`;
  const view = renderApp(
    <Observed log={log}>
      <Routed projectId={A} initial={blockId} />
    </Observed>,
  );
  await screen.findByTestId("scene-title");
  await ctl.releaseAll();
  await waitFor(() => expect(main()?.disabled).toBe(false));
  return { ctl, view, log };
}

describe("P64 — trava comum das mutações (F215-P1)", () => {
  it("1. ação de um filho adquire a trava: as outras mutações ficam indisponíveis, navegação e leitura não", async () => {
    const { ctl } = await open((name) => (name === "createFlowExport" ? "hold" : "auto"));
    await userEvent.setup().click(frameA()!);
    expect(ctl.held((c) => c.name === "createFlowExport")).toHaveLength(1);
    expect(main()!.disabled).toBe(true);
    expect(frameB()!.disabled).toBe(true);
    expect(importInput()!.disabled).toBe(true);
    expect((screen.getByLabelText("Ir para a cena") as HTMLSelectElement).disabled).toBe(false);
    expect(screen.getByRole("button", { name: "Frames (opcional)" })).not.toBeDisabled();
    await ctl.releaseAll();
    await waitFor(() => expect(main()!.disabled).toBe(false));
    expect(ctl.unexpected).toEqual([]);
  });

  it("2. guarda antes do disparo: dois cliques no mesmo turno e um em outro filho geram uma chamada só", async () => {
    const { ctl } = await open((name) => (name === "createFlowExport" ? "hold" : "auto"));
    const a = frameA()!;
    const b = frameB()!;
    act(() => {
      fireEvent.click(a);
      fireEvent.click(a);
      fireEvent.click(b);
    });
    await flush();
    expect(ctl.calls.filter((c) => c.name === "createFlowExport")).toHaveLength(1);
  });

  it("3. concorrência: com a ação principal retida, um handler de filho chamado contornando o disabled não chama a API", async () => {
    const { ctl } = await open((name) => (name === "runPipeline" ? "hold" : "auto"));
    await userEvent.setup().click(main()!);
    const a = frameA()!;
    expect(a.disabled).toBe(true);
    await act(async () => callHandler(a));
    await flush();
    expect(ctl.calls.filter((c) => c.name === "createFlowExport")).toHaveLength(0);
    expect(await screen.findByText("Aguarde a ação em curso terminar.")).toBeInTheDocument();
  });

  it("4. fim da ação antes da recarga: nenhum commit com mutação disponível até os cinco principais confirmarem", async () => {
    const log: Snap[] = [];
    const { ctl } = await open((name) => (name === "runPipeline" ? "hold" : "auto"), "a2", log);
    await userEvent.setup().click(main()!);
    ctl.setPolicy((name) => (READS.includes(name) ? "hold" : "auto"));
    const from = log.length;
    await act(async () => ctl.held((c) => c.name === "runPipeline").forEach((c) => c.deliver()));
    await flush();
    const between = log.slice(from);
    expect(between.length).toBeGreaterThan(0);
    expect(between.filter((s) => s.principal === "disponível")).toEqual([]);
    expect(between.every((s) => s.titulo && !s.carregando)).toBe(true);
    await ctl.releaseAll();
    await waitFor(() => expect(main()!.disabled).toBe(false));
  });

  it("5. falha da ação: libera a trava, pede a recarga (todas as leituras) e mostra o erro só na cena de origem", async () => {
    const { ctl } = await open((name) => (name === "runPipeline" ? { fail: "falha sintética da ação" } : "auto"));
    const before = ctl.calls.length;
    await userEvent.setup().click(main()!);
    expect(await screen.findByText("falha sintética da ação")).toBeInTheDocument();
    await waitFor(() => expect(ctl.names(before).filter((n) => READS.includes(n)).sort()).toEqual([...READS].sort()));
    await waitFor(() => expect(main()!.disabled).toBe(false));
    await userEvent.setup().selectOptions(screen.getByLabelText("Ir para a cena"), "a3");
    await waitFor(() => expect(screen.getByTestId("scene-title")).toHaveTextContent("Cena 03"));
    expect(screen.queryByText("falha sintética da ação")).toBeNull();
  });

  it("6. conclusão depois da desmontagem não gera commit nem erro", async () => {
    const log: Snap[] = [];
    const { ctl, view } = await open((name) => (name === "runPipeline" ? "hold" : "auto"), "a2", log);
    await userEvent.setup().click(main()!);
    view.unmount();
    const from = log.length;
    await act(async () => ctl.held().forEach((c) => c.deliver()));
    await flush();
    expect(log.length).toBe(from);
    expect(consoleErrors).toEqual([]);
  });

  it("7. navegação: trocar de cena com a ação retida mantém as mutações indisponíveis; o resultado só aparece na cena de origem; sair e voltar começa livre", async () => {
    const { ctl, view } = await open((name) => (name === "runPipeline" ? "hold" : "auto"));
    const user = userEvent.setup();
    await user.click(main()!);
    await user.selectOptions(screen.getByLabelText("Ir para a cena"), "a3");
    await waitFor(() => expect(screen.getByTestId("scene-title")).toHaveTextContent("Cena 03"));
    expect(main()!.disabled).toBe(true);
    expect(frameA()!.disabled).toBe(true);
    await ctl.releaseAll();
    await waitFor(() => expect(main()!.disabled).toBe(false));
    expect(q('[data-testid="scene-run-result"]')).toBeNull(); // o resultado é da cena 02
    view.unmount();
    const ctl2 = control(auto);
    renderApp(<ScenePage key={A} projectId={A} blockId="a2" />);
    await screen.findByTestId("scene-title");
    await waitFor(() => expect(main()!.disabled).toBe(false));
    expect(ctl2.calls.map((c) => c.name).sort()).toEqual([...READS, "flowCapabilities", "bridgeStatus", "assetQueueCurrent"].sort());
  });
});

describe("P64 — desatualização calculada no render (F215-P2)", () => {
  it("8. primeiro render depois da ação: título visível, marcado como atualizando; nenhum “Carregando…”; a ação e cada leitura uma vez", async () => {
    const log: Snap[] = [];
    const { ctl } = await open(auto, "a2", log);
    ctl.setPolicy((name) => (READS.includes(name) ? "hold" : "auto"));
    const before = ctl.calls.length;
    const from = log.length;
    await userEvent.setup().click(main()!);
    await flush();
    const after = log.slice(from);
    expect(after.some((s) => s.atualizando)).toBe(true);
    expect(after.every((s) => s.titulo && !s.carregando)).toBe(true);
    await ctl.releaseAll();
    await waitFor(() => expect(main()!.disabled).toBe(false));
    expect(ctl.names(before).sort()).toEqual(["runPipeline", ...READS].sort());
    expect(log.slice(from).filter((s) => s.carregando)).toEqual([]);
  });

  it("9. respostas parciais: só a Esteira nova chega → atualizando e indisponível; os outros principais chegam → disponível", async () => {
    const { ctl } = await open(auto);
    ctl.setPolicy((name) => (READS.includes(name) ? "hold" : "auto"));
    await userEvent.setup().click(main()!);
    await flush();
    await act(async () => ctl.held((c) => c.name === "pipeline").forEach((c) => c.deliver()));
    await flush();
    expect(q('[data-testid="scene-updating"]')).not.toBeNull();
    expect(screen.getByTestId("scene-title")).toBeInTheDocument();
    expect(main()!.disabled).toBe(true);
    await ctl.releaseAll();
    await waitFor(() => expect(main()!.disabled).toBe(false));
    expect(q('[data-testid="scene-updating"]')).toBeNull();
  });

  it("10. falha de um principal na recarga: desatualizado e indisponível; “Tentar de novo” pede só o que falhou, na mesma revisão", async () => {
    const { ctl } = await open(auto);
    ctl.setPolicy((name) => (name === "promptsBoard" ? { fail: "falha sintética em promptsBoard" } : "auto"));
    await userEvent.setup().click(main()!);
    const alerta = await screen.findByTestId("scene-stale-error");
    expect(alerta).toHaveTextContent("falha sintética em promptsBoard");
    expect(screen.getByTestId("scene-title")).toBeInTheDocument();
    expect(main()!.disabled).toBe(true);
    expect(frameA()!.disabled).toBe(true);
    ctl.setPolicy(auto);
    const before = ctl.calls.length;
    await userEvent.setup().click(within(alerta).getByRole("button", { name: "Tentar de novo" }));
    await waitFor(() => expect(main()!.disabled).toBe(false));
    expect(ctl.names(before)).toEqual(["promptsBoard"]);
    expect(q('[data-testid="scene-stale-error"]')).toBeNull();
  });

  it("11. resposta antiga não confirma a revisão atual nem libera ações", async () => {
    const { ctl } = await open(auto);
    ctl.setPolicy((name) => (name === "pipeline" ? "hold" : name === "promptsBoard" ? { fail: "falha sintética" } : "auto"));
    await userEvent.setup().click(main()!);
    const alerta = await screen.findByTestId("scene-stale-error");
    ctl.setPolicy((name) => (name === "pipeline" ? "hold" : "auto"));
    await userEvent.setup().click(within(alerta).getByRole("button", { name: "Tentar de novo" }));
    const pipelines = ctl.held((c) => c.name === "pipeline");
    expect(pipelines).toHaveLength(2);
    await act(async () => pipelines[0]!.deliver()); // a do pedido anterior
    await flush();
    expect(main()!.disabled).toBe(true);
    expect(q('[data-testid="scene-updating"]')).not.toBeNull();
    await act(async () => pipelines[1]!.deliver());
    await waitFor(() => expect(main()!.disabled).toBe(false));
  });

  it("12. falha de capacidades e montagem: leitura com reserva; caixas de referência indisponíveis; as outras mutações seguem", async () => {
    await open(auto, "a1");
    const ok = screen.getByLabelText(/Usar como referência extra no pacote — Pai/) as HTMLInputElement;
    expect(ok.disabled).toBe(false); // linha de base: com capacidades, a caixa está disponível
    vi.restoreAllMocks();
    vi.spyOn(console, "error").mockImplementation(() => undefined);
  });

  it("12b. (continuação) com capacidades e montagem falhando", async () => {
    const ctl = control((name) => (name === "flowCapabilities" || name === "getTimeline" ? { fail: "fora do ar" } : "auto"));
    renderApp(<ScenePage key={A} projectId={A} blockId="a1" />);
    await screen.findByTestId("scene-title");
    await ctl.releaseAll();
    await waitFor(() => expect(main()!.disabled).toBe(false));
    const box = screen.getByLabelText(/Usar como referência extra no pacote — Pai/) as HTMLInputElement;
    expect(box.disabled).toBe(true);
    expect(frameB()!.disabled).toBe(false);
    expect(q('[data-testid="scene-stale-error"]')).toBeNull(); // auxiliares não derrubam a página
  });

  it("13a. regressão 1c: o indicador do Flow não mostra a fila de um projeto anterior que responde por último", async () => {
    const ctl = control((name, pid) => (name === "assetQueueCurrent" && pid === A ? "hold" : "auto"));
    const { result, rerender } = renderHook(({ pid }) => useFlowStatus(pid, 60_000), { initialProps: { pid: A } });
    rerender({ pid: B });
    await waitFor(() => expect(result.current.run?.id).toBe("fila-B"));
    await act(async () => ctl.held().forEach((c) => c.deliver()));
    await flush();
    expect(result.current.run?.id).toBe("fila-B");
  });

  it("13b. regressão 1a: trocar de projeto (key) isola a página do anterior", async () => {
    const ctl = control((_name, pid) => (pid === A ? "hold" : "auto"));
    renderApp(<ProjectSwitch initial={A} />);
    await flush();
    act(() => switchProject(B));
    await screen.findByTestId("scene-title");
    await ctl.releaseAll((c) => c.pid !== A);
    await waitFor(() => expect(screen.getByTestId("scene-title")).toHaveTextContent("B · Título 1"));
    await act(async () => ctl.held().forEach((c) => c.deliver()));
    await flush();
    expect(screen.getByTestId("scene-title")).toHaveTextContent("B · Título 1");
    expect(document.body.textContent).not.toContain("Projeto A");
  });
});
