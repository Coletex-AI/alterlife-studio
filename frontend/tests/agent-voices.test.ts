import { expect, it } from "vitest";
import { rankBrazilianVoices, selectAgentVoice } from "../src/lib/agentVoices";

function voice(name: string, lang = "pt-BR", localService = false, isDefault = false): SpeechSynthesisVoice {
  return { name, lang, localService, default: isDefault, voiceURI: name };
}
const francisca = voice("Microsoft Francisca Online (Natural) - Portuguese (Brazil)");
const antonio = voice("Microsoft Antonio Online (Natural) - Portuguese (Brazil)");
const thalita = voice("Microsoft Thalita Online (Natural) - Portuguese (Brazil)");
const maria = voice("Microsoft Maria - Portuguese (Brazil)", "pt-BR", true, true);

it("prioriza as naturais pt-BR mesmo com a voz local marcada como padrão", () => {
  const ranked = rankBrazilianVoices([maria, thalita, voice("Natural em Portugal", "pt-PT"), antonio, francisca]);
  expect(ranked.map(item => item.name)).toEqual([francisca.name, antonio.name, thalita.name, maria.name]);
  expect(selectAgentVoice(ranked, { gemini: null, claude: null }, "gemini")).toBe(francisca);
  expect(selectAgentVoice(ranked, { gemini: null, claude: null }, "claude")).toBe(antonio);
});

it("não manda um agente para a voz robótica quando só há uma natural", () => {
  const ranked = rankBrazilianVoices([maria, francisca]);
  expect(selectAgentVoice(ranked, { gemini: null, claude: null }, "claude")).toBe(francisca);
});

it("preserva escolha explícita por agente e recupera voz que chegou depois", () => {
  const names = { gemini: thalita.name, claude: antonio.name };
  const initial = rankBrazilianVoices([maria]);
  expect(selectAgentVoice(initial, names, "gemini")).toBe(maria);
  const loaded = rankBrazilianVoices([maria, thalita, antonio, francisca]);
  expect(selectAgentVoice(loaded, names, "gemini")).toBe(thalita);
  expect(selectAgentVoice(loaded, names, "claude")).toBe(antonio);
  expect(selectAgentVoice(loaded, { gemini: maria.name, claude: null }, "gemini")).toBe(maria);
});

it("padrão do outro agente evita a voz já escolhida quando há outra natural", () => {
  const ranked = rankBrazilianVoices([antonio, francisca, maria]);
  expect(selectAgentVoice(ranked, { gemini: antonio.name, claude: null }, "claude")).toBe(francisca);
});

it("sem natural usa pt-BR disponível; sem pt-BR não escolhe outra língua", () => {
  const portuguesePortugal = voice("Microsoft Portuguese", "pt-PT");
  const ranked = rankBrazilianVoices([portuguesePortugal, maria]);
  expect(selectAgentVoice(ranked, { gemini: null, claude: null }, "gemini")).toBe(maria);
  expect(selectAgentVoice(rankBrazilianVoices([portuguesePortugal]), { gemini: null, claude: null }, "gemini")).toBeUndefined();
});
