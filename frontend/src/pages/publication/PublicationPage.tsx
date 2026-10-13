import { CalendarDays, Copy, FolderOpen, Megaphone } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, errorMessage } from "../../api/client";
import type { PublicationAgenda, PublicationDraft, PublicationReadingBody, PublicationSuggestion, PublicationView } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { ArchiveButton } from "../../components/ArchiveButton";
import { ProjectNav } from "../../components/ProjectNav";
import { Button, Callout, EmptyState, Section, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { NavLink, paths, useLeaveGuard, useNavigation } from "../../navigation";
import { formatObservedHours as hours } from "../../lib/time";

const STATUS = { rascunho: "Rascunho", pronto_para_postar: "Pronto para postar", postado: "Postado" };
const number = (value: number | null | undefined) => value == null ? "não informado" : value.toLocaleString("pt-BR");
const postTime = (value: string) => new Date(value).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" });
const dateToday = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" });
const inputPostTime = (value: string | null) => value ? new Date(new Date(value).getTime() - 3 * 3600000).toISOString().slice(0, 16) : "";
const SLOT_STATE = { planejado: "Planejado", agendado: "Agendado no TikTok Studio", cancelado: "Cancelado" } as const;
const dayMonth = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;

export function PublicationPage({ projectId }: { projectId?: string }) {
  const queue = useResource(api.publicationQueue, "publication-queue");
  const agenda = useResource(api.publicationAgenda, "publication-agenda");
  const timing = useResource(api.episodeTimingAverage, "publication-timing-average");
  const reloadAll = async () => { await Promise.all([queue.reload(), agenda.reload(), timing.reload()]); };
  const reviewer = useResource(api.reviewer, "publication-reviewer");
  const projects = useResource(api.listProjects, "publication-projects");
  const { navigate } = useNavigation();
  const post = queue.data?.series.flatMap((s) => s.episodes).find((p) => p.project_id === projectId) ?? null;
  const project = projects.data?.find((item) => item.id === projectId);
  const [candidate, setCandidate] = useState("");
  const existing = new Set(queue.data?.series.flatMap((s) => s.episodes.map((p) => p.project_id)) ?? []);
  const available = projects.data?.filter((p) => !existing.has(p.id)) ?? [];
  const firstSeries = queue.data?.series.find(series => series.episodes.length > 0);
  const nextProjectId = firstSeries?.next_project_id ?? firstSeries?.episodes[0]?.project_id;

  return <div className="page publication-page">
    <header className="page-header"><div><h1>Publicação</h1><p className="page-header__lead">Um episódio por dia, na ordem da série. Prepare a ficha, agende no TikTok Studio e registre os números. Nada é enviado pelo Estúdio.</p></div><Button disabled={queue.loading || agenda.loading} onClick={() => void reloadAll()}>Atualizar fila</Button></header>
    {project && <ProjectNav projectId={project.id} area="publicacao" authored={isAuthoredProject(project)} />}
    {timing.data?.mean_elapsed_seconds != null && <p data-testid="publication-timing-average">média dos últimos 5 episódios: {hours(timing.data.mean_elapsed_seconds)} <span className="small muted">· {timing.data.count} com dados · tempo decorrido observado até publicação, não esforço ativo{timing.data.missing_episode_ids.length > 0 ? ` · ${timing.data.missing_episode_ids.length} não medido(s)` : ""}</span></p>}
    {!!timing.error && <Callout tone="error" role="alert">Tempo por etapa: {errorMessage(timing.error)}</Callout>}
    {queue.error ? <Callout tone="error" role="alert">{errorMessage(queue.error)}</Callout> : !queue.data ? <p role="status">Carregando publicação…</p> : <>
      <WeekAgenda agenda={agenda.data} error={agenda.error} projectId={projectId} onChanged={reloadAll} />
      <Section title="Meta da conta" hint="Leituras manuais; vídeos com mais de 1 minuto. Não é confirmação de elegibilidade.">
        <div className="publication-goals">
          <div><strong>{number(queue.data.goal.followers)} / 10.000</strong><p>Seguidores{queue.data.goal.followers_date ? ` · leitura de ${queue.data.goal.followers_date}` : " · falta leitura"}</p></div>
          <div><strong>{number(queue.data.goal.views_30_days)} / 100.000</strong><p>Views nos últimos 30 dias · {queue.data.goal.start_date} a {queue.data.goal.end_date}{queue.data.goal.incomplete ? " · parcial/aproximado" : ""}</p></div>
        </div>
        <details><summary>Como a janela de views é calculada</summary>{queue.data.goal.notes.map((note, i) => <p key={i}>{note}</p>)}</details>
      </Section>
      <div className="publication-layout">
        <aside aria-label="Fila por série">
          {queue.data.series.length === 0 && <EmptyState icon={Megaphone} title="Nenhum post preparado ainda"
            actions={available.length > 0
              ? <Button variant="primary" size="sm" onClick={() => document.getElementById("publication-project")?.focus()}>Escolher um projeto</Button>
              : <NavLink to={paths.newProject()} className="btn btn--primary btn--sm">Criar um projeto</NavLink>}>
            <p>Prepare o primeiro post a partir de um projeto. O Estúdio não publica sozinho.</p>
          </EmptyState>}
          {queue.data.series.map((series) => <Section key={series.series} title={series.series} icon={Megaphone}>
            <ol className="publication-queue">{series.episodes.map((episode) => <li key={episode.project_id} className={cx(series.next_project_id === episode.project_id && "publication-next")}>
              {series.next_project_id === episode.project_id && <strong>Próximo a postar · </strong>}
              <NavLink to={paths.publication(episode.project_id)} current={projectId === episode.project_id}>Ep. {episode.draft.episode} · {episode.project_name}</NavLink>
              <p>{STATUS[episode.status]}{episode.status === "postado" ? ` · ${episode.readings[0] ? number(episode.readings[0].views) + " views · " + episode.readings[0].reading_date : "sem leitura"}` : ""}</p>
            </li>)}</ol>
          </Section>)}
          <Section title="Ficha para outro projeto">
            <label className="field"><span className="field__label">Projeto sem ficha</span><select id="publication-project" value={candidate} onChange={(e) => setCandidate(e.target.value)}><option value="">Escolha…</option>{available.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            {!!projects.error && <p role="alert">{errorMessage(projects.error)}</p>}
            <Button disabled={!candidate} onClick={() => void navigate(paths.publication(candidate))}>Preparar rascunho</Button>
          </Section>
        </aside>
        <main aria-label="Ficha de publicação">
          {!projectId ? nextProjectId && <EmptyState icon={Megaphone} title="Escolha um episódio"
            actions={<NavLink to={paths.publication(nextProjectId)} className="btn btn--primary btn--sm">Abrir o próximo post</NavLink>}>
            <p>Confira o arquivo, a legenda e o histórico antes de postar.</p>
          </EmptyState> : post ?
            <PublicationEditor key={`${post.project_id}:${post.revision}`} projectId={projectId} post={post} human={reviewer.data?.kind === "human" && reviewer.confirmed} onSaved={reloadAll} /> :
            <NewPublication key={projectId} projectId={projectId} human={reviewer.data?.kind === "human" && reviewer.confirmed} onSaved={reloadAll} />}
        </main>
      </div>
    </>}
  </div>;
}

function WeekAgenda({ agenda, error, projectId, onChanged }: { agenda: PublicationAgenda | null; error: unknown; projectId?: string; onChanged: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const toast = useToast();
  async function fill() {
    setBusy(true); setFailure(null);
    try { await api.fillPublicationAgenda(); toast("Vagas planejadas. Agende no TikTok Studio e confirme na ficha.", "success"); await onChanged(); }
    catch (problem) { setFailure(errorMessage(problem)); }
    finally { setBusy(false); }
  }
  const covered = agenda ? agenda.days.filter((day) => day.covered).length : 0;
  return <Section title="Próximos 7 dias" icon={CalendarDays} hint="Uma vaga por dia, em horário de Brasília. Planejado é proposta; agendado é você confirmando que agendou no TikTok Studio. Nada é enviado pelo Estúdio."
    actions={<Button disabled={busy || !agenda} onClick={() => void fill()}>Preencher a semana</Button>}>
    {error ? <Callout tone="error" role="alert">{errorMessage(error)}</Callout> : !agenda ? <p role="status">Carregando agenda…</p> : <>
      <div className="publication-goals">
        <div><strong>{agenda.streak_days} {agenda.streak_days === 1 ? "dia seguido" : "dias seguidos"}</strong><p>com post{agenda.streak_last_day ? ` · até ${dayMonth(agenda.streak_last_day)}` : ""}</p></div>
        <div><strong>{covered} de 7 dias cobertos</strong><p>{agenda.covered_until ? `Sem buraco até ${dayMonth(agenda.covered_until)}` : "Hoje ainda sem post nem vaga pronta"}</p></div>
      </div>
      {failure && <Callout tone="error" role="alert">{failure}</Callout>}
      {agenda.warnings.map((warning, i) => <Callout key={i} tone="warning">{warning}</Callout>)}
      <ol className="publication-week" aria-label="Agenda dos próximos 7 dias">{agenda.days.map((day) =>
        <li key={day.day} className={cx("publication-day", !day.covered && "publication-day--open", day.day === agenda.today && "publication-day--today")}>
          <h3>{day.day === agenda.today ? "Hoje" : new Date(`${day.day}T12:00:00-03:00`).toLocaleDateString("pt-BR", { weekday: "short", timeZone: "America/Sao_Paulo" }).replace(".", "")} · {dayMonth(day.day)}</h3>
          {day.posts.map((p) => <p key={p.project_id} className="publication-day__posted">Postado · Ep. {p.episode}<small>{p.series}</small></p>)}
          {day.slots.filter((slot) => !day.posts.some((p) => p.project_id === slot.project_id)).map((slot) => <p key={slot.project_id}>
            <NavLink to={paths.publication(slot.project_id)} current={projectId === slot.project_id}>Ep. {slot.episode} · {slot.planned_time}</NavLink>
            <small>{slot.series}</small>
            <span className={cx("publication-slot-state", `publication-slot-state--${slot.state}`)}>{slot.publication_status === "postado" ? "Postado" : SLOT_STATE[slot.state]}</span>
            {slot.publication_status === "rascunho" && <small>ficha em rascunho</small>}
          </p>)}
          {!day.posts.length && !day.slots.length && <p className="publication-day__free">Livre</p>}
        </li>)}</ol>
    </>}
  </Section>;
}

function SlotPanel({ post, human, onSaved }: { post: PublicationView; human: boolean; onSaved: () => Promise<void> }) {
  const slot = post.slot && post.slot.state !== "cancelado" ? post.slot : null;
  const [day, setDay] = useState(slot?.planned_date ?? "");
  const [time, setTime] = useState(slot?.planned_time ?? post.draft.suggested_time);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const confirm = useConfirm();
  const toast = useToast();
  const revision = post.slot?.revision ?? 0;
  const scheduled = slot?.state === "agendado";
  const editable = post.status !== "postado" && (human || !scheduled);
  const unchanged = !!slot && day === slot.planned_date && time === slot.planned_time;
  async function run(action: () => Promise<unknown>, message: string) {
    setBusy(true); setError(null);
    try { await action(); toast(message, "success"); await onSaved(); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  async function plan(event: FormEvent) {
    event.preventDefault();
    if (scheduled && !(await confirm({ title: "Replanejar a vaga agendada?", body: "A vaga volta para planejada. Mude também o agendamento no TikTok Studio e confirme de novo aqui.", confirmLabel: "Replanejar", tone: "danger" }))) return;
    await run(() => api.planPublicationSlot(post.project_id, revision, day, time), scheduled ? "Vaga replanejada. Ajuste o TikTok Studio e confirme de novo." : "Vaga planejada.");
  }
  async function schedule() {
    if (!slot) return;
    if (await confirm({ title: "Agendou no TikTok Studio?", body: `Confirme que o Ep. ${post.draft.episode} está agendado no TikTok Studio para ${dayMonth(slot.planned_date)} às ${slot.planned_time}, com o arquivo e a legenda desta ficha. O Estúdio não envia nada.`, confirmLabel: "Agendei no TikTok Studio", tone: "approve" }))
      await run(() => api.schedulePublicationSlot(post.project_id, revision), "Agendamento registrado. Depois do post, cole a URL aqui.");
  }
  async function cancel() {
    if (scheduled && !(await confirm({ title: "Cancelar a vaga agendada?", body: "Cancele também o agendamento no TikTok Studio, senão o post sai mesmo assim.", confirmLabel: "Cancelar a vaga", tone: "danger" }))) return;
    await run(() => api.cancelPublicationSlot(post.project_id, revision), "Vaga cancelada.");
  }
  return <form onSubmit={(event) => void plan(event)} className="publication-post" aria-label="Vaga na agenda">
    <h3>Vaga na agenda</h3>
    {error && <Callout tone="error" role="alert">{error}</Callout>}
    <p>{slot ? `${SLOT_STATE[slot.state]} · ${dayMonth(slot.planned_date)} às ${slot.planned_time} · planejado por ${slot.planned_by}${slot.planned_kind === "agent" ? " (agente)" : ""}${slot.scheduled_by ? ` · agendado por ${slot.scheduled_by}` : ""}` : "Sem vaga na agenda."}</p>
    {scheduled && post.status !== "postado" && <p className="field__hint">{human ? "Para editar a ficha, cancele a vaga e o agendamento no TikTok Studio." : "Vaga agendada pela pessoa: só ela replaneja ou cancela."}</p>}
    {post.status !== "postado" && <fieldset disabled={busy || !editable} className="publication-fields">
      <div className="field-row"><label className="field"><span className="field__label">Data da vaga (Brasília)</span><input required type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>
        <label className="field"><span className="field__label">Hora da vaga (Brasília)</span><input required type="time" value={time} onChange={(e) => setTime(e.target.value)} /></label></div>
      <div className="publication-actions">
        <Button type="submit" disabled={!day || !time || unchanged}>{slot ? "Replanejar a vaga" : "Planejar a vaga"}</Button>
        {human && slot?.state === "planejado" && <Button variant="approve" disabled={post.status !== "pronto_para_postar"} onClick={() => void schedule()}>Agendei no TikTok Studio</Button>}
        {slot && <Button variant="ghost" onClick={() => void cancel()}>Cancelar a vaga</Button>}
      </div>
      {human && slot?.state === "planejado" && post.status !== "pronto_para_postar" && <p className="field__hint">Marque a ficha como pronta para postar antes de agendar.</p>}
    </fieldset>}
  </form>;
}

function NewPublication({ projectId, human, onSaved }: { projectId: string; human: boolean; onSaved: () => Promise<void> }) {
  const draft = useResource(() => api.publicationDraft(projectId), `${projectId}:publication-draft`);
  if (draft.error) return <Callout tone="error" role="alert">{errorMessage(draft.error)}</Callout>;
  if (!draft.data) return <p role="status">Preparando sugestão local…</p>;
  return <PublicationEditor projectId={projectId} post={null} suggestion={draft.data} human={human} onSaved={onSaved} />;
}

function PublicationEditor({ projectId, post, suggestion, human, onSaved }: { projectId: string; post: PublicationView | null; suggestion?: PublicationSuggestion; human: boolean; onSaved: () => Promise<void> }) {
  const initial = post?.draft ?? suggestion!.draft;
  const [draft, setDraft] = useState<PublicationDraft>(initial);
  const [tags, setTags] = useState(initial.tags.join(" "));
  const [url, setUrl] = useState(post?.posted_url ?? "");
  const [postedAt, setPostedAt] = useState(inputPostTime(post?.posted_at ?? null));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dirty = JSON.stringify(draft) !== JSON.stringify(initial) || tags !== initial.tags.join(" ");
  const metadataDirty = url !== (post?.posted_url ?? "") || postedAt !== inputPostTime(post?.posted_at ?? null);
  const [readingDirty, setReadingDirty] = useState(false);
  useLeaveGuard(dirty || metadataDirty || readingDirty);
  const confirm = useConfirm();
  const toast = useToast();
  const { navigate } = useNavigation();
  const locked = post?.status === "postado" || (post?.status === "pronto_para_postar" && !human) || post?.slot?.state === "agendado";
  const file = post?.file ?? suggestion?.file;
  const revision = post?.revision ?? 0;

  async function run(action: () => Promise<unknown>, message: string) {
    setBusy(true); setError(null);
    try { await action(); toast(message, "success"); await onSaved(); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  async function copy(text: string) {
    try { await navigator.clipboard.writeText(text); toast("Copiado.", "success"); }
    catch { setError("Não foi possível copiar. Selecione o texto da ficha e copie manualmente."); }
  }
  function save(event: FormEvent) {
    event.preventDefault();
    const next = tags.trim().split(/\s+/).filter(Boolean);
    if (next.length !== 5 || new Set(next.map((t) => t.toLowerCase())).size !== 5) { setError("Use exatamente 5 tags distintas."); return; }
    void run(() => api.savePublication(projectId, revision, { ...draft, tags: next }), "Rascunho salvo. Editar uma ficha pronta retira a aprovação.");
  }
  async function ready() {
    if (await confirm({ title: "Marcar pronto para postar?", body: "Confirme que ouviu e revisou o MP4, o gancho, a legenda, as 5 tags e a capa. Esta decisão é sua e não publica nada.", confirmLabel: "Conferido por mim", tone: "approve" }))
      await run(() => api.readyPublication(projectId, revision), "Pronto para postar. Nenhum envio foi feito.");
  }
  function posted(event: FormEvent) {
    event.preventDefault();
    void run(() => api.postedPublication(projectId, revision, url, `${postedAt}:00-03:00`, post?.status === "postado"), "Registro de postagem salvo.");
  }
  const field = <K extends keyof PublicationDraft>(key: K, value: PublicationDraft[K]) => setDraft({ ...draft, [key]: value });
  return <>
    <Section title={post ? `Ep. ${post.draft.episode} · ${post.project_name}` : "Novo rascunho automático"}
      // T67: rascunho que não vai ao ar sai da fila; postado ou agendado no TikTok Studio fica (o servidor também recusa postado).
      actions={post && human && post.status !== "postado" && post.slot?.state !== "agendado"
        ? <ArchiveButton kind="publicacao" itemId={post.project_id} name={`Ep. ${post.draft.episode} · ${post.project_name}`}
            onArchived={() => void navigate(paths.publication()).then(() => onSaved())} />
        : undefined}
      hint={post ? `${STATUS[post.status]} · revisão ${revision} · ${post.actor}${post.actor_kind === "agent" ? " (agente)" : ""}` : "Sugestão local; nenhum uso de IA paga."}>
      {error && <Callout tone="error" role="alert">{error}</Callout>}
      {!human && <Callout>Modo agente/leitura: apenas rascunhos editáveis. Só o revisor registra aprovações, postagem e números.</Callout>}
      {suggestion?.notes.map((note, i) => <p key={i} className="field__hint">{note}</p>)}
      {post?.warnings.map((warning, i) => <Callout key={i} tone="warning">{warning}</Callout>)}
      <div className="publication-file"><strong>Arquivo para postar · {file?.kind === "edicao_pro" ? "Edição pro" : "MP4 final"}</strong><p className="mono">{file?.path ?? "MP4 ainda não disponível"}</p>
        {file?.duration_seconds != null && <p>{number(file.duration_seconds)} s{file.duration_seconds <= 60 ? " · não tem mais de 1 minuto" : ""}</p>}
        <Button icon={FolderOpen} disabled={!post || !file?.available || !human || busy} onClick={() => void run(() => api.openPublicationFolder(projectId), "Pasta aberta no computador do Estúdio.")}>Abrir a pasta do arquivo</Button>
      </div>
      <form onSubmit={save}>
        <fieldset disabled={locked || busy} className="publication-fields">
          <div className="field-row"><label className="field"><span className="field__label">Série</span><input required maxLength={200} value={draft.series} onChange={(e) => field("series", e.target.value)} /></label><label className="field"><span className="field__label">Episódio (ordem)</span><input required type="number" min={1} max={9999} value={draft.episode} onChange={(e) => field("episode", Number(e.target.value))} /></label></div>
          <label className="field"><span className="field__label">Texto na tela (gancho)</span><textarea rows={2} maxLength={500} value={draft.hook} onChange={(e) => field("hook", e.target.value)} /></label>
          <label className="field"><span className="field__label">Legenda</span><textarea rows={4} maxLength={4000} value={draft.caption} onChange={(e) => field("caption", e.target.value)} /></label>
          <label className="field"><span className="field__label">5 tags (separadas por espaço)</span><input value={tags} onChange={(e) => setTags(e.target.value)} /></label>
          <div className="field-row"><label className="field"><span className="field__label">Horário sugerido (Brasília)</span><input required type="time" value={draft.suggested_time} onChange={(e) => field("suggested_time", e.target.value)} /></label><label className="field"><span className="field__label">Tempo do quadro da capa (s)</span><input required type="number" min={0} step="0.1" value={draft.cover_seconds} onChange={(e) => field("cover_seconds", Number(e.target.value))} /></label></div>
          <label className="field"><span className="field__label">Capa sugerida</span><textarea rows={2} maxLength={2000} value={draft.cover} onChange={(e) => field("cover", e.target.value)} /></label>
          {!locked && <Button id="publication-save" type="submit" variant="primary">Salvar rascunho{post?.status === "pronto_para_postar" ? " (retira pronto)" : ""}</Button>}
        </fieldset>
      </form>
      <div className="publication-actions"><Button icon={Copy} onClick={() => void copy(draft.caption)}>Copiar legenda</Button><Button icon={Copy} onClick={() => void copy(tags)}>Copiar tags</Button>
        {human && post?.status === "rascunho" && <Button id="publication-ready" variant="approve" disabled={busy || dirty || !file?.available} onClick={() => void ready()}>Pronto para postar</Button>}
      </div>
      {(!human || !post || post.status === "rascunho") && <div className="publication-post">
        <h3>Já postou no TikTok?</h3>
        <Button disabled variant="primary" aria-describedby="publication-register-why">Registrar como postado no TikTok</Button>
        <p id="publication-register-why" className="field__hint">
          {!human ? "Só o revisor pode registrar a postagem." : !post ? "Falta salvar o rascunho da ficha." : !file?.available ? "Falta o vídeo final e a conferência da ficha." : dirty ? "Falta salvar as alterações da ficha." : "Falta conferir o vídeo e marcar a ficha como pronta para postar."}
        </p>
        {human && (!post || dirty) ? <Button size="sm" onClick={() => document.getElementById("publication-save")?.focus()}>Ir a Salvar rascunho</Button>
          : human && !file?.available ? <NavLink to={paths.production(projectId)} className="btn btn--secondary btn--sm">Conferir montagem</NavLink>
          : human && <Button size="sm" onClick={() => document.getElementById("publication-ready")?.focus()}>Ir a Pronto para postar</Button>}
      </div>}
      {dirty && <p className="field__hint">Salve as alterações antes de marcar pronto.</p>}
      {post?.ready_by && <p>Conferido por {post.ready_by}{post.ready_at ? ` · ${postTime(post.ready_at)} (Brasília)` : ""}.</p>}
      {post?.posted_at && <p>Postado em {postTime(post.posted_at)} (Brasília) · {post.posted_url ? <a href={post.posted_url} target="_blank" rel="noreferrer">Abrir post no TikTok</a> : "URL ainda não informada"}</p>}
      {post && <SlotPanel key={post.slot?.revision ?? 0} post={post} human={human} onSaved={onSaved} />}
      {human && post && post.status !== "rascunho" && <form onSubmit={posted} className="publication-post">
        <h3>{post.status === "postado" ? "Completar/corrigir registro" : "Já postou no TikTok?"}</h3>
        <fieldset disabled={busy} className="publication-fields"><label className="field"><span className="field__label">URL do post</span><input required type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.tiktok.com/@conta/video/…" /></label>
          <label className="field"><span className="field__label">Data e hora do post (Brasília)</span><input required type="datetime-local" value={postedAt} onChange={(e) => setPostedAt(e.target.value)} /></label>
          <Button type="submit" disabled={dirty || readingDirty} variant="primary">Registrar como postado no TikTok</Button>
        </fieldset>
        {readingDirty && <p className="field__hint">Guarde a leitura pendente antes de corrigir o registro do post.</p>}
      </form>}
    </Section>
    {post?.status === "postado" && <ReadingPanel post={post} human={human} onSaved={onSaved} onDirty={setReadingDirty} />}
  </>;
}

const METRICS = [
  ["views", "Views", null], ["likes", "Curtidas", null], ["comments", "Comentários", null], ["shares", "Compartilhamentos", null],
  ["completion_pct", "% que assistiu até o fim", 100], ["average_seconds", "Tempo médio (s)", null],
  ["exit_2s_pct", "% que saiu nos primeiros 2 s", 100], ["followers", "Seguidores da conta no dia", null],
] as const;

function ReadingPanel({ post, human, onSaved, onDirty }: { post: PublicationView; human: boolean; onSaved: () => Promise<void>; onDirty: (dirty: boolean) => void }) {
  const [values, setValues] = useState<Record<string, string>>({ reading_date: dateToday() });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const readingForm = useRef<HTMLFormElement>(null);
  const dirty = METRICS.some(([key]) => !!values[key]);
  useEffect(() => { onDirty(dirty); }, [dirty, onDirty]);
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(null);
    const body = { reading_date: values.reading_date, ...Object.fromEntries(METRICS.map(([key]) => [key, values[key]?.trim() ? Number(values[key]) : null])) } as PublicationReadingBody;
    try { await api.addPublicationReading(post.project_id, body); setValues({ reading_date: dateToday() }); await onSaved(); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  return <Section title="Números manuais · TikTok Studio" hint="Views e interações são contadores acumulados do post. Campos em branco são desconhecidos, não zero. Leituras novas nunca apagam as anteriores.">
    {error && <Callout tone="error" role="alert">{error}</Callout>}
    {human && <form ref={readingForm} onSubmit={submit}><fieldset disabled={busy} className="publication-fields">
      <label className="field"><span className="field__label">Data da leitura</span><input required type="date" max={dateToday()} value={values.reading_date} onChange={(e) => setValues({ ...values, reading_date: e.target.value })} /></label>
      <div className="publication-metrics">{METRICS.map(([key, label, max]) => <label className="field" key={key}><span className="field__label">{label}</span><input type="number" required={key === "views"} min={0} max={max ?? undefined} step={key.endsWith("pct") || key === "average_seconds" ? "0.1" : "1"} value={values[key] ?? ""} onChange={(e) => setValues({ ...values, [key]: e.target.value })} /></label>)}</div>
      <Button type="submit" variant="primary">Guardar leitura</Button>
    </fieldset></form>}
    <h3>Histórico das leituras</h3>
    {post.readings.length === 0 ? <EmptyState icon={CalendarDays} title="Nenhum número registrado ainda"
      actions={<Button size="sm" disabled={!human || busy} onClick={() => readingForm.current?.querySelector<HTMLInputElement>('input[type="number"]')?.focus()}>Registrar números do post</Button>}>
      <p>{human ? "Anote os números depois de publicar. Campos em branco continuam desconhecidos." : "Somente o revisor humano pode registrar os números."}</p>
    </EmptyState> : <div className="publication-history"><table><thead><tr><th>Data</th>{METRICS.map(([key, label]) => <th key={key}>{label}</th>)}<th>Registrado por</th></tr></thead><tbody>{post.readings.map((reading) => <tr key={reading.id}><td>{reading.reading_date}</td>{METRICS.map(([key]) => <td key={key}>{number(reading[key])}</td>)}<td>{reading.actor}</td></tr>)}</tbody></table></div>}
  </Section>;
}
