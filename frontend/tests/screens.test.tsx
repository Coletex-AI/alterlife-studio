import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type { PackageView } from "../src/api/types";
import { App } from "../src/App";
import { paths } from "../src/navigation";
import { Environment } from "../src/pages/Environment";
import { NewProject } from "../src/pages/NewProject";
import { Projects } from "../src/pages/Projects";
import { Workbench } from "../src/pages/Workbench";
import { diagnostics, media, workspace } from "./fixtures";
import { answerDialog, renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

function pilotPackage(extra: Partial<PackageView> = {}): PackageView {
  return {
    package_id: "pkg1",
    name: "piloto",
    suggested_name: "Piloto 7647297738756967710",
    display_path: "/repo/pacote/piloto",
    readable: true,
    source_url: "https://www.tiktok.com/@watch_dashcam/video/7647297738756967710",
    duration_us: 69_400_000,
    scene_count: 12,
    segment_count: 31,
    frame_count: 35,
    imported_projects: [],
    ...extra,
  };
}

function renderWorkbench() {
  return renderApp(<Workbench projectId={PROJECT} />);
}

describe("estados do estúdio", () => {
  it("mostra carregando e depois os blocos, as etiquetas de incerteza e as pendências", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    let resolve: (value: ReturnType<typeof workspace>) => void = () => undefined;
    vi.spyOn(api, "getProject").mockReturnValue(new Promise((r) => (resolve = r)));
    renderWorkbench();
    expect(screen.getByText("Carregando projeto…")).toBeInTheDocument();
    resolve(workspace());
    expect(await screen.findAllByRole("option")).toHaveLength(3);
    expect(screen.getByText(/3 blocos aproximados · 4 falas automáticas · 3 frames observados/)).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Storyboard 3 pendentes" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Transcrição 4 pendentes" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Você está em" })).toHaveTextContent("Projetos");
  });

  it("erro de servidor oferece tentar de novo", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    const get = vi
      .spyOn(api, "getProject")
      .mockRejectedValueOnce(new ApiError(0, "network_error", "Não foi possível falar com o servidor local."))
      .mockResolvedValueOnce(workspace());
    renderWorkbench();
    expect(await screen.findByText(/Não foi possível falar com o servidor local/)).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Tentar de novo" }));
    expect(await screen.findAllByRole("option")).toHaveLength(3);
    expect(get).toHaveBeenCalledTimes(2);
  });

  it("projeto vazio explica o que fazer e leva ao assistente de importação", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [], segments: [], frames: [], media: [], imports: [] }));
    renderWorkbench();
    expect(await screen.findByText("Projeto vazio.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Importar um pacote neste projeto" }));
    expect(window.location.hash).toBe(`#/novo?destino=${PROJECT}`);
  });

  it("arquivo de vídeo ausente aparece como tal, sem esconder blocos e falas", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ media: [media({ availability: "missing", storage: "linked" })] }));
    renderWorkbench();
    expect(await screen.findByText("Arquivo ausente.")).toBeInTheDocument();
    expect(screen.getByText(/o pacote vinculado pode ter sido movido/)).toBeInTheDocument();
    expect(screen.getAllByRole("option")).toHaveLength(3);
  });

  it("codec sem reprodução com FFmpeg ausente mostra ferramenta indisponível", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics(false));
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(HTMLMediaElement.prototype, "canPlayType").mockImplementation((type: string) =>
      type.includes("avc1") ? "probably" : "",
    );
    renderWorkbench();
    const video = await screen.findByTestId("player-video");
    Object.defineProperty(video, "error", { configurable: true, value: { code: 4 } });
    fireEvent.error(video);
    const panel = await screen.findByTestId("codec-panel");
    expect(panel).toHaveTextContent("O vídeo original não tocou neste navegador");
    await waitFor(() => expect(panel).toHaveTextContent("Ferramenta indisponível"));
    expect(within(panel).queryByRole("button", { name: /Gerar cópia/ })).not.toBeInTheDocument();
  });

  it("codec sem reprodução oferece só formatos que o navegador declara tocar", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics(true));
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(HTMLMediaElement.prototype, "canPlayType").mockImplementation((type: string) =>
      type.includes("vp9") ? "probably" : "",
    );
    const create = vi.spyOn(api, "createCompatCopy").mockRejectedValue(new ApiError(502, "tool_failed", "FFmpeg falhou (código 1)."));
    renderWorkbench();
    const video = await screen.findByTestId("player-video");
    Object.defineProperty(video, "error", { configurable: true, value: { code: 4 } });
    fireEvent.error(video);
    const panel = await screen.findByTestId("codec-panel");
    await waitFor(() => expect(within(panel).getByRole("button", { name: /Gerar cópia VP9\/Opus/ })).toBeEnabled());
    expect(within(panel).queryByRole("button", { name: /H\.264/ })).not.toBeInTheDocument();
    await userEvent.setup().click(within(panel).getByRole("button", { name: /Gerar cópia VP9\/Opus/ }));
    expect(create).toHaveBeenCalledWith("m1", "vp9_opus_webm", expect.objectContaining({ error: expect.any(String) }));
    expect(await within(panel).findByText("FFmpeg falhou (código 1).")).toBeInTheDocument();
  });

  it("vídeo que carrega só o áudio é tratado como codec sem reprodução", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics(true));
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    renderWorkbench();
    const video = await screen.findByTestId("player-video");
    fireEvent.loadedMetadata(video);
    expect(await screen.findByTestId("codec-panel")).toHaveTextContent("só o áudio");
  });

  it("trocar de bloco com alterações não salvas pede confirmação no diálogo", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    renderWorkbench();
    await screen.findAllByRole("option");
    await user.type(screen.getByLabelText("Título"), " editado");
    await user.click(screen.getByTestId("block-item-2"));
    await answerDialog(user, "Continuar editando");
    expect(screen.getByRole("region", { name: "Bloco 01" })).toBeInTheDocument();
    expect(screen.getByLabelText("Título")).toHaveValue("Bloco 1 editado");
    await user.click(screen.getByTestId("block-item-2"));
    await answerDialog(user, "Descartar e continuar");
    expect(await screen.findByRole("region", { name: "Bloco 02" })).toBeInTheDocument();
  });

  it("transcrição pendente quando o pacote não trouxe falas", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    const empty = workspace({ segments: [] });
    empty.blocks = empty.blocks.map((b) => ({ ...b, transcript_segment_ids: [] }));
    empty.transcript_review = { ...empty.transcript_review, total: 0, counts: { ...empty.transcript_review.counts, needs_review: 0 } };
    vi.spyOn(api, "getProject").mockResolvedValue(empty);
    renderWorkbench();
    await screen.findAllByRole("option");
    await userEvent.setup().click(screen.getByRole("tab", { name: /Transcrição/ }));
    expect(screen.getByText("Transcrição pendente.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Acrescentar fala/ })).toBeInTheDocument();
  });

  it("aprovação do storyboard inteiro fica bloqueada até cada bloco ser aprovado", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    renderWorkbench();
    const button = await screen.findByRole("button", { name: "Aprovar storyboard (rev 1)" });
    expect(button).toBeDisabled();
    expect(screen.getByText("Faltam 3 blocos para liberar a aprovação do storyboard inteiro.")).toBeInTheDocument();
  });

  it("storyboard com trecho fora dos blocos explica por que não pode ser aprovado", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    const ws = workspace();
    ws.blocks = ws.blocks.map((b) => ({ ...b, review: { state: "approved", approved_revision: 1, last_decision: null } }));
    const problem = "O trecho 0,00–1,00 s, no início do vídeo, não está em nenhum bloco.";
    ws.storyboard_review = {
      ...ws.storyboard_review,
      counts: { ...ws.storyboard_review.counts, needs_review: 0, approved: 3 },
      can_approve: false,
      problems: [problem],
    };
    vi.spyOn(api, "getProject").mockResolvedValue(ws);
    renderWorkbench();
    const box = await screen.findByTestId("aggregate-problems");
    expect(box).toHaveTextContent("O storyboard não pode ser aprovado assim:");
    expect(box).toHaveTextContent(problem);
    expect(screen.queryByText(/Faltam 0 blocos/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Aprovar storyboard (rev 1)" })).toBeDisabled();
    // Nem a aba nem o cartão do bloco dizem que falta só aprovar o conjunto.
    expect(screen.getByRole("tab", { name: "Storyboard precisa de ajuste" })).toBeInTheDocument();
    expect(screen.getByText(/há trecho do vídeo fora dos blocos/)).toBeInTheDocument();
    expect(screen.queryByText(/Falta aprovar o storyboard inteiro/)).not.toBeInTheDocument();
  });

  it("menu Exportar oferece os quatro arquivos", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    renderWorkbench();
    await screen.findAllByRole("option");
    const toggle = screen.getByRole("button", { name: "Exportar" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const base = `/api/projects/${PROJECT}/exports/`;
    expect(screen.getByRole("link", { name: /Storyboard \(JSON\)/ })).toHaveAttribute("href", `${base}storyboard.json`);
    expect(screen.getByRole("link", { name: /Storyboard \(Markdown\)/ })).toHaveAttribute("href", `${base}storyboard.md`);
    expect(screen.getByRole("link", { name: /Transcrição \(SRT\)/ })).toHaveAttribute("href", `${base}transcript.srt`);
    expect(screen.getByRole("link", { name: /Pacote de revisão/ })).toHaveAttribute("href", `${base}review-package.zip`);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("link", { name: /Storyboard \(JSON\)/ })).not.toBeInTheDocument();
  });

  it("guia rápido pode ser ocultado e continua oculto", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    const { unmount } = renderWorkbench();
    await screen.findAllByRole("option");
    expect(screen.getByRole("region", { name: "Como revisar" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Ocultar o guia" }));
    expect(screen.queryByRole("region", { name: "Como revisar" })).not.toBeInTheDocument();
    unmount();
    renderWorkbench();
    await screen.findAllByRole("option");
    expect(screen.queryByRole("region", { name: "Como revisar" })).not.toBeInTheDocument();
  });

  it("linha do tempo tem legenda explicando cores e listras", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    renderWorkbench();
    await screen.findAllByRole("option");
    const legend = screen.getByRole("list", { name: "Legenda da linha do tempo" });
    expect(legend).toHaveTextContent("Bloco: precisa revisar");
    expect(legend).toHaveTextContent("Fala que atravessa o limite entre dois blocos (é uma fala só)");
    expect(legend).toHaveTextContent("Posição do vídeo");
  });
});

