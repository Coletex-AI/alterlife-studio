// Procedência do cenário na Visão Geral do Roteiro (revisão C1 do Codex sobre 8e06ed7, 04/10/2026): o cenário ligado
// à Biblioteca primeiro, depois o “Onde:” do roteiro de produção e só então a leitura do original, identificada.
// O local do original nunca passa na frente do adaptado que será gerado.
import { describe, expect, it } from "vitest";
import type { BlockPromptEntry, NarrativeBlockEntry } from "../src/api/types";
import { settingOf } from "../src/pages/script/sceneInfo";

function entry(action: string | null, settings: string[] = []): BlockPromptEntry {
  return {
    block_id: "b1", position: 1, revision: 1,
    prompt: action === null ? null : { fields: { action } },
    cast: settings.map((name, i) => ({ entity_id: `s${i}`, kind: "setting", name, entity_revision: 1, entity_state: "approved", references: [] })),
  } as unknown as BlockPromptEntry; // prettier-ignore
}

function reading(setting_name: string | null, settingText: string | null = null): NarrativeBlockEntry {
  return {
    block_id: "b1", position: 1, current_title: "t", start_us: 0, end_us: 1, pending_proposals: 0, versions: 1,
    reading: { block_id: "b1", title: "t", setting_name, setting: settingText ? { text: settingText, basis: "observado", confidence: "alta", evidence: { frame_ids: [], segment_ids: [] } } : null,
               characters: [], objects: [], dialogue: [], uncertainties: [] },
  } as unknown as NarrativeBlockEntry; // prettier-ignore
}

describe("cenário principal da cena (C1)", () => {
  it("produção e original divergentes, sem cenário ligado: vale o “Onde:” do roteiro de produção", () => {
    expect(settingOf(entry("Onde: Cozinha da casa adaptada.\nO que acontece: Algo."), reading("Jardim do original"))).toEqual({
      text: "Cozinha da casa adaptada.",
      source: "producao",
    });
  });

  it("controle: com cenário ligado à Biblioteca, ele vem primeiro (mesmo com “Onde:” e original)", () => {
    expect(settingOf(entry("Onde: Cozinha da casa adaptada.", ["Cozinha da família"]), reading("Jardim do original"))).toEqual({
      text: "Cozinha da família",
      source: "producao",
    });
  });

  it("controle: sem roteiro de produção, a leitura do original, identificada como tal", () => {
    expect(settingOf(entry(null), reading("Jardim do original"))).toEqual({ text: "Jardim do original", source: "leitura" });
    expect(settingOf(undefined, reading(null, "Um jardim à noite"))).toEqual({ text: "Um jardim à noite", source: "leitura" });
  });

  it("controle: roteiro sem “Onde:” cai na leitura do original; sem nada, nada", () => {
    expect(settingOf(entry("Texto livre da direção."), reading("Jardim do original"))).toEqual({ text: "Jardim do original", source: "leitura" });
    expect(settingOf(entry(null), reading(null))).toBeNull();
  });
});
