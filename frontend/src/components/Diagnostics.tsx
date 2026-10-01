import type { Diagnostic } from "../api/types";
import { DIAGNOSTIC_LEVELS } from "../lib/labels";

/** Lista de diagnósticos (informação, atenção, erro) com ícone e texto. */
export function DiagnosticList({ diagnostics }: { diagnostics: Diagnostic[] }) {
  if (diagnostics.length === 0) return null;
  return (
    <ul className="diagnostics">
      {diagnostics.map((item, index) => {
        const level = DIAGNOSTIC_LEVELS[item.level];
        return (
          <li key={`${item.code}-${index}`} className={`diagnostics__item diagnostics__item--${item.level}`}>
            <level.Icon aria-hidden="true" size={16} strokeWidth={2} />
            <span>
              <strong>{level.label}:</strong> {item.message}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
