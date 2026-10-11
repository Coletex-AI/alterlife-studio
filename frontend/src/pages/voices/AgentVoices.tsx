// Voz dos agentes (V05, correção 1): a mesma preferência do “Falar com o agente” (P37, lib/agentVoices): escolher
// aqui muda lá e vice-versa. As vozes são as do navegador (Edge: naturais primeiro), faladas na hora pelo sistema.
import { Check, Volume2 } from "lucide-react";
import { useState } from "react";
import { Button, Section } from "../../components/ui";
import { selectAgentVoice, useAgentVoices, type VoiceAgent } from "../../lib/agentVoices";

const AGENTS: Record<VoiceAgent, string> = { gemini: "Gemini", claude: "Claude" };

export function AgentVoices() {
  const { voices, names, choose } = useAgentVoices();
  return (
    <Section
      icon={Volume2}
      title="Voz dos agentes"
      labelledBy="voices-agents"
      hint="A voz com que o Gemini e o Claude respondem em “Falar com o agente”. Trocar aqui muda lá."
    >
      {voices.length === 0 ? (
        <p className="muted" data-testid="agent-voices-empty">
          Este navegador não oferece vozes em português do Brasil. No Microsoft Edge aparecem as vozes naturais (Francisca, Antonio, Thalita).
        </p>
      ) : (
        <dl className="voice-engines">
          {(Object.keys(AGENTS) as VoiceAgent[]).map((agent) => (
            <AgentRow key={agent} agent={agent} voices={voices} current={selectAgentVoice(voices, names, agent)} onUse={(name) => choose(agent, name)} />
          ))}
        </dl>
      )}
    </Section>
  );
}

function AgentRow({ agent, voices, current, onUse }: {
  agent: VoiceAgent;
  voices: SpeechSynthesisVoice[];
  current: SpeechSynthesisVoice | undefined;
  onUse: (name: string) => void;
}) {
  const [picked, setPicked] = useState<string | null>(null);
  const chosen = picked ?? current?.name ?? "";

  function listen() {
    const voice = voices.find((v) => v.name === chosen);
    if (!voice || !window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(`Olá, eu sou o ${AGENTS[agent]}. Esta é a minha voz para conversar com você.`);
    utterance.lang = "pt-BR";
    utterance.voice = voice;
    window.speechSynthesis.speak(utterance);
  }
  return (
    <div data-testid={`agent-voice-${agent}`}>
      <dt>
        {AGENTS[agent]}
        <span className="small muted voice-agent__current">Atual: {current?.name ?? "padrão do navegador"}</span>
      </dt>
      <dd>
        <select aria-label={`Voz do ${AGENTS[agent]}`} value={chosen} onChange={(e) => setPicked(e.target.value)}>
          {voices.map((v) => (
            <option key={v.name} value={v.name}>
              {v.name}
            </option>
          ))}
        </select>
        <Button size="sm" icon={Volume2} disabled={!chosen} onClick={listen}>
          Ouvir
        </Button>
        <Button
          size="sm"
          variant="primary"
          icon={Check}
          disabled={!chosen || chosen === current?.name}
          onClick={() => {
            onUse(chosen);
            setPicked(null);
          }}
        >
          Usar esta
        </Button>
      </dd>
    </div>
  );
}
