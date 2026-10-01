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
  // Página inteira: imagens com carregamento preguiçoso fora da janela nunca carregariam (sairiam pretas na captura).
  if (fullPage) {
    await page.evaluate(() => {
      for (const img of document.images) if (img.loading === "lazy") img.loading = "eager";
    });
  }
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

/**
 * Espera a renderização estabilizar: fontes carregadas e nenhuma transição ou animação finita em curso.
 * O axe mede as cores calculadas no instante: no meio de uma transição de cor (troca de tema, hover, botão que
 * muda de estado) ele acusa contraste baixo que não existe na tela parada (medido: 2,29:1 e 1,02:1 logo após trocar
 * o tema; 0 violações depois). Esperar não relaxa a regra: a auditoria continua sobre a tela real.
 */
export async function settle(page: Page) {
  await page.evaluate(async () => {
    await document.fonts.ready;
    const deadline = Date.now() + 5_000;
    for (;;) {
      const running = document
        .getAnimations()
        .filter((a) => a.playState === "running" && Number.isFinite(Number(a.effect?.getComputedTiming().endTime)));
      if (running.length === 0 || Date.now() > deadline) break;
      await Promise.race([Promise.all(running.map((a) => a.finished.catch(() => undefined))), new Promise((r) => setTimeout(r, 500))]);
    }
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  });
}

interface ContrastEvidence {
  target: string;
  axe: unknown;
  page: unknown;
}

/** O que o axe mediu e o estado do elemento, para entender uma violação de contraste (ex.: só no Edge do Windows). */
async function contrastEvidence(page: Page, nodes: { target: unknown[]; any: { data?: unknown }[] }[]): Promise<ContrastEvidence[]> {
  const evidence: ContrastEvidence[] = [];
  for (const node of nodes) {
    const selector = node.target.map(String).join(" ");
    const state = await page
      .evaluate((sel) => {
        const element = document.querySelector(sel);
        if (!element) return { found: false };
        const chain: string[] = [];
        let running = 0;
        for (let el: Element | null = element; el && chain.length < 4; el = el.parentElement) {
          const cs = getComputedStyle(el);
          running += el.getAnimations().filter((a) => a.playState === "running").length;
          chain.push(`${el.tagName.toLowerCase()}.${[...el.classList].join(".")} color=${cs.color} bg=${cs.backgroundColor} opacity=${cs.opacity}`);
        }
        const rect = element.getBoundingClientRect();
        const parent = element.parentElement?.getBoundingClientRect();
        return {
          found: true,
          text: element.textContent?.trim().slice(0, 60),
          chain,
          runningAnimationsInChain: running,
          runningAnimationsInDocument: document.getAnimations().filter((a) => a.playState === "running").length,
          hover: element.matches(":hover") || !!element.parentElement?.matches(":hover"),
          focus: document.activeElement?.tagName ?? null,
          rect: [Math.round(rect.x), Math.round(rect.y), Math.round(rect.width), Math.round(rect.height)],
          outsideParent: parent ? rect.right > parent.right + 0.5 || rect.left < parent.left - 0.5 : false,
          theme: document.documentElement.dataset.theme,
          dpr: devicePixelRatio,
          viewport: [innerWidth, innerHeight],
          userAgent: navigator.userAgent,
        };
      }, selector)
      .catch((error: Error) => ({ error: error.message }));
    evidence.push({ target: selector, axe: node.any.map((check) => check.data ?? null), page: state });
  }
  return evidence;
}

/** Auditoria axe-core (WCAG 2.2 A/AA) sobre a tela estável: nenhuma violação séria ou crítica. */
export async function audit(page: Page, label: string) {
  await settle(page);
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const blocking = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  const others = results.violations.filter((v) => !blocking.includes(v));
  // Contraste que o axe não conseguiu decidir (ex.: texto sobre degradê) não conta como violação, mas fica registrado.
  const reasons = new Map<string, number>();
  for (const v of results.incomplete.filter((item) => item.id === "color-contrast")) {
    for (const n of v.nodes) {
      const key = n.any.map((c) => (c.data as { messageKey?: string } | null)?.messageKey ?? "?").join(",");
      reasons.set(key, (reasons.get(key) ?? 0) + 1);
    }
  }
  const undecided = [...reasons].map(([reason, count]) => `${reason}: ${count}`);
  test.info().annotations.push({
    type: `axe: ${label}`,
    description:
      `${blocking.length} sérias/críticas; ${others.length} menores` +
      (others.length ? ` (${others.map((v) => `${v.id}/${v.impact}`).join(", ")})` : "") +
      (undecided.length ? `; contraste não decidido pelo axe (por motivo): ${undecided.join(", ")}` : ""),
  });
  const contrast = blocking.find((v) => v.id === "color-contrast");
  let details: ContrastEvidence[] = [];
  if (contrast) {
    details = await contrastEvidence(page, contrast.nodes as never);
    await test.info().attach(`contraste-${label}.json`, { body: JSON.stringify(details, null, 2), contentType: "application/json" });
    await test.info().attach(`contraste-${label}.png`, { body: await page.screenshot(), contentType: "image/png" });
  }
  expect(
    blocking.map((v) => {
      const nodes = v.nodes.map((n) => {
        const data = n.any[0]?.data as { fgColor?: string; bgColor?: string; contrastRatio?: number } | undefined;
        const measured = v.id === "color-contrast" && data ? ` [texto ${data.fgColor} sobre ${data.bgColor}: ${data.contrastRatio}:1]` : "";
        return `${n.target.join(" ")}${measured}`;
      });
      return `${v.id} (${v.impact}): ${nodes.join(" | ")}`;
    }),
    details.length ? `evidência anexada (contraste-${label}.json): ${JSON.stringify(details)}` : undefined,
  ).toEqual([]);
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
