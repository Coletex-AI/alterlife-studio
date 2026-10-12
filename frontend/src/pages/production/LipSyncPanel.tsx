import { useRef, useState, type PointerEvent } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { LipSyncMeasurement, TimelineClip } from "../../api/types";
import { Button, Callout } from "../../components/ui";

type Rect = [number, number, number, number];
const COORDS = ["X", "Y", "largura", "altura"];

export function LipSyncPanel({ projectId, clip, timelineSha256, disabled, onSaved }: {
  projectId: string; clip: TimelineClip; timelineSha256: string; disabled: boolean; onSaved: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [mouth, setMouth] = useState<Rect>([0, 0, 0, 0]);
  const [anchor, setAnchor] = useState<Rect>([0, 0, 0, 0]);
  const [select, setSelect] = useState<"mouth" | "anchor">("mouth");
  const [size, setSize] = useState<[number, number]>([1, 1]);
  const [measurement, setMeasurement] = useState<LipSyncMeasurement | null>(null);
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const start = useRef<[number, number] | null>(null);
  const locked = busy || disabled;
  const shift = clip.edit?.audio_shift_us ?? 0;

  function change(kind: "mouth" | "anchor", rect: Rect) {
    (kind === "mouth" ? setMouth : setAnchor)(rect);
    setMeasurement(null);
    setReviewed(false);
  }

  function point(e: PointerEvent<SVGSVGElement>): [number, number] {
    const box = e.currentTarget.getBoundingClientRect();
    return [Math.round(Math.max(0, Math.min(size[0], (e.clientX - box.left) * size[0] / box.width))),
      Math.round(Math.max(0, Math.min(size[1], (e.clientY - box.top) * size[1] / box.height)))];
  }

  async function measure() {
    setBusy(true); setError(null); setMeasurement(null); setReviewed(false);
    try {
      setMeasurement(await api.measureLipSync(projectId, clip.block_id, { mouth, anchor, expected_timeline_sha256: timelineSha256 }));
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  async function save(reset: boolean) {
    setBusy(true); setError(null);
    try {
      if (reset) await api.resetLipSync(projectId, clip.block_id, timelineSha256);
      else if (measurement?.measured) await api.applyLipSync(projectId, clip.block_id, measurement.id, timelineSha256);
      onSaved();
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  return <section aria-label="Sincronia de boca" data-testid="lip-sync-panel">
    <div className="button-row">
      {!open && <Button size="sm" disabled={locked} onClick={() => setOpen(true)}>Medir sincronia de boca</Button>}
      {shift !== 0 && <><span>Sincronia vigente: {shift / 1000} ms</span><Button size="sm" disabled={locked} onClick={() => void save(true)}>Desfazer sincronia</Button></>}
    </div>
    {disabled && <p className="small muted">Salve ou descarte os valores carregados de corte e volume antes de medir.</p>}
    {open && <>
      <p className="small">No primeiro quadro, marque a boca e uma região estável do rosto para rastreá-la. Método V05: cavidade escura × energia do áudio; não reconhece fonemas. Fonte preservada.</p>
      <fieldset disabled={locked}>
        <legend>Regiões da fala com boca visível</legend>
        <div className="button-row">
          <label><input type="radio" checked={select === "mouth"} onChange={() => setSelect("mouth")} /> Marcar boca (verde)</label>
          <label><input type="radio" checked={select === "anchor"} onChange={() => setSelect("anchor")} /> Marcar rosto (azul)</label>
        </div>
        <div style={{ position: "relative", width: "fit-content", maxWidth: "100%" }}>
          <img src={urls.lipSyncFrame(projectId, clip.block_id)} alt="Primeiro quadro: marque a boca e o rosto"
            style={{ display: "block", maxHeight: 360, maxWidth: "100%" }}
            onLoad={e => setSize([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])}
            onError={() => setError("Não deu para carregar o primeiro quadro.")} />
          <svg viewBox={`0 0 ${size[0]} ${size[1]}`} preserveAspectRatio="none" role="img" aria-label="Arraste para selecionar a região"
            style={{ position: "absolute", inset: 0, width: "100%", height: "100%", touchAction: "none", cursor: "crosshair" }}
            onPointerDown={e => { if (locked) return; start.current = point(e); e.currentTarget.setPointerCapture(e.pointerId); }}
            onPointerMove={e => {
              if (locked || !start.current) return;
              const p = point(e), s = start.current;
              change(select, [Math.min(s[0], p[0]), Math.min(s[1], p[1]), Math.abs(s[0] - p[0]), Math.abs(s[1] - p[1])]);
            }} onPointerUp={() => { start.current = null; }} onPointerCancel={() => { start.current = null; }}>
            {[mouth, anchor].map((r, i) => <rect key={i} x={r[0]} y={r[1]} width={r[2]} height={r[3]} fill="none" stroke={i ? "#55bfff" : "#22ee77"} strokeWidth={3} />)}
          </svg>
        </div>
        {(["mouth", "anchor"] as const).map(kind => <div className="button-row" key={kind}>
          <strong>{kind === "mouth" ? "Boca" : "Rosto"} (pixels)</strong>
          {(kind === "mouth" ? mouth : anchor).map((v, i) => <label key={i}>{COORDS[i]} <input type="number" min={0} step={1} style={{ width: 70 }}
            aria-label={`${kind === "mouth" ? "Boca" : "Rosto"} ${COORDS[i]}`} value={v}
            onChange={e => { const r: Rect = [...(kind === "mouth" ? mouth : anchor)]; r[i] = Number(e.target.value); change(kind, r); }} /></label>)}
        </div>)}
      </fieldset>
      <Button size="sm" disabled={locked || mouth[2] <= 0 || mouth[3] <= 0 || anchor[2] <= 0 || anchor[3] <= 0} onClick={() => void measure()}>
        {busy ? "Medindo…" : "Medir sincronia de boca"}
      </Button>
      {measurement && <div role="status">
        <p>{measurement.message}</p>
        {measurement.correlation !== null && <p className="small">Correlação: {measurement.correlation.toFixed(4)} · resolução: {measurement.resolution_ms} ms</p>}
        {measurement.measured && <>
          <p>Áudio {measurement.audio_delay_ms! >= 0 ? "atrasado" : "adiantado"}: {Math.abs(measurement.audio_delay_ms!).toFixed(1)} ms. Ajuste proposto: {measurement.correction_ms} ms.</p>
          <video controls preload="metadata" style={{ maxHeight: 360, maxWidth: "100%" }} src={urls.lipSyncPreview(projectId, clip.block_id, measurement.id)} aria-label="Prévia com sincronia corrigida" />
          <p className="small">O deslocamento pode aparar som na borda. Assista e ouça antes de aplicar; não é uma avaliação fonética.</p>
          <label><input type="checkbox" checked={reviewed} disabled={locked} onChange={e => setReviewed(e.target.checked)} /> Conferi a prévia corrigida</label>
          <div className="button-row"><Button size="sm" variant="primary" disabled={locked || !reviewed} onClick={() => void save(false)}>Aplicar</Button></div>
        </>}
      </div>}
      <Button size="sm" variant="ghost" disabled={busy} onClick={() => setOpen(false)}>Fechar medição</Button>
    </>}
    {error && <Callout tone="error" role="alert"><p>{error}</p></Callout>}
  </section>;
}