describe("tela de projetos", () => {
  it("sem projetos, mostra o piloto encontrado e um único caminho para começar", async () => {
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    vi.spyOn(api, "listPackages").mockResolvedValue([pilotPackage()]);
    renderApp(<Projects onOpen={vi.fn()} />);
    expect(await screen.findByRole("heading", { name: "Comece pelo piloto" })).toBeInTheDocument();
    expect(await screen.findByText("69,4 s · 12 blocos · 31 falas · 35 frames")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Importar o piloto" })).toHaveAttribute("href", "#/novo?pacote=pkg1");
    const steps = screen.getAllByRole("listitem").map((item) => item.textContent);
    expect(steps.join(" | ")).toMatch(/Importar.*Revisar.*Aprovar e exportar/);
  });

  it("cada projeto mostra capa, progresso e o próximo passo", async () => {
    const onOpen = vi.fn();
    vi.spyOn(api, "listProjects").mockResolvedValue([workspace().project]);
    vi.spyOn(api, "listPackages").mockResolvedValue([pilotPackage()]);
    renderApp(<Projects onOpen={onOpen} />);
    const card = await screen.findByTestId("project-card");
    expect(within(card).getByRole("heading", { name: "Projeto de teste" })).toBeInTheDocument();
    expect(within(card).getByRole("img", { name: "0 de 3 blocos aprovados" })).toBeInTheDocument();
    expect(within(card).getByRole("img", { name: "0 de 4 falas aprovadas" })).toBeInTheDocument();
    expect(card).toHaveTextContent("Próximo passo: Revisar 3 blocos pendentes");
    await userEvent.setup().click(within(card).getByRole("button", { name: "Abrir estúdio" }));
    expect(onOpen).toHaveBeenCalledWith(PROJECT);
  });
});

describe("assistente de novo projeto", () => {
  it("importa o pacote em etapas: origem, modo, confirmação e pronto", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "listPackages").mockResolvedValue([pilotPackage()]);
    const importPilot = vi.spyOn(api, "importPilot").mockResolvedValue({
      project_id: PROJECT,
      created: true,
      import_id: "i",
      diagnostics: [{ level: "info", code: "media_hash_ok", message: "SHA-256 do vídeo confere com o declarado." }],
    });
    const onOpen = vi.fn();
    renderApp(<NewProject initialPackageId="pkg1" onOpen={onOpen} />);
    expect(await screen.findByRole("heading", { name: "De onde vem o projeto?" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Pacote “piloto”/ })).toBeChecked();
    expect(screen.getByRole("list", { name: "Etapas" })).toHaveTextContent("Atual: Origem");
    await user.click(screen.getByRole("button", { name: "Continuar" }));

    expect(screen.getByRole("heading", { name: "Como trazer os arquivos?" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Copiar para o estúdio/ })).toBeChecked();
    await user.click(screen.getByRole("radio", { name: /Vincular \(somente leitura\)/ }));
    const name = screen.getByLabelText("Nome do projeto");
    await user.clear(name);
    await user.type(name, "Meu piloto");
    await user.click(screen.getByRole("button", { name: "Continuar" }));

    expect(screen.getByRole("heading", { name: "Confirme a importação" })).toBeInTheDocument();
    expect(screen.getByText("Vincular (somente leitura)")).toBeInTheDocument();
    expect(screen.getByText(/Nada é aprovado automaticamente/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Importar" }));
    expect(importPilot).toHaveBeenCalledWith({
      package_id: "pkg1",
      mode: "link",
      name: "Meu piloto",
      allow_duplicate: false,
      target_project_id: undefined,
    });
    expect(await screen.findByRole("heading", { name: "Projeto pronto para revisão" })).toBeInTheDocument();
    expect(screen.getByText("SHA-256 do vídeo confere com o declarado.")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Etapas" })).toHaveTextContent("Concluída: Pronto");
    await user.click(screen.getByRole("button", { name: "Abrir estúdio" }));
    expect(onOpen).toHaveBeenCalledWith(PROJECT);
  });

  it("pacote já importado não duplica sem escolha explícita", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "listPackages").mockResolvedValue([pilotPackage({ imported_projects: [{ id: PROJECT, name: "Piloto x" }] })]);
    const importPilot = vi.spyOn(api, "importPilot").mockResolvedValue({ project_id: PROJECT, created: true, diagnostics: [] });
    renderApp(<NewProject initialPackageId="pkg1" onOpen={vi.fn()} />);
    expect(await screen.findByText(/Já importado como/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    expect(screen.getByText(/Este pacote já foi importado como “Piloto x”/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continuar" })).toBeDisabled();
    await user.click(screen.getByLabelText(/Criar outro projeto independente mesmo assim/));
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    await user.click(screen.getByRole("button", { name: "Importar" }));
    expect(importPilot).toHaveBeenCalledWith(expect.objectContaining({ allow_duplicate: true }));
  });

  it("projeto vazio é criado e oferece importar um pacote nele", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "listPackages").mockResolvedValue([pilotPackage()]);
    const create = vi.spyOn(api, "createProject").mockResolvedValue({ ...workspace().project, name: "Vazio", block_count: 0 });
    renderApp(<NewProject onOpen={vi.fn()} />);
    await user.click(await screen.findByRole("radio", { name: /Projeto vazio/ }));
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    await user.type(screen.getByLabelText("Nome"), "Vazio");
    await user.click(screen.getByRole("button", { name: "Criar projeto" }));
    expect(create).toHaveBeenCalledWith({ name: "Vazio", language: "pt-BR", aspect_ratio: "9:16" });
    expect(await screen.findByRole("heading", { name: "Projeto “Vazio” criado" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Importar um pacote agora" }));
    expect(window.location.hash).toBe(`#/novo?destino=${PROJECT}`);
  });
});

describe("ambiente", () => {
  it("mostra servidor, FFmpeg indisponível e as pastas de pacotes", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics(false));
    renderApp(<Environment />); // a página tem o quadro da vez do Flow (usa os avisos do app)
    expect(await screen.findByRole("region", { name: "Servidor" })).toHaveTextContent("Só este computador");
    expect(screen.getByRole("region", { name: "FFmpeg" })).toHaveTextContent("Indisponível");
    expect(screen.getByRole("region", { name: "FFmpeg" })).toHaveTextContent("FFmpeg não encontrado no PATH.");
    expect(screen.getByRole("region", { name: "Pastas de pacotes" })).toHaveTextContent("/pacote/piloto");
  });
});

describe("app", () => {
  it("troca o tema e lembra a escolha", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    vi.spyOn(api, "listPackages").mockResolvedValue([]);
    render(<App />);
    expect(document.documentElement.dataset.theme).toBe("dark");
    await user.click(screen.getByRole("button", { name: "Tema claro" }));
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(screen.getByRole("button", { name: "Tema claro" })).toHaveAttribute("aria-pressed", "true");
    expect(window.localStorage.getItem("alterlife.tema")).toBe("claro");
  });

  it("sair do estúdio com alterações não salvas pede confirmação", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    vi.spyOn(api, "listPackages").mockResolvedValue([]);
    window.location.hash = `#/projeto/${PROJECT}`;
    render(<App />);
    await screen.findAllByRole("option");
    await user.type(screen.getByLabelText("Título"), " editado");
    await user.click(screen.getAllByRole("link").find(link => link.getAttribute("href") === paths.environment)!);
    await answerDialog(user, "Continuar editando");
    // Continua no estúdio (o endereço guarda o bloco aberto).
    expect(window.location.hash).toBe(`#/projeto/${PROJECT}?bloco=b1`);
    await user.click(screen.getAllByRole("link").find(link => link.getAttribute("href") === paths.environment)!);
    await answerDialog(user, "Descartar e sair");
    await waitFor(() => expect(window.location.hash).toBe("#/ambiente"));
  });
});
