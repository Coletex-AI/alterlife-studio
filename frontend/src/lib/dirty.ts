// Telas com vários formulários (biblioteca, prompts): cada formulário avisa se tem alterações não salvas
// e a tela informa o conjunto para a proteção de navegação do estúdio.
import { useCallback, useEffect, useRef, useState } from "react";

export type MarkDirty = (key: string, dirty: boolean) => void;

export function useDirtySet(onChange: (dirty: boolean) => void): { dirty: boolean; mark: MarkDirty; reset: () => void } {
  const [keys, setKeys] = useState<ReadonlySet<string>>(() => new Set());
  const mark = useCallback<MarkDirty>((key, dirty) => {
    setKeys((previous) => {
      if (previous.has(key) === dirty) return previous;
      const next = new Set(previous);
      if (dirty) next.add(key);
      else next.delete(key);
      return next;
    });
  }, []);
  const reset = useCallback(() => setKeys(new Set()), []);
  const report = useRef(onChange);
  report.current = onChange;
  useEffect(() => report.current(keys.size > 0), [keys]);
  return { dirty: keys.size > 0, mark, reset };
}

/** Um formulário informa seu estado; ao desmontar, deixa de contar como não salvo. */
export function useReportDirty(mark: MarkDirty, key: string, dirty: boolean): void {
  useEffect(() => mark(key, dirty), [mark, key, dirty]);
  useEffect(() => () => mark(key, false), [mark, key]);
}
