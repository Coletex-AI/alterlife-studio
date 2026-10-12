// Criar influencer (T40), guiado em 4 passos, sobre o que já existe — personagem e imagens na Biblioteca, ficha de
// influencer e aprovações humanas; nenhum cadastro paralelo:
//   1. Nome e ideia opcional → personagem na Biblioteca + pedido ao agente (só proposta);
//   2. Imagem do personagem: subir, ou gerar no Flow pela fila existente (x1, uma imagem por vez) → aprovar;
//   3. Ficha de 3 painéis pela fila do Flow, com o texto FIXO do pacote e a imagem aprovada anexada;
//   4. Conferência humana (rosto, gênero, traço-marca) e Aprovar.
// O passo atual sai do estado salvo: dá para sair (ex.: para a Fila do Flow) e voltar em “Completar a ficha”.
import { ArrowLeft, Check, FileUp, RefreshCw, Send, Sparkles, Upload, X } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { AssetExportView, EntityView, ImageResult, InfluencerFields, InfluencerProfileView, ReferenceView } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, Stepper, cx } from "../../components/ui";
import { ImagePreview, type ViewerImage } from "../../components/ImageViewer";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useNavigation } from "../../navigation";
import { AgentProfileRequest } from "./AgentProfileRequest";

const STEPS = ["Nome e conceito", "Imagem do personagem", "Ficha de 3 painéis", "Conferir e aprovar"];
/** Direção de arte do pacote da imagem do personagem (a ficha de 3 painéis usa só o texto fixo). */
const INFLUENCER_ART = "Fotografia realista de uma pessoa adulta fictícia, de corpo inteiro e de frente, fundo de estúdio neutro e luz suave.";
const DISCLOSURE = "Personagem virtual criado com IA.";
const SHEET = "ficha_3_paineis";

const EMPTY: InfluencerFields = {
  handle: "", adult_age: "", persona: "", niche: "", language: "português do Brasil", catchphrases: [], signature_dance: "",
  recurring_bit: "", limits: "", face: "", hair: "", beard: "", skin: "", body: "", signature_trait: "", voice: "",
  voice_rights: "", disclosure: DISCLOSURE,
}; // prettier-ignore

/** O que a aprovação da ficha exige (mesmas regras do backend, que continua decidindo). */
function fieldsMissing(f: InfluencerFields): string[] {
  const out: string[] = [];
  const need: [string, string][] = [
    [f.adult_age, "faixa adulta"], [f.persona, "quem é"], [f.niche, "nicho"], [f.signature_trait, "traço absurdo-marca"],
    [f.face, "rosto"], [f.hair, "cabelo"], [f.skin, "pele"], [f.body, "corpo"],
  ]; // prettier-ignore
  for (const [value, label] of need) if (!value.trim()) out.push(label);
  const phrases = f.catchphrases.filter((p) => p.trim()).length;
  if (phrases < 3) out.push(`${3 - phrases} bordão(ões)`);
  return out;
}

const approved = (r: { review: { state: string } }) => r.review.state === "approved";
const newest = <T extends { created_at: string }>(list: T[]) => [...list].sort((a, b) => b.created_at.localeCompare(a.created_at));

function Why({ children }: { children: ReactNode }) {
  return <span className="inf-why">{children}</span>;
}

function Text({ label, value, onChange, hint, area, testId }: {
  label: string; value: string; onChange: (v: string) => void; hint?: string; area?: boolean; testId?: string;
}) {
  return (
    <label className="field">
      <span className="field__label">{label}</span>
      {area ? (
        <textarea rows={3} value={value} onChange={(e) => onChange(e.target.value)} data-testid={testId} />
      ) : (
        <input value={value} onChange={(e) => onChange(e.target.value)} data-testid={testId} />
      )}
      {hint && <span className="field__hint">{hint}</span>}
    </label>
  );
} // prettier-ignore

