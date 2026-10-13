import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { renderApp as render } from "./render";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { VoiceTurn } from "../src/api/client";
import { VoiceConversation } from "../src/components/VoiceConversation";
import { ConfirmProvider, ToastProvider } from "../src/components/feedback";
import { NavigationProvider } from "../src/navigation";
import type { Route } from "../src/navigation";

const route: Route = { page: "project", projectId: "first-project", area: "estudio" };
const stopTrack = vi.fn();
const media = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream;

beforeEach(() => {
  vi.spyOn(api, "voiceHistory").mockResolvedValue([]);
  vi.spyOn(api, "voiceConverse");
  vi.stubGlobal("speechSynthesis", { cancel: vi.fn(), getVoices: () => [], speak: vi.fn(), addEventListener: vi.fn(), removeEventListener: vi.fn() });
  vi.stubGlobal("SpeechSynthesisUtterance", class { lang = ""; voice: SpeechSynthesisVoice | null = null; onstart = null; onend = null; onerror = null; constructor(public text: string) {} });
  vi.stubGlobal("MediaRecorder", class {});
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); stopTrack.mockClear(); });

it("soltar antes da permissão encerra o microfone sem enviar áudio", async () => {
  let allow!: (media: MediaStream) => void;
  const permission = new Promise<MediaStream>(resolve => { allow = resolve; });
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia: () => permission } });
  render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  const hold = screen.getByRole("button", { name: "Segurar para falar" });
  fireEvent.keyDown(hold, { key: " " });
  fireEvent.keyUp(hold, { key: " " });
  allow(media);
  await waitFor(() => expect(stopTrack).toHaveBeenCalledOnce());
  expect(api.voiceConverse).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Segurar para falar" })).toBeEnabled();
});

it("trocar de projeto durante a permissão não envia fala ao projeto anterior", async () => {
  let allow!: (media: MediaStream) => void;
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia: () => new Promise<MediaStream>(resolve => { allow = resolve; }) } });
  const ui = render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  fireEvent.keyDown(screen.getByRole("button", { name: "Segurar para falar" }), { key: " " });
  ui.rerender(<ToastProvider><ConfirmProvider><NavigationProvider><VoiceConversation route={{ ...route, projectId: "other-project" }} /></NavigationProvider></ConfirmProvider></ToastProvider>);
  allow(media);
  await waitFor(() => expect(stopTrack).toHaveBeenCalledOnce());
  expect(api.voiceConverse).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Segurar para falar" })).toBeEnabled();
});

it("permissão negada permite tentar novamente sem criar conversa", async () => {
  const getUserMedia = vi.fn(() => Promise.reject(new DOMException("denied", "NotAllowedError")));
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } });
  render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  fireEvent.keyDown(screen.getByRole("button", { name: "Segurar para falar" }), { key: " " });
  await screen.findByRole("alert");
  fireEvent.keyDown(screen.getByRole("button", { name: "Segurar para falar" }), { key: " " });
  await waitFor(() => expect(getUserMedia).toHaveBeenCalledTimes(2));
  expect(api.voiceConverse).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Segurar para falar" })).toBeEnabled();
});

it("perder foco com ponteiro capturado não envia antes de soltar", async () => {
  vi.stubGlobal("PointerEvent", MouseEvent);
  let recordingState = "inactive";
  vi.stubGlobal("MediaRecorder", class {
    get state() { return recordingState; }
    start() { recordingState = "recording"; }
    stop() { recordingState = "inactive"; }
  });
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia: () => Promise.resolve(media) } });
  render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  const hold = screen.getByRole("button", { name: "Segurar para falar" });
  Object.defineProperty(hold, "setPointerCapture", { value: () => {} });
  fireEvent.pointerDown(hold, { button: 0 });
  await waitFor(() => expect(recordingState).toBe("recording"));
  fireEvent.blur(hold);
  expect(recordingState).toBe("recording");
  expect(stopTrack).not.toHaveBeenCalled();
  expect(api.voiceConverse).not.toHaveBeenCalled();
  fireEvent.pointerUp(hold);
  expect(recordingState).toBe("inactive");
  expect(stopTrack).toHaveBeenCalledOnce();
});

it("vozes que chegam depois permitem escolher e lembrar a voz ao reabrir", async () => {
  const events = new EventTarget();
  let voices: SpeechSynthesisVoice[] = [];
  vi.stubGlobal("speechSynthesis", {
    cancel: vi.fn(), speak: vi.fn(), getVoices: () => voices,
    addEventListener: events.addEventListener.bind(events), removeEventListener: events.removeEventListener.bind(events),
  });
  const ui = render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  expect(screen.getByRole("combobox", { name: "Voz" })).toBeDisabled();
  const names = { francisca: "Microsoft Francisca Online (Natural)", antonio: "Microsoft Antonio Online (Natural)", thalita: "Thalita (Natural)" };
  voices = Object.values(names).map(name => ({
    name, lang: "pt-BR", localService: false, default: false, voiceURI: name,
  }));
  act(() => events.dispatchEvent(new Event("voiceschanged")));
  const select = screen.getByRole("combobox", { name: "Voz" });
  fireEvent.change(select, { target: { value: names.thalita } });
  ui.unmount();
  render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  expect(screen.getByRole("combobox", { name: "Voz" })).toHaveValue(names.thalita);
});

