import { execFileSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";
import { pilotWithApprovedPrompt, png } from "./producao-apoio";

// Etapa 6 (parte sem Windows) no navegador real, contra o servidor real e o piloto real: com só o bloco 01 aprovado
// (um PNG feito aqui, não pelo Flow), a linha do tempo diz "prévia incompleta"; a prévia MP4 sai do FFmpeg com o
// áudio original inteiro (69,4 s); o pacote para o CapCut (não é draft nativo) é baixado e conferido de volta.

const DATA = process.env.ALTERLIFE_E2E_DATA!;

function hasFfmpeg(): boolean {
  try {
    execFileSync("ffmpeg", ["-hide_banner", "-version"], { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

test("montagem: linha do tempo incompleta, prévia com o áudio original inteiro e pacote CapCut conferido", async ({ page, request }) => {
  test.skip(!hasFfmpeg(), "precisa do FFmpeg no PATH para montar a prévia");
  const problems = watchProblems(page);
  const projectId = await pilotWithApprovedPrompt(request);
  const exported = await request.post(`/api/projects/${projectId}/flow/exports`, { data: { media_kind: "image" } });
  expect(exported.ok(), await exported.text()).toBe(true);
  const prefix = ((await exported.json()) as { items: { file_prefix: string }[] }).items[0]!.file_prefix;
  const uploaded = await request.post(`/api/projects/${projectId}/flow/results`, {
    data: png(72, 128, [40, 160, 90]),
    headers: { "content-type": "application/octet-stream", "x-nome-arquivo": `${prefix}_ok.png` },
  });
  expect(uploaded.ok(), await uploaded.text()).toBe(true);
  const result = ((await uploaded.json()) as { result: { id: string } }).result;
  const decided = await request.post(`/api/flow-results/${result.id}/decision`, { data: { expected_revision: 1, decision: "approved" } });
  expect(decided.ok(), await decided.text()).toBe(true);

  await page.goto(`/#/projeto/${projectId}/producao`);
  const summary = page.getByTestId("assembly-summary");
  await expect(summary).toContainText("prévia incompleta");
  await expect(summary).toContainText("1 de 12 blocos com cena");
  await expect(summary).toContainText("69,4 s de áudio original");
  await expect(page.getByTestId("assembly-issues")).toContainText("11 blocos sem resultado aprovado (02, 03, 04");
  await expect(page.getByTestId("assembly-row").first()).toContainText("pronto");
  await expect(page.getByRole("button", { name: "Marcar como final" })).toBeDisabled();
  await audit(page, "montagem: linha do tempo incompleta");

  await page.getByRole("button", { name: "Montar prévia incompleta" }).click();
  const preview = page.getByTestId("assembly-preview");
  await expect(preview).toBeVisible({ timeout: 180_000 });
  await expect(preview).toContainText("prévia incompleta");
  await expect(preview).toContainText(/áudio 69,4 s/);
  await shot(page, "54-montagem-previa-incompleta", true);

  await page.getByRole("button", { name: "Montar pacote CapCut" }).click();
  const capcut = page.getByTestId("assembly-capcut");
  await expect(capcut).toContainText("pacote CapCut (prévia incompleta)");
  const download = page.waitForEvent("download");
  await capcut.getByRole("link", { name: /Baixar capcut-/ }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/^capcut-.*-previa-incompleta-[0-9a-f]{8}\.zip$/);
  const folder = join(DATA, "capcut-e2e");
  mkdirSync(folder, { recursive: true });
  const saved = join(folder, file.suggestedFilename());
  await file.saveAs(saved);

  await page.getByTestId("capcut-check-input").setInputFiles(saved);
  await expect(page.getByTestId("capcut-check")).toContainText("O pacote bate com o projeto.");
  await expect(page.getByTestId("capcut-check")).toContainText("12 bloco(s) conferido(s)");
  await audit(page, "montagem: prévia e pacote");
  await shot(page, "55-montagem-pacote-conferido", true);
  expect(problems).toEqual([]);
});
