export type ServiceKey = "estudio" | "agente" | "atendente" | "extensao";
export interface ServiceState {
  key: ServiceKey;
  label: string;
  state: "no_ar" | "parado" | "ocupada";
  detail: string;
  last_signal: string | null;
  /** O Religar (ligar-tudo.ps1) liga este serviço quando está parado. */
  restartable: boolean;
}
export interface ServicesView {
  services: ServiceState[];
  can_restart: boolean;
  restart_note: string | null;
  restart_running: boolean;
  restart_started_at: string | null;
}
export interface RestartStarted {
  started_at: string;
  already_running: boolean;
  log: string;
}
