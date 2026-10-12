import { Bot, CircleCheck, Cpu, Database, Film, FolderSearch, Inbox, Puzzle, RefreshCw, RotateCcw, Server, ShieldCheck, TriangleAlert, Wrench, type LucideIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { api, errorMessage } from "../api/client";
import type { ServiceKey, ServiceState } from "../api/servicos";
import type { ProfileModel, ToolReport } from "../api/types";
import { megabytes } from "../lib/analysis";
import { formatDateTime } from "../lib/time";
import { FlowTurnPanel } from "../components/FlowTurnPanel";
import { Button, Callout, cx } from "../components/ui";
import { useResource } from "../lib/useResource";
import { NavLink, paths } from "../navigation";

function EnvCard({
  icon: Icon,
  title,
  status,
  children,
}: {
  icon: LucideIcon;
  title: string;
  status?: { ok: boolean; text: string };
  children: ReactNode;
}) {
  return (
    <section className="env-card" aria-label={title}>
      <header className="env-card__header">
        <span className="env-card__icon" aria-hidden="true">
          <Icon size={18} strokeWidth={1.9} />
        </span>
        <h2 className="env-card__title">{title}</h2>
        {status && (
          <span className={cx("env-status", status.ok ? "env-status--ok" : "env-status--warn")}>
            {status.ok ? <CircleCheck aria-hidden="true" size={14} strokeWidth={2.25} /> : <TriangleAlert aria-hidden="true" size={14} strokeWidth={2.25} />}
            {status.text}
          </span>
        )}
      </header>
      <div className="env-card__body">{children}</div>
    </section>
  );
}

const TOOL_STATE: Record<ToolReport["state"], { ok: boolean; text: string }> = {
  available: { ok: true, text: "Disponível" },
  unavailable: { ok: false, text: "Indisponível" },
  not_configured: { ok: false, text: "Não configurado" },
};

const TOOL_USE: Record<string, string> = {
  vtower:
    "Baixa links públicos (o estúdio chama vtower.downloader.baixar). Sem login e sem cookies: o estúdio passa um arquivo de cookies vazio, então o arquivo padrão do vTower não é usado.",
  tvideo: "Transcreve as falas no seu computador (o estúdio chama transcribe_audio, só com modelos já presentes).",
};

function yesNo(value: unknown): string {
  return value === true ? "sim" : value === false ? "não" : "?";
}

/** O que a função aceita, dito por extenso (a partir da assinatura inspecionada). */
function capabilityText(tool: ToolReport): string | null {
  const caps = tool.capabilities ?? {};
  if (Object.keys(caps).length === 0) return null;
  if (tool.name === "vtower") {
    const dest = caps.destination === "arquivo" ? "arquivo final" : caps.destination === "pasta" ? "pasta" : "não reconhecido";
    const type = caps.destination_type ? ` (${String(caps.destination_type)})` : "";
    const cookies = caps.cookies_controllable
      ? "o estúdio passa um arquivo vazio"
      : "a função não aceita cookiefile: o estúdio não a chama";
    return `destino: ${dest}${type} · cookies: ${cookies}`;
  }
  return `modelo escolhido pelo estúdio: ${yesNo(caps.model)} · idioma: ${yesNo(caps.language)} · tempos por palavra: ${yesNo(caps.word_timestamps)}`;
}

function profileText(p: ProfileModel): string {
  if (p.usable === false) {
    if (p.source === "TVideo" && p.profile === "precise") return "indisponível (o TVideo não recebe o modelo)";
    if (p.model === null) return "não configurado";
    return `${p.model} (não encontrado: não será baixado)`;
  }
  const where = p.present === true ? "no computador" : p.present === null ? "não conferido" : "não encontrado";
  return `${p.model ?? "modelo do TVideo"} (${where}${p.source === "TVideo" ? ", configuração do TVideo" : ""})`;
}

function ToolCard({ tool }: { tool: ToolReport }) {
  return (
    <EnvCard icon={Wrench} title={tool.label} status={TOOL_STATE[tool.state]}>
      <p className="muted">{TOOL_USE[tool.name]}</p>
      {tool.folder && (
        <p className="mono break small">
          {tool.folder}
          {tool.origin ? ` (${tool.origin})` : ""}
        </p>
      )}
      {tool.problem && (
        <p className="tool-line tool-line--warn">
          <TriangleAlert aria-hidden="true" size={14} strokeWidth={2.25} /> {tool.problem}
        </p>
      )}
      {tool.next_action && <p className="small">{tool.next_action}</p>}
      {(tool.python || tool.signature) && (
        <dl className="kv">
          {tool.python && (
            <div>
              <dt>Python</dt>
              <dd className="mono break">
                {tool.python_version ? `${tool.python_version} · ` : ""}
                {tool.python}
              </dd>
            </div>
          )}
          {tool.function && (
            <div>
              <dt>Função</dt>
              <dd className="mono break">
                {tool.module}.{tool.function}
                {tool.signature ?? ""}
              </dd>
            </div>
          )}
          {Object.keys(tool.versions).length > 0 && (
            <div>
              <dt>Versões</dt>
              <dd className="mono break">
                {Object.entries(tool.versions)
                  .map(([name, version]) => `${name} ${version}`)
                  .join(" · ")}
              </dd>
            </div>
          )}
          {tool.state === "available" && capabilityText(tool) && (
            <div>
              <dt>Aceita</dt>
              <dd>{capabilityText(tool)}</dd>
            </div>
          )}
          {tool.name === "tvideo" && tool.state === "available" && tool.capabilities?.model === false && (
            <div>
              <dt>Modelo usado</dt>
              <dd>
                {tool.config_model
                  ? `${tool.config_model} (configuração do TVideo: ${tool.config_model_source ?? "?"}; o estúdio não o escolhe)`
                  : "escolhido pelo TVideo e não informado por ele"}
              </dd>
            </div>
          )}
          {tool.name === "tvideo" && tool.state === "available" && (
            <div>
              <dt>Modelos</dt>
              <dd>
                {tool.models.length > 0
                  ? tool.models.map((m) => `${m.name} (${[m.kind, megabytes(m.size_bytes)].filter(Boolean).join(", ") || "?"})`).join(", ")
                  : "nenhum arquivo de modelo encontrado nas pastas conhecidas; sem o modelo no computador, o estúdio não chama a transcrição. Se os modelos estiverem em outra pasta, informe tvideo_pasta_modelos no alterlife.toml."}
              </dd>
            </div>
          )}
          {tool.name === "tvideo" && tool.state === "available" && (tool.profiles ?? []).length > 0 && (
            <div>
              <dt>Perfis</dt>
              <dd>
                {(tool.profiles ?? [])
                  .map((p) => `${p.profile === "basic" ? "básico" : "preciso"}: ${profileText(p)}`)
                  .join(" · ")}
              </dd>
            </div>
          )}
          {tool.gpu && (
            <div>
              <dt>GPU (detecção)</dt>
              <dd>{tool.gpu}</dd>
            </div>
          )}
        </dl>
      )}
    </EnvCard>
  );
}

function LocalTools() {
  const [round, setRound] = useState(0);
  const tools = useResource(() => api.tools(round > 0), `ferramentas:${round}`);
  return (
    <section className="env-section" aria-labelledby="tools-title">
      <header className="env-section__header">
        <h2 id="tools-title">Ferramentas locais</h2>
        <Button size="sm" icon={RefreshCw} disabled={tools.loading} onClick={() => setRound((n) => n + 1)}>
          {tools.loading ? "Verificando…" : "Verificar as ferramentas"}
        </Button>
      </header>
      <p className="muted">
        O estúdio usa as ferramentas que já estão no seu computador, cada uma no próprio ambiente, sem alterá-las. Configure as
        pastas em <span className="mono">[ferramentas]</span> no <span className="mono">alterlife.toml</span> (veja{" "}
        <span className="mono">alterlife.example.toml</span>). A análise de vídeo também precisa do FFmpeg.
      </p>
      {tools.error ? (
        <Callout tone="error" title="Não foi possível verificar as ferramentas." role="alert">
          <p>{errorMessage(tools.error)}</p>
        </Callout>
      ) : !tools.data ? (
        <p role="status">Verificando o vTower e o TVideo (pode levar alguns segundos)…</p>
      ) : (
        <div className="env-grid">
          {tools.data.tools.map((tool) => (
            <ToolCard key={tool.name} tool={tool} />
          ))}
        </div>
      )}
    </section>
  );
}

const SERVICE_ICON: Record<ServiceKey, LucideIcon> = { estudio: Server, agente: Bot, atendente: Inbox, extensao: Puzzle };
const SERVICE_STATE: Record<ServiceState["state"], { ok: boolean; text: string }> = {
  no_ar: { ok: true, text: "No ar" },
  parado: { ok: false, text: "Parado" },
  ocupada: { ok: false, text: "Porta ocupada" },
};
const serviceStatus = (s: ServiceState) => (s.key === "extensao" && s.state === "parado" ? { ok: false, text: "Sem sinal" } : SERVICE_STATE[s.state]);
const SIGNAL_LABEL: Partial<Record<ServiceKey, string>> = { atendente: "Último registro", extensao: "Último sinal" };

/** Estúdio, instância do agente, atendente e extensão. "Religar" roda o ligar-tudo.ps1, que liga só o que está parado. */
function Services() {
  const services = useResource(() => api.services(), "servicos");
  const [asking, setAsking] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  const data = services.data;
  const restarting = asking || Boolean(data?.restart_running);
  const { reload } = services;

  useEffect(() => {
    const timer = window.setInterval(() => void reload(), restarting ? 3000 : 15000);
    return () => window.clearInterval(timer);
  }, [reload, restarting]);

  const restart = async () => {
    setAsking(true);
    setFailure(null);
    try {
      await api.restartServices();
    } catch (error) {
      setFailure(error);
    } finally {
      setAsking(false);
      void reload();
    }
  };

  const stopped = data?.services.some((s) => s.restartable && s.state === "parado") ?? false;
  return (
    <section className="env-section" aria-labelledby="services-title">
      <header className="env-section__header">
        <h2 id="services-title">Serviços</h2>
        <Button size="sm" icon={RefreshCw} disabled={services.loading} onClick={() => void reload()}>
          Verificar os serviços
        </Button>
      </header>
      <p className="muted">
        O que precisa estar ligado para o estúdio trabalhar sozinho. O atalho “Dramatika Studio” liga tudo o que estiver parado.
      </p>
      {services.error && !data ? (
        <Callout tone="error" title="Não foi possível verificar os serviços." role="alert">
          <p>{errorMessage(services.error)}</p>
        </Callout>
      ) : null}
      {failure ? (
        <Callout tone="error" title="O Religar não começou." role="alert">
          <p>{errorMessage(failure)}</p>
        </Callout>
      ) : null}
      {restarting && <p role="status">Religando o que está parado… o estúdio pode levar alguns minutos na primeira vez.</p>}
      {data && stopped && !data.can_restart && data.restart_note && <p className="muted">{data.restart_note}</p>}
      {!data && services.loading && <p role="status">Verificando os serviços…</p>}
      {data && (
        <div className="env-grid">
          {data.services.map((service) => (
            <EnvCard key={service.key} icon={SERVICE_ICON[service.key]} title={service.label} status={serviceStatus(service)}>
              <p>{service.detail}</p>
              {SIGNAL_LABEL[service.key] && (
                <p className="muted">
                  {SIGNAL_LABEL[service.key]}: {service.last_signal ? formatDateTime(service.last_signal) : "nenhum"}
                </p>
              )}
              {service.restartable && service.state === "parado" && (
                <Button
                  size="sm"
                  variant="primary"
                  icon={RotateCcw}
                  disabled={!data.can_restart || restarting}
                  title={data.can_restart ? undefined : (data.restart_note ?? undefined)}
                  onClick={() => void restart()}
                >
                  Religar
                </Button>
              )}
            </EnvCard>
          ))}
        </div>
      )}
    </section>
  );
}

export function Environment() {
  const diagnostics = useResource(() => api.diagnostics(), "diagnostics");
  const data = diagnostics.data;

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>Ambiente</h1>
          <p className="page-header__lead">Como o estúdio está rodando neste computador. Nada aqui contém senhas ou chaves.</p>
        </div>
        <Button icon={RefreshCw} onClick={() => void diagnostics.reload()} disabled={diagnostics.loading}>
          Verificar de novo
        </Button>
      </header>

      {!data && diagnostics.loading && <p role="status">Verificando o ambiente…</p>}
      {!data && diagnostics.error ? (
        <Callout tone="error" title="Não foi possível verificar o ambiente." role="alert">
          <p>{errorMessage(diagnostics.error)}</p>
        </Callout>
      ) : null}
      <section className="env-section">
        <h2>Agentes e cotas</h2>
        <p>Padrões por tarefa, reservas automáticas e contas do OMP.</p>
        <NavLink to={paths.agents} className="btn">Abrir Agentes e cotas</NavLink>
      </section>
      <Services />

      <FlowTurnPanel />

      {data && (
        <div className="env-grid">
          <EnvCard
            icon={Server}
            title="Servidor"
            status={data.loopback ? { ok: true, text: "Só este computador" } : { ok: false, text: "Aberto na rede" }}
          >
            <p className="mono">
              http://{data.host}:{data.port}
            </p>
            <p className="muted">
              {data.loopback
                ? "O estúdio não tem login, por isso escuta apenas em 127.0.0.1."
                : "Atenção: outros computadores da rede podem abrir o estúdio. Volte host para 127.0.0.1 no alterlife.toml."}
            </p>
          </EnvCard>

          <EnvCard icon={Database} title="Dados e backup">
            <p className="mono break">{data.data_dir}</p>
            <p className="muted">
              Banco, cópias de mídia e backups ficam aqui. Para um backup manual, feche o estúdio e copie esta pasta. Antes
              de qualquer migração futura o estúdio grava um backup automático em <span className="mono">backups/</span>.
            </p>
          </EnvCard>

          <EnvCard
            icon={Film}
            title="FFmpeg"
            status={data.ffmpeg.available ? { ok: true, text: "Disponível" } : { ok: false, text: "Indisponível" }}
          >
            {data.ffmpeg.available ? (
              <p>
                Versão <span className="mono">{data.ffmpeg.version}</span>, encontrado via {data.ffmpeg.origin}.
              </p>
            ) : (
              <p>{data.ffmpeg.problem}</p>
            )}
            <p className="muted">
              Usado na análise de vídeo (imagens, áudio e frames, com o ffprobe que vem junto) e para gerar uma cópia de
              compatibilidade quando o navegador não reproduz o original. O original nunca é alterado.
            </p>
          </EnvCard>

          <EnvCard icon={FolderSearch} title="Pastas de pacotes">
            <ul className="plain-list">
              {data.import_roots.map((root) => (
                <li key={root.path} className="mono break">
                  {root.exists ? (
                    <CircleCheck aria-hidden="true" size={14} strokeWidth={2.25} className="ok" />
                  ) : (
                    <TriangleAlert aria-hidden="true" size={14} strokeWidth={2.25} className="warn" />
                  )}{" "}
                  {root.path}
                  {root.exists ? "" : " (não encontrada)"}
                </li>
              ))}
            </ul>
            <p className="muted">
              Para revisar outros pilotos, acrescente a pasta em <span className="mono">[importacao] raizes</span> no{" "}
              <span className="mono">alterlife.toml</span>. Limite por arquivo: {String(data.max_import_file_mb).replace(".", ",")} MB.
            </p>
          </EnvCard>

          <EnvCard icon={ShieldCheck} title="Revisor e aprovações">
            <p>
              As decisões são gravadas como <strong>{data.reviewer_name}</strong>.
            </p>
            <p className="muted">
              Troque em <span className="mono">[revisor] nome</span> no alterlife.toml. Aprovações são registros
              imutáveis ligados à revisão exata.
            </p>
          </EnvCard>

          <EnvCard icon={Cpu} title="Versões">
            <dl className="kv">
              <div>
                <dt>Estúdio</dt>
                <dd className="mono">{data.version}</dd>
              </div>
              <div>
                <dt>Python</dt>
                <dd className="mono">{data.python}</dd>
              </div>
              <div>
                <dt>SQLite</dt>
                <dd className="mono">{data.sqlite}</dd>
              </div>
              <div>
                <dt>Esquema do banco</dt>
                <dd className="mono">{data.schema_version}</dd>
              </div>
            </dl>
          </EnvCard>
        </div>
      )}
      <LocalTools />
    </div>
  );
}
