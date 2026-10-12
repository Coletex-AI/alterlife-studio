import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AgentVoices } from "../src/pages/voices/AgentVoices";
import { rankBrazilianVoices, speakWithFallback } from "../src/lib/agentVoices";

const voice = (name: string) => ({ name, lang: "pt-BR", localService: false, default: false, voiceURI: name }) as SpeechSynthesisVoice;
const VOICES = [voice("Francisca Natural"), voice("Antonio Natural"), voice("Thalita Natural")];
const spoken: string[] = [];
beforeEach(() => {
  localStorage.clear(); spoken.length = 0;
  vi.stubGlobal("speechSynthesis", { cancel: vi.fn(), getVoices: () => VOICES, speak: vi.fn((u: SpeechSynthesisUtterance) => {
    spoken.push(u.voice!.name);
    queueMicrotask(() => {
      if (u.voice!.name === VOICES[0]!.name) u.onerror?.({ error: "network" } as SpeechSynthesisErrorEvent);
      else { u.onstart?.({} as SpeechSynthesisEvent); u.onend?.({} as SpeechSynthesisEvent); }
    });
  }), addEventListener: vi.fn(), removeEventListener: vi.fn() });
  vi.stubGlobal("SpeechSynthesisUtterance", class { lang = ""; voice: SpeechSynthesisVoice | null = null; onstart = null; onend = null; onerror = null; constructor(public text: string) {} });
});
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

it("falha cai para outra natural; persiste diagnóstico, prioridade e preferência após remontar", async () => {
  const first = render(<AgentVoices />);
  fireEvent.click(within(screen.getByTestId("agent-voice-gemini")).getByRole("button", { name: "Ouvir" }));
  await waitFor(() => expect(localStorage.getItem("alterlife.voz.gemini")).toBe("Antonio Natural"));
  expect(spoken).toEqual(["Francisca Natural", "Antonio Natural"]);
  expect(JSON.parse(localStorage.getItem("alterlife.voz.saude")!)).toEqual({ "Francisca Natural": "failed", "Antonio Natural": "worked" });
  first.unmount(); render(<AgentVoices />);
  const selector = within(screen.getByTestId("agent-voice-gemini")).getByRole("combobox");
  expect(within(selector).getAllByRole("option").map(o => o.textContent)).toEqual(["Antonio Natural", "Thalita Natural"]);
  const failed = screen.getByText(/Não funcionam aqui/).closest("details")!;
  expect(failed.open).toBe(false);
});

it("teste percorre cada voz uma vez; silenciar interrompe e impede novos testes", async () => {
  render(<AgentVoices />);
  fireEvent.click(screen.getByRole("button", { name: "Testar as vozes" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Testar as vozes" })).toBeEnabled());
  expect(spoken).toEqual(VOICES.map(v => v.name));
  expect(rankBrazilianVoices(VOICES).map(v => v.name)).toEqual(["Antonio Natural", "Thalita Natural", "Francisca Natural"]);
  fireEvent.click(screen.getByRole("button", { name: "Silenciar" }));
  expect(screen.getByRole("button", { name: "Testar as vozes" })).toBeDisabled();
  expect(within(screen.getByTestId("agent-voice-gemini")).getByRole("button", { name: "Ouvir" })).toBeDisabled();
});

it("voz que não começa em três segundos falha; cancelamento não envenena a voz", async () => {
  vi.useFakeTimers();
  const synth = window.speechSynthesis;
  vi.mocked(synth.speak).mockImplementation(u => {
    spoken.push(u.voice!.name);
    if (u.voice!.name !== VOICES[0]!.name) queueMicrotask(() => u.onend?.({} as SpeechSynthesisEvent));
  });
  const controller = new AbortController();
  let selected = "";
  const promise = speakWithFallback("Olá", VOICES[0], VOICES, controller.signal, () => {}, v => { selected = v.name; });
  await vi.advanceTimersByTimeAsync(3000); await promise;
  expect(selected).toBe("Antonio Natural");
  localStorage.clear(); spoken.length = 0;
  const canceled = new AbortController();
  const pending = speakWithFallback("Olá", VOICES[0], VOICES, canceled.signal, () => {}, () => {});
  canceled.abort(); await vi.advanceTimersByTimeAsync(4000); await pending;
  expect(localStorage.getItem("alterlife.voz.saude")).toBeNull();
  expect(spoken).toEqual(["Francisca Natural"]);
  vi.mocked(synth.speak).mockImplementation(u => u.onerror?.({ error: "interrupted" } as SpeechSynthesisErrorEvent));
  await speakWithFallback("Olá", VOICES[0], VOICES, new AbortController().signal, () => {}, () => {});
  expect(localStorage.getItem("alterlife.voz.saude")).toBeNull();
});
