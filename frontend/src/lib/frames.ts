// Montagem fina: entrada e saída em quadros inteiros a 30 fps (a grade da saída), com as MESMAS contas do backend
// (backend/src/alterlife/timeline/edits.py). O painel só mostra; quem decide e confere é o servidor.

export const FRAME_RATE = 30;

/** µs → quadro mais próximo (meio quadro arredonda para cima). */
export function frameOf(us: number): number {
  return Math.floor((us * FRAME_RATE + 500_000) / 1_000_000);
}

/** quadro → µs (arredondado ao µs). */
export function usOf(frame: number): number {
  return Math.floor((frame * 1_000_000 + Math.floor(FRAME_RATE / 2)) / FRAME_RATE);
}

/** Último quadro inteiro de um clipe. */
export function maxFrame(clipUs: number): number {
  return Math.floor((clipUs * FRAME_RATE) / 1_000_000);
}

/** “1,40” ou “1.40” (segundos) → µs; null se não for um número ≥ 0. */
export function parseSecondsUs(text: string): number | null {
  const value = Number(text.trim().replace(",", "."));
  if (!text.trim() || !Number.isFinite(value) || value < 0) return null;
  return Math.round(value * 1_000_000);
}

/** µs → “4,30”. */
export function secondsText(us: number): string {
  return (us / 1_000_000).toFixed(2).replace(".", ",");
}

/** ganho em dB → “+6,0 dB”. */
export function dbText(db: number): string {
  return `${db > 0 ? "+" : ""}${db.toFixed(1).replace(".", ",")} dB`;
}
