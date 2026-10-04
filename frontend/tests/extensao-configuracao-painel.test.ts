import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const source = readFileSync(resolve(process.cwd(), "../extensao/alterlife-flow/sidepanel/sidepanel.js"), "utf8");
const start = source.indexOf("  async function lerOuAjustar(");
const end = source.indexOf("\n  /**", start);
const VIDEO = { mode: "Vídeo", video_mode: "Frames", model: "Omni 1.1 Flash", resolution: "720p", duration_s: 10, aspect: "9:16", count: 1 };

function load(read: any, adjust: any, messages: any[]) {
  return new Function("naAba", "ajustarCaixa", "caixaConfere", `${source.slice(start, end)}; return lerOuAjustar;`)(
    async (_tab: number, message: any) => { messages.push(message); return read; },
    async () => adjust,
    (seen: any, expected: any) => Object.keys(expected).every((key) => seen?.[key] === expected[key]),
  );
}

describe("painel respeita erro do ajuste da caixa", () => {
  it("propaga a recusa por caixa ocupada em vez de descartá-la e afirmar que a caixa foi lida", async () => {
    const messages: any[] = [];
    const ler = load({ ok: true, settings: { mode: "Imagem" } }, { ok: false, error: "a caixa não está vazia" }, messages);
    const result = await ler(VIDEO, { aba: 7 });
    expect(result).toEqual({ ok: false, error: "a caixa não está vazia" });
    expect(messages).toHaveLength(1);
  });

  it("confere leitura atual mesmo se uma leitura guardada aparentaria conferir", async () => {
    const messages: any[] = [];
    const result = await load({ ok: true, settings: VIDEO, cost_credits: 15 }, { ok: true }, messages)(VIDEO, { aba: 7 });
    expect(messages).toEqual([{ type: "AL_DIR_SETTINGS", fresh: true }]);
    expect(result.cost_credits).toBe(15);
  });
});
