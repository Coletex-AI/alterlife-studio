import { expect, test, type Page } from "@playwright/test";

// Fluxo crítico da etapa 1 no navegador real, contra o servidor real e o piloto real.
// Capturas de tela são gravadas só quando ALTERLIFE_CAPTURAS aponta para uma pasta.
const CAPTURAS = process.env.ALTERLIFE_CAPTURAS;

async function shot(page: Page, name: string, fullPage = false) {
  if (!CAPTURAS) return;
  // Espera a busca do vídeo terminar e as miniaturas carregarem, para a captura mostrar o quadro certo.
  await page
    .waitForFunction(() => {
      const video = document.querySelector("video");
      const images = [...document.images].filter((img) => img.loading !== "lazy" || img.getBoundingClientRect().top < innerHeight);
      const settled = !video || video.error !== null || (!video.seeking && video.readyState >= 2);
      return settled && images.every((img) => img.complete);
    }, null, { timeout: 15_000 })
    .catch(() => undefined);
  await page.screenshot({ path: `${CAPTURAS}/${name}.png`, fullPage });
}

const blocks = (page: Page) => page.getByRole("listbox", { name: "Blocos do storyboard" }).getByRole("option");

async function videoState(page: Page) {
  return page.getByTestId("player-video").evaluate((element) => {
    const video = element as HTMLVideoElement;
    return { time: video.currentTime, ready: video.readyState, width: video.videoWidth, seeking: video.seeking };
  });
}