function Phrases({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const three = [0, 1, 2].map((i) => value[i] ?? "");
  return (
    <fieldset className="influencer-group">
      <legend>3 bordões</legend>
      {three.map((p, i) => (
        <input key={i} value={p} aria-label={`Bordão ${i + 1}`} placeholder={`Bordão ${i + 1}`} data-testid={`phrase-${i}`}
          onChange={(e) => onChange(three.map((old, j) => (j === i ? e.target.value : old)))} />
      ))}
    </fieldset>
  );
} // prettier-ignore

function ConceptFields({ fields, set }: { fields: InfluencerFields; set: (patch: Partial<InfluencerFields>) => void }) {
  return (
    <div className="inf-fields">
      <Text label="Faixa adulta" value={fields.adult_age} onChange={(v) => set({ adult_age: v })} hint="ex.: uns 30 anos (sempre adulto)" testId="field-age" />
      <Text label="Nicho" value={fields.niche} onChange={(v) => set({ niche: v })} hint="ex.: humor de academia" testId="field-niche" />
      <Text label="Quem é (persona)" area value={fields.persona} onChange={(v) => set({ persona: v })} testId="field-persona" />
      <Text label="Traço absurdo-marca" area value={fields.signature_trait} onChange={(v) => set({ signature_trait: v })} hint="Reconhecível em meio segundo." testId="field-trait" />
      <Phrases value={fields.catchphrases} onChange={(v) => set({ catchphrases: v })} />
    </div>
  );
} // prettier-ignore

function RefCard({ reference, label, images, children }: { reference: ReferenceView; label: string; images: ViewerImage[]; children?: ReactNode }) {
  return (
    <figure className={cx("inf-ref", approved(reference) && "is-approved")} data-testid="inf-ref" data-state={reference.review.state}>
      <ImagePreview src={urls.asset(reference.asset.id)} alt={label} images={images} />
      <figcaption>
        <span className={cx("ws-badge", approved(reference) ? "ws-badge--ok" : reference.review.state === "rejected" ? "ws-badge--danger" : "ws-badge--warn")}>
          {approved(reference) ? "aprovada" : reference.review.state === "rejected" ? "recusada" : "a conferir"}
        </span>
        <span className="ws-meta-note">{reference.caption}</span>
        {children}
      </figcaption>
    </figure>
  );
}

/** Pacote x1 no Flow: abrir a Fila do Flow (criar não envia; só “Iniciar” lá) ou importar o arquivo gerado à mão. */
function FlowPack({ projectId, pack, busy, onImport }: {
  projectId: string; pack: AssetExportView; busy: boolean; onImport: (file: File) => void;
}) {
  const item = pack.items[0]!;
  return (
    <div className="inf-pack" data-testid="inf-pack" data-code={pack.code}>
      <p>
        Pacote <strong className="mono">{pack.code}</strong> pronto: 1 imagem ({item.label}). Nada foi enviado.
      </p>
      <details>
        <summary>Ver o texto que vai ao Flow</summary>
        <pre className="asset-item__text" data-testid="inf-pack-text">{item.text}</pre>
        {item.support.length > 0 && <p className="ws-meta-note">Anexa: {item.support.map((s) => s.role_label).join("; ")}</p>}
      </details>
      <div className="button-row">
        <NavLink to={paths.queue(projectId, { packId: pack.id, itemCodes: [item.code] })} className="btn btn--primary btn--sm">
          <Send aria-hidden="true" size={14} /> Gerar no Flow (abre a fila, 1 imagem)
        </NavLink>
        <label className={cx("btn", "btn--secondary", "btn--sm", busy && "is-disabled")}>
          <FileUp aria-hidden="true" size={14} /> Importar a imagem gerada
          <input type="file" accept="image/png,image/jpeg,image/webp" hidden disabled={busy} data-testid="inf-pack-import"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) onImport(f); e.target.value = ""; }} />
        </label>
      </div>
      <p className="ws-meta-note">Na fila, “Criar fila” não envia; só “Iniciar” envia. A imagem volta para cá, para você conferir.</p>
    </div>
  );
} // prettier-ignore

