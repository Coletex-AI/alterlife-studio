import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Fluxo crítico da etapa 1 no navegador real, contra o servidor real e o piloto real,
// com auditoria de acessibilidade (axe-core) nos dois temas.
// Capturas de tela são gravadas só quando ALTERLIFE_CAPTURAS aponta para uma pasta.
const CAPTURAS = process.env.ALTERLIFE_CAPTURAS;

async function shot(page: Page, name: string, fullPage = false) {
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
async function audit(page: Page, label: string) {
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

const blocks = (page: Page) => page.getByRole("listbox", { name: "Blocos do storyboard" }).getByRole("option");

async function videoState(page: Page) {
  return page.getByTestId("player-video").evaluate((element) => {
    const video = element as HTMLVideoElement;
    return { time: video.currentTime, ready: video.readyState, width: video.videoWidth, seeking: video.seeking };
  });
}

test("importar o piloto pelo assistente, revisar, aprovar, desatualizar e persistir", async ({ page, request }) => {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(`pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console: ${message.text().slice(0, 300)}`);
  });

  // 1. Projetos vazio: um caminho claro para começar, com o piloto encontrado.
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Comece pelo piloto" })).toBeVisible();
  await expect(page.getByText("69,4 s · 12 blocos · 31 falas · 35 frames")).toBeVisible();
  await audit(page, "projetos vazio (escuro)");
  await shot(page, "01-projetos-vazio");

  // 2. Assistente: origem → como importar → confirmar → pronto.
  await page.getByRole("link", { name: "Importar o piloto" }).click();
  await expect(page.getByRole("heading", { name: "De onde vem o projeto?" })).toBeVisible();
  await expect(page.getByRole("radio", { name: /Pacote “piloto”/ })).toBeChecked();
  await audit(page, "novo projeto: origem");
  await shot(page, "02-novo-projeto-origem");
  await page.getByRole("button", { name: "Continuar" }).click();
  await expect(page.getByRole("heading", { name: "Como trazer os arquivos?" })).toBeVisible();
  await expect(page.getByRole("radio", { name: /Copiar para o estúdio/ })).toBeChecked();
  await shot(page, "03-novo-projeto-modo");
  await page.getByRole("button", { name: "Continuar" }).click();
  await expect(page.getByRole("heading", { name: "Confirme a importação" })).toBeVisible();
  await audit(page, "novo projeto: confirmar");
  await shot(page, "04-novo-projeto-confirmar");
  await page.getByRole("button", { name: "Importar", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Projeto pronto para revisão" })).toBeVisible();
  await expect(page.getByText("SHA-256 do vídeo confere com o declarado.")).toBeVisible();
  await shot(page, "05-novo-projeto-pronto");
  await page.getByRole("button", { name: "Abrir estúdio" }).click();

  // 3. Estúdio com 12 blocos, 31 falas, 35 frames e duração 69,4 s.
  await expect(blocks(page)).toHaveCount(12);
  await expect(page.getByText(/69,4 s · 9:16 · en · 12 blocos · 31 falas · 35 frames/)).toBeVisible();
  await expect(page.getByText(/12 blocos aproximados · 31 falas automáticas · 35 frames observados/)).toBeVisible();
  await expect(page.getByRole("tab", { name: "Storyboard 12 pendentes" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Legenda da linha do tempo" })).toContainText("Fala que atravessa o limite entre dois blocos");

  // 4. Reprodução real: se o navegador não tocar o original (HEVC), gera a cópia de compatibilidade pelo botão.
  const codecPanel = page.getByTestId("codec-panel");
  const outcome = await Promise.race([
    codecPanel.waitFor({ timeout: 20_000 }).then(() => "codec" as const),
    page
      .waitForFunction(() => {
        const video = document.querySelector("video");
        return video !== null && video.readyState >= 1 && video.videoWidth > 0;
      }, null, { timeout: 20_000 })
      .then(() => "original" as const),
  ]);
  test.info().annotations.push({ type: "reprodução", description: outcome === "codec" ? "original não tocou; cópia gerada" : "original tocou" });
  if (outcome === "codec") {
    await shot(page, "06-codec-sem-reproducao");
    await codecPanel.getByRole("button", { name: /Gerar cópia/ }).first().click();
    await expect(page.getByTestId("compat-active")).toBeVisible({ timeout: 180_000 });
  }
  await expect.poll(async () => (await videoState(page)).width, { timeout: 30_000 }).toBe(576);
  // O vídeo cabe inteiro no quadro (os controles nativos ficam visíveis).
  const fits = await page.evaluate(() => {
    const frame = document.querySelector(".player__frame")!.getBoundingClientRect();
    const video = document.querySelector("video")!.getBoundingClientRect();
    return video.height <= frame.height + 1 && video.bottom <= frame.bottom + 1;
  });
  expect(fits).toBe(true);

  // 5. Clicar no bloco 06 busca o início do intervalo (31,00–36,70 s).
  await page.getByTestId("block-item-6").click();
  await expect.poll(async () => {
    const state = await videoState(page);
    return !state.seeking && state.time >= 31 && state.time < 36.7;
  }).toBe(true);
  await page.getByRole("button", { name: /Tocar bloco 06/ }).click();
  await expect.poll(async () => (await videoState(page)).time, { timeout: 10_000 }).toBeGreaterThan(31.3);
  await page.getByTestId("player-video").evaluate((element) => (element as HTMLVideoElement).pause());
  await expect(page.getByTestId("current-caption")).toContainText("Bloco 06");
  await audit(page, "estúdio (escuro)");

  // 6. Editar, salvar, aprovar e editar de novo: a aprovação fica desatualizada.
  const panel = page.getByRole("region", { name: "Bloco 06" });
  await panel.getByLabel(/Visual observado/).fill("O 7 verte o conteúdo do frasco em um copo; rótulo WEIGHT LOSS legível.");
  await expect(panel.getByText("Alterações não salvas")).toBeVisible();
  await expect(panel.getByText(/Salve ou descarte as alterações antes de decidir/)).toBeVisible();
  await shot(page, "07-alteracao-pendente");
  await panel.getByRole("button", { name: /Salvar/ }).click();
  await expect(panel.getByRole("heading", { name: /revisão 2/ })).toBeVisible();
  await expect(page.getByTestId("toasts")).toContainText("Bloco 06 salvo na revisão 2.");
  await expect(page.getByTestId("block-item-6").getByText("Rascunho")).toBeVisible();
  await panel.getByRole("button", { name: "Aprovar revisão 2" }).click();
  await expect(page.getByTestId("block-item-6").getByText("Aprovado")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Próximo pendente: bloco 07" })).toBeVisible();
  await panel.getByLabel("Título").fill("Preparo da bebida (revisado)");
  await panel.getByRole("button", { name: /Salvar/ }).click();
  await expect(page.getByTestId("block-item-6").getByText("Aprovação desatualizada")).toBeVisible();
  await expect(panel.getByText(/a revisão 2 foi aprovada, mas o conteúdo agora está na revisão 3/)).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, "08-aprovacao-desatualizada");

  // 7. Sair com alteração pendente pede confirmação (e cancelar mantém a edição).
  await panel.getByLabel("Título").fill("Título provisório");
  await page.getByRole("navigation", { name: "Principal" }).getByRole("link", { name: "Ambiente" }).click();
  const leave = page.getByRole("dialog", { name: "Sair sem salvar?" });
  await expect(leave).toBeVisible();
  await leave.getByRole("button", { name: "Continuar editando" }).click();
  await expect(panel.getByLabel("Título")).toHaveValue("Título provisório");
  await panel.getByRole("button", { name: "Descartar" }).click();
  await expect(panel.getByLabel("Título")).toHaveValue("Preparo da bebida (revisado)");

  // 8. Teclado: ↓ na lista seleciona o bloco seguinte e busca o início dele (36,70 s).
  await page.getByTestId("block-item-6").focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.getByTestId("block-item-7")).toHaveAttribute("aria-selected", "true");
  await expect.poll(async () => (await videoState(page)).time).toBeCloseTo(36.7, 1);
  await shot(page, "09-teclado-foco-visivel");

  // 9. Dividir pede confirmação num diálogo que explica o efeito (aqui, cancelado).
  const block7 = page.getByRole("region", { name: "Bloco 07" });
  await block7.getByRole("button", { name: "Dividir bloco" }).click();
  const splitDialog = page.getByRole("dialog");
  await expect(splitDialog).toContainText("Nada é apagado: o histórico guarda a versão anterior.");
  await audit(page, "diálogo de confirmação");
  await shot(page, "10-dialogo-confirmacao");
  await splitDialog.getByRole("button", { name: "Cancelar" }).click();
  await expect(blocks(page)).toHaveCount(12);

  // 10. Transcrição: cada fala uma vez; editar uma fala; filtrar por estado.
  await page.getByRole("tab", { name: /Transcrição/ }).click();
  await expect(page.locator("tbody tr")).toHaveCount(31);
  await expect(page.getByText("Skinnier than me.", { exact: true })).toHaveCount(1);
  const row = page.getByTestId("segment-row-6");
  await row.getByRole("button", { name: "Editar fala 06" }).click();
  await row.getByLabel("Texto da fala").fill("I've got a great idea to become rich.");
  await row.getByLabel("Quem fala").fill("7");
  await row.getByRole("button", { name: "Salvar" }).click();
  await expect(row).toContainText("I've got a great idea to become rich.");
  await page.getByRole("group", { name: "Filtrar falas por estado" }).getByRole("button", { name: /Precisam revisar 30/ }).click();
  await expect(page.locator("tbody tr")).toHaveCount(30);
  await audit(page, "transcrição (escuro)");
  await shot(page, "11-transcricao");
  await page.getByRole("group", { name: "Filtrar falas por estado" }).getByRole("button", { name: /Todas 31/ }).click();

  // 11. Histórico do projeto registra importação, edições e decisão.
  await page.getByRole("tab", { name: /Histórico do projeto/ }).click();
  await expect(page.getByText(/Pacote importado \(cópia\): 12 blocos, 31 falas, 35 frames\./)).toBeVisible();
  await expect(page.getByText(/\(rev 2\) aprovado por/)).toBeVisible();
  await shot(page, "12-historico");

  // 12. Recarregar a página preserva tudo (o estado vive no banco local).
  await page.reload();
  await expect(blocks(page)).toHaveCount(12);
  await expect(page.getByTestId("block-item-6")).toContainText("Preparo da bebida (revisado)");
  await page.getByRole("tab", { name: /Transcrição/ }).click();
  await expect(page.getByTestId("segment-row-6")).toContainText("I've got a great idea to become rich.");

  // 13. SRT exportado: 31 falas, a que cruza o limite aparece uma vez, com o texto editado.
  const projectId = new URL(page.url()).hash.split("/").pop() as string;
  const srt = await (await request.get(`/api/projects/${projectId}/exports/transcript.srt`)).text();
  expect(srt.split(" --> ")).toHaveLength(32);
  expect(srt.split("Skinnier than me.")).toHaveLength(2);
  expect(srt).toContain("I've got a great idea to become rich.");

  // 14. Tema claro: mesma auditoria e capturas.
  await page.getByRole("tab", { name: /Storyboard/ }).click();
  await page.getByTestId("block-item-3").click();
  await page.getByRole("button", { name: "Tema claro" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.evaluate(() => window.scrollTo(0, 0));
  await audit(page, "estúdio (claro)");
  await shot(page, "13-estudio-claro");
  await page.getByRole("tab", { name: /Transcrição/ }).click();
  await audit(page, "transcrição (claro)");
  await shot(page, "14-transcricao-claro");
  await page.getByRole("navigation", { name: "Principal" }).getByRole("link", { name: "Projetos" }).click();
  await expect(page.getByTestId("project-card")).toContainText("Próximo passo:");
  await audit(page, "projetos (claro)");
  await shot(page, "15-projetos-claro");
  await page.getByRole("navigation", { name: "Principal" }).getByRole("link", { name: "Ambiente" }).click();
  await expect(page.getByRole("region", { name: "FFmpeg" })).toBeVisible();
  await audit(page, "ambiente (claro)");
  await shot(page, "16-ambiente-claro");
  await page.getByRole("button", { name: "Tema escuro" }).click();
  await audit(page, "ambiente (escuro)");
  await shot(page, "17-ambiente-escuro");

  // 15. Tamanhos: desktop, notebook e celular (consulta).
  await page.getByRole("navigation", { name: "Principal" }).getByRole("link", { name: "Projetos" }).click();
  await page.getByRole("button", { name: "Abrir estúdio" }).click();
  await expect(blocks(page)).toHaveCount(12);
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, "18-estudio-1920");
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, "19-estudio-1366");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(blocks(page)).toHaveCount(12);
  await audit(page, "estúdio no celular");
  await shot(page, "20-celular-390");

  expect(problems).toEqual([]);
});

test("pacote com caminho externo nunca vem do navegador: a API exige o ID descoberto", async ({ request }) => {
  const response = await request.post("/api/imports/pilot", { data: { package_id: "x", path: "../../segredo" } });
  expect(response.status()).toBe(422);
  const unknown = await request.post("/api/imports/pilot", { data: { package_id: "nao-existe" } });
  expect(unknown.status()).toBe(404);
});
