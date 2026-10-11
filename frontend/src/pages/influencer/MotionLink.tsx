// Vídeo de movimento por link (YouTube, TikTok, Instagram…) e corte 9:16 centrado (T40, retomada 1). O estúdio pede ao
// vTower que baixe (com os cookies dele); o vídeo entra no banco como referência de terceiro, com link, autor/canal e
// data na origem. Vídeo que não é 9:16 ganha “Cortar em 9:16 (centro)”: um movimento novo, e o original fica no banco.
import { Crop, Link2 } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { api, errorMessage } from "../../api/client";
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
  if (motion.compat.aspect_ok) return null;
  return (
    <span className="influencer-crop" data-testid="motion-crop">
      <Button size="sm" icon={Crop} disabled={busy || !motion.width || !motion.height}
        onClick={() => {
          setBusy(true);
          setError(null);
          api.cropInfluencerMotionVertical(motion.id)
            .then(async (made) => {
              notify(`“${made.title}” criado pelo centro do vídeo. O original continua no banco.`, "success");
              await onCropped(made);
            })
            .catch((failure) => setError(errorMessage(failure)))
            .finally(() => setBusy(false));
        }}>
        {busy ? "Cortando…" : "Cortar em 9:16 (centro)"}
      </Button>
      <span className="inf-why">
        {!motion.width || !motion.height ? "O formato não foi medido: não dá para cortar." : `O vídeo é ${motion.compat.aspect_label}: o corte cria uma cópia vertical; o original fica.`}
      </span>
      {error && <span className="field-error" role="alert">{error}</span>}
    </span>
  );
} // prettier-ignore
