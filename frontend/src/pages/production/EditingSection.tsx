// Edição profissional (F2-27): o PLANO de edição do método dramatika-edicao-profissional, montado e revisado aqui, e
// o MP4 editado para o TikTok feito a partir do MP4 final do projeto (legendas, etiquetas, zoom, tremor, clarão, trilha,
// efeitos e volume em −14 LUFS). O rascunho automático só preenche o editor: nada é gravado até “Salvar plano”. O
// MP4 editado passa pela revisão de 7 itens da skill antes de “pronto para postar”. Nada é publicado.
import { Clapperboard, Download, Film, Plus, Sparkles, Timer, Trash2, Upload, Wand2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { EditBeat, EditBeatKind, EditingView, EditPlan, EditRender, EditSfx } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { JobProgress } from "../../components/JobProgress";
import { Button, Callout, EmptyState, IconButton, Section, cx } from "../../components/ui";
import { useLeaveGuard } from "../../navigation";
import { formatDateTime, formatSeconds } from "../../lib/time";
import { useResource } from "../../lib/useResource";

const BEAT_LABELS: Record<EditBeatKind, string> = { zoom: "zoom", zoom_lento: "zoom lento", tremor: "tremor", flash: "clarão" };
const SFX: EditSfx[] = ["impacto", "pop", "brilho", "boing", "whoosh", "riser"];

/** “\N” do PLANO ↔ quebra de linha no campo. */
const shown = (text: string) => text.replace(/\\N/g, "\n");
const stored = (text: string) => text.replace(/\r?\n/g, "\\N");

function patchAt<T>(list: T[], index: number, patch: Partial<T>): T[] {
  return list.map((item, i) => (i === index ? { ...item, ...patch } : item));
}
function dropAt<T>(list: T[], index: number): T[] {
  return list.filter((_, i) => i !== index);
}
function byTime<T extends { t: number }>(list: T[]): T[] {
  return [...list].sort((a, b) => a.t - b.t);
}

/** Campo numérico (segundos, força, dB). Vazio = sem valor (o editor usa o padrão da skill). */
function Num({ label, value, onChange, step = 0.05, min, max, hint }: { label: string; value: number | null | undefined; onChange: (v: number | null) => void; step?: number; min?: number; max?: number; hint?: string }) {
  return (
    <input
      type="number"
      className="edit-pro__num"
      aria-label={label}
      title={hint ?? label}
      step={step}
      min={min}
      max={max}
      value={value ?? ""}
      onChange={(e) => {
        const v = e.target.value === "" ? null : Number(e.target.value);
        onChange(v !== null && Number.isFinite(v) ? v : null);
      }}
    />
  );
}

function lufs(n: number | null | undefined): string {
  return n === null || n === undefined ? "—" : n.toFixed(1).replace(".", ",");
}

const LISTS = {
  words: {
    parse: (text: string) => text.split(",").map((w) => w.trim()).filter(Boolean),
    format: (value: string[]) => value.join(", "),
  },
  gaps: {
    parse: (text: string) =>
      text
        .split(";")
        .map((p) => p.trim())
        .filter(Boolean)
        .map((p) => p.split(":").map((x) => Number(x.trim().replace(",", "."))))
        .filter((p): p is [number, number] => p.length === 2 && p.every(Number.isFinite)),
    format: (value: [number, number][]) => value.map(([a, d]) => `${a}:${d}`.replace(/\./g, ",")).join("; "),
  },
  times: {
    parse: (text: string) =>
      text
        .split(";")
        .map((x) => x.trim())
        .filter(Boolean)
        .map((x) => Number(x.replace(",", ".")))
        .filter(Number.isFinite),
    format: (value: number[]) => value.map((x) => String(x).replace(".", ",")).join("; "),
  },
};

/** Lista digitada num campo só (destaques, silêncios, subidas): o texto fica como a pessoa digita (vírgula ou
 * separador no fim); o plano recebe o que já dá para ler. Mudança vinda de fora (rascunho, plano salvo) reescreve. */
function ListInput<T>({ label, value, list, onChange, placeholder }: { label: string; value: T[]; list: { parse: (text: string) => T[]; format: (value: T[]) => string }; onChange: (value: T[]) => void; placeholder?: string }) {
  const [text, setText] = useState(() => list.format(value));
  useEffect(() => {
    if (JSON.stringify(list.parse(text)) !== JSON.stringify(value)) setText(list.format(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  return (
    <input
      aria-label={label}
      value={text}
      placeholder={placeholder}
      onChange={(e) => {
        setText(e.target.value);
        onChange(list.parse(e.target.value));
      }}
    />
  );
}

// ------------------------------------------------------------------ revisão de um MP4 editado

function RenderCard({ render, onChanged, latest }: { render: EditRender; onChanged: () => void; latest: boolean }) {
  const notify = useToast();
  const [items, setItems] = useState(() => new Map(render.review.map((i) => [i.key, { ok: i.ok, note: i.note ?? "" }])));
  const [note, setNote] = useState(render.review_note ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    setItems(new Map(render.review.map((i) => [i.key, { ok: i.ok, note: i.note ?? "" }])));
    setNote(render.review_note ?? "");
  }, [render]);
  const allOk = render.review.every((i) => items.get(i.key)?.ok === true && i.auto !== false);
  const ready = render.status === "pronto_para_postar";
  const m = render.measures;

  async function save(markReady: boolean) {
    setBusy(true);
    setError(null);
    try {
      const body = {
        items: [...items.entries()].map(([key, v]) => ({ key, ok: v.ok, note: v.note.trim() || null })),
        ready: markReady,
        note: note.trim() || null,
      };
      const saved = await api.reviewEditRender(render.id, body);
      notify(saved.status === "pronto_para_postar" ? "Marcado como pronto para postar. Nada foi publicado." : "Revisão salva.", "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="edit-pro__render" open={latest} data-testid="edit-render">
      <summary>
        <span className={cx("badge", ready ? "badge--approved" : "badge--draft")}>{render.status_label}</span> MP4 editado do plano rev. {render.plan_revision} ·{" "}
        {formatSeconds(render.duration_us)} s · {lufs(m.I_LUFS)} LUFS · pico {lufs(m.pico_dBTP)} dBTP
        <span className="muted small"> · {formatDateTime(render.created_at)}</span>
      </summary>
      <div className="edit-pro__media">
        <figure>
          <video src={urls.editRenderFile(render.id, "video")} controls preload="metadata" aria-label={`MP4 editado do plano rev. ${render.plan_revision}`} />
          <figcaption>
            <a href={urls.editRenderFile(render.id, "video", true)} download>
              <Download size={14} aria-hidden="true" /> Baixar MP4
            </a>{" "}
            · <a href={urls.editRenderFile(render.id, "legendas", true)}>legendas (.ass)</a>
            {render.track_name ? ` · trilha: ${render.track_name}` : " · sem música"}
          </figcaption>
        </figure>
        <div className="edit-pro__sheets">
          <figure>
            <img src={urls.editRenderFile(render.id, "folha-inicio")} alt="Folha de 0 a 3 segundos (4 quadros por segundo)" loading="lazy" />
            <figcaption>0–3 s (4 quadros/s): gancho legível e algo se movendo no quadro 0</figcaption>
          </figure>
          <figure>
            <img src={urls.editRenderFile(render.id, "folha")} alt="Folha de 1 quadro por segundo" loading="lazy" />
            <figcaption>1 quadro por segundo: legendas, zooms, clarões e a chamada final</figcaption>
          </figure>
        </div>
      </div>
      <p className="small" data-testid="edit-measures">
        <span className={cx("badge", render.on_target ? "badge--approved" : "badge--rejected")}>{render.on_target ? "volume no alvo" : "volume fora do alvo"}</span> Integrado{" "}
        <strong>{lufs(m.I_LUFS)} LUFS</strong> (alvo −15 a −13) · pico verdadeiro <strong>{lufs(m.pico_dBTP)} dBTP</strong> (≤ −1) · LRA {lufs(m.LRA)} LU
        {!render.file_ok && <span className="badge badge--rejected"> arquivo ausente ou alterado</span>}
      </p>

      <fieldset className="edit-pro__review" disabled={busy}>
        <legend className="subhead">Revisão (7 itens da skill, antes de postar)</legend>
        <ol>
          {render.review.map((item) => {
            const value = items.get(item.key) ?? { ok: null, note: "" };
            const set = (patch: Partial<typeof value>) => setItems(new Map(items).set(item.key, { ...value, ...patch }));
            return (
              <li key={item.key} className="edit-pro__item">
                <div>
                  <strong>
                    {item.key}. {item.title}
                  </strong>{" "}
                  <span className="muted small">{item.description}</span>
                  {item.auto !== null && (
                    <span className={cx("badge", item.auto ? "badge--approved" : "badge--rejected")}>
                      {item.auto ? "conferido" : "não passou"}: {item.auto_note}
                    </span>
                  )}
                </div>
                <div className="edit-pro__tri" role="radiogroup" aria-label={`Item ${item.key}: ${item.title}`}>
                  {(
                    [
                      [true, "✔"],
                      [false, "✘"],
                      [null, "—"],
                    ] as const
                  ).map(([ok, label]) => (
                    <button
                      key={label}
                      type="button"
                      role="radio"
                      aria-checked={value.ok === ok}
                      className={cx("edit-pro__tri-btn", value.ok === ok && "is-on", ok === true && "is-ok", ok === false && "is-bad")}
                      disabled={ok === true && item.auto === false}
                      onClick={() => set({ ok })}
                    >
                      {label}
                    </button>
                  ))}
                  <input aria-label={`Nota do item ${item.key}`} placeholder="nota (o que viu, o que corrigir)" value={value.note} maxLength={500} onChange={(e) => set({ note: e.target.value })} />
                </div>
              </li>
            );
          })}
        </ol>
        <label className="field">
          <span className="field__label">Nota da revisão</span>
          <input value={note} maxLength={1000} onChange={(e) => setNote(e.target.value)} />
        </label>
        <div className="button-row">
          <Button onClick={() => void save(false)}>{ready ? "Voltar para revisão" : "Salvar revisão"}</Button>
          {!ready && (
            <Button variant="approve" disabled={!allOk || !render.file_ok} onClick={() => void save(true)} title={allOk ? undefined : "Só com os 7 itens ✔"}>
              Pronto para postar
            </Button>
          )}
          {ready && (
            <span className="small muted">
              marcado por {render.reviewed_by}
              {render.reviewed_kind === "agent" ? " (agente)" : ""} em {render.reviewed_at ? formatDateTime(render.reviewed_at) : "—"} · só Coletex publica
            </span>
          )}
        </div>
        {!ready && render.ready_blockers.length > 0 && <p className="small muted">Falta: {render.ready_blockers.join(" ")}</p>}
        {error && (
          <p className="field-error" role="alert">
            {error}
          </p>
        )}
      </fieldset>
    </details>
  );
}

// ------------------------------------------------------------------ trilha

function TrackUpload({ projectId, onDone }: { projectId: string; onDone: (trackId: string) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [origin, setOrigin] = useState("");
  const [series, setSeries] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const track = await api.importEditTrack(projectId, file, { name: name.trim() || file.name, origin, series });
      setFile(null);
      setName("");
      onDone(track.id);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="edit-pro__upload" onSubmit={(e) => void submit(e)} aria-label="Enviar trilha">
      <label className="field">
        <span className="field__label">Arquivo de áudio do computador</span>
        <input type="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </label>
      <label className="field">
        <span className="field__label">Nome</span>
        <input value={name} maxLength={120} onChange={(e) => setName(e.target.value)} placeholder="ex.: Pomar — intriga (original)" />
      </label>
      <label className="field">
        <span className="field__label">De onde vem (obrigatório)</span>
        <input value={origin} maxLength={500} required onChange={(e) => setOrigin(e.target.value)} placeholder="composta para a série; sem música de terceiros" />
      </label>
      <label className="edit-pro__check">
        <input type="checkbox" checked={series} onChange={(e) => setSeries(e.target.checked)} /> Trilha original da série (padrão do rascunho)
      </label>
      <Button type="submit" icon={Upload} disabled={!file || !origin.trim() || busy}>
        Enviar trilha
      </Button>
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}

// ------------------------------------------------------------------ editor do plano

function PlanEditor({ projectId, data, plan, setPlan, sourceUrl, onTracksChanged }: { projectId: string; data: EditingView; plan: EditPlan; setPlan: (p: EditPlan) => void; sourceUrl: string | null; onTracksChanged: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [uploading, setUploading] = useState(false);
  const notify = useToast();
  const shift = plan.tempo === "master" ? 0 : (plan.corte_inicio_s ?? 0);
  const up = (patch: Partial<EditPlan>) => setPlan({ ...plan, ...patch });
  // tempo do vídeo de origem no tempo do plano, em centésimos
  const now = () => Math.round(Math.max(0, (video.current?.currentTime ?? 0) - shift) * 100) / 100;
  const seek = (t: number) => {
    if (video.current) video.current.currentTime = t + shift;
  };
  const timeCell = (label: string, t: number, onChange: (v: number) => void) => (
    <span className="edit-pro__time">
      <Num label={label} value={t} min={0} onChange={(v) => v !== null && onChange(v)} />
      {sourceUrl && (
        <>
          <IconButton icon={Film} label={`Ver ${label} no vídeo`} onClick={() => seek(t)} />
          <IconButton icon={Timer} label={`Usar o tempo do vídeo em ${label}`} onClick={() => onChange(now())} />
        </>
      )}
    </span>
  );

  return (
    <div className="edit-pro__editor">
      {sourceUrl && (
        <figure className="edit-pro__source">
          <video ref={video} src={sourceUrl} controls preload="metadata" aria-label="MP4 final de origem" />
          <figcaption className="small muted">
            MP4 final de origem. <Film size={12} aria-hidden="true" /> leva o vídeo ao tempo da linha; <Timer size={12} aria-hidden="true" /> usa o tempo do vídeo
            {shift ? ` (menos o corte inicial de ${shift} s)` : ""}.
          </figcaption>
        </figure>
      )}
      <div className="edit-pro__fields">
        <h4 className="subhead">Gancho (0–2 s) e chamada final</h4>
        <div className="field-row">
          <label className="field field--grow">
            <span className="field__label">Gancho: a promessa absurda, ≤ 8 palavras, sem contar o final</span>
            <textarea rows={2} maxLength={200} value={shown(plan.gancho?.texto ?? "")} onChange={(e) => up({ gancho: e.target.value.trim() ? { texto: stored(e.target.value), fim: plan.gancho?.fim ?? 2 } : null })} />
          </label>
          <label className="field field--narrow">
            <span className="field__label">até (s)</span>
            <Num label="Fim do gancho" value={plan.gancho?.fim ?? 2} min={0.5} max={4} onChange={(v) => plan.gancho && v !== null && up({ gancho: { ...plan.gancho, fim: v } })} />
          </label>
        </div>
        <div className="field-row">
          <label className="field field--grow">
            <span className="field__label">Chamada final: o gancho do próximo episódio (últimos ~1,5–2 s)</span>
            <textarea
              rows={2}
              maxLength={200}
              value={shown(plan.cta_final?.texto ?? "")}
              onChange={(e) => up({ cta_final: e.target.value.trim() ? { texto: stored(e.target.value), inicio: plan.cta_final?.inicio ?? Math.max(0, Math.floor(plan.duracao_s - 2)) } : null })}
            />
          </label>
          <label className="field field--narrow">
            <span className="field__label">a partir de (s)</span>
            <Num label="Início da chamada" value={plan.cta_final?.inicio ?? null} min={0} onChange={(v) => plan.cta_final && v !== null && up({ cta_final: { ...plan.cta_final, inicio: v } })} />
          </label>
        </div>

        <h4 className="subhead">Batidas (uma a cada 2–4 s; nunca 6 s sem nada)</h4>
        <div className="table-wrap">
          <table className="data-table edit-pro__table" data-testid="edit-beats">
            <thead>
              <tr>
                <th scope="col">Tempo (s)</th>
                <th scope="col">Tipo</th>
                <th scope="col">Duração (s)</th>
                <th scope="col">Força</th>
                <th scope="col">Efeito sonoro</th>
                <th scope="col">dB</th>
                <th scope="col">
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {plan.batidas.map((b, i) => {
                const set = (patch: Partial<EditBeat>) => up({ batidas: patchAt(plan.batidas, i, patch) });
                const zoom = b.tipo === "zoom" || b.tipo === "zoom_lento";
                return (
                  <tr key={i}>
                    <td>{timeCell(`batida ${i + 1}`, b.t, (t) => set({ t }))}</td>
                    <td>
                      <select aria-label={`Tipo da batida ${i + 1}`} value={b.tipo} onChange={(e) => set({ tipo: e.target.value as EditBeatKind, forca: null, dur: e.target.value === "flash" ? 0.1 : b.dur })}>
                        {(Object.keys(BEAT_LABELS) as EditBeatKind[]).map((k) => (
                          <option key={k} value={k}>
                            {BEAT_LABELS[k]}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <Num label={`Duração da batida ${i + 1}`} value={b.dur} min={0.05} max={b.tipo === "tremor" ? data.limits.tremor_max_s : 10} onChange={(dur) => set({ dur })} />
                    </td>
                    <td>
                      {b.tipo === "flash" ? (
                        <span className="muted small">—</span>
                      ) : (
                        <Num
                          label={`Força da batida ${i + 1}`}
                          value={b.forca}
                          step={zoom ? 0.01 : 1}
                          min={0}
                          max={zoom ? data.limits.zoom_max : data.limits.tremor_max}
                          hint={zoom ? `zoom: até ${data.limits.zoom_max} (mais corta cabeças)` : `tremor: até ${data.limits.tremor_max}`}
                          onChange={(forca) => set({ forca })}
                        />
                      )}
                    </td>
                    <td>
                      <select aria-label={`Efeito sonoro da batida ${i + 1}`} value={b.sfx ?? ""} onChange={(e) => set({ sfx: (e.target.value || null) as EditSfx | null })}>
                        <option value="">nenhum</option>
                        {SFX.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>{b.sfx ? <Num label={`Volume do efeito da batida ${i + 1}`} value={b.sfx_db ?? -6} step={1} min={-40} max={0} onChange={(sfx_db) => set({ sfx_db })} /> : <span className="muted small">—</span>}</td>
                    <td>
                      <IconButton icon={Trash2} tone="danger" label={`Tirar a batida ${i + 1}`} onClick={() => up({ batidas: dropAt(plan.batidas, i) })} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="button-row">
          <Button size="sm" icon={Plus} onClick={() => up({ batidas: byTime([...plan.batidas, { t: sourceUrl ? now() : 0, tipo: "zoom", dur: 0.8, forca: 0.1 }]) })}>
            Batida
          </Button>
          <Button size="sm" variant="ghost" onClick={() => up({ batidas: byTime(plan.batidas) })}>
            Ordenar por tempo
          </Button>
        </div>

        <h4 className="subhead">Falas (legenda em blocos de até 4 palavras; “subir legenda” quando cobriria a prova ou um rosto)</h4>
        <div className="table-wrap">
          <table className="data-table edit-pro__table" data-testid="edit-speech">
            <thead>
              <tr>
                <th scope="col">Início (s)</th>
                <th scope="col">Fim (s)</th>
                <th scope="col">Texto</th>
                <th scope="col">Subir legenda</th>
                <th scope="col">
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {plan.falas.map((f, i) => (
                <tr key={i}>
                  <td>{timeCell(`início da fala ${i + 1}`, f.inicio, (inicio) => up({ falas: patchAt(plan.falas, i, { inicio }) }))}</td>
                  <td>
                    <Num label={`Fim da fala ${i + 1}`} value={f.fim} min={0} onChange={(fim) => fim !== null && up({ falas: patchAt(plan.falas, i, { fim }) })} />
                  </td>
                  <td className="edit-pro__text">
                    <input aria-label={`Texto da fala ${i + 1}`} value={f.texto} maxLength={600} onChange={(e) => up({ falas: patchAt(plan.falas, i, { texto: e.target.value }) })} />
                  </td>
                  <td>
                    <label className="edit-pro__check">
                      <input type="checkbox" checked={!!f.alto} onChange={(e) => up({ falas: patchAt(plan.falas, i, { alto: e.target.checked }) })} /> subir
                    </label>
                  </td>
                  <td>
                    <IconButton icon={Trash2} tone="danger" label={`Tirar a fala ${i + 1} da legenda`} onClick={() => up({ falas: dropAt(plan.falas, i) })} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <label className="field">
          <span className="field__label">Palavras em destaque (5–7: nomes, a prova, a herança), separadas por vírgula</span>
          <ListInput label="Palavras em destaque" value={plan.destaques} list={LISTS.words} onChange={(destaques) => up({ destaques })} />
        </label>

        <h4 className="subhead">Etiquetas “quem é quem” (1ª aparição; nunca antes do fim do gancho)</h4>
        <div className="table-wrap">
          <table className="data-table edit-pro__table" data-testid="edit-names">
            <thead>
              <tr>
                <th scope="col">Tempo (s)</th>
                <th scope="col">Nome</th>
                <th scope="col">Papel</th>
                <th scope="col">Lado</th>
                <th scope="col">
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {plan.nomes.map((n, i) => (
                <tr key={i}>
                  <td>{timeCell(`etiqueta ${i + 1}`, n.t, (t) => up({ nomes: patchAt(plan.nomes, i, { t }) }))}</td>
                  <td>
                    <input aria-label={`Nome da etiqueta ${i + 1}`} value={n.nome} maxLength={60} onChange={(e) => up({ nomes: patchAt(plan.nomes, i, { nome: e.target.value }) })} />
                  </td>
                  <td>
                    <input aria-label={`Papel da etiqueta ${i + 1}`} value={n.papel ?? ""} maxLength={80} placeholder="ex.: o filho da fazenda" onChange={(e) => up({ nomes: patchAt(plan.nomes, i, { papel: e.target.value || null }) })} />
                  </td>
                  <td>
                    <select aria-label={`Lado da etiqueta ${i + 1}`} value={n.lado ?? "esquerda"} onChange={(e) => up({ nomes: patchAt(plan.nomes, i, { lado: e.target.value === "direita" ? "direita" : null }) })}>
                      <option value="esquerda">esquerda</option>
                      <option value="direita">direita</option>
                    </select>
                  </td>
                  <td>
                    <IconButton icon={Trash2} tone="danger" label={`Tirar a etiqueta ${i + 1}`} onClick={() => up({ nomes: dropAt(plan.nomes, i) })} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="button-row">
          <Button size="sm" icon={Plus} onClick={() => up({ nomes: byTime([...plan.nomes, { t: sourceUrl ? now() : 2, nome: "" }]) })}>
            Etiqueta
          </Button>
        </div>

        <h4 className="subhead">Clarões nas trocas de cenário</h4>
        <ul className="edit-pro__chips" data-testid="edit-cuts">
          {plan.cortes.map((c, i) => (
            <li key={i}>
              {timeCell(`corte ${i + 1}`, c.t, (t) => up({ cortes: patchAt(plan.cortes, i, { t }) }))}
              <select aria-label={`Tipo do corte ${i + 1}`} value={c.tipo} onChange={(e) => up({ cortes: patchAt(plan.cortes, i, { tipo: e.target.value === "corte" ? "corte" : "flash" }) })}>
                <option value="flash">clarão + whoosh</option>
                <option value="corte">corte seco</option>
              </select>
              <IconButton icon={Trash2} tone="danger" label={`Tirar o corte ${i + 1}`} onClick={() => up({ cortes: dropAt(plan.cortes, i) })} />
            </li>
          ))}
          <li>
            <Button size="sm" icon={Plus} onClick={() => up({ cortes: byTime([...plan.cortes, { t: sourceUrl ? now() : 0, tipo: "flash" }]) })}>
              Clarão
            </Button>
          </li>
        </ul>

        <h4 className="subhead">Música e revelação</h4>
        <div className="field-row">
          <label className="field">
            <span className="field__label">Trilha (só arquivo local; sem trilha, sem música)</span>
            <select value={plan.musica.trilha_id ?? ""} onChange={(e) => up({ musica: { ...plan.musica, trilha_id: e.target.value || null } })}>
              <option value="">Sem música</option>
              {data.tracks.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({formatSeconds(t.duration_us, 1)} s{t.series_original ? ", original da série" : ""})
                </option>
              ))}
            </select>
          </label>
          <label className="field field--narrow">
            <span className="field__label">Ganho da trilha (dB)</span>
            <Num label="Ganho da trilha" value={plan.musica.ganho_db} step={1} min={-20} max={0} onChange={(v) => v !== null && up({ musica: { ...plan.musica, ganho_db: v } })} />
          </label>
          <label className="field">
            <span className="field__label">Silêncio antes da revelação (início:duração; …)</span>
            <ListInput label="Silêncios da trilha" value={plan.musica.silencios} list={LISTS.gaps} placeholder="ex.: 31:0,5" onChange={(silencios) => up({ musica: { ...plan.musica, silencios } })} />
          </label>
          <label className="field">
            <span className="field__label">Subida (riser) até (s; …)</span>
            <ListInput label="Subidas (riser) até" value={plan.musica.riser_ate} list={LISTS.times} placeholder="ex.: 31,4" onChange={(riser_ate) => up({ musica: { ...plan.musica, riser_ate } })} />
          </label>
        </div>
        {data.tracks.length > 0 && plan.musica.trilha_id && (
          <audio className="edit-pro__audio" src={urls.editTrackFile(plan.musica.trilha_id)} controls preload="none" aria-label="Ouvir a trilha escolhida" />
        )}
        {uploading ? (
          <TrackUpload
            projectId={projectId}
            onDone={(trackId) => {
              setUploading(false);
              notify("Trilha enviada.", "success");
              up({ musica: { ...plan.musica, trilha_id: plan.musica.trilha_id ?? trackId } });
              onTracksChanged();
            }}
          />
        ) : (
          <Button size="sm" icon={Upload} variant="ghost" onClick={() => setUploading(true)}>
            Enviar uma trilha do computador
          </Button>
        )}

        <details className="field-section edit-pro__advanced">
          <summary>
            <span className="field-section__title">Avançado</span>
            <span className="small muted">
              duração {plan.duracao_s} s · corte inicial {plan.corte_inicio_s ?? 0} s · tempo {plan.tempo === "master" ? "do master" : "da edição"}
            </span>
          </summary>
          <div className="field-row">
            <label className="field field--narrow">
              <span className="field__label">Duração (s)</span>
              <Num label="Duração do vídeo editado" value={plan.duracao_s} min={1} onChange={(v) => v !== null && up({ duracao_s: v })} />
            </label>
            <label className="field field--narrow">
              <span className="field__label">Corte inicial (s)</span>
              <Num label="Corte inicial" value={plan.corte_inicio_s ?? 0} min={0} max={30} onChange={(v) => up({ corte_inicio_s: v ?? 0 })} />
            </label>
            <label className="field field--narrow">
              <span className="field__label">Tempos do plano</span>
              <select value={plan.tempo ?? "edicao"} onChange={(e) => up({ tempo: e.target.value === "master" ? "master" : "edicao" })}>
                <option value="edicao">da edição (já sem o corte)</option>
                <option value="master">do master (o editor desloca)</option>
              </select>
            </label>
            <label className="field field--narrow">
              <span className="field__label">Volume alvo (LUFS)</span>
              <Num label="Volume alvo" value={plan.loudness?.alvo ?? -14} step={0.5} min={-24} max={-8} onChange={(v) => v !== null && up({ loudness: { alvo: v, pico: plan.loudness?.pico ?? -1.5 } })} />
            </label>
            <label className="edit-pro__check">
              <input type="checkbox" checked={plan.barra_progresso ?? true} onChange={(e) => up({ barra_progresso: e.target.checked })} /> Barra de progresso
            </label>
            <label className="edit-pro__check">
              <input
                type="checkbox"
                checked={plan.cor?.vinheta ?? true}
                onChange={(e) => up({ cor: { contraste: plan.cor?.contraste ?? 1.06, saturacao: plan.cor?.saturacao ?? 1.12, vinheta: e.target.checked } })}
              />{" "}
              Vinheta
            </label>
          </div>
        </details>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ seção

export function EditingSection({ projectId, finals }: { projectId: string; finals: number }) {
  const notify = useToast();
  const confirm = useConfirm();
  const resource = useResource(() => api.editing(projectId), `${projectId}:edicao:${finals}`);
  const data = resource.data;
  const [plan, setPlan] = useState<EditPlan | null>(null);
  const [base, setBase] = useState<string>("null");
  const [notes, setNotes] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const savedRevision = data?.plan?.revision ?? 0;

  // Plano salvo mais novo entra no editor quando chega (ou muda), se não houver alteração não salva.
  useEffect(() => {
    const saved = data?.plan?.plan ?? null;
    if (plan === null || JSON.stringify(plan) === base) {
      setPlan(saved);
      setBase(JSON.stringify(saved));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data?.plan?.revision, data?.project_id]);

  const dirty = plan !== null && JSON.stringify(plan) !== base;
  useLeaveGuard(dirty);
  const sourceId = plan?.fonte_id ?? data?.sources[0]?.output_id ?? null;
  const sourceUrl = sourceId ? urls.assemblyOutput(sourceId) : null;
  const latestRenderOfPlan = useMemo(() => data?.renders.find((r) => r.plan_revision === savedRevision) ?? null, [data, savedRevision]);

  async function draft() {
    if (dirty && !(await confirm({ title: "Trocar o plano pelo rascunho automático?", body: "As alterações não salvas deste plano se perdem.", confirmLabel: "Trocar" }))) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.editingDraft(projectId, sourceId ?? undefined);
      setPlan(result.plan);
      setNotes(result.notes);
      notify("Rascunho automático no editor: confira e salve. Nada foi gravado.", "success");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!plan) return;
    setBusy(true);
    setError(null);
    try {
      const view = await api.saveEditPlan(projectId, savedRevision, plan);
      const saved = view.plan?.plan ?? plan;
      setPlan(saved);
      setBase(JSON.stringify(saved));
      await resource.reload();
      notify(`Plano salvo (revisão ${view.plan?.revision}).`, "success");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function generate() {
    setBusy(true);
    setError(null);
    try {
      const started = await api.startEditRender(projectId, savedRevision);
      setJobId(started.job_id);
      if (started.reused) notify("Este plano já foi pedido com a mesma fonte e trilha: acompanhando a mesma tarefa.", "info");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  if (!data) {
    return resource.error ? (
      <Callout tone="error" role="alert" title="Não foi possível abrir a edição.">
        <p>{errorMessage(resource.error)}</p>
      </Callout>
    ) : (
      <p className="muted" role="status">
        Carregando a edição…
      </p>
    );
  }

  return (
    <Section
      icon={Clapperboard}
      title="4. Edição profissional (TikTok)"
      hint="Plano de edição sobre o MP4 final: gancho de 0–2 s, legendas com destaque, etiquetas de nome, zoom, tremor e clarão nas batidas, trilha com silêncio e subida antes da revelação, efeitos e volume em −14 LUFS. O MP4 editado é uma cópia; nada é publicado."
      className="edit-pro"
    >
      {data.sources.length === 0 ? (
        <EmptyState icon={Film} title="Ainda não há MP4 final">
          <p>Exporte o MP4 final na Montagem: a edição parte dele.</p>
        </EmptyState>
      ) : (
        <>
          <div className="field-row edit-pro__top">
            <label className="field">
              <span className="field__label">MP4 final de origem</span>
              <select value={sourceId ?? ""} onChange={(e) => plan && setPlan({ ...plan, fonte_id: e.target.value })} disabled={!plan}>
                {data.sources.map((s) => (
                  <option key={s.output_id} value={s.output_id}>
                    {s.label}
                    {s.duration_us ? ` · ${formatSeconds(s.duration_us, 1)} s` : ""}
                  </option>
                ))}
              </select>
            </label>
            <div className="button-row field-row__button">
              <Button icon={Wand2} onClick={() => void draft()} disabled={busy}>
                Rascunho automático
              </Button>
              <Button variant="primary" onClick={() => void save()} disabled={busy || !plan || !dirty}>
                Salvar plano{savedRevision ? ` (rev. ${savedRevision + 1})` : ""}
              </Button>
              <Button icon={Sparkles} variant="approve" onClick={() => void generate()} disabled={busy || dirty || !data.plan || data.problems.length > 0 || jobId !== null} title={dirty ? "Salve o plano antes de gerar" : undefined}>
                Gerar MP4 editado
              </Button>
            </div>
          </div>
          <p className="small muted" data-testid="edit-plan-state">
            {data.plan
              ? `Plano rev. ${data.plan.revision} por ${data.plan.actor}${data.plan.actor_kind === "agent" ? " (agente)" : ""} em ${formatDateTime(data.plan.created_at)}${dirty ? " · alterações não salvas" : ""}.`
              : plan
                ? "Rascunho no editor, ainda não salvo."
                : "Sem plano: comece pelo rascunho automático."}
            {latestRenderOfPlan && !dirty ? ` Já gerado: ${latestRenderOfPlan.status_label}.` : ""}
          </p>
          {notes.length > 0 && (
            <Callout tone="info" title="De onde veio o rascunho">
              <ul>
                {notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            </Callout>
          )}
          {data.plan && data.problems.length > 0 && !dirty && (
            <Callout tone="warning" title="O plano salvo ainda não pode ser gerado">
              <ul>
                {data.problems.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </Callout>
          )}
          {error && (
            <Callout tone="error" role="alert" title="Nada foi gravado.">
              <p>{error}</p>
            </Callout>
          )}
          {jobId && (
            <JobProgress
              jobId={jobId}
              compact
              title="MP4 editado"
              onSettled={(job) => {
                setJobId(null);
                if (job.status === "succeeded") notify("MP4 editado pronto: confira as folhas e faça a revisão de 7 itens.", "success");
                void resource.reload();
              }}
            />
          )}
          {plan && <PlanEditor projectId={projectId} data={data} plan={plan} setPlan={setPlan} sourceUrl={sourceUrl} onTracksChanged={() => void resource.reload()} />}
          {data.renders.length > 0 && (
            <>
              <h4 className="subhead">MP4 editados</h4>
              {data.renders.map((r, i) => (
                <RenderCard key={r.id} render={r} latest={i === 0} onChanged={() => void resource.reload()} />
              ))}
            </>
          )}
        </>
      )}
    </Section>
  );
}
