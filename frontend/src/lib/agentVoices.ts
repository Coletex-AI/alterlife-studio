import { useEffect, useRef, useState } from "react";

export type VoiceAgent = "gemini" | "claude";
export type AgentVoiceNames = Record<VoiceAgent, string | null>;
const KEYS: Record<VoiceAgent, string> = { gemini: "alterlife.voz.gemini", claude: "alterlife.voz.claude" };
export type VoiceHealth = Record<string, "worked" | "failed">;
const HEALTH_KEY = "alterlife.voz.saude";
const VOICE_EVENT = "alterlife-voices-changed";
let memoryHealth: VoiceHealth = {};
function loadHealth(): VoiceHealth {
  try { memoryHealth = JSON.parse(localStorage.getItem(HEALTH_KEY) ?? "{}"); } catch { /* Diagnóstico em memória. */ }
  return memoryHealth;
}
function markVoice(name: string, result: "worked" | "failed") {
  const health = { ...loadHealth(), [name]: result };
  memoryHealth = health;
  try { localStorage.setItem(HEALTH_KEY, JSON.stringify(health)); } catch { /* Sem persistência nesta aba. */ }
  window.dispatchEvent(new CustomEvent(VOICE_EVENT, { detail: health }));
}

/** Uma tentativa; cancelamento nunca é classificado como falha da voz. */
export function tryVoice(text: string, voice: SpeechSynthesisVoice, signal: AbortSignal): Promise<boolean | null> {
  const { promise, resolve } = Promise.withResolvers<boolean | null>();
    if (signal.aborted) { resolve(null); return promise; }
    const synth = window.speechSynthesis;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "pt-BR"; utterance.voice = voice;
    let done = false;
    const finish = (result: boolean | null) => {
      if (done) return;
      done = true; window.clearTimeout(timer); signal.removeEventListener("abort", abort);
      utterance.onstart = null; utterance.onend = null; utterance.onerror = null;
      if (result !== true) synth.cancel();
      resolve(result);
    };
    const abort = () => finish(null);
    const timer = window.setTimeout(() => finish(false), 3000);
    signal.addEventListener("abort", abort, { once: true });
    utterance.onstart = () => window.clearTimeout(timer);
    utterance.onend = () => finish(true);
    utterance.onerror = event => finish(event.error === "canceled" || event.error === "interrupted" ? null : false);
    try { synth.speak(utterance); } catch { finish(false); }
  return promise;
}

export async function speakWithFallback(text: string, preferred: SpeechSynthesisVoice | undefined,
  voices: SpeechSynthesisVoice[], signal: AbortSignal, notice: (message: string) => void,
  used: (voice: SpeechSynthesisVoice) => void) {
  const health = loadHealth();
  const eligible = voices.filter(v => health[v.name] !== "failed");
  const candidates = [...(preferred && health[preferred.name] !== "failed" ? [preferred] : []),
    ...eligible.filter(v => v !== preferred)];
  for (const voice of candidates) {
    const result = await tryVoice(text, voice, signal);
    if (result === null) return;
    markVoice(voice.name, result ? "worked" : "failed");
    if (result) { used(voice); return; }
    notice(`${voice.name} não funcionou neste navegador; tentando a próxima voz.`);
  }
  if (!signal.aborted) notice("Nenhuma voz funcionou neste navegador. A resposta continua disponível em texto.");
}

/** Natural primeiro; os três nomes pedidos têm prioridade sobre as outras vozes naturais. */
export function rankBrazilianVoices(voices: SpeechSynthesisVoice[]) {
  const health = loadHealth();
  const ranked = voices.filter(voice => /^pt[-_]BR$/i.test(voice.lang)).map(voice => {
    let rank = 6;
    if (/natural/i.test(voice.name)) {
      rank = /\bFrancisca\b/i.test(voice.name) ? 0 : /\bAntonio\b/i.test(voice.name) ? 1 : /\bThalita\b/i.test(voice.name) ? 2 : 3;
    } else if (!voice.localService) rank = 4;
    else if (voice.default) rank = 5;
    return { voice, rank };
  }).sort((a, b) => (health[a.voice.name] === "worked" ? 0 : health[a.voice.name] === "failed" ? 2 : 1)
    - (health[b.voice.name] === "worked" ? 0 : health[b.voice.name] === "failed" ? 2 : 1) || a.rank - b.rank);
  const names = new Set<string>();
  return ranked.filter(({ voice }) => {
    if (names.has(voice.name)) return false;
    names.add(voice.name);
    return true;
  }).map(({ voice }) => voice);
}

