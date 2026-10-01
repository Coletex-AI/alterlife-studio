import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Apoio comum aos testes de ponta a ponta: capturas de tela e auditoria de acessibilidade.
// Capturas de tela são gravadas só quando ALTERLIFE_CAPTURAS aponta para uma pasta.
const CAPTURAS = process.env.ALTERLIFE_CAPTURAS;

export async function shot(page: Page, name: string, fullPage = false) {
  if (!CAPTURAS) return;
  // A coluna do vídeo pode ter sido rolada pelo próprio teste: volta ao topo antes de fotografar.
  await page.evaluate(() => {
    const side = document.querySelector(".studio-side");
    if (side) side.scrollTop = 0;
  });
  // Espera a busca do vídeo terminar e as miniaturas carregarem, para a captura mostrar o quadro certo.
  await page
    .waitForFunction(() => {
      const video = document.querySelector("video");
      const images = [...document.images].filter((img) => img.loading !== "lazy" || img.getBoundingClientRect().top < innerHeight);
      const settled = !video || video.error !== null || (!video.seeking && video.readyState >= 2);
      return settled && images.every((img) => img.complete);
    }, null, { timeout: 15_000 })
    .catch(() => undefined);
  await page.waitForTimeout(200); // transições curtas (≤180 ms) terminam
  await page.screenshot({ path: `${CAPTURAS}/${name}.png`, fullPage });
}

/** Auditoria axe-core (WCAG 2.2 A/AA): nenhuma violação séria ou crítica. */
export async function audit(page: Page, label: string) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const blocking = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  const others = results.violations.filter((v) => !blocking.includes(v));
  test.info().annotations.push({
    type: `axe: ${label}`,
    description:
      `${blocking.length} sérias/críticas; ${others.length} menores` +
      (others.length ? ` (${others.map((v) => `${v.id}/${v.impact}`).join(", ")})` : ""),
  });
  expect(blocking.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
}

/** Junta erros de página e do console para conferir no fim do teste. */
export function watchProblems(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(`pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console: ${message.text().slice(0, 300)}`);
  });
  return problems;
}
