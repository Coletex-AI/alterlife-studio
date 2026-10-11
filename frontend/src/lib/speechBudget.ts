import type { AuthoredScene } from "../api/types";

/** Mesma tokenização de domain/speech_budget.py; só as falas, nunca rubricas/locutores. */
export function speechBudget(scene: AuthoredScene, rate: number, position: number) {
  const words = scene.lines.reduce((total, line) => total + (line.text.match(/[\p{L}\p{N}]+(?:[’'\-][\p{L}\p{N}]+)*/gu)?.length ?? 0), 0);
  // Taxa decimal até 2 casas: evita erro binário na fronteira do piso.
  const maxWords = Math.floor(scene.planned_duration_us * Math.round(rate * 100) / 100_000_000);
  const excess = Math.max(0, words - maxWords);
  const seconds = (scene.planned_duration_us / 1_000_000).toString().replace(".", ",");
  return excess ? `Cena ${position}: ${words} palavras em ${seconds} s; máximo ${maxWords}. Corte ${excess} palavras.` : null;
}
