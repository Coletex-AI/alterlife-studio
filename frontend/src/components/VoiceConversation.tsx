import { Mic, Volume2, VolumeX, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, type VoiceTurn } from "../api/client";
import type { Route } from "../navigation";
import { NavLink, paths } from "../navigation";
import { selectAgentVoice, useAgentVoices, type VoiceAgent } from "../lib/agentVoices";
import "../styles/voice-conversation.css";

export function VoiceConversation({ route }: { route: Route }) {
  const projectId = "projectId" in route ? route.projectId : undefined;
  const [open, setOpen] = useState(false);
  const [agent, setAgent] = useState<VoiceAgent>("gemini");
  const { voices, names, choose } = useAgentVoices();
  const voice = selectAgentVoice(voices, names, agent);
  const voiceChoices = useRef({ voices, names });
  voiceChoices.current = { voices, names };
  const hasNaturalVoice = voices.some(available => /natural/i.test(available.name));
  const [muted, setMuted] = useState(false);
  const [turns, setTurns] = useState<VoiceTurn[]>([]);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState("");
  const hold = useRef(false);
  const pointerHeld = useRef(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const generation = useRef(0);
  const silent = useRef(muted);
  silent.current = muted;
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLElement>(null);
  const holdButton = useRef<HTMLButtonElement>(null);
  const conversation = useRef<HTMLDivElement>(null);

  function stop() {
    hold.current = false;
    pointerHeld.current = false;
    window.clearTimeout(timer.current);
    if (recorder.current?.state === "recording") recorder.current.stop();
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
    setRecording(false);
  }
  function close() {
    generation.current++;
    stop();
    window.speechSynthesis?.cancel();
    setBusy(false);
    setStatus("");
    setOpen(false);
    trigger.current?.focus();
  }

  useEffect(() => {
    generation.current++;
    stop();
    window.speechSynthesis?.cancel();
    setTurns([]); setBusy(false); setStatus(""); setError("");
    if (!open || !projectId) return;
    const version = generation.current;
    void api.voiceHistory(projectId).then(data => {
      if (generation.current === version) setTurns(data);
    }).catch(err => { if (generation.current === version) setError(String(err.message ?? err)); });
    return () => { generation.current++; hold.current = false; recorder.current?.state === "recording" && recorder.current.stop(); stream.current?.getTracks().forEach(track => track.stop()); window.clearTimeout(timer.current); window.speechSynthesis?.cancel(); };
  }, [projectId, route, open]);

  useEffect(() => { if (open) holdButton.current?.focus(); }, [open]);
  useEffect(() => { if (conversation.current) conversation.current.scrollTop = conversation.current.scrollHeight; }, [turns, status]);

  function speak(text: string, version: number, speaker: VoiceAgent = agent) {
    if (silent.current) { setStatus("Resposta pronta. Voz silenciada."); return; }
    if (!("speechSynthesis" in window)) { setStatus("Resposta pronta. Este navegador não lê em voz alta."); return; }
    const voice = selectAgentVoice(voiceChoices.current.voices, voiceChoices.current.names, speaker);
    if (!voice) { setStatus("Este navegador ainda não oferece uma voz pt-BR."); return; }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "pt-BR";
    utterance.voice = voice;
    utterance.onstart = () => { if (generation.current === version) setStatus("O agente está falando."); };
    utterance.onend = () => { if (generation.current === version) setStatus("Resposta lida. Pode falar de novo."); };
    utterance.onerror = () => { if (generation.current === version && !silent.current) setError("Não consegui ler a resposta. Use Ouvir resposta para tentar de novo."); };
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }

  async function start() {
    if (busy || hold.current || !projectId) return;
    const version = generation.current;
    hold.current = true;
    setError(""); setBusy(true); setStatus("Abrindo o microfone…");
    window.speechSynthesis?.cancel();
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error("Este navegador não grava áudio. Abra o Estúdio no Chrome ou Edge deste computador.");
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!hold.current || version !== generation.current) { media.getTracks().forEach(track => track.stop()); if (version === generation.current) { setBusy(false); setStatus("Segure o botão enquanto fala."); } return; }
      stream.current = media;
      const chunks: BlobPart[] = [];
      const rec = new MediaRecorder(media);
      recorder.current = rec;
      rec.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      const place: Record<string, string> = { area: route.page === "project" ? route.area : route.page };
      if (route.page === "project") {
        if (route.blockId) place.block_id = route.blockId;
        if (route.entityId) place.entity_id = route.entityId;
        if (route.referenceId) place.reference_id = route.referenceId;
      } else if (route.page === "influencers" && route.entityId) place.entity_id = route.entityId;
      // A seleção do Estúdio e a cena inicial podem não estar no hash.
      const visibleScene = document.querySelector<HTMLElement>("[data-voice-project][data-voice-block]");
      if (visibleScene?.dataset.voiceProject === projectId && visibleScene.dataset.voiceBlock) {
        place.block_id = visibleScene.dataset.voiceBlock;
      }
      rec.onstop = () => {
        media.getTracks().forEach(track => track.stop());
        if (version !== generation.current) return;
        setRecording(false); setStatus("Transcrevendo aqui e esperando o agente…");
        void api.voiceConverse(projectId, new Blob(chunks, { type: rec.mimeType }), place).then(turn => {
          if (version !== generation.current) return;
          setTurns(prev => [...prev, turn].slice(-12));
          const speaker = turn.agent === "claude" ? "claude" : "gemini";
          setAgent(speaker);
          setBusy(false); setStatus("Resposta pronta."); speak(turn.answer, version, speaker);
        }).catch(err => { if (version === generation.current) { setBusy(false); setStatus(""); setError(String(err.message ?? err)); } });
      };
      rec.onerror = () => { stop(); if (version === generation.current) setError("A gravação falhou. Tente de novo."); };
      rec.start(); setRecording(true); setStatus("Estou ouvindo. Solte para enviar.");
      timer.current = window.setTimeout(stop, 59_000);
    } catch (err) {
      hold.current = false;
      if (version === generation.current) { setBusy(false); setStatus(""); setError((err instanceof Error || err instanceof DOMException) && err.name === "NotAllowedError" ? "Permita o microfone no navegador para falar." : String((err as Error).message ?? err)); }
    }
  }

  return <>
    <button ref={trigger} className="btn btn--sm voice-trigger" type="button" aria-expanded={open} aria-controls="voice-panel" onClick={() => open ? close() : setOpen(true)}><Mic size={16} aria-hidden="true" /> Falar com o agente</button>
    {open && <aside ref={panel} id="voice-panel" className="voice-panel" role="dialog" aria-modal="false" aria-labelledby="voice-title" onKeyDown={event => { if (event.key === "Escape") { event.stopPropagation(); close(); } }}>
      <header className="voice-panel__header"><h2 id="voice-title">Falar com o agente</h2><button type="button" className="btn btn--sm" aria-label="Fechar conversa" onClick={close}><X size={18} /></button></header>
      <p>Fale sobre o que está aberto. O áudio é transcrito neste computador. Pedidos viram propostas; nada é aprovado ou enviado ao Flow.</p>
      <p>Modelo e reservas: <NavLink to={paths.agents}>Agentes e cotas em Ajustes</NavLink>.</p>
      <label>Voz <select value={voice?.name ?? ""} disabled={recording || !voices.length} onChange={event => { window.speechSynthesis?.cancel(); choose(agent, event.target.value); }}>
        {!voices.length && <option value="">Sem voz pt-BR disponível</option>}
        {voices.map(available => <option key={available.name} value={available.name}>{available.name}</option>)}
      </select></label>
      {!hasNaturalVoice && <p className="voice-panel__notice">{voice ? `Nenhuma voz natural pt-BR disponível neste navegador. Usando ${voice.name}.` : "Este navegador ainda não oferece uma voz pt-BR."}</p>}
      <button type="button" className="btn btn--sm" disabled={muted || busy || !voice} onClick={() => speak("Olá! Esta é a voz selecionada para conversar com você.", generation.current)}>Ouvir exemplo</button>
      <button type="button" className="btn btn--sm" aria-pressed={muted} onClick={() => { silent.current = !muted; setMuted(!muted); if (!muted) { window.speechSynthesis?.cancel(); setStatus("Voz silenciada."); } }}>{muted ? <VolumeX size={16} /> : <Volume2 size={16} />}{muted ? "Ativar voz" : "Silenciar"}</button>
      {!projectId && <p>Abra um projeto ou uma ficha para conversar.</p>}
      <div className="voice-panel__conversation" ref={conversation} role="log" aria-label="Conversa">
        {turns.map((turn, index) => <div key={index} className="voice-turn"><p><strong>Você</strong><br />{turn.said}</p><p><strong>{turn.model ?? (turn.agent === "gemini" ? "Gemini" : turn.agent === "claude" ? "Claude" : "Codex")}</strong><br />{turn.answer}</p><button type="button" className="btn btn--sm" disabled={muted || recording} onClick={() => speak(turn.answer, generation.current, turn.agent === "claude" ? "claude" : "gemini")}>Ouvir resposta</button></div>)}
      </div>
      <p role="status">{status || (turns.length ? "Segure para continuar a conversa." : "Segure o botão e fale. Solte para enviar.")}</p>
      {error && <p role="alert">{error}</p>}
      <button ref={holdButton} type="button" className={`btn btn--primary voice-hold${recording ? " is-recording" : ""}`} disabled={!projectId || (busy && !recording && !hold.current)}
        onPointerDown={event => { if (event.button !== 0) return; event.preventDefault(); pointerHeld.current = true; event.currentTarget.setPointerCapture(event.pointerId); void start(); }}
        onPointerUp={stop} onPointerCancel={stop} onLostPointerCapture={() => { if (hold.current) stop(); }} onBlur={() => { if (hold.current && !pointerHeld.current) stop(); }}
        onKeyDown={event => { if ((event.key === " " || event.key === "Enter") && !event.repeat) { event.preventDefault(); void start(); } }}
        onKeyUp={event => { if (event.key === " " || event.key === "Enter") { event.preventDefault(); stop(); } }}><Mic size={18} aria-hidden="true" />{recording ? "Solte para enviar" : busy ? "Esperando resposta…" : "Segurar para falar"}</button>
      <small>Até 60 segundos por fala. Histórico: últimas 12 falas deste projeto.</small>
    </aside>}
  </>;
}