test("importar o piloto, reproduzir, buscar, editar, aprovar, desatualizar e persistir", async ({ page, request }) => {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));

  // 1. Projetos vazio → importar o pacote incluído (modo cópia, padrão).
  await page.goto("/");
  await expect(page.getByText("Nenhum projeto ainda.")).toBeVisible();
  await expect(page.getByText(/69,4 s · 12 blocos · 31 falas · 35 frames/)).toBeVisible();
  await shot(page, "01-projetos-vazio");
  await page.getByRole("button", { name: "Importar pacote" }).click();
  await expect(page.getByText("Importação concluída.")).toBeVisible();
  await expect(page.getByText("SHA-256 do vídeo confere com o declarado.")).toBeVisible();
  await shot(page, "02-importacao-concluida");
  await page.getByRole("button", { name: "Abrir projeto" }).click();

  // 2. Workbench com 12 blocos, 31 falas, 35 frames e duração 69,4 s.
  await expect(blocks(page)).toHaveCount(12);
  await expect(page.getByText(/69,4 s · 12 blocos · 31 falas · 35 frames/)).toBeVisible();
  await expect(page.getByText(/12 blocos aproximados · 31 falas automáticas · 35 frames observados/)).toBeVisible();

  // 3. Reprodução real: se o navegador não tocar o original (HEVC), gera a cópia de compatibilidade pelo botão.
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
    await shot(page, "03-codec-sem-reproducao");
    await codecPanel.getByRole("button", { name: /Gerar cópia/ }).first().click();
    await expect(page.getByTestId("compat-active")).toBeVisible({ timeout: 180_000 });
  }
  await expect.poll(async () => (await videoState(page)).width, { timeout: 30_000 }).toBe(576);

  // 4. Clicar no bloco 06 busca o início do intervalo (31,00–36,70 s).
  await page.getByTestId("block-item-6").click();
  await expect.poll(async () => {
    const state = await videoState(page);
    return !state.seeking && state.time >= 31 && state.time < 36.7;
  }).toBe(true);
  await page.getByRole("button", { name: /Tocar bloco 06/ }).click();
  await expect.poll(async () => (await videoState(page)).time, { timeout: 10_000 }).toBeGreaterThan(31.3);
  await page.getByTestId("player-video").evaluate((element) => (element as HTMLVideoElement).pause());
  await expect(page.getByTestId("current-caption")).toContainText("Bloco 06");

  // 5. Editar, salvar, aprovar e editar de novo: a aprovação fica desatualizada.
  const details = page.getByRole("form", { name: "Bloco 06" });
  await details.getByLabel(/Visual observado/).fill("O 7 verte o conteúdo do frasco em um copo; rótulo WEIGHT LOSS legível.");
  await expect(details.getByText("● Alterações não salvas")).toBeVisible();
  await details.getByRole("button", { name: /Salvar/ }).click();
  await expect(details.getByRole("heading", { name: /revisão 2/ })).toBeVisible();
  await expect(page.getByTestId("block-item-6").getByText("Rascunho")).toBeVisible();
  await details.getByRole("button", { name: "✓ Aprovar revisão 2" }).click();
  await expect(page.getByTestId("block-item-6").getByText("Aprovado")).toBeVisible();
  await details.getByLabel("Título").fill("Preparo da bebida (revisado)");
  await details.getByRole("button", { name: /Salvar/ }).click();
  await expect(page.getByTestId("block-item-6").getByText("Aprovação desatualizada")).toBeVisible();
  await expect(details.getByText(/a revisão 2 foi aprovada, mas o conteúdo agora está na revisão 3/)).toBeVisible();
  await page.getByTestId("block-item-6").scrollIntoViewIfNeeded();
  await shot(page, "04-bloco-aprovacao-desatualizada");

  // 6. Teclado: ↓ na lista seleciona o bloco seguinte e busca o início dele (36,70 s).
  await page.getByTestId("block-item-6").focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.getByTestId("block-item-7")).toHaveAttribute("aria-selected", "true");
  await expect.poll(async () => (await videoState(page)).time).toBeCloseTo(36.7, 1);
  await shot(page, "05-teclado-foco-visivel");

  // 7. Transcrição: cada fala uma vez; editar uma fala.
  await page.getByRole("tab", { name: "Transcrição" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(31);
  await expect(page.getByText("Skinnier than me.", { exact: true })).toHaveCount(1);
  const row = page.getByTestId("segment-row-6");
  await row.getByRole("button", { name: "Editar" }).click();
  await row.getByLabel("Texto da fala").fill("I've got a great idea to become rich.");
  await row.getByLabel("Quem fala").fill("7");
  await row.getByRole("button", { name: "Salvar" }).click();
  await expect(row).toContainText("I've got a great idea to become rich.");
  await shot(page, "06-transcricao");

  // 8. Histórico do projeto registra importação, edições e decisão.
  await page.getByRole("tab", { name: "Histórico do projeto" }).click();
  await expect(page.getByText(/Pacote importado \(cópia\): 12 blocos, 31 falas, 35 frames\./)).toBeVisible();
  await expect(page.getByText(/\(rev 2\) aprovado por/)).toBeVisible();
  await shot(page, "07-historico");

  // 9. Recarregar a página preserva tudo (o estado vive no banco local).
  await page.reload();
  await expect(blocks(page)).toHaveCount(12);
  await expect(page.getByTestId("block-item-6")).toContainText("Preparo da bebida (revisado)");
  await page.getByRole("tab", { name: "Transcrição" }).click();
  await expect(page.getByTestId("segment-row-6")).toContainText("I've got a great idea to become rich.");

  // 10. SRT exportado: 31 falas, a que cruza o limite aparece uma vez, com o texto editado.
  const projectId = new URL(page.url()).hash.split("/").pop() as string;
  const srt = await (await request.get(`/api/projects/${projectId}/exports/transcript.srt`)).text();
  expect(srt.split(" --> ")).toHaveLength(32);
  expect(srt.split("Skinnier than me.")).toHaveLength(2);
  expect(srt).toContain("I've got a great idea to become rich.");

  // 11. Capturas em outros tamanhos: desktop e celular (consulta).
  await page.getByRole("tab", { name: "Storyboard" }).click();
  await page.getByTestId("block-item-3").click();
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, "08-workbench-desktop-1920");
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, "09-workbench-notebook-1366");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(blocks(page)).toHaveCount(12);
  await shot(page, "10-celular-390");

  expect(problems).toEqual([]);
});

test("pacote com caminho externo nunca vem do navegador: a API exige o ID descoberto", async ({ request }) => {
  const response = await request.post("/api/imports/pilot", { data: { package_id: "x", path: "../../segredo" } });
  expect(response.status()).toBe(422);
  const unknown = await request.post("/api/imports/pilot", { data: { package_id: "nao-existe" } });
  expect(unknown.status()).toBe(404);
});