/** Preferência explícita vence; padrões diferentes quando há duas vozes da melhor categoria. */
export function selectAgentVoice(voices: SpeechSynthesisVoice[], names: AgentVoiceNames, agent: VoiceAgent) {
  voices = voices.filter(v => loadHealth()[v.name] !== "failed");
  const remembered = voices.find(voice => voice.name === names[agent]);
  if (remembered) return remembered;
  const worked = voices.filter(v => loadHealth()[v.name] === "worked");
  const pool = worked.length ? worked : voices;
  const natural = pool.filter(voice => /natural/i.test(voice.name));
  const candidates = natural.length ? natural : pool;
  const other = names[agent === "gemini" ? "claude" : "gemini"];
  const primary = candidates[agent === "claude" && candidates.length > 1 ? 1 : 0];
  if (primary?.name === other) {
    return candidates.find(voice => voice.name !== other) ?? primary;
  }
  return primary;
}

export function useAgentVoices() {
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [health, setHealth] = useState<VoiceHealth>(loadHealth);
  const [testing, setTesting] = useState(false);
  const [notice, setNotice] = useState("");
  const active = useRef<AbortController | null>(null);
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
    const refresh = (event?: Event) => {
      setVoices(rankBrazilianVoices(synth.getVoices()));
      setHealth(event instanceof CustomEvent ? event.detail : loadHealth());
      try { setNames({ gemini: localStorage.getItem(KEYS.gemini), claude: localStorage.getItem(KEYS.claude) }); } catch { /* Escolha em memória. */ }
    };
    refresh();
    synth.addEventListener("voiceschanged", refresh);
    window.addEventListener(VOICE_EVENT, refresh);
    return () => { synth.removeEventListener("voiceschanged", refresh); window.removeEventListener(VOICE_EVENT, refresh); active.current?.abort(); };
  }, []);

  function choose(agent: VoiceAgent, name: string) {
    setNames(previous => ({ ...previous, [agent]: name }));
    try {
      window.localStorage.setItem(KEYS[agent], name);
    } catch {
      // Sem persistência: não impede usar a voz nesta aba.
    }
    window.dispatchEvent(new CustomEvent(VOICE_EVENT, { detail: loadHealth() }));
  }
  function stopSpeech() { active.current?.abort(); window.speechSynthesis?.cancel(); setTesting(false); }
  async function speak(text: string, agent: VoiceAgent, preferred = selectAgentVoice(voices, names, agent)) {
    stopSpeech();
    if (!window.speechSynthesis) return;
    const controller = new AbortController(); active.current = controller; setNotice("");
    await speakWithFallback(text, preferred, voices, controller.signal, setNotice, voice => choose(agent, voice.name));
  }
  async function testVoices() {
    stopSpeech();
    const controller = new AbortController(); active.current = controller; setTesting(true);
    for (const voice of voices) {
      if (controller.signal.aborted) break;
      setNotice(`Testando ${voice.name}…`);
      const result = await tryVoice("Olá", voice, controller.signal);
      if (result === null) break;
      markVoice(voice.name, result ? "worked" : "failed");
    }
    if (!controller.signal.aborted) { setTesting(false); setNotice("Teste concluído. As vozes que funcionaram aparecem primeiro."); }
  }
  return { voices: voices.filter(v => health[v.name] !== "failed"), failed: voices.filter(v => health[v.name] === "failed"),
    names, choose, health, speak, testVoices, stopSpeech, testing, notice };
}
