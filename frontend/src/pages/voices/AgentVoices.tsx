// Mesma preferência, diagnóstico e fallback do painel Falar com o agente.
import { Volume2 } from "lucide-react";
import { useState } from "react";
import { Button, Section } from "../../components/ui";
import { selectAgentVoice, useAgentVoices, type VoiceAgent } from "../../lib/agentVoices";

const AGENTS: Record<VoiceAgent, string> = { gemini: "Gemini", claude: "Claude" };
export function AgentVoices() {
  const { voices, failed, names, choose, speak, testVoices, stopSpeech, testing, notice } = useAgentVoices();
  const [muted, setMuted] = useState(false);
  return <Section icon={Volume2} title="Voz dos agentes" labelledBy="voices-agents"
    hint="A mesma voz usada em Falar com o agente. As que funcionaram neste navegador aparecem primeiro.">
    {!voices.length && <p className="muted" data-testid="agent-voices-empty">Nenhuma voz pt-BR disponível que tenha funcionado ou ainda não tenha sido testada.</p>}
    <dl className="voice-engines">{(Object.keys(AGENTS) as VoiceAgent[]).map(agent => {
      const current = selectAgentVoice(voices, names, agent);
      return <div key={agent} data-testid={`agent-voice-${agent}`}>
        <dt>{AGENTS[agent]}<span className="small muted voice-agent__current">Atual: {current?.name ?? "sem voz disponível"}</span></dt>
        <dd><select aria-label={`Voz do ${AGENTS[agent]}`} value={current?.name ?? ""} disabled={testing || !voices.length} onChange={e => {
          choose(agent, e.target.value);
          if (!muted) void speak("Olá", agent, voices.find(v => v.name === e.target.value));
        }}>{voices.map(v => <option key={v.name} value={v.name}>{v.name}</option>)}</select>
          <Button size="sm" icon={Volume2} disabled={muted || testing || !current} onClick={() => void speak(`Olá, eu sou o ${AGENTS[agent]}.`, agent)}>Ouvir</Button>
        </dd>
      </div>;
    })}</dl>
    <Button disabled={muted || testing || (!voices.length && !failed.length)} onClick={() => void testVoices()}>Testar as vozes</Button>{" "}
    <Button aria-pressed={muted} onClick={() => { setMuted(!muted); if (!muted) stopSpeech(); }}>{muted ? "Ativar voz" : "Silenciar"}</Button>
    {notice && <p role="status">{notice}</p>}
    {failed.length > 0 && <details><summary>Não funcionam aqui ({failed.length})</summary>{failed.map(v => <p key={v.name}>{v.name} — não funcionou neste navegador</p>)}</details>}
  </Section>;
}