it.each<Route>([{ page: "projects" }, { page: "inbox" }, { page: "candidates" }, { page: "influencers", view: "home" }])("texto funciona sem projeto: $page, sem microfone e silenciado", async route => {
  const getUserMedia = vi.fn();
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } });
  vi.spyOn(api, "voiceText").mockResolvedValue({
    said: "O que está aberto?", answer: "Falta o seu clique em Para aprovar.", agent: "gemini",
    request_id: null, area: route.page, links: [{ label: "Para aprovar", url: "#/para-aprovar" }],
  });
  render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  await waitFor(() => expect(api.voiceHistory).toHaveBeenCalled());
  fireEvent.click(screen.getByRole("button", { name: "Silenciar" }));
  fireEvent.change(screen.getByRole("textbox", { name: "Mensagem" }), { target: { value: "O que está aberto?" } });
  fireEvent.submit(screen.getByRole("textbox", { name: "Mensagem" }).closest("form")!);
  expect(await screen.findByText("Falta o seu clique em Para aprovar.")).toBeVisible();
  expect(screen.getByRole("link", { name: "Para aprovar" })).toHaveAttribute("href", "#/para-aprovar");
  expect(getUserMedia).not.toHaveBeenCalled();
  expect(speechSynthesis.speak).not.toHaveBeenCalled();
});

