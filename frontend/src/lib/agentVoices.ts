import { useEffect, useState } from "react";

export type VoiceAgent = "gemini" | "claude";
export type AgentVoiceNames = Record<VoiceAgent, string | null>;
const KEYS: Record<VoiceAgent, string> = { gemini: "alterlife.voz.gemini", claude: "alterlife.voz.claude" };

/** Natural primeiro; os três nomes pedidos têm prioridade sobre as outras vozes naturais. */
export function rankBrazilianVoices(voices: SpeechSynthesisVoice[]) {
  const ranked = voices.filter(voice => /^pt[-_]BR$/i.test(voice.lang)).map(voice => {
    let rank = 6;
    if (/natural/i.test(voice.name)) {
      rank = /\bFrancisca\b/i.test(voice.name) ? 0 : /\bAntonio\b/i.test(voice.name) ? 1 : /\bThalita\b/i.test(voice.name) ? 2 : 3;
    } else if (!voice.localService) rank = 4;
    else if (voice.default) rank = 5;
    return { voice, rank };
  }).sort((a, b) => a.rank - b.rank);
  const names = new Set<string>();
  return ranked.filter(({ voice }) => {
    if (names.has(voice.name)) return false;
    names.add(voice.name);
    return true;
  }).map(({ voice }) => voice);
}

/** Preferência explícita vence; padrões diferentes quando há duas vozes da melhor categoria. */
export function selectAgentVoice(voices: SpeechSynthesisVoice[], names: AgentVoiceNames, agent: VoiceAgent) {
  const remembered = voices.find(voice => voice.name === names[agent]);
  if (remembered) return remembered;
  const natural = voices.filter(voice => /natural/i.test(voice.name));
  const candidates = natural.length ? natural : voices;
  const other = names[agent === "gemini" ? "claude" : "gemini"];
  const primary = candidates[agent === "claude" && candidates.length > 1 ? 1 : 0];
  if (primary?.name === other) {
    return candidates.find(voice => voice.name !== other) ?? primary;
  }
  return primary;
}

export function useAgentVoices() {
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [names, setNames] = useState<AgentVoiceNames>(() => {
    try {
      return { gemini: window.localStorage.getItem(KEYS.gemini), claude: window.localStorage.getItem(KEYS.claude) };
    } catch {
      // Como o tema, a escolha funciona nesta aba mesmo sem armazenamento disponível.
      return { gemini: null, claude: null };
    }
  });
  useEffect(() => {
    const synth = window.speechSynthesis;
    if (!synth) return;
    const refresh = () => setVoices(rankBrazilianVoices(synth.getVoices()));
    refresh();
    synth.addEventListener("voiceschanged", refresh);
    return () => synth.removeEventListener("voiceschanged", refresh);
  }, []);

  function choose(agent: VoiceAgent, name: string) {
    setNames(previous => ({ ...previous, [agent]: name }));
    try {
      window.localStorage.setItem(KEYS[agent], name);
    } catch {
      // Sem persistência: não impede usar a voz nesta aba.
    }
  }
  return { voices, names, choose };
}
