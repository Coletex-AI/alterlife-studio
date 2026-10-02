import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";
import { pilotWithApprovedPrompt, png } from "./producao-apoio";

// Etapa 5 (parte sem Windows) no navegador real, contra o servidor real e o piloto real: o pacote para o Flow leva
// só o prompt aprovado (nada é gerado), dois arquivos "gerados" (PNGs feitos aqui, não pelo Flow) voltam pelo
// prefixo e por escolha, a pessoa escolhe qual aprovar e rejeita o outro, que continua na lista.

const DATA = process.env.ALTERLIFE_E2E_DATA!;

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