it("resposta atrasada não aparece na página nova e o histórico da página anterior volta", async () => {
  const { promise, resolve: finish } = Promise.withResolvers<VoiceTurn>();
  const turn = { said: "Pergunta anterior", answer: "Histórico da página inicial", agent: "gemini" as const, request_id: null, area: "projects" };
  vi.mocked(api.voiceHistory).mockImplementation(async place => place.page === "projects" ? [turn] : []);
  vi.spyOn(api, "voiceText").mockReturnValue(promise);
  const ui = render(<VoiceConversation route={{ page: "projects" }} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  await screen.findByText(turn.answer);
  fireEvent.change(screen.getByRole("textbox", { name: "Mensagem" }), { target: { value: "Demorada" } });
  fireEvent.submit(screen.getByRole("textbox", { name: "Mensagem" }).closest("form")!);
  ui.rerender(<ToastProvider><ConfirmProvider><NavigationProvider><VoiceConversation route={{ page: "inbox" }} /></NavigationProvider></ConfirmProvider></ToastProvider>);
  await act(async () => finish({ ...turn, answer: "Resposta atrasada" }));
  expect(screen.queryByText("Resposta atrasada")).not.toBeInTheDocument();
  expect(screen.queryByText(turn.answer)).not.toBeInTheDocument();
  ui.rerender(<ToastProvider><ConfirmProvider><NavigationProvider><VoiceConversation route={{ page: "projects" }} /></NavigationProvider></ConfirmProvider></ToastProvider>);
  expect(await screen.findByText(turn.answer)).toBeVisible();
});

it("preparar ficha não inicia fila; o botão confirma a fala certa e mostra o andamento até o resultado", async () => {
  const create = vi.spyOn(api, "createGeminiSheet");
  const sheet = { id: "s1", name: "Lontra", kind: "character", style: "3D", description: "Casaco amarelo", state: "queued",
    variation_of: null, candidate_id: null, created_at: "", finished_at: null, message: null, requested_by: "Coletex",
    conversation_url: null, conversation_images: 0,
    requests: [{ id: "r1", view: "frente", label: "Frente", state: "sending", attempts: 1 }] } as never;
  const confirmSheet = vi.spyOn(api, "voiceConfirmSheet").mockResolvedValue(sheet);
  const progress = vi.spyOn(api, "geminiSheet").mockResolvedValue(sheet);
  vi.spyOn(api, "voiceText").mockResolvedValue({
    id: 7, said: "Prepare lontra", answer: "Ficha preparada", agent: "gemini", request_id: null, area: "candidates",
    prepared: { type: "ficha_gemini", fields: { name: "Lontra", kind: "character", style: "3D", description: "Casaco amarelo" },
      requests: [{ view: "frente", label: "Frente", prompt: "Lontra de frente", problems: [] }], sheet_id: null },
  });
  render(<VoiceConversation route={{ page: "candidates" }} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  await waitFor(() => expect(api.voiceHistory).toHaveBeenCalled());
  fireEvent.click(screen.getByRole("button", { name: "Silenciar" }));
  fireEvent.change(screen.getByRole("textbox", { name: "Mensagem" }), { target: { value: "Prepare lontra" } });
  fireEvent.submit(screen.getByRole("textbox", { name: "Mensagem" }).closest("form")!);
  await screen.findByText("Ficha preparada");
  // Coletex, 12/10: "não consegui ver os dados porque fica escondido" — a ficha aparece aberta; só os prompts recolhem.
  expect(screen.getByText("Casaco amarelo")).toBeVisible();
  expect(screen.getByText("3D")).toBeVisible();
  expect(screen.getByText("Lontra de frente")).not.toBeVisible();
  expect(confirmSheet).not.toHaveBeenCalled();
  expect(progress).not.toHaveBeenCalled();
  // A transcrição errou o nome: a pessoa corrige no cartão antes de criar.
  fireEvent.change(screen.getByRole("textbox", { name: /Nome do personagem/ }), { target: { value: "Lontrinha" } });
  fireEvent.click(screen.getByRole("button", { name: "Criar ficha e iniciar fila" }));
  await waitFor(() => expect(confirmSheet).toHaveBeenCalledOnce());
  expect(confirmSheet.mock.calls[0]![0]).toBe(7);
  expect(confirmSheet.mock.calls[0]![2]).toBe("Lontrinha");
  expect(create).not.toHaveBeenCalled();
  expect(await screen.findByTestId("voice-sheet-progress")).toHaveTextContent("Frente: gerando");
  expect(screen.queryByRole("button", { name: "Criar ficha e iniciar fila" })).not.toBeInTheDocument();
});

it("resposta fora do formato devolve a fala para a caixa com o motivo", async () => {
  const { ApiError } = await import("../src/api/client");
  vi.spyOn(api, "voiceText").mockRejectedValue(new ApiError(422, "voice_answer_invalid", "O agente respondeu fora do formato duas vezes.",
    { said: "Cria o Jorginho", problems: ["ficha_gemini.style: String should have at most 120 characters"] }));
  render(<VoiceConversation route={{ page: "projects" }} />);
  fireEvent.click(screen.getByRole("button", { name: "Conversar com o agente" }));
  await waitFor(() => expect(api.voiceHistory).toHaveBeenCalled());
  fireEvent.change(screen.getByRole("textbox", { name: "Mensagem" }), { target: { value: "Cria o Jorginho" } });
  fireEvent.submit(screen.getByRole("textbox", { name: "Mensagem" }).closest("form")!);
  expect(await screen.findByRole("alert")).toHaveTextContent("ficha_gemini.style");
  expect(screen.getByRole("textbox", { name: "Mensagem" })).toHaveValue("Cria o Jorginho");
});

it("o agente avisa sozinho quando a ficha para, mesmo com a janela fechada, e continua sem gerar de novo", async () => {
  localStorage.setItem("dramatika.agente.fichas", JSON.stringify(["s9"]));
  const parked = { id: "s9", name: "Georginho", kind: "character", style: "", description: "", state: "failed", variation_of: null, candidate_id: null,
    created_at: "", finished_at: null, message: "parado para conferir", requested_by: "Coletex", conversation_url: null, conversation_images: 0,
    requests: [{ id: "r1", view: "frente", label: "Frente", state: "done", attempts: 1, last_error: null, image_url: "/f.jpg" },
      { id: "r2", view: "folha", label: "Folha (4 vistas)", state: "review", attempts: 1, last_error: "folha: achei 1 figura(s) na folha, não 4", image_url: "/h.jpg" }] } as never;
  vi.spyOn(api, "geminiSheet").mockResolvedValue(parked);
  const recheck = vi.spyOn(api, "geminiRecheck").mockResolvedValue({ ...(parked as object), state: "queued" } as never);
  vi.spyOn(api, "voiceHistory").mockResolvedValue([{ id: 3, said: "pode criar", answer: "Criei", agent: "gemini", request_id: null, area: "projects",
    prepared: { type: "ficha_gemini_criada", sheet_id: "s9", name: "Georginho", turn_id: 2 } }]);
  render(<VoiceConversation route={{ page: "projects" }} />);
  expect(await screen.findByText(/Parei folha \(4 vistas\) de Georginho para você conferir: achei 1 figura/)).toBeInTheDocument();
  expect(screen.getByLabelText("1 avisos novos")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Conversar com o agente/ }));
  fireEvent.click(screen.getByRole("button", { name: "Silenciar" }));
  expect(await screen.findByRole("img", { name: "Folha (4 vistas)" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Conferir de novo e continuar" }));
  await waitFor(() => expect(recheck).toHaveBeenCalledWith("r2"));
  expect(JSON.parse(localStorage.getItem("dramatika.agente.fichas")!)).toContain("s9");
  localStorage.removeItem("dramatika.agente.fichas");
});
