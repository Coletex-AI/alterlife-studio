import { Maximize2, Mic, Minus, Volume2, VolumeX, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError, api, type ConversationPlace, type VoiceTurn } from "../api/client";
import { SheetProgress } from "./VoiceSheetProgress";
import { useToast } from "./feedback";
import { useSheetWatch, watchSheet, type SheetNews } from "../lib/sheetWatch";
import type { Route } from "../navigation";
import { NavLink, paths } from "../navigation";
import { selectAgentVoice, useAgentVoices, type VoiceAgent } from "../lib/agentVoices";
import "../styles/voice-conversation.css";

export function VoiceConversation({ route }: { route: Route }) {
  const projectId = "projectId" in route ? route.projectId : undefined;
  const routeKey = JSON.stringify(Object.fromEntries(Object.entries(route).sort(([a], [b]) => a.localeCompare(b))));
  const place: ConversationPlace = {
    page: route.page, area: route.page === "project" ? route.area : route.page,
    project_id: projectId, route: routeKey, url: window.location.hash.startsWith("#/") ? window.location.hash : "#/",
    ...("entityId" in route ? { entity_id: route.entityId } : {}),
    ...(route.page === "project" ? { block_id: route.blockId, reference_id: route.referenceId } : {}),
  };
  const [text, setText] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const [createdSheets, setCreatedSheets] = useState<Record<number, string>>({});
  // Nome corrigido no cartão antes de criar (a transcrição erra nomes inventados: “Jorgim”, “Georginho”).
  const [fixedNames, setFixedNames] = useState<Record<number, string>>({});
  const [open, setOpen] = useState(false);
  const [minimized, setMinimized] = useState(false);
  const [pos, setPos] = useState<{ x: number; y: number } | null>(null);
  const [agent, setAgent] = useState<VoiceAgent>("gemini");
  const { voices, failed, names, choose, speak: readAloud, testVoices, stopSpeech, testing, notice } = useAgentVoices();
  const voice = selectAgentVoice(voices, names, agent);
  const hasNaturalVoice = voices.some(available => /natural/i.test(available.name));
  const [muted, setMuted] = useState(false);
  const [turns, setTurns] = useState<VoiceTurn[]>([]);
  // Avisos do agente sobre o que ele está executando (T70): ficam na conversa, são falados e, com a janela
  // fechada ou minimizada, viram aviso na tela e um ponto no botão.
  const [notes, setNotes] = useState<(SheetNews & { at: number })[]>([]);
  const [unread, setUnread] = useState(0);
  const notify = useToast();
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

  function currentPlace(): ConversationPlace {
    const content = document.getElementById("conteudo");
    const visible = content ? Array.from(content.querySelectorAll<HTMLElement>("h1,h2,h3,p,li,td,th,label,a,button,img,input,textarea,select"))
      .filter(node => !node.closest("[hidden],[aria-hidden='true']") && node.getClientRects().length > 0)
      .map(node => {
        if (node instanceof HTMLInputElement) return node.type === "password" ? "" : `${node.labels?.[0]?.textContent ?? node.name}: ${node.value}`;
        if (node instanceof HTMLTextAreaElement || node instanceof HTMLSelectElement) return `${node.labels?.[0]?.textContent ?? node.name}: ${node.value}`;
        if (node instanceof HTMLImageElement) return node.alt;
        if (node instanceof HTMLAnchorElement) return `${node.innerText} (${node.getAttribute("href")})`;
        return node.innerText;
      }).filter(Boolean).join("\n").slice(0, 12000) : "";
    const current = { ...place, visible };
    const scene = document.querySelector<HTMLElement>("[data-voice-project][data-voice-block]");
    if (scene && scene.dataset.voiceProject === projectId && scene.dataset.voiceBlock) current.block_id = scene.dataset.voiceBlock;
    return current;
  }

  /** Falha do agente: a fala volta para a caixa (inclusive a transcrita do microfone) e o motivo aparece. */
  function failWith(err: unknown, version: number) {
    if (version !== generation.current) return;
    setBusy(false); setStatus("");
    const said = err instanceof ApiError && typeof err.details.said === "string" ? err.details.said : "";
    const problems = err instanceof ApiError && Array.isArray(err.details.problems) ? ` Motivo: ${err.details.problems.join("; ")}.` : "";
    if (said) setText(said);
    setError(String((err as Error).message ?? err) + problems);
  }

  const openRef = useRef(false);
  const minimizedRef = useRef(false);
  useSheetWatch(news => {
    const visible = openRef.current && !minimizedRef.current;
    setNotes(prev => [...prev, ...news.map(n => ({ ...n, at: Date.now() }))].slice(-20));
    if (visible) speak(news.map(n => n.text).join(" "), generation.current);
    else { setUnread(n => n + news.length); news.forEach(n => notify(n.text, n.tone)); }
  });

  function receive(turn: VoiceTurn, version: number) {
    if (version !== generation.current) return;
    if (turn.prepared?.type === "ficha_gemini_criada") watchSheet(turn.prepared.sheet_id);
    // Confirmação por voz: a fala que preparou a ficha passa a mostrar o andamento, não o botão.
    const created = turn.prepared?.type === "ficha_gemini_criada" ? turn.prepared : null;
    setTurns(prev => [...prev.map(t => created && t.id === created.turn_id && t.prepared?.type === "ficha_gemini"
      ? { ...t, prepared: { ...t.prepared, sheet_id: created.sheet_id } } : t), turn].slice(-12));
    const speaker = turn.agent === "claude" ? "claude" : "gemini";
    setAgent(speaker); setBusy(false); setStatus("Resposta pronta."); speak(turn.answer, version, speaker);
  }

  async function sendText() {
    if (busy || !text.trim()) return;
    const version = generation.current;
    setBusy(true); setError(""); setStatus("Esperando o agente…"); stopSpeech();
    try {
      const turn = await api.voiceText(text.trim(), currentPlace());
      if (version !== generation.current) return;
      setText(""); receive(turn, version);
    } catch (err) {
      failWith(err, version);
    }
  }
  /** Botão da conversa: confirma a ficha que o agente preparou nesta fala (o servidor usa os campos gravados). */
  async function createSheet(turn: VoiceTurn, index: number) {
    if (busy || turn.prepared?.type !== "ficha_gemini" || turn.prepared.sheet_id || createdSheets[index] || turn.id === undefined) return;
    const version = generation.current;
    setBusy(true); setError("");
    try {
      const fixed = fixedNames[index]?.trim();
      const sheet = await api.voiceConfirmSheet(turn.id, currentPlace(), fixed && fixed !== turn.prepared.fields.name ? fixed : undefined);
      if (version !== generation.current) return;
      setCreatedSheets(previous => ({ ...previous, [index]: sheet.id }));
      watchSheet(sheet.id);
      setBusy(false); setStatus(`Ficha de ${sheet.name} criada; as imagens entraram na fila do Gemini.`);
    } catch (err) {
      if (version === generation.current) { setBusy(false); setError(String((err as Error).message ?? err)); }
    }
  }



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
    stopSpeech();
    setBusy(false);
    setStatus("");
    setOpen(false);
    trigger.current?.focus();
  }

  useEffect(() => {
    generation.current++;
    stop();
    stopSpeech();
    setTurns([]); setText(""); setCreatedSheets({}); setBusy(false); setStatus(""); setError("");
    if (!open) return;
    const version = generation.current;
    void api.voiceHistory(place).then(data => {
      if (generation.current === version) setTurns(previous => previous.length ? previous : data);
    }).catch(err => { if (generation.current === version) setError(String(err.message ?? err)); });
    return () => { generation.current++; hold.current = false; recorder.current?.state === "recording" && recorder.current.stop(); stream.current?.getTracks().forEach(track => track.stop()); window.clearTimeout(timer.current); stopSpeech(); };
  }, [routeKey, open]);

  useEffect(() => { if (open) input.current?.focus(); }, [open]);
  useEffect(() => { if (conversation.current) conversation.current.scrollTop = conversation.current.scrollHeight; }, [turns, status]);

  function speak(text: string, version: number, speaker: VoiceAgent = agent) {
    if (silent.current) { setStatus("Resposta pronta. Voz silenciada."); return; }
    if (!("speechSynthesis" in window)) { setStatus("Resposta pronta. Este navegador não lê em voz alta."); return; }
    void readAloud(text, speaker).then(() => {
      if (generation.current === version && !silent.current) setStatus("Resposta em texto disponível. Pode falar de novo.");
    });
  }

  async function start() {
    if (busy || hold.current) return;
    const version = generation.current;
    hold.current = true;
    setError(""); setBusy(true); setStatus("Abrindo o microfone…");
    stopSpeech();
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error("Este navegador não grava áudio. Abra o Estúdio no Chrome ou Edge deste computador.");
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!hold.current || version !== generation.current) { media.getTracks().forEach(track => track.stop()); if (version === generation.current) { setBusy(false); setStatus("Segure o botão enquanto fala."); } return; }
      stream.current = media;
      const chunks: BlobPart[] = [];
      const rec = new MediaRecorder(media);
      recorder.current = rec;
      rec.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      const location = currentPlace();
      rec.onstop = () => {
        media.getTracks().forEach(track => track.stop());
        if (version !== generation.current) return;
        setRecording(false); setStatus("Transcrevendo aqui e esperando o agente…");
        void api.voiceConverse(new Blob(chunks, { type: rec.mimeType }), location).then(turn => receive(turn, version))
          .catch(err => failWith(err, version));
      };
      rec.onerror = () => { generation.current++; stop(); setBusy(false); setStatus(""); setError("A gravação falhou. Tente de novo."); };
      rec.start(); setRecording(true); setStatus("Estou ouvindo. Solte para enviar.");
      timer.current = window.setTimeout(stop, 59_000);
    } catch (err) {
      hold.current = false;
      if (version === generation.current) { setBusy(false); setStatus(""); setError((err instanceof Error || err instanceof DOMException) && err.name === "NotAllowedError" ? "Permita o microfone no navegador para falar." : String((err as Error).message ?? err)); }
    }
  }

  const agentName = (turn: VoiceTurn) => turn.model?.split("/").pop() ?? (turn.agent === "gemini" ? "Gemini" : turn.agent === "claude" ? "Claude" : "Codex");
  const position = pos ? { left: pos.x, top: pos.y, right: "auto", bottom: "auto" } : undefined;
  function dragStart(event: React.PointerEvent<HTMLElement>) {
    if ((event.target as HTMLElement).closest("button,select,summary,a,input")) return;
    const box = panel.current?.getBoundingClientRect();
    if (!box) return;
    const dx = event.clientX - box.left, dy = event.clientY - box.top;
    const move = (e: PointerEvent) => setPos({
      x: Math.min(Math.max(0, e.clientX - dx), window.innerWidth - 120), y: Math.min(Math.max(0, e.clientY - dy), window.innerHeight - 48) });
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }

  openRef.current = open;
  minimizedRef.current = minimized;
  useEffect(() => { if (open && !minimized) setUnread(0); }, [open, minimized]);

  return <>
    <button ref={trigger} className="btn btn--sm voice-trigger" type="button" aria-expanded={open} aria-controls="voice-panel" onClick={() => open ? close() : setOpen(true)}><Mic size={16} aria-hidden="true" /> Conversar com o agente{unread > 0 && <span className="voice-trigger__dot" aria-label={`${unread} avisos novos`}>{unread}</span>}</button>
    {open && <aside ref={panel} id="voice-panel" className={`voice-panel voice-chat${minimized ? " is-minimized" : ""}`} style={position} role="dialog" aria-modal="false" aria-labelledby="voice-title" onKeyDown={event => { if (event.key === "Escape") { event.stopPropagation(); close(); } }}>
      {/* Janela de chat flutuante (Coletex, 12/10): arrasta pelo topo, minimiza; o que foi dito e decidido fica à vista. */}
      <header className="voice-chat__header" onPointerDown={dragStart}>
        <h2 id="voice-title">Agente</h2>
        <span className="voice-chat__status">{recording ? "ouvindo…" : busy ? "pensando…" : agent === "claude" ? "Claude" : "Gemini"}</span>
        <button type="button" className="btn btn--sm btn--ghost" aria-pressed={muted} aria-label={muted ? "Ativar voz" : "Silenciar"} title={muted ? "Ativar voz" : "Silenciar"} onClick={() => { silent.current = !muted; setMuted(!muted); if (!muted) { stopSpeech(); setStatus("Voz silenciada."); } }}>{muted ? <VolumeX size={16} /> : <Volume2 size={16} />}</button>
        <button type="button" className="btn btn--sm btn--ghost" aria-label={minimized ? "Abrir a conversa" : "Minimizar conversa"} title={minimized ? "Abrir" : "Minimizar"} onClick={() => setMinimized(!minimized)}>{minimized ? <Maximize2 size={16} /> : <Minus size={16} />}</button>
        <button type="button" className="btn btn--sm btn--ghost" aria-label="Fechar conversa" title="Fechar" onClick={close}><X size={16} /></button>
      </header>
      {!minimized && <>
      <div className="voice-chat__messages" ref={conversation} role="log" aria-label="Conversa">
        {turns.length === 0 && <p className="voice-chat__empty">Fale ou digite sobre esta página. Ex.: “cria um dinossauro infantil chamado Jorginho”. O agente prepara; criar, aprovar e gastar continuam com você.</p>}
        {turns.map((turn, index) => <div key={turn.id ?? index} className="voice-turn">
          <p className="voice-bubble voice-bubble--me"><span className="voice-bubble__who">Você</span>{turn.said}</p>
          <div className="voice-bubble voice-bubble--agent">
            <span className="voice-bubble__who">{agentName(turn)}
              <button type="button" className="voice-bubble__listen" disabled={muted || recording} onClick={() => speak(turn.answer, generation.current, turn.agent === "claude" ? "claude" : "gemini")}>Ouvir resposta</button></span>
            <p>{turn.answer}</p>
            {turn.links?.map(link => <p key={link.url}><NavLink to={link.url}>{link.label}</NavLink></p>)}
            {turn.prepared?.type === "ficha_gemini" && (() => {
              const prepared = turn.prepared;
              const sheetId = prepared.sheet_id ?? createdSheets[index];
              const blocked = prepared.requests.some(item => item.problems.length > 0);
              return <section className="voice-card" aria-label={`Ficha preparada: ${prepared.fields.name}`}>
                <h3>{sheetId ? prepared.fields.name : <label className="voice-card__name">Nome <input value={fixedNames[index] ?? prepared.fields.name} maxLength={120}
                  onChange={event => setFixedNames(previous => ({ ...previous, [index]: event.target.value }))} aria-label="Nome do personagem (corrija se a transcrição errou)" /></label>}
                  {" "}<small>· {prepared.fields.kind === "character" ? "personagem" : prepared.fields.kind === "setting" ? "cenário" : "objeto"}</small></h3>
                <dl>
                  <dt>Estilo</dt><dd>{prepared.fields.style}</dd>
                  <dt>Aparência</dt><dd>{prepared.fields.description}</dd>
                  <dt>Imagens</dt><dd>{prepared.requests.map(item => item.label).join(" · ")}</dd>
                </dl>
                {prepared.requests.flatMap(item => item.problems).map(problem => <p key={problem} role="alert">{problem}</p>)}
                {sheetId ? <SheetProgress sheetId={sheetId} preparedBy={turn.model} />
                  : <div className="voice-card__actions"><button type="button" className="btn btn--primary btn--sm" disabled={busy || blocked || turn.id === undefined} onClick={() => void createSheet(turn, index)}>Criar ficha e iniciar fila</button>
                    <small>ou diga “pode criar”. Para mudar, fale o que trocar.</small></div>}
                <details><summary>Ver os prompts (detalhes técnicos)</summary>
                  {prepared.requests.map(item => <section key={item.view}><h4>{item.label}</h4><p>{item.prompt}</p></section>)}
                </details>
              </section>;
            })()}
            {turn.prepared?.type === "ficha_gemini_criada" && (turns.some(t => t.id === (turn.prepared as { turn_id: number }).turn_id)
              ? <p className="ws-meta-note">Andamento na ficha preparada acima.</p>
              : <SheetProgress sheetId={turn.prepared.sheet_id} preparedBy={turn.model} />)}
          </div>
        </div>)}
        {notes.map(note => <div key={`${note.at}-${note.text}`} className={`voice-bubble voice-bubble--agent voice-bubble--news is-${note.tone}`} role="status">
          <span className="voice-bubble__who">Agente · andamento</span><p>{note.text}</p>
          {note.candidateId && <p><NavLink className="btn btn--primary btn--sm" to={paths.candidate(note.candidateId)}>Conferir o resultado</NavLink></p>}
        </div>)}
        {(status || error) && <p className={error ? "voice-chat__error" : "voice-chat__note"} role={error ? "alert" : "status"}>{error || status}</p>}
      </div>
      <footer className="voice-chat__composer">
        <button ref={holdButton} type="button" className={`btn btn--primary voice-hold${recording ? " is-recording" : ""}`} disabled={busy && !recording && !hold.current}
          onPointerDown={event => { if (event.button !== 0) return; event.preventDefault(); pointerHeld.current = true; event.currentTarget.setPointerCapture(event.pointerId); void start(); }}
          onPointerUp={stop} onPointerCancel={stop} onLostPointerCapture={() => { if (hold.current) stop(); }} onBlur={() => { if (hold.current && !pointerHeld.current) stop(); }}
          onKeyDown={event => { if ((event.key === " " || event.key === "Enter") && !event.repeat) { event.preventDefault(); void start(); } }}
          onKeyUp={event => { if (event.key === " " || event.key === "Enter") { event.preventDefault(); stop(); } }}><Mic size={18} aria-hidden="true" />{recording ? "Solte para enviar" : busy ? "Esperando resposta…" : "Segurar para falar"}</button>
        <form className="voice-panel__text" onSubmit={event => { event.preventDefault(); void sendText(); }}>
          <label htmlFor="voice-text" className="voice-chat__hidden-label">Mensagem</label>
          <input ref={input} id="voice-text" value={text} maxLength={4000} disabled={busy} placeholder="ou digite aqui…" onChange={event => setText(event.target.value)} />
          <button type="submit" className="btn btn--sm" disabled={busy || !text.trim()}>Enviar</button>
        </form>
      </footer>
      <details className="voice-chat__settings"><summary>Voz e ajustes</summary>
        <label>Voz <select value={voice?.name ?? ""} disabled={recording || testing || !voices.length} onChange={event => {
          stopSpeech(); choose(agent, event.target.value);
          if (!silent.current) void readAloud("Olá", agent, voices.find(v => v.name === event.target.value));
        }}>
          {!voices.length && <option value="">Sem voz pt-BR disponível</option>}
          {voices.map(available => <option key={available.name} value={available.name}>{available.name}</option>)}
        </select></label>
        {failed.length > 0 && <p>Não funcionam aqui: {failed.map(v => v.name).join(", ")}</p>}
        <button type="button" className="btn btn--sm" disabled={muted || busy || recording || testing || (!voices.length && !failed.length)} onClick={() => void testVoices()}>Testar as vozes</button>
        <button type="button" className="btn btn--sm" disabled={muted || busy || !voice} onClick={() => speak(`Olá, eu sou o ${agent === "gemini" ? "Gemini" : "Claude"}. Esta é a minha voz para conversar com você.`, generation.current)}>Ouvir exemplo</button>
        {notice && <p role="status">{notice}</p>}
        {!hasNaturalVoice && <p className="voice-panel__notice">{voice ? `Nenhuma voz natural pt-BR disponível neste navegador. Usando ${voice.name}.` : "Este navegador ainda não oferece uma voz pt-BR."}</p>}
        <p>Áudio transcrito neste computador; até 60 s por fala; guarda as últimas 12 mensagens desta página. Modelo: <NavLink to={paths.agents}>Agentes e cotas</NavLink>.</p>
      </details>
      </>}
    </aside>}
  </>;
}
