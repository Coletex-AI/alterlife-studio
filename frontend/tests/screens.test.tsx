import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import { Projects } from "../src/pages/Projects";
import { Workbench } from "../src/pages/Workbench";
import { diagnostics, media, workspace } from "./fixtures";

const PROJECT = "11111111-1111-4111-8111-111111111111";

function renderWorkbench() {
  return render(<Workbench projectId={PROJECT} onBack={vi.fn()} onOpenProject={vi.fn()} />);
}

describe("estados da tela de revisão", () => {
  it("mostra carregando e depois os blocos e as etiquetas de incerteza", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    let resolve: (value: ReturnType<typeof workspace>) => void = () => undefined;
    vi.spyOn(api, "getProject").mockReturnValue(new Promise((r) => (resolve = r)));
    renderWorkbench();
    expect(screen.getByRole("status")).toHaveTextContent("Carregando projeto");
    resolve(workspace());
    expect(await screen.findAllByRole("option")).toHaveLength(3);
    expect(screen.getByText(/3 blocos aproximados · 4 falas automáticas · 3 frames observados/)).toBeInTheDocument();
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

  it("projeto vazio explica o que fazer e oferece importar nele", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "listPackages").mockResolvedValue([]);
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [], segments: [], frames: [], media: [], imports: [] }));
    renderWorkbench();
    expect(await screen.findByText("Projeto vazio.")).toBeInTheDocument();
    expect(await screen.findByText(/Nenhum pacote encontrado/)).toBeInTheDocument();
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

  it("trocar de bloco com alterações não salvas pede confirmação", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    renderWorkbench();
    await screen.findAllByRole("option");
    await user.type(screen.getByLabelText("Título"), " editado");
    await user.click(screen.getByTestId("block-item-2"));
    expect(confirm).toHaveBeenCalled();
    expect(screen.getByRole("heading", { name: /Bloco 01/ })).toBeInTheDocument();
  });

  it("transcrição pendente quando o pacote não trouxe falas", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    const empty = workspace({ segments: [] });
    empty.blocks = empty.blocks.map((b) => ({ ...b, transcript_segment_ids: [] }));
    vi.spyOn(api, "getProject").mockResolvedValue(empty);
    renderWorkbench();
    await screen.findAllByRole("option");
    await userEvent.setup().click(screen.getByRole("tab", { name: "Transcrição" }));
    expect(screen.getByText("Transcrição pendente.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Acrescentar fala/ })).toBeInTheDocument();
  });

  it("aprovação do storyboard inteiro fica bloqueada até cada bloco ser aprovado", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    renderWorkbench();
    const button = await screen.findByRole("button", { name: "Aprovar storyboard (rev 1)" });
    expect(button).toBeDisabled();
    expect(screen.getByText("Faltam 3 blocos para liberar a aprovação.")).toBeInTheDocument();
  });
});

describe("tela de projetos", () => {
  it("lista vazia e importação do pacote com diagnóstico", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics(false));
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    vi.spyOn(api, "listPackages").mockResolvedValue([
      {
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
      },
    ]);
    const importPilot = vi.spyOn(api, "importPilot").mockResolvedValue({
      project_id: PROJECT,
      created: true,
      import_id: "i",
      diagnostics: [{ level: "info", code: "media_hash_ok", message: "SHA-256 do vídeo confere com o declarado." }],
    });
    const onOpen = vi.fn();
    render(<Projects onOpen={onOpen} />);
    expect(await screen.findByText("Nenhum projeto ainda.")).toBeInTheDocument();
    expect(await screen.findByText(/69,4 s · 12 blocos · 31 falas · 35 frames/)).toBeInTheDocument();
    expect(await screen.findByText(/ferramenta indisponível/)).toBeInTheDocument();
    await user.click(screen.getByLabelText(/Vincular somente leitura/));
    await user.click(screen.getByRole("button", { name: "Importar pacote" }));
    expect(importPilot).toHaveBeenCalledWith({
      package_id: "pkg1",
      mode: "link",
      name: undefined,
      allow_duplicate: false,
      target_project_id: undefined,
    });
    expect(await screen.findByText("SHA-256 do vídeo confere com o declarado.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Abrir projeto" }));
    expect(onOpen).toHaveBeenCalledWith(PROJECT);
  });

  it("pacote já importado não duplica sem escolha explícita", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    vi.spyOn(api, "listPackages").mockResolvedValue([
      {
        package_id: "pkg1",
        name: "piloto",
        suggested_name: "Piloto x",
        display_path: "/p",
        readable: true,
        imported_projects: [{ id: PROJECT, name: "Piloto x" }],
      },
    ]);
    const importPilot = vi.spyOn(api, "importPilot").mockResolvedValue({ project_id: PROJECT, created: false, diagnostics: [] });
    render(<Projects onOpen={vi.fn()} />);
    expect(await screen.findByText(/Já importado como/)).toBeInTheDocument();
    await user.click(screen.getByLabelText(/Criar outro projeto mesmo assim/));
    await user.click(screen.getByRole("button", { name: "Importar pacote" }));
    expect(importPilot).toHaveBeenCalledWith(expect.objectContaining({ allow_duplicate: true }));
  });
});
