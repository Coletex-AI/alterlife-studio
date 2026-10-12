// Biblioteca: imagens de referência para gerar no Flow. Cada prompt de imagem sai da ficha APROVADA do item (Quem é +
// aparência) e de uma direção de arte comum; o estúdio só monta o pacote e importa o que voltar (pelo prefixo
// AL-<código>-R<nn>), em rascunho. Uma aparência só sai depois da imagem gerada e aprovada da aparência principal.
import { Download, FileUp, ImagePlus, PackageOpen, Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { AssetExportView, AssetImportResult, AssetPromptItem } from "../../api/types";
import { useToast } from "../../components/feedback";
import { RequirementsFields, toRequirements, type RequirementsDraft } from "../../components/ResultStages";
import { Button, Callout, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

export function AssetPackSection({ projectId, version, onImported }: { projectId: string; version: string; onImported: () => Promise<void> }) {
  const notify = useToast();
  const prompts = useResource(() => api.assetPrompts(projectId), `${projectId}:asset-prompts:${version}`);
  const exports = useResource(() => api.listAssetExports(projectId), `${projectId}:asset-exports:${version}`);
  const [art, setArt] = useState<string | null>(null);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [support, setSupport] = useState<Record<string, string>>({});
  const [model, setModel] = useState("");
  const [requirements, setRequirements] = useState<RequirementsDraft>({ width: "", height: "", maxSeconds: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [imported, setImported] = useState<{ name: string; result?: AssetImportResult; error?: string }[]>([]);
  const input = useRef<HTMLInputElement>(null);
  const view = prompts.data;
  useEffect(() => {
    if (view && art === null) setArt(view.art_direction);
  }, [view, art]);
  if (!view) return null;
  const items = view.items;

  function toggle(item: AssetPromptItem) {
    setChosen((current) => {
      const next = new Set(current);
      if (next.has(item.key)) next.delete(item.key);
      else next.add(item.key);
      return next;
    });
  }

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const selected = items.filter((i) => chosen.has(i.key));
      const created = await api.createAssetExport(projectId, {
        art_direction: art ?? view!.art_direction,
        ...(toRequirements(requirements, false) ? { requirements: toRequirements(requirements, false) } : {}),
        items: selected.map((i) => ({
          entity_id: i.entity_id,
          variant_id: i.variant_id ?? null,
          support_reference_ids: support[i.key] ? [...i.support.map((s) => s.reference_id), support[i.key]!] : null,
        })),
      });
      notify(`Pacote ${created.code} pronto com ${created.items.length} imagem(ns) para gerar. Nada foi gerado.`, "success");
      setChosen(new Set());
      void exports.reload();
      void prompts.reload();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function upload(files: FileList | null) {
    if (!files || files.length === 0) return;
    setBusy(true);
    const outcome: { name: string; result?: AssetImportResult; error?: string }[] = [];
    for (const file of Array.from(files)) {
      try {
        outcome.push({ name: file.name, result: await api.importAssetResult(projectId, file, model.trim() || undefined) });
      } catch (failure) {
        outcome.push({ name: file.name, error: errorMessage(failure) });
      }
    }
    setImported(outcome);
    setBusy(false);
    if (input.current) input.current.value = "";
    await onImported();
  }

  // Candidatas a apoio extra: qualquer imagem aprovada que ainda não está na sugestão (inclui a versão anterior).
  const others = (item: AssetPromptItem) =>
    view.candidates.filter((c) => !item.support.some((s) => s.reference_id === c.reference_id));

  // Pacote antigo: substituído por outro, ou com todos os itens desatualizados ou levados por um pacote mais novo.
  const isOld = (pack: AssetExportView) => !!pack.superseded_by || pack.items.every((i) => !!i.stale_reason || !!i.replaced_by);
  const current = (exports.data ?? []).filter((pack) => !isOld(pack));
  const old = (exports.data ?? []).filter(isOld);
  // Já tem imagem gerada e aprovada (a mesma ficha/aparência): “Gerar no Flow” não pré-marca (a pessoa pode marcar).
  const approved = (i: AssetExportView["items"][number]) =>
    (items.find((p) => p.key === (i.variant_id ? `${i.entity_id}:${i.variant_id}` : i.entity_id))?.generated_count ?? 0) > 0;
  const renderPack = (pack: AssetExportView) => {
    const usable = isOld(pack) ? [] : pack.items.filter((i) => !i.stale_reason);
    const toGenerate = usable.filter((i) => !approved(i));
    return (
      <li key={pack.id} className="card asset-export" data-testid="asset-export" data-code={pack.code}>
        <div className="flow-export__head">
          <strong className="mono">{pack.code}</strong>
          <span className="small muted">
            {formatDateTime(pack.created_at)} · {pack.items.length} imagem(ns) · {pack.actor}
          </span>
          {pack.requirements && (pack.requirements.width || pack.requirements.height) && (
            <span className="small" data-testid="asset-export-requirements">
              Exigido: {pack.requirements.width ?? "?"}×{pack.requirements.height ?? "?"} (fora disso, a imagem é não conforme)
            </span>
          )}
          {pack.superseded_by && (
            <span className="small asset-item__warn" data-testid="asset-export-superseded">
              Substituído pelo pacote {pack.superseded_by_code ?? "mais novo"} — não use para gerar
            </span>
          )}
          {usable.length > 0 && (
            <NavLink
              to={paths.queue(projectId, { packId: pack.id, itemCodes: toGenerate.map((i) => i.code) })}
              className="btn btn--primary btn--sm"
              title={`Abre a Fila do Flow com este pacote: ${toGenerate.length} item(ns) marcado(s) (os sem imagem aprovada${toGenerate.length ? "" : " — todos já têm; marque o que quiser"}). Criar a fila não envia nada; só Iniciar envia.`}
            >
              <Send aria-hidden="true" size={15} strokeWidth={2} /> Gerar no Flow
            </NavLink>
          )}
          <a className="btn btn--ghost btn--sm" href={urls.assetPackage(pack.id)} download>
            <Download aria-hidden="true" size={15} strokeWidth={2} /> Baixar pacote
          </a>
        </div>
        <ul className="small">
          {pack.items.map((i) => (
            <li key={i.code}>
              <code>{i.file_prefix}</code> · {i.label}
              {i.support.length > 0 ? ` · anexar ${i.support.length} imagem(ns) de apoio` : ""}
              {i.stale_reason && <span className="asset-item__warn"> — desatualizado: {i.stale_reason}</span>}
              {i.warnings.map((w) => (
                <span key={w} className="asset-item__warn">
                  {" "}
                  Aviso: {w}
                </span>
              ))}
            </li>
          ))}
        </ul>
      </li>
    );
  };

  return (
    <section className="asset-pack" aria-labelledby="asset-pack-title" data-testid="asset-pack">
      <h2 id="asset-pack-title">Imagens de referência para gerar no Flow</h2>
      <p className="muted">
        Cada prompt sai da <strong>ficha aprovada</strong> do item (Quem é + aparência) e da direção de arte abaixo. Monte o pacote, gere no
        Flow (modo imagem), salve cada arquivo com o prefixo do item e importe aqui: a imagem entra no item certo, em rascunho, para você
        conferir e aprovar. O estúdio não gera nada nem gasta créditos.
      </p>
      <label className="field">
        <span className="field__label">Direção de arte (igual em todas as imagens do pacote)</span>
        <textarea rows={3} value={art ?? ""} onChange={(e) => setArt(e.target.value)} data-testid="asset-art" />
      </label>
      <ul className="asset-items">
        {items.map((item) => (
          <li key={item.key} className={cx("asset-item", !item.ready && "asset-item--blocked")} data-testid="asset-item" data-label={item.label}>
            <label className="check asset-item__head">
              <input type="checkbox" disabled={!item.ready || busy} checked={chosen.has(item.key)} onChange={() => toggle(item)} />
              <strong>{item.label}</strong>
              <span className="small muted">
                {item.generated_count > 0 ? `${item.generated_count} imagem(ns) gerada(s) e aprovada(s)` : "sem imagem gerada"}
              </span>
            </label>
            {item.blockers.map((b) => (
              <p key={b} className="small asset-item__blocker">
                {(item.conflicts ?? []).includes(b) ? "Corrigir a ficha" : "Aguardando"}: {b}
              </p>
            ))}
            {item.warnings.map((w) => (
              <p key={w} className="small asset-item__warn">
                Aviso: {w}
              </p>
            ))}
            {item.support.length > 0 && (
              <ul className="asset-item__support">
                {item.support.map((s) => (
                  <li key={s.reference_id}>
                    <ImagePreview src={urls.asset(s.asset_id)} alt={`Apoio: ${s.entity_name}`} images={item.support.map(ref => ({ src: urls.asset(ref.asset_id), alt: `Apoio: ${ref.entity_name}`, caption: `${ref.entity_name} · ${ref.role_label} · pacote da Biblioteca` }))} />
                    <span className="small">{s.role_label}</span>
                  </li>
                ))}
              </ul>
            )}
            {item.ready && others(item).length > 0 && (
              <label className="field field--inline small">
                <span className="field__label">{item.support.length > 0 ? "Mais uma imagem de apoio (opcional)" : "Imagem de apoio (opcional)"}</span>
                <select
                  value={support[item.key] ?? ""}
                  onChange={(e) => setSupport({ ...support, [item.key]: e.target.value })}
                  aria-label={`Imagem de apoio para ${item.label}`}
                >
                  <option value="">Nenhuma</option>
                  {others(item).map((c) => (
                    <option key={c.reference_id} value={c.reference_id}>
                      {c.entity_name}
                      {c.variant_name ? ` — ${c.variant_name}` : ""} · {c.generated ? "gerada" : "provisória"} · {c.caption.slice(0, 60)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <details className="small">
              <summary>Ver o texto do prompt</summary>
              <pre className="asset-item__text">{item.text}</pre>
              <p className="muted">O pacote usa a direção de arte acima e a imagem de apoio escolhida; o texto final fica em prompts/&lt;item&gt;.txt.</p>
            </details>
          </li>
        ))}
      </ul>
      <RequirementsFields value={requirements} onChange={setRequirements} video={false} />
      <div className="button-row">
        <Button variant="primary" icon={PackageOpen} disabled={busy || chosen.size === 0} onClick={() => void create()}>
          Montar pacote de imagens ({chosen.size}) — não gasta créditos
        </Button>
        <label className="field field--inline small">
          <span className="field__label">Modelo usado no Flow (opcional)</span>
          <input value={model} onChange={(e) => setModel(e.target.value)} placeholder="ex.: Nano Banana 2" maxLength={80} data-testid="asset-model" />
        </label>
        <input
          ref={input}
          id={`asset-import-${projectId}`}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          multiple
          hidden
          onChange={(e) => void upload(e.target.files)}
          data-testid="asset-import"
        />
        <label htmlFor={`asset-import-${projectId}`} className={cx("btn", "btn--secondary", busy && "is-disabled")}>
          <FileUp aria-hidden="true" size={16} strokeWidth={2} /> Importar imagens geradas
        </label>
      </div>
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      {imported.length > 0 && (
        <ul className="small asset-imported" data-testid="asset-imported">
          {imported.map((entry) => (
            <li key={entry.name} className={entry.error ? "asset-item__blocker" : undefined}>
              <ImagePlus aria-hidden="true" size={14} strokeWidth={2} /> {entry.name}: {entry.error ?? entry.result?.message}
            </li>
          ))}
        </ul>
      )}
      {current.length > 0 && <ul className="asset-exports">{current.map(renderPack)}</ul>}
      {old.length > 0 && (
        <details className="asset-exports-old" data-testid="asset-exports-old">
          <summary>Pacotes antigos, substituídos ou desatualizados ({old.length})</summary>
          <ul className="asset-exports">{old.map(renderPack)}</ul>
        </details>
      )}
      <p className="small" data-testid="asset-queue-link">
        <Send aria-hidden="true" size={14} /> A fila que gera os pacotes no Flow pela extensão fica na página{" "}
        <NavLink to={paths.queue(projectId)}>Fila do Flow</NavLink>.
      </p>
    </section>
  );
}
