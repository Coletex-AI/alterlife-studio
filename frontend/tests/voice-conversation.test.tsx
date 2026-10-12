import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import { VoiceConversation } from "../src/components/VoiceConversation";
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
  fireEvent.click(screen.getByRole("button", { name: "Falar com o agente" }));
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
  fireEvent.click(screen.getByRole("button", { name: "Falar com o agente" }));
  fireEvent.keyDown(screen.getByRole("button", { name: "Segurar para falar" }), { key: " " });
  ui.rerender(<VoiceConversation route={{ ...route, projectId: "other-project" }} />);
  allow(media);
  await waitFor(() => expect(stopTrack).toHaveBeenCalledOnce());
  expect(api.voiceConverse).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Segurar para falar" })).toBeEnabled();
});

it("permissão negada permite tentar novamente sem criar conversa", async () => {
  const getUserMedia = vi.fn(() => Promise.reject(new DOMException("denied", "NotAllowedError")));
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } });
  render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Falar com o agente" }));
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
  fireEvent.click(screen.getByRole("button", { name: "Falar com o agente" }));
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

it("vozes que chegam depois permitem escolhas distintas e lembradas ao reabrir", async () => {
  const events = new EventTarget();
  let voices: SpeechSynthesisVoice[] = [];
  vi.stubGlobal("speechSynthesis", {
    cancel: vi.fn(), speak: vi.fn(), getVoices: () => voices,
    addEventListener: events.addEventListener.bind(events), removeEventListener: events.removeEventListener.bind(events),
  });
  const ui = render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Falar com o agente" }));
  expect(screen.getByRole("combobox", { name: "Voz" })).toBeDisabled();
  const names = { francisca: "Microsoft Francisca Online (Natural)", antonio: "Microsoft Antonio Online (Natural)", thalita: "Thalita (Natural)" };
  voices = Object.values(names).map(name => ({
    name, lang: "pt-BR", localService: false, default: false, voiceURI: name,
  }));
  act(() => events.dispatchEvent(new Event("voiceschanged")));
  const select = screen.getByRole("combobox", { name: "Voz" });
  expect(select).toHaveValue(names.francisca);
  fireEvent.change(select, { target: { value: names.thalita } });
  fireEvent.change(screen.getByRole("combobox", { name: "Agente" }), { target: { value: "claude" } });
  expect(select).toHaveValue(names.antonio);
  fireEvent.change(select, { target: { value: names.francisca } });
  ui.unmount();
  render(<VoiceConversation route={route} />);
  fireEvent.click(screen.getByRole("button", { name: "Falar com o agente" }));
  expect(screen.getByRole("combobox", { name: "Voz" })).toHaveValue(names.thalita);
  fireEvent.change(screen.getByRole("combobox", { name: "Agente" }), { target: { value: "claude" } });
  expect(screen.getByRole("combobox", { name: "Voz" })).toHaveValue(names.francisca);
});
