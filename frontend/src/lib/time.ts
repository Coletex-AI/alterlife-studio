// Tempo na interface: o estado é sempre inteiro em microssegundos (µs);
// a exibição usa vírgula decimal (pt-BR). A conversão de texto não passa por float.

export const US_PER_SECOND = 1_000_000;

function splitRounded(us: number, decimals: number): { whole: number; frac: number } {
  const unit = 10 ** (6 - decimals);
  const rounded = Math.round(Math.abs(us) / unit);
  const scale = 10 ** decimals;
  return { whole: Math.floor(rounded / scale), frac: rounded % scale };
}

/** µs → "5,50" (segundos). */
export function formatSeconds(us: number, decimals = 2): string {
  const { whole, frac } = splitRounded(us, decimals);
  const text = decimals > 0 ? `${whole},${String(frac).padStart(decimals, "0")}` : String(whole);
  return us < 0 ? `-${text}` : text;
}

/** µs → "01:09,40" (minutos:segundos,centésimos); com horas quando necessário. */
export function formatClock(us: number): string {
  const { whole, frac } = splitRounded(us, 2);
  const hours = Math.floor(whole / 3600);
  const minutes = Math.floor((whole % 3600) / 60);
  const seconds = whole % 60;
  const base = `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")},${String(frac).padStart(2, "0")}`;
  return hours > 0 ? `${hours}:${base}` : base;
}

/** Intervalo legível: "16,50–21,50 s". */
export function formatRange(startUs: number, endUs: number): string {
  return `${formatSeconds(startUs)}–${formatSeconds(endUs)} s`;
}

/**
 * Texto digitado → µs. Aceita "5,5", "5.5", "5", "5,5 s", "0:05,5", "1:02:03.25".
 * Até 6 casas decimais (precisão de 1 µs). Retorna null se o texto não for um tempo válido.
 */
export function parseTimeToUs(text: string): number | null {
  const cleaned = text.trim().replace(/\s+/g, "").replace(/s$/i, "");
  if (!cleaned) return null;
  const parts = cleaned.split(":");
  if (parts.length > 3) return null;
  const secondsText = parts.pop() as string;
  const match = /^(\d+)(?:[.,](\d{1,6}))?$/.exec(secondsText);
  if (!match) return null;
  const secondsWhole = Number(match[1]);
  if (parts.length > 0 && secondsWhole >= 60) return null;
  let us = secondsWhole * US_PER_SECOND + Number((match[2] ?? "").padEnd(6, "0"));
  let multiplier = 60;
  for (const part of parts.reverse()) {
    if (!/^\d+$/.test(part)) return null;
    us += Number(part) * multiplier * US_PER_SECOND;
    multiplier *= 60;
  }
  return Number.isSafeInteger(us) ? us : null;
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

/** Valor para campo de edição: preserva a precisão salva (até µs), com pelo menos 2 casas. */
export function formatSecondsInput(us: number): string {
  const whole = Math.floor(us / US_PER_SECOND);
  let frac = String(us % US_PER_SECOND).padStart(6, "0").replace(/0+$/, "");
  if (frac.length < 2) frac = frac.padEnd(2, "0");
  return `${whole},${frac}`;
}

/** Tempo do player arredondado ao milissegundo, para usar como limite. */
export function roundToMs(us: number): number {
  return Math.round(us / 1000) * 1000;
}

/** Tempo decorrido observado em segundos; null não vira zero. */
export function formatObservedHours(seconds: number | null): string {
  if (seconds === null) return "não medido";
  const value = seconds / 3600;
  if (seconds > 0 && value < 0.01) return "<0,01 h";
  return `${value.toLocaleString("pt-BR", { maximumFractionDigits: 2 })} h`;
}
