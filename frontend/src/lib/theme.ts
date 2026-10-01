import { useCallback, useEffect, useState } from "react";

export type ThemeChoice = "escuro" | "claro" | "sistema";

const KEY = "alterlife.tema";
const CHOICES: ThemeChoice[] = ["escuro", "claro", "sistema"];

export function readThemeChoice(): ThemeChoice {
  try {
    const stored = window.localStorage.getItem(KEY);
    if (stored && (CHOICES as string[]).includes(stored)) return stored as ThemeChoice;
  } catch {
    // armazenamento indisponível: fica no padrão
  }
  return "escuro";
}

function systemPrefersDark(): boolean {
  return typeof window.matchMedia !== "function" || window.matchMedia("(prefers-color-scheme: dark)").matches;
}

/** Aplica o tema no <html> (data-theme="dark" | "light"). */
export function applyTheme(choice: ThemeChoice): void {
  const dark = choice === "escuro" || (choice === "sistema" && systemPrefersDark());
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

export function useTheme(): [ThemeChoice, (choice: ThemeChoice) => void] {
  const [choice, setChoice] = useState<ThemeChoice>(readThemeChoice);

  useEffect(() => {
    applyTheme(choice);
    if (choice !== "sistema" || typeof window.matchMedia !== "function") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const follow = () => applyTheme("sistema");
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, [choice]);

  const update = useCallback((next: ThemeChoice) => {
    setChoice(next);
    try {
      window.localStorage.setItem(KEY, next);
    } catch {
      // sem persistência: o tema vale só nesta aba
    }
  }, []);

  return [choice, update];
}
