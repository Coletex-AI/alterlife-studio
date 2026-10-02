import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { deflateSync } from "node:zlib";
import { expect, test, type APIRequestContext } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";

// Etapa 5 (parte sem Windows) no navegador real, contra o servidor real e o piloto real: o pacote para o Flow leva
// só o prompt aprovado (nada é gerado), dois arquivos "gerados" (PNGs feitos aqui, não pelo Flow) voltam pelo
// prefixo e por escolha, a pessoa escolhe qual aprovar e rejeita o outro, que continua na lista.

const DATA = process.env.ALTERLIFE_E2E_DATA!;

function crc32(buf: Buffer): number {
  let c = ~0;
  for (const byte of buf) {
    c ^= byte;
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return ~c >>> 0;
}

function png(width: number, height: number, rgb: [number, number, number]): Buffer {
  const chunk = (kind: string, data: Buffer) => {
    const len = Buffer.alloc(4);
    len.writeUInt32BE(data.length);
    const body = Buffer.concat([Buffer.from(kind, "ascii"), data]);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(body));
    return Buffer.concat([len, body, crc]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.set([8, 2, 0, 0, 0], 8);
  const row = Buffer.concat([Buffer.from([0]), Buffer.from(Array.from({ length: width }, () => rgb).flat())]);
  const raw = Buffer.concat(Array.from({ length: height }, () => row));
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk("IHDR", header), chunk("IDAT", deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

/** Piloto vinculado com o bloco 01 aprovado e um prompt aprovado para ele (pela API). */
async function pilotWithApprovedPrompt(request: APIRequestContext): Promise<string> {
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const pilot = packages.find((item) => item.readable)!;
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: pilot.package_id, mode: "link", name: "Piloto — Flow assistido", allow_duplicate: true },
  });
  expect(imported.ok(), await imported.text()).toBe(true);
  const projectId = ((await imported.json()) as { project_id: string }).project_id;
  const ws = (await (await request.get(`/api/projects/${projectId}`)).json()) as { blocks: { id: string; position: number; revision: number }[] };
  const block = ws.blocks.find((b) => b.position === 1)!;
  const approve = (subject_type: string, subject_id: string, subject_revision: number) =>
    request.post("/api/approvals", { data: { subject_type, subject_id, subject_revision, decision: "approved" } });
  expect((await approve("storyboard_block", block.id, block.revision)).ok()).toBe(true);
  const created = await request.post(`/api/blocks/${block.id}/prompt`, {
    data: { expected_block_revision: block.revision, entity_versions: [], fields: { identity: "Personagem verde em forma do número 6.", camera: "Plano médio, câmera parada.", style: "Animação 3D." } },
  });
  expect(created.ok(), await created.text()).toBe(true);
  const prompt = (await created.json()) as { id: string; revision: number };
  const decided = await approve("prompt", prompt.id, prompt.revision);
  expect(decided.ok(), await decided.text()).toBe(true);
  return projectId;
}

test("Flow assistido: pacote só com aprovados, resultados pelo prefixo e por escolha, escolher um e rejeitar outro", async ({ page, request }) => {
  const problems = watchProblems(page);
  const projectId = await pilotWithApprovedPrompt(request);
  await page.goto(`/#/projeto/${projectId}/producao`);
  await expect(page.getByRole("heading", { name: "Produção", level: 1 })).toBeVisible();
  await expect(page.getByText(/não gera nada, não abre o Flow e não gasta créditos/)).toBeVisible();

  await page.getByRole("button", { name: "Montar pacote (não gasta créditos)" }).click();
  const exported = page.getByTestId("flow-export");
  await expect(exported).toHaveCount(1);
  await expect(exported).toContainText("1 item(ns)");
  await expect(exported).toContainText("11 bloco(s) de fora");
  const prefix = (await exported.locator("code").first().textContent())!.trim();
  expect(prefix).toMatch(/^AL-[0-9a-f]{6}-B01$/);
  const download = page.waitForEvent("download");
  await exported.getByRole("link", { name: "Baixar pacote" }).click();
  expect((await download).suggestedFilename()).toMatch(/^flow-[0-9a-f]{6}\.zip$/);
  await audit(page, "produção: pacote para o Flow");

  const folder = join(DATA, "flow-e2e");
  mkdirSync(folder, { recursive: true });
  const first = join(folder, `${prefix}_tentativa1.png`);
  const second = join(folder, "sem-prefixo.png");
  writeFileSync(first, png(64, 114, [40, 160, 90]));
  writeFileSync(second, png(64, 114, [200, 120, 40]));
  await page.getByTestId("flow-results-input").setInputFiles([first, second]);
  await expect(page.getByTestId("result-card")).toHaveCount(2);

  // O arquivo sem prefixo espera a escolha do item; depois, os dois disputam o bloco 01.
  const loose = page.getByTestId("result-card").filter({ hasText: "sem-prefixo.png" });
  await expect(loose.getByRole("button", { name: "Aprovar" })).toBeDisabled();
  await loose.getByLabel("Item").selectOption({ index: 1 });
  await loose.getByRole("button", { name: "Ligar ao item" }).click();
  await expect(page.getByText(/Há 2 arquivos para este bloco/)).toBeVisible();
  await shot(page, "52-producao-resultados-para-escolher", true);

  const good = page.getByTestId("result-card").filter({ hasText: "_tentativa1.png" });
  await good.getByRole("button", { name: "Aprovar" }).click();
  await expect(good.locator(".badge")).toHaveText("aprovado");
  const other = page.getByTestId("result-card").filter({ hasText: "sem-prefixo.png" });
  await other.getByRole("button", { name: "Rejeitar" }).click();
  await expect(other.locator(".badge")).toHaveText("rejeitado");
  await expect(page.getByTestId("result-card")).toHaveCount(2); // rejeitado continua na lista
  await audit(page, "produção: resultados revisados");
  await shot(page, "53-producao-resultado-aprovado", true);
  expect(problems).toEqual([]);
});
