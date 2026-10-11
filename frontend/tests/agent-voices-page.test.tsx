import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AgentVoices } from "../src/pages/voices/AgentVoices";

const voice = (name: string, localService = false) => ({ name, lang: "pt-BR", localService, default: false }) as SpeechSynthesisVoice;
const VOICES = [voice("Microsoft Francisca Online (Natural)"), voice("Microsoft Antonio Online (Natural)"), voice("Microsoft Thalita Online (Natural)"), voice("Microsoft Maria", true)];
const speak = vi.fn();

beforeEach(() => {
  window.localStorage.clear();
  vi.stubGlobal("speechSynthesis", { cancel: vi.fn(), getVoices: () => VOICES, speak, addEventListener: vi.fn(), removeEventListener: vi.fn() });
  vi.stubGlobal("SpeechSynthesisUtterance", class { lang = ""; voice: SpeechSynthesisVoice | null = null; constructor(public text: string) {} });
});
afterEach(() => { vi.unstubAllGlobals(); speak.mockClear(); });

it("Ouvir fala com a voz escolhida sem salvar; Usar esta grava a preferência que o Falar com o agente lê", () => {
  const first = render(<AgentVoices />);
  const gemini = within(screen.getByTestId("agent-voice-gemini"));
  expect(gemini.getByText(/Atual: Microsoft Francisca/)).toBeInTheDocument();
  fireEvent.change(gemini.getByLabelText("Voz do Gemini"), { target: { value: "Microsoft Thalita Online (Natural)" } });
  fireEvent.click(gemini.getByRole("button", { name: "Ouvir" }));
  expect(speak.mock.calls[0]![0].voice.name).toBe("Microsoft Thalita Online (Natural)");
  expect(window.localStorage.getItem("alterlife.voz.gemini")).toBeNull();

  fireEvent.click(gemini.getByRole("button", { name: "Usar esta" }));
  expect(window.localStorage.getItem("alterlife.voz.gemini")).toBe("Microsoft Thalita Online (Natural)");
  first.unmount();
  render(<AgentVoices />);
  expect(within(screen.getByTestId("agent-voice-gemini")).getByText(/Atual: Microsoft Thalita/)).toBeInTheDocument();
  expect(within(screen.getByTestId("agent-voice-claude")).getByText(/Atual: Microsoft Antonio/)).toBeInTheDocument();
});
