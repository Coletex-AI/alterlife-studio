// Biblioteca de vozes (V05): cartões com amostra, origem e licença; adicionar (WAV, ELTON, Edge, ElevenLabs);
// testar uma frase com os ajustes do motor; ligar e desligar o motor local. Nada toca sozinho: só o player.
import { AudioLines, Download, Pencil, Play, Power, Upload, Wand2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { ElevenAccountVoice, Voice, VoiceControl, VoiceEngines } from "../../api/vozes";
import { ArchiveButton } from "../../components/ArchiveButton";
import { useToast } from "../../components/feedback";
import { Button, Callout, Section } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { AgentVoices } from "./AgentVoices";
import { CharacterVoice } from "../library/CharacterVoice";
import { NavLink, paths } from "../../navigation";

export function VoicesPage() {
  const voices = useResource(() => api.voices(), "vozes");
  const engines = useResource(() => api.voiceEngines(), "vozes:motores");
  const reload = async () => {
    await Promise.all([voices.reload(), engines.reload()]);
  };
  return (
    <div className="page voices-page">
      <div className="page-header">
        <div>
          <h1>Vozes</h1>
          <p className="page-header__lead">
            Vozes para os personagens de todos os projetos. Escolha personagem e voz abaixo; amostras só tocam quando você manda.
          </p>
        </div>
        {voices.data && <p className="library-summary mono">{voices.data.length} {voices.data.length === 1 ? "voz" : "vozes"}</p>}
      </div>
      <CharacterVoicePicker voices={voices.data ?? undefined} />
      {!!engines.error && <Callout tone="error">{errorMessage(engines.error)} — <a href="#voices-engines" onClick={e => { e.preventDefault(); void engines.reload(); }}>Atualizar motores em Vozes</a>.</Callout>}
      {engines.data && <EnginesPanel engines={engines.data} onChanged={reload} />}
      <AgentVoices />
      {engines.data && <AddVoice engines={engines.data} onChanged={reload} />}
      {!!voices.error && <Callout tone="error">{errorMessage(voices.error)} — <a href="#voices-add" onClick={e => { e.preventDefault(); void voices.reload(); }}>Atualizar biblioteca de vozes</a>.</Callout>}
      {voices.loading && !voices.data && <p className="page-loading" role="status">Carregando vozes…</p>}
      {voices.data && voices.data.length === 0 && (
        <p className="muted">Nenhuma voz ainda. Importe as vozes do ELTON ou envie um WAV de referência.</p>
      )}
      {voices.data && voices.data.length > 0 && engines.data && (
        <ul className="voice-cards" aria-label="Vozes">
          {voices.data.map((voice) => (
            <VoiceCard key={voice.id} voice={voice} controls={engines.data!.controls[voice.engine]} onChanged={reload} />
          ))}
        </ul>
      )}
    </div>
  );
}

function CharacterVoicePicker({ voices }: { voices: Voice[] | undefined }) {
  const hub = useResource(api.influencerHub, "voices:characters");
  const [entity, setEntity] = useState("");
  const people = [
    ...(hub.data?.influencers.map(p => ({ id: p.entity_id, name: p.entity_name, project: p.project_id, projectName: p.project_name })) ?? []),
    ...(hub.data?.characters.map(p => ({ id: p.entity_id, name: p.name, project: p.project_id, projectName: p.project_name })) ?? []),
  ];
  const person = people.find(p => p.id === entity);
  const current = useResource(() => person ? api.characterVoices(person.project) : Promise.resolve([]), `voices:character:${entity}`);
  const selected = current.data?.find(v => v.entity_id === entity);
  return <Section title="Escolher a voz de um personagem">
    {!!hub.error && <Callout tone="error" role="alert">{errorMessage(hub.error)} — <NavLink to={paths.influencers}>Conferir personagens em Influencers</NavLink> · <Button onClick={() => void hub.reload()}>Tentar ler os personagens de novo</Button></Callout>}
    <label className="field">Personagem
      <select value={entity} onChange={e => setEntity(e.target.value)}>
        <option value="">Escolha o personagem</option>
        {people.map(p => <option key={p.id} value={p.id}>{p.name} · {p.projectName}</option>)}
      </select>
    </label>
    {!!current.error && <Callout tone="error" role="alert">{errorMessage(current.error)} — <NavLink to={person ? paths.libraryItem(person.project, person.id) : paths.influencers}>Conferir cadastro do personagem</NavLink> · <Button onClick={() => void current.reload()}>Tentar ler a voz de novo</Button></Callout>}
    {selected && person && <CharacterVoice key={person.id} name={person.name} current={selected} voices={voices ?? []} onChanged={current.reload} />}
    {person && <NavLink to={paths.libraryItem(person.project, person.id)}>Abrir personagem na Biblioteca</NavLink>}
    {voices?.length === 0 && <p>Falta uma voz: <a href="#voices-add" onClick={e => { e.preventDefault(); document.getElementById("voices-add")?.scrollIntoView({ block: "start" }); }}>Adicionar voz abaixo</a>.</p>}
  </Section>;
}

function EnginesPanel({ engines, onChanged }: { engines: VoiceEngines; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [cap, setCap] = useState(String(engines.elevenlabs.monthly_cap));
  const local = engines.local;
  const eleven = engines.elevenlabs;

  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    try {
      await action();
      notify(done);
      await onChanged();
    } catch (failure) {
      notify(errorMessage(failure), "error");
    } finally {
      setBusy(false);
    }
  }

  const localState = !local.installed
    ? "não instalado"
    : local.running
      ? `ligado · ${local.device === "cuda" ? `GPU ${local.gpu ?? ""}`.trim() : "CPU"}${local.loaded ? " · modelo carregado" : ""}`
      : "desligado";
  return (
    <Section icon={Power} title="Motores" labelledBy="voices-engines">
      <dl className="voice-engines">
        <div data-testid="engine-local">
          <dt>Chatterbox local e Edge</dt>
          <dd>
            <span className={local.running ? "voice-state voice-state--on" : "voice-state"}>{localState}</span>
            {local.installed && (
              <Button size="sm" disabled={busy} onClick={() => void run(local.running ? api.stopVoiceEngine : api.startVoiceEngine, local.running ? "Motor local desligado." : "Motor local ligado.")}>
                {local.running ? "Desligar" : "Ligar"}
              </Button>
            )}
            {!local.installed && <span className="small muted">Instale com scripts\vozes\instalar-motor-voz.ps1.</span>}
          </dd>
        </div>
        <div data-testid="engine-elevenlabs">
          <dt>ElevenLabs</dt>
          <dd>
            {eleven.configured ? (
              <span className="voice-state voice-state--on">configurado ({eleven.key_source})</span>
            ) : (
              <span className="voice-state">não configurado</span>
            )}
            {eleven.account && (
              <span className="small">
                Conta: {eleven.account.character_count ?? "?"} de {eleven.account.character_limit ?? "?"} caracteres
              </span>
            )}
            {eleven.account_error && <span className="small voice-warn">{eleven.account_error}</span>}
            <span className="small">Estúdio neste mês: {eleven.used_this_month} caracteres</span>
            <form
              className="voice-cap"
              onSubmit={(event) => {
                event.preventDefault();
                void run(() => api.setElevenLabsCap(Math.max(0, Math.floor(Number(cap) || 0))), "Teto mensal salvo.");
              }}
            >
              <label>
                Teto mensal (caracteres; 0 = desligado; padrão 2.000){" "}
                <input className="mono voice-cap__input" type="number" min={0} step={100} value={cap} onChange={(e) => setCap(e.target.value)} />
              </label>
              <Button size="sm" type="submit" disabled={busy}>
                Salvar teto
              </Button>
            </form>
          </dd>
        </div>
      </dl>
    </Section>
  );
}

const EMPTY_META = { name: "", gender: "", apparent_age: "", tone: "", language: "pt-BR", tags: "", origin: "", license: "" };

function AddVoice({ engines, onChanged }: { engines: VoiceEngines; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [upload, setUpload] = useState(false);
  const [eleven, setEleven] = useState<ElevenAccountVoice[] | null>(null);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [file, setFile] = useState<File | null>(null);
  const [meta, setMeta] = useState(EMPTY_META);

  async function run<T>(action: () => Promise<T>, done: (value: T) => string) {
    setBusy(true);
    try {
      const value = await action();
      notify(done(value));
      await onChanged();
      return value;
    } catch (failure) {
      notify(errorMessage(failure), "error");
      return null;
    } finally {
      setBusy(false);
    }
  }
  const summary = (r: { imported: unknown[]; skipped: unknown[] }) =>
    `${r.imported.length} importada(s)${r.skipped.length ? `, ${r.skipped.length} já estavam ou não serviram` : ""}.`;

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    const created = await run(() => api.uploadVoiceReference(file, meta), (v) => `Voz ${v.name} adicionada.`);
    if (created) {
      setUpload(false);
      setFile(null);
      setMeta(EMPTY_META);
    }
  }

  const field = (key: keyof typeof EMPTY_META, label: string, required = false) => (
    <label className="field">
      <span className="field__label">{label}</span>
      <input required={required} value={meta[key]} onChange={(e) => setMeta({ ...meta, [key]: e.target.value })} />
    </label>
  );
  return (
    <Section icon={AudioLines} title="Adicionar voz" labelledBy="voices-add">
      <div className="voice-add">
        <Button icon={Download} disabled={busy} onClick={() => void run(api.importEltonVoices, summary)} title={engines.elton_dir}>
          Importar vozes do ELTON
        </Button>
        <Button icon={Download} disabled={busy} onClick={() => void run(api.importEdgeVoices, summary)}>
          Vozes naturais do Edge
        </Button>
        <Button icon={Upload} aria-expanded={upload} onClick={() => setUpload(!upload)}>
          Enviar WAV de referência
        </Button>
        <Button
          icon={Download}
          disabled={busy || !engines.elevenlabs.configured}
          title={engines.elevenlabs.configured ? undefined : "ElevenLabs não configurado"}
          onClick={() => void run(api.elevenAccountVoices, (list) => {
            setEleven(list);
            return `${list.length} voz(es) na conta.`;
          })}
        >
          Importar do ElevenLabs
        </Button>
      </div>
      {upload && (
        <form className="voice-form" onSubmit={(e) => void send(e)} aria-label="Enviar WAV de referência">
          <p className="small muted">WAV de 2 a 60 s, só a voz, sem música. O Chatterbox clona a partir dele.</p>
          <label className="field">
            <span className="field__label">Arquivo WAV</span>
            <input type="file" accept=".wav,audio/wav" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
          <div className="voice-form__grid">
            {field("name", "Nome", true)}
            {field("gender", "Gênero")}
            {field("apparent_age", "Idade aparente")}
            {field("tone", "Tom")}
            {field("language", "Idioma")}
            {field("tags", "Etiquetas (vírgula)")}
          </div>
          {field("origin", "Origem (de quem é a voz)", true)}
          {field("license", "Licença ou consentimento", true)}
          <Button variant="primary" type="submit" disabled={busy || !file}>
            Adicionar voz
          </Button>
        </form>
      )}
      {eleven && (
        <fieldset className="voice-eleven">
          <legend>Vozes da conta ElevenLabs</legend>
          {eleven.map((v) => (
            <label key={v.voice_id} className="voice-eleven__item">
              <input
                type="checkbox"
                disabled={v.imported}
                checked={v.imported || chosen.has(v.voice_id)}
                onChange={(e) => {
                  const next = new Set(chosen);
                  if (e.target.checked) next.add(v.voice_id);
                  else next.delete(v.voice_id);
                  setChosen(next);
                }}
              />
              {v.name} <span className="small muted">{[v.category, v.gender, v.age, v.accent].filter(Boolean).join(" · ")}{v.imported ? " · já na biblioteca" : ""}</span>
            </label>
          ))}
          <Button size="sm" disabled={busy || chosen.size === 0} onClick={() => void run(() => api.importElevenVoices([...chosen]), (r) => {
            setChosen(new Set());
            setEleven(null);
            return summary(r);
          })}>
            Importar escolhidas
          </Button>
        </fieldset>
      )}
    </Section>
  );
}

function VoiceCard({ voice, controls, onChanged }: { voice: Voice; controls: VoiceControl[]; onChanged: () => Promise<void> }) {
  const [testing, setTesting] = useState(false);
  const [editing, setEditing] = useState(false);
  return (
    <li className="voice-card" data-testid={`voice-card-${voice.name}`}>
      <div className="voice-card__head">
        <h3 className="voice-card__name">{voice.name}</h3>
        <span className={`voice-engine voice-engine--${voice.engine}`}>{voice.engine}</span>
      </div>
      <p className="voice-card__facts">{[voice.gender, voice.apparent_age, voice.tone, voice.language].filter(Boolean).join(" · ") || "Sem descrição ainda"}</p>
      {voice.tags.length > 0 && (
        <ul className="voice-tags" aria-label="Etiquetas">
          {voice.tags.map((tag) => (
            <li key={tag}>{tag}</li>
          ))}
        </ul>
      )}
      {voice.has_sample ? (
        <audio className="voice-card__audio" controls preload="none" src={urls.voiceSample(voice.id)} aria-label={`Amostra de ${voice.name}`} />
      ) : (
        <p className="small muted">Sem amostra: gere um teste.</p>
      )}
      <p className="voice-card__origin small" title={`${voice.origin} — ${voice.license}`}>
        {voice.origin} · {voice.license}
      </p>
      <p className="small muted">
        {voice.characters ? `Voz de ${voice.characters} personagem(ns)` : "Sem personagem"} · {voice.takes} teste(s)
      </p>
      <div className="voice-card__actions">
        <Button size="sm" icon={Play} aria-expanded={testing} onClick={() => setTesting(!testing)}>
          Testar
        </Button>
        <Button size="sm" variant="ghost" icon={Pencil} aria-expanded={editing} onClick={() => setEditing(!editing)}>
          Editar
        </Button>
        {/* Voz escolhida para personagem: o servidor recusa e diz qual trocar antes. */}
        <ArchiveButton kind="voz" itemId={voice.id} name={voice.name} onArchived={() => void onChanged()} />
      </div>
      {editing && <EditVoice voice={voice} onDone={async () => { setEditing(false); await onChanged(); }} />}
      {testing && <TestVoice voice={voice} controls={controls} onGenerated={onChanged} />}
    </li>
  );
}

function EditVoice({ voice, onDone }: { voice: Voice; onDone: () => Promise<void> }) {
  const notify = useToast();
  const [form, setForm] = useState({ gender: voice.gender, apparent_age: voice.apparent_age, tone: voice.tone, language: voice.language, tags: voice.tags.join(", ") });
  async function save(event: FormEvent) {
    event.preventDefault();
    try {
      await api.updateVoice(voice.id, { ...form, tags: form.tags.split(",").map((t) => t.trim()).filter(Boolean) });
      notify("Voz atualizada.");
      await onDone();
    } catch (failure) {
      notify(errorMessage(failure), "error");
    }
  }
  const labels = { gender: "Gênero", apparent_age: "Idade aparente", tone: "Tom", language: "Idioma", tags: "Etiquetas (vírgula)" } as const;
  return (
    <form className="voice-form voice-form__grid" onSubmit={(e) => void save(e)} aria-label={`Editar ${voice.name}`}>
      {(Object.keys(labels) as (keyof typeof labels)[]).map((key) => (
        <label key={key} className="field">
          <span className="field__label">{labels[key]}</span>
          <input value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
        </label>
      ))}
      <Button size="sm" variant="primary" type="submit">
        Salvar
      </Button>
    </form>
  );
}

function TestVoice({ voice, controls, onGenerated }: { voice: Voice; controls: VoiceControl[]; onGenerated: () => Promise<void> }) {
  const notify = useToast();
  const takes = useResource(() => api.voiceTakes(voice.id), `vozes:${voice.id}:testes`);
  const [text, setText] = useState("Que bom ver você por aqui!");
  const [params, setParams] = useState<Record<string, number>>(() => Object.fromEntries(controls.map((c) => [c.key, c.default])));
  const [busy, setBusy] = useState(false);

  async function generate(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await api.generateVoiceTake(voice.id, text, params);
      notify("Teste gerado e salvo.");
      await Promise.all([takes.reload(), onGenerated()]);
    } catch (failure) {
      notify(errorMessage(failure), "error");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="voice-test">
      <form onSubmit={(e) => void generate(e)} aria-label={`Testar ${voice.name}`}>
        <label className="field">
          <span className="field__label">Frase</span>
          <textarea rows={2} maxLength={1000} required value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        {controls.map((c) => (
          <label key={c.key} className="voice-test__control">
            <span>
              {c.label} <span className="mono">{params[c.key]}</span>
            </span>
            <input type="range" min={c.min} max={c.max} step={c.step} value={params[c.key]} onChange={(e) => setParams({ ...params, [c.key]: Number(e.target.value) })} />
          </label>
        ))}
        <Button variant="primary" size="sm" icon={Wand2} type="submit" disabled={busy || !text.trim()}>
          {busy ? "Gerando…" : "Gerar"}
        </Button>
      </form>
      {takes.data && takes.data.length > 0 && (
        <ol className="voice-takes" aria-label="Testes gravados">
          {takes.data.slice(0, 3).map((take) => (
            <li key={take.id}>
              <audio controls preload="none" src={urls.voiceTake(take.id)} aria-label={`Teste: ${take.text}`} />
              <span className="small">“{take.text}”</span>
              <span className="small muted mono">
                {Object.entries(take.params)
                  .filter(([key]) => !["reference_sha256", "model", "voice_id", "voice"].includes(key))
                  .map(([key, value]) => `${key} ${value}`)
                  .join(" · ")}{" "}
                · sha256 {take.sha256.slice(0, 12)}… · {(take.elapsed_ms / 1000).toFixed(1)} s
              </span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