function ConceptStep({ entity, projectId, onCreated }: {
  entity: EntityView | null; projectId?: string; onCreated: (projectId: string, entityId: string) => void;
}) {
  const hub = useResource(() => api.influencerHub(), "influencer-hub:create");
  const [name, setName] = useState(entity?.name ?? "");
  const [idea, setIdea] = useState("");
  const [fields, setFields] = useState<InfluencerFields>(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const target = projectId || hub.data?.home_project_id || "";
  const missing = !name.trim() ? ["nome"] : [];

  async function submit(event: FormEvent, automatic = true) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const where = target || (await api.createProject({ name: "Influencers", language: "pt-BR", aspect_ratio: "9:16" })).id;
      const created = entity ?? (await api.createEntity(where, { kind: "character", name: name.trim(), identity_spec: idea.trim() }));
      if (automatic) {
        await api.createAgentRequest({ target_id: created.id, instruction: idea.trim() });
      } else {
        const view = await api.influencerProfile(created.id);
        const o = view.options;
        await api.saveInfluencerProfile(created.id, {
          expected_revision: view.current?.revision ?? 0,
          fields: { ...fields, catchphrases: fields.catchphrases.filter((p) => p.trim()) },
          look: { variant_id: null, master_reference_id: null, views: [] },
          sources_read: [{ kind: "identidade", ref_id: created.id, revision: o.entity_revision, state: o.entity_state || null, decision_id: o.entity_decision_id }],
          note: "Preenchida à mão no criador de influencer (passo 1).",
        });
      }
      onCreated(where, created.id);
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }

  return (
    <form className="guided-step" onSubmit={(e) => void submit(e)} aria-label={STEPS[0]} data-testid="step-concept">
      <h2 className="guided-step__title">1. {STEPS[0]}</h2>
      <p className="guided-step__lead">Diga o nome; o agente propõe a ficha e você confere e aprova. Nada é gerado aqui.</p>
      <div className="inf-fields">
        {entity ? (
          <p className="ws-meta-note">Personagem da Biblioteca: <strong>{entity.name}</strong></p>
        ) : (
          <Text label="Nome" value={name} onChange={setName} testId="field-name" />
        )}
        <Text label="Ideia em uma linha (opcional)" value={idea} onChange={setIdea} testId="field-idea" />
      </div>
      <details>
        <summary>Preencher à mão (opcional)</summary>
        <ConceptFields fields={fields} set={(patch) => setFields({ ...fields, ...patch })} />
        <Button disabled={busy || missing.length > 0} onClick={(e) => void submit(e, false)}>Gravar e continuar à mão</Button>
      </details>
      <div className="button-row">
        <Button type="submit" variant="primary" disabled={busy || missing.length > 0} data-testid="concept-save">
          {busy ? "Pedindo…" : "Preencher automaticamente"}
        </Button>
        {missing.length > 0 && <Why>Falta: {missing.join(", ")}.</Why>}
      </div>
      {error && <Callout tone="error" role="alert"><p>{error}</p></Callout>}
    </form>
  );
} // prettier-ignore

