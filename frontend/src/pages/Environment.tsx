import { CircleCheck, Cpu, Database, Film, FolderSearch, RefreshCw, Server, ShieldCheck, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { api, errorMessage } from "../api/client";
import { Button, Callout, cx } from "../components/ui";
import { useResource } from "../lib/useResource";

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
              Só é usado para gerar uma cópia de compatibilidade quando o navegador não reproduz o vídeo original. O
              original nunca é alterado.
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
    </div>
  );
}
