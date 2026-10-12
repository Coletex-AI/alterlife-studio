// Vídeo de movimento por link (YouTube, TikTok, Instagram…) e corte 9:16 centrado (T40, retomada 1). O estúdio pede ao
// vTower que baixe (com os cookies dele); o vídeo entra no banco como referência de terceiro, com link, autor/canal e
// data na origem. “Recortar em pé” cria outro movimento 9:16 na pessoa (heurístico ou ajuste); o original fica.
import { Crop, Link2 } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { MotionKind, MotionView } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button } from "../../components/ui";

export function MotionLinkImport({ projectId, onImported }: { projectId: string; onImported: () => Promise<void> }) {
  const notify = useToast();
  const id = useId();
  const [url, setUrl] = useState("");
  const [kind, setKind] = useState<MotionKind>("danca");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const motion = await api.importInfluencerMotionLink(projectId, { url: url.trim(), title: "", kind });
      notify(`“${motion.title}” baixado pelo vTower e guardado no banco. Confira o trecho e o corpo inteiro.`, "success");
      setUrl("");
      await onImported();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="influencer-import influencer-import--link" onSubmit={(e) => void submit(e)} data-testid="motion-link">
      <div className="field-row">
        <label className="field field--grow" htmlFor={`${id}-url`}>
          <span className="field__label">Colar link (YouTube, TikTok, Instagram)</span>
          <input id={`${id}-url`} type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.youtube.com/shorts/…"
            data-testid="motion-link-url" disabled={busy} />
        </label>
        <label className="field field--narrow">
          <span className="field__label">Tipo</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as MotionKind)} disabled={busy}>
            <option value="danca">Dança</option>
            <option value="gesto">Gesto</option>
          </select>
        </label>
        <Button type="submit" variant="primary" icon={Link2} className="field-row__button" disabled={busy || !url.trim()} data-testid="motion-link-go">
          {busy ? "Baixando pelo vTower…" : "Baixar e guardar"}
        </Button>
      </div>
      <p className="ws-meta-note">
        {busy
          ? "O vTower está baixando; depois o estúdio prepara o trecho, a miniatura e a folha."
          : url.trim()
            ? "Entra como referência de terceiro, com link, autor/canal e data na origem."
            : "Cole o link para liberar o botão. Ou suba um arquivo logo abaixo."}
      </p>
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
} // prettier-ignore

/** Botão do corte 9:16 pelo centro, para o vídeo que não é vertical. */
export function CropVertical({ motion, onCropped }: { motion: MotionView; onCropped: (made: MotionView) => void | Promise<void> }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [center, setCenter] = useState<number | undefined>(undefined);
  if (motion.compat.aspect_ok) return null;
  return (
    <span className="influencer-crop" data-testid="motion-crop">
      <details><summary>Ajustar o centro na pessoa</summary>
        <video src={urls.motionFile(motion.id, "original")} controls muted preload="metadata" style={{ width: "100%", maxHeight: 260 }} />
        <label className="field"><span>Posição da pessoa na largura: {Math.round((center ?? 0.5) * 100)}%</span>
          <input type="range" min="0" max="1" step="0.01" value={center ?? 0.5} onChange={e => setCenter(Number(e.target.value))} />
        </label>
        <Button size="sm" onClick={() => setCenter(undefined)}>Usar detecção automática</Button>
      </details>
      <Button size="sm" icon={Crop} disabled={busy || !motion.width || !motion.height}
        onClick={() => {
          setBusy(true);
          setError(null);
          api.cropInfluencerMotionVertical(motion.id, center)
            .then(async (made) => {
              notify(`“${made.title}” criado. Original e áudio preservados. ${made.origin.split(";").at(-1) ?? ""}`, "success");
              await onCropped(made);
            })
            .catch((failure) => setError(errorMessage(failure)))
            .finally(() => setBusy(false));
        }}>
        {busy ? "Recortando…" : "Recortar em pé"}
      </Button>
      <span className="inf-why">
        {!motion.width || !motion.height ? "O formato não foi medido: não dá para recortar." : `Vídeo ${motion.compat.aspect_label}: cópia 9:16 centrada na pessoa, com áudio. Detecção heurística; sem pessoa detectada, usa o centro. Ajuste se necessário e confira o corpo; o original fica intacto.`}
      </span>
      {error && <span className="field-error" role="alert">{error}</span>}
    </span>
  );
} // prettier-ignore