export function CreateInfluencer({ projectId, entityId }: { projectId?: string; entityId?: string }) {
  const { navigate } = useNavigation();
  const notify = useToast();
  const key = `${projectId ?? ""}:${entityId ?? ""}`;
  const ready = Boolean(projectId && entityId);
  const library = useResource(() => (ready ? api.getLibrary(projectId!) : Promise.resolve(null)), `${key}:lib`);
  const profile = useResource(() => (ready ? api.influencerProfile(entityId!) : Promise.resolve(null)), `${key}:profile`);
  const exports = useResource(() => (ready ? api.listAssetExports(projectId!) : Promise.resolve([] as AssetExportView[])), `${key}:exports`);
  const results = useResource(() => (ready ? api.listAssetResults(projectId!) : Promise.resolve([] as ImageResult[])), `${key}:results`);
  const [back, setBack] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<InfluencerFields | null>(null);
  const [checks, setChecks] = useState({ face: false, gender: false, trait: false });
  const [requested, setRequested] = useState(false);
  const [requestRefresh, setRequestRefresh] = useState(0);

  async function reloadAll() {
    await Promise.all([library.reload(), profile.reload(), exports.reload(), results.reload()]);
  }
  async function act(work: () => Promise<unknown>, done?: string) {
    setBusy(true);
    setError(null);
    try {
      await work();
      await reloadAll();
      if (done) notify(done, "success");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const crumbs = (
    <nav className="crumbs" aria-label="Caminho">
      <NavLink to={paths.influencers}>Influencers</NavLink> › <span aria-current="page">Criar influencer</span>
    </nav>
  );
  const onCreated = (p: string, e: string) => void navigate(paths.createInfluencer({ projectId: p, entityId: e }));

  if (!ready) {
    return (
      <div className="page inf-page">
        {crumbs}
        <header className="page-header"><div><h1>Criar influencer</h1></div></header>
        <Stepper steps={STEPS} current={0} />
        <ConceptStep entity={null} projectId={projectId} onCreated={onCreated} />
      </div>
    );
  } // prettier-ignore

  const loadError = library.error ?? profile.error ?? exports.error ?? results.error;
  if (!library.data || !profile.data || !exports.data || !results.data) {
    return (
      <div className="page" role="status">
        {loadError ? <Callout tone="error" title="Não foi possível abrir o criador." role="alert"><p>{errorMessage(loadError)}</p></Callout> : <p className="page-loading">Carregando…</p>}
      </div>
    );
  } // prettier-ignore
  const entity = library.data.entities.find((e) => e.id === entityId);
  if (!entity) {
    return (
      <div className="page">
        <Callout tone="error" title="Personagem não encontrado neste projeto." role="alert">
          <p><NavLink to={paths.influencers}>Voltar aos Influencers</NavLink></p>
        </Callout>
      </div>
    );
  } // prettier-ignore
  const view: InfluencerProfileView = profile.data;
  const isSheet = (x: AssetExportView) => x.items.some((i) => i.preset === SHEET && i.entity_id === entity.id);
  const isMain = (x: AssetExportView) => x.items.some((i) => !i.preset && i.entity_id === entity.id && !i.variant_id);
  const sheetExports = new Set(exports.data.filter(isSheet).map((x) => x.id));
  const sheetRefs = new Set(results.data.filter((r) => sheetExports.has(r.export_id)).map((r) => r.reference_id));
  const withResult = new Set(results.data.map((r) => r.export_id));
  const mainRefs = newest(entity.references.filter((r) => !sheetRefs.has(r.id) && !r.variant_id));
  const chosen = view.current?.look.master_reference_id;
  const master = mainRefs.find((r) => r.id === chosen && approved(r)) ?? mainRefs.find(approved) ?? null;
  const sheets = newest(entity.references.filter((r) => sheetRefs.has(r.id)));
  const sheet = sheets.find((r) => r.review.state !== "rejected") ?? null;
  const referenceImages = entity.references.filter(r => !r.variant_id && r.asset.availability === "available").map(r => ({ src: urls.asset(r.asset.id), alt: `Imagem de ${entity.name}: ${r.caption || "referência"}`, caption: `${entity.name} · ${r.caption || "referência"} · Biblioteca` }));
  const open = (pick: (x: AssetExportView) => boolean) =>
    exports.data!.find((x) => pick(x) && !x.superseded_by && !withResult.has(x.id) && x.items.every((i) => !i.stale_reason)) ?? null;
  const mainPack = open(isMain);
  const sheetPack = open((x) => isSheet(x) && x.items[0]?.support[0]?.reference_id === master?.id);
  const done = view.shown?.status === "approved" && !view.shown_needs_review;
  const auto = !view.current && !requested ? 0 : !master ? 1 : !sheet ? 2 : 3;
  const step = back ?? auto;
  const fields = draft ?? { ...EMPTY, ...(view.current?.fields ?? {}) };
  const setFields = (patch: Partial<InfluencerFields>) => setDraft({ ...fields, ...patch });
  const missing = fieldsMissing(fields);
  const unchecked = [!checks.face && "rosto", !checks.gender && "gênero", !checks.trait && "traço-marca"].filter(Boolean) as string[];
  const importTo = (pack: AssetExportView, what: string) => (file: File) =>
    void act(() => api.importAssetResult(projectId!, file, undefined, { package: pack.code, item: pack.items[0]!.code }), `${what} importada: confira e aprove.`);
  const decide = (subject: "library_reference" | "library_entity", id: string, revision: number, decision: "approved" | "rejected", note: string) =>
    api.decide({ subject_type: subject, subject_id: id, subject_revision: revision, decision, note });

  async function approveAll() {
    if (!master || !sheet) return;
    if (!approved(entity!)) await decide("library_entity", entity!.id, entity!.revision, "approved", "Conferido no criador de influencer.");
    if (!approved(sheet)) await decide("library_reference", sheet.id, sheet.revision, "approved", "Ficha de 3 painéis conferida: rosto, gênero e traço-marca.");
    const fresh = await api.influencerProfile(entity!.id);
    const o = fresh.options;
    const read = (id: string) => o.references.find((r) => r.id === id)!;
    const saved = await api.saveInfluencerProfile(entity!.id, {
      expected_revision: fresh.current?.revision ?? 0,
      fields: { ...fields, catchphrases: fields.catchphrases.filter((p) => p.trim()) },
      look: { variant_id: null, master_reference_id: master.id, views: [{ reference_id: sheet.id, view: "corpo_inteiro" }] },
      sources_read: [
        { kind: "identidade", ref_id: entity!.id, revision: o.entity_revision, state: o.entity_state || null, decision_id: o.entity_decision_id },
        ...[master.id, sheet.id].map((id) => ({ kind: "imagem" as const, ref_id: id, revision: read(id).revision, state: read(id).state || null, decision_id: read(id).decision_id })),
      ],
      note: "Conferida no criador de influencer (passo 4).",
    });
    await api.decideInfluencerProfile(entity!.id, { expected_revision: saved.current!.revision, decision: "approved", note: "Conferido: rosto, gênero e traço-marca." });
    setDraft(null);
    setBack(null);
  } // prettier-ignore

  return (
    <div className="page inf-page">
      {crumbs}
      <header className="page-header">
        <div>
          <h1>{done ? entity.name : `Criar influencer · ${entity.name}`}</h1>
          <p className="page-header__lead">O personagem e as imagens ficam na Biblioteca do projeto; a ficha é a mesma da aba Influencer. Nada é aprovado sem você.</p>
        </div>
      </header>
      <Stepper steps={STEPS} current={done ? STEPS.length : step} />
      {error && <Callout tone="error" title="Não deu certo" role="alert"><p>{error}</p></Callout>}
      <AgentProfileRequest entityId={entity.id} showButton={false} refreshKey={requestRefresh}
        onProposed={() => void profile.reload()}
        onRequests={(requests) => setRequested(requests.some((r) => r.type === "influencer_profile"))} />

      {done && back === null ? (
        <section className="guided-step" data-testid="step-done">
          <h2 className="guided-step__title"><Check aria-hidden="true" size={18} /> {entity.name} está pronto para vídeos</h2>
          <div className="inf-compare">
            {master && <RefCard reference={master} label={`Imagem de ${entity.name}`} images={referenceImages} />}
            {sheet && <RefCard reference={sheet} label={`Ficha de 3 painéis de ${entity.name}`} images={referenceImages} />}
          </div>
          <div className="button-row">
            <NavLink to={paths.influencerVideo({ projectId, entityId: entity.id })} className="btn btn--primary" data-testid="done-new-video">
              <Sparkles aria-hidden="true" size={16} /> Novo vídeo com {entity.name}
            </NavLink>
            <NavLink to={paths.influencers} className="btn btn--ghost">Voltar aos Influencers</NavLink>
          </div>
        </section>
      ) : step === 0 ? (
        <ConceptStep entity={entity} projectId={projectId} onCreated={() => { setRequested(true); setRequestRefresh((n) => n + 1); void reloadAll(); }} />
      ) : step === 1 ? (
        <section className="guided-step" aria-label={STEPS[1]} data-testid="step-image">
          <h2 className="guided-step__title">2. {STEPS[1]}</h2>
          <p className="guided-step__lead">Uma imagem de corpo inteiro, de frente, que você aprova. Ela vai anexada na ficha de 3 painéis.</p>
          {mainRefs.length > 0 && (
            <div className="inf-refs">
              {mainRefs.map((r) => (
                <RefCard key={r.id} reference={r} label={`Imagem de ${entity.name}`} images={referenceImages}>
                  {!approved(r) && r.review.state !== "rejected" && (
                    <span className="button-row">
                      <Button size="sm" variant="primary" icon={Check} disabled={busy} data-testid="image-approve"
                        onClick={() => void act(async () => {
                          await decide("library_reference", r.id, r.revision, "approved", "Imagem do personagem conferida no criador de influencer.");
                          await api.createAgentRequest({ target_id: entity.id, type: "influencer_appearance", reference_id: r.id });
                          setRequestRefresh((n) => n + 1);
                        }, "Imagem aprovada. Aparência pedida ao agente.")}>Aprovar esta imagem</Button>
                      <Button size="sm" icon={X} disabled={busy} onClick={() => void act(() => decide("library_reference", r.id, r.revision, "rejected", "Recusada no criador de influencer."))}>Recusar</Button>
                    </span>
                  )}
                </RefCard>
              ))}
            </div>
          )}
          <div className="inf-options">
            <div className="inf-option">
              <h3>Subir uma imagem</h3>
              <label className={cx("btn", "btn--secondary", busy && "is-disabled")}>
                <Upload aria-hidden="true" size={16} /> Escolher a imagem…
                <input type="file" accept="image/png,image/jpeg,image/webp" hidden disabled={busy} data-testid="image-upload"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    e.target.value = "";
                    if (file) void act(async () => {
                      const up = await api.uploadImage(projectId!, file, file.name);
                      await api.attachReference(entity.id, { asset_id: up.asset.id, caption: `Imagem de ${entity.name} (enviada)` });
                    }, "Imagem recebida: confira e aprove.");
                  }} />
              </label>
              <p className="ws-meta-note">PNG, JPEG ou WebP. Entra na Biblioteca em rascunho.</p>
            </div>
            <div className="inf-option">
              <h3>Gerar no Flow (1 imagem)</h3>
              {mainPack ? (
                <FlowPack projectId={projectId!} pack={mainPack} busy={busy} onImport={importTo(mainPack, "Imagem")} />
              ) : !approved(entity) ? (
                <>
                  <p className="ws-meta-note">O Flow gera a partir da descrição do personagem: “{entity.identity_spec || "sem descrição"}”{entity.style_spec ? ` ${entity.style_spec}` : ""}</p>
                  <span className="inf-disabled">
                    <Button disabled icon={Send}>Preparar no Flow</Button>
                    <Why>Falta: aprovar a descrição do personagem.</Why>
                  </span>
                  <Button size="sm" variant="primary" icon={Check} disabled={busy || !entity.identity_spec} data-testid="entity-approve"
                    onClick={() => void act(() => decide("library_entity", entity.id, entity.revision, "approved", "Descrição aprovada no criador de influencer."), "Descrição aprovada.")}>Aprovar a descrição</Button>
                </>
              ) : (
                <Button variant="primary" icon={Send} disabled={busy} data-testid="image-flow"
                  onClick={() => void act(() => api.createAssetExport(projectId!, { art_direction: INFLUENCER_ART, items: [{ entity_id: entity.id }] }), "Pacote de 1 imagem pronto. Nada foi enviado.")}>Preparar no Flow (1 imagem)</Button>
              )}
            </div>
          </div>
          <div className="button-row">
            {back !== null && <Button icon={ArrowLeft} onClick={() => setBack(null)}>Voltar ao passo atual</Button>}
            <Button icon={RefreshCw} disabled={busy} onClick={() => void act(async () => undefined)}>Procurar imagem nova</Button>
            {!master && <Why>Para continuar: uma imagem aprovada do personagem.</Why>}
          </div>
        </section>
      ) : step === 2 ? (
        <section className="guided-step" aria-label={STEPS[2]} data-testid="step-sheet">
          <h2 className="guided-step__title">3. {STEPS[2]}</h2>
          <p className="guided-step__lead">
            Frente sem cabeça, costas com cabeça e o rosto de perto, num fundo de estúdio: as costas e o corpo ajudam o motor a acertar roupa e silhueta.
            O texto do pedido é fixo; a imagem aprovada vai anexada.
          </p>
          <div className="inf-refs">
            {master && <RefCard reference={master} label={`Imagem aprovada de ${entity.name}`} images={referenceImages} />}
            {sheets.map((r) => <RefCard key={r.id} reference={r} label={`Ficha de 3 painéis de ${entity.name}`} images={referenceImages} />)}
          </div>
          {sheetPack ? (
            <FlowPack projectId={projectId!} pack={sheetPack} busy={busy} onImport={importTo(sheetPack, "Ficha")} />
          ) : (
            <div className="button-row">
              <Button variant="primary" icon={Send} disabled={busy || !master} data-testid="sheet-flow"
                onClick={() => void act(() => api.createAssetExport(projectId!, {
                  art_direction: INFLUENCER_ART, items: [{ entity_id: entity.id, support_reference_ids: [master!.id], preset: SHEET }],
                }), "Pacote da ficha pronto (1 imagem). Nada foi enviado.")}>Preparar a ficha no Flow (1 imagem)</Button>
              {!master && <Why>Falta: aprovar a imagem do personagem (passo 2).</Why>}
            </div>
          )}
          <div className="button-row">
            <Button icon={ArrowLeft} onClick={() => setBack(1)}>Trocar a imagem do personagem</Button>
            {back !== null && <Button onClick={() => setBack(null)}>Voltar ao passo atual</Button>}
            <Button icon={RefreshCw} disabled={busy} onClick={() => void act(async () => undefined)}>Procurar a ficha gerada</Button>
          </div>
        </section>
      ) : (
        <section className="guided-step" aria-label={STEPS[3]} data-testid="step-review">
          <h2 className="guided-step__title">4. {STEPS[3]}</h2>
          <p className="guided-step__lead">Confira lado a lado. Descreva a pessoa como ela é na ficha: é o que se confere em cada vídeo depois.</p>
          <div className="inf-compare">
            {master && <RefCard reference={master} label={`Imagem aprovada de ${entity.name}`} images={referenceImages} />}
            {sheet && <RefCard reference={sheet} label={`Ficha de 3 painéis de ${entity.name}`} images={referenceImages} />}
          </div>
          <fieldset className="influencer-checks" data-testid="review-checks">
            <legend className="field__label">Conferência humana</legend>
            {([["face", "O rosto é o mesmo nas imagens"], ["gender", "O gênero confere"], ["trait", "O traço-marca aparece"]] as const).map(([k, label]) => (
              <label key={k} className="influencer-check">
                <input type="checkbox" checked={checks[k]} onChange={(e) => setChecks({ ...checks, [k]: e.target.checked })} data-testid={`check-${k}`} /> {label}
              </label>
            ))}
          </fieldset>
          <div className="inf-fields">
            <Text label="Rosto" value={fields.face} onChange={(v) => setFields({ face: v })} testId="field-face" />
            <Text label="Cabelo" value={fields.hair} onChange={(v) => setFields({ hair: v })} testId="field-hair" />
            <Text label="Barba ou bigode (ou “sem”)" value={fields.beard} onChange={(v) => setFields({ beard: v })} testId="field-beard" />
            <Text label="Pele" value={fields.skin} onChange={(v) => setFields({ skin: v })} testId="field-skin" />
            <Text label="Corpo e roupa" area value={fields.body} onChange={(v) => setFields({ body: v })} testId="field-body" />
          </div>
          <details>
            <summary>Conceito (nome, nicho, persona, traço, bordões)</summary>
            <ConceptFields fields={fields} set={setFields} />
          </details>
          <div className="button-row">
            <Button variant="primary" icon={Check} disabled={busy || missing.length > 0 || unchecked.length > 0} data-testid="review-approve"
              onClick={() => void act(approveAll, `${entity.name} aprovado: pronto para vídeos.`)}>Aprovar influencer</Button>
            {(missing.length > 0 || unchecked.length > 0) && (
              <Why>Falta: {[...unchecked.map((c) => `conferir ${c}`), ...missing].join(", ")}.</Why>
            )}
          </div>
          <div className="button-row">
            {sheet && !approved(sheet) && (
              <Button icon={X} disabled={busy} onClick={() => void act(() => decide("library_reference", sheet.id, sheet.revision, "rejected", "Ficha recusada no criador: refazer."))}>Recusar a ficha e refazer</Button>
            )}
            <Button icon={ArrowLeft} onClick={() => setBack(1)}>Trocar a imagem do personagem</Button>
          </div>
        </section>
      )}
    </div>
  );
} // prettier-ignore
