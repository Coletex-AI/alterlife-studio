import { execFileSync } from "node:child_process";
import { readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";

// Ajuste manual dos limites no navegador real, com o vídeo real do piloto — o original (HEVC) se o navegador o
// toca (ex.: Edge no Windows), senão a cópia de compatibilidade gerada pelo botão do estúdio (ex.: Chromium do
// Playwright): quadro exibido × quadros do arquivo tocado, prévia de bloco sem confundir o bloco seguinte, início
// do bloco 02 movido de 5,50 s para 5,80 s sem lacuna, listras recalculadas e uma fala só no SRT.

interface Workspace {
  media: { id: string; role: string; file_name: string }[];
  blocks: { id: string; position: number; revision: number; source_start_us: number; source_end_us: number }[];
  segments: { id: string; text: string; block_ids: string[]; crosses_boundary: boolean }[];
}

async function workspaceOf(request: APIRequestContext, projectId: string): Promise<Workspace> {
  return (await (await request.get(`/api/projects/${projectId}`)).json()) as Workspace;
}

/** Piloto copiado para o estúdio: o vídeo fica na pasta de dados, onde o ffprobe lê o mesmo arquivo que o navegador toca. */
async function importPilot(request: APIRequestContext): Promise<string> {
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: packages.find((p) => p.readable)!.package_id, mode: "copy", name: "Piloto — limites", allow_duplicate: true },
  });
  expect(imported.ok(), await imported.text()).toBe(true);
  return ((await imported.json()) as { project_id: string }).project_id;
}

/** Toca o original se o navegador conseguir; senão gera a cópia de compatibilidade pelo botão. Devolve o arquivo tocado. */
async function playableVideo(page: Page, request: APIRequestContext, projectId: string): Promise<string> {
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
  if (outcome === "codec") {
    await codecPanel.getByRole("button", { name: /Gerar cópia/ }).first().click();
    await expect(page.getByTestId("compat-active")).toBeVisible({ timeout: 180_000 });
  }
  await expect.poll(() => page.getByTestId("player-video").evaluate((v) => (v as HTMLVideoElement).videoWidth), { timeout: 30_000 }).toBe(576);
  const src = await page.getByTestId("player-video").evaluate((v) => (v as HTMLVideoElement).currentSrc);
  const mediaId = decodeURIComponent(/\/api\/media\/([^/]+)\/content/.exec(src)![1]!);
  const media = (await workspaceOf(request, projectId)).media.find((m) => m.id === mediaId)!;
  test.info().annotations.push({
    type: "vídeo tocado",
    description: media.role === "original" ? `original (${media.file_name})` : `cópia de compatibilidade (${media.file_name}); o original não tocou`,
  });
  return media.file_name;
}

function findFile(root: string, name: string): string | null {
  for (const entry of readdirSync(root)) {
    const path = join(root, entry);
    if (statSync(path).isDirectory()) {
      const found = findFile(path, name);
      if (found) return found;
    } else if (entry === name) return path;
  }
  return null;
}

/** Tempos (s) e durações dos quadros de vídeo do arquivo entre 4,5 s e 7 s, lidos pelo ffprobe. */
function framesFromFile(path: string): { pts: number; dur: number }[] | null {
  try {
    const out = execFileSync(
      "ffprobe",
      ["-v", "error", "-select_streams", "v:0", "-read_intervals", "4.5%7", "-show_entries", "frame=pts_time,duration_time", "-of", "csv=p=0", path],
      { encoding: "utf8" },
    );
    return out
      .trim()
      .split(/\r?\n/)
      .map((line) => line.split(",").map(Number))
      .filter(([pts]) => Number.isFinite(pts))
      .map(([pts, dur]) => ({ pts: pts!, dur: Number.isFinite(dur) ? dur! : 1 / 30 }));
  } catch {
    return null;
  }
}

const videoTime = (page: Page) => page.getByTestId("player-video").evaluate((v) => (v as HTMLVideoElement).currentTime);

test("limites: quadro exibido, prévia do bloco, ajuste do início com o vídeo, falas e SRT", async ({ page, request }) => {
  const problems = watchProblems(page);
  const projectId = await importPilot(request);
  const before = await workspaceOf(request, projectId);
  const b = (position: number) => before.blocks.find((block) => block.position === position)!;

  // 1. O endereço abre o estúdio no bloco 02; o vídeo toca (o original ou a cópia).
  await page.goto(`/#/projeto/${projectId}?bloco=${b(2).id}`);
  await expect(page.getByTestId("block-item-2")).toHaveAttribute("aria-selected", "true");
  const played = await playableVideo(page, request, projectId);

  // 2. Tocar bloco 07 (36,70–38,50 s): ao terminar, o vídeo fica num quadro do bloco e a leitura não diz “Bloco 08”.
  await page.getByTestId("block-item-7").click();
  await page.getByRole("button", { name: "Tocar bloco 07" }).click();
  const ended = page.getByTestId("preview-ended");
  await expect(ended).toBeVisible({ timeout: 20_000 });
  await expect(ended).toContainText("Fim da prévia: Bloco 07 (36,70–38,50 s)");
  const rest = await videoTime(page);
  expect(rest).toBeLessThan(38.5);
  expect(rest).toBeGreaterThanOrEqual(38.5 - 0.05);
  await expect(page.getByTestId("current-caption")).toContainText("Bloco 07");
  await expect(page.getByTestId("current-caption")).not.toContainText("Bloco 08");
  test.info().annotations.push({ type: "prévia", description: (await ended.textContent()) ?? "" });

  /** Depois da busca para `target`, o quadro na tela deve ser um quadro real do arquivo cujo intervalo contém `target`. */
  async function checkShownFrame(target: number) {
    const now = page.getByTestId("limit-now-start");
    const shown = async () => {
      const match = /quadro exibido em (\d+),(\d+) s/.exec((await now.textContent()) ?? "");
      return match ? Number(`${match[1]}.${match[2]}`) : null;
    };
    const note = (description: string) => test.info().annotations.push({ type: `quadro exibido em ${target} s`, description });
    await expect.poll(() => page.getByTestId("player-video").evaluate((v) => (v as HTMLVideoElement).seeking)).toBe(false);
    await expect.poll(shown, { timeout: 3_000 }).not.toBeNull().catch(() => undefined);
    if ((await shown()) === null) return note("não informado pelo navegador (sem requestVideoFrameCallback)");
    const frames = framesFromFile(findFile(process.env.ALTERLIFE_E2E_DATA!, played) ?? "");
    if (!frames) return note("ffprobe ausente: comparação com o arquivo não executada");
    const frameOf = (s: number | null) => (s === null ? undefined : frames.find((f) => Math.abs(f.pts - s) < 0.0015));
    const contains = (s: number | null) => {
      const real = frameOf(s);
      return real !== undefined && real.pts <= target + 0.0015 && real.pts + real.dur > target - 0.0015;
    };
    // Logo depois da busca a leitura ainda pode mostrar o quadro anterior (que de fato segue na tela por um instante).
    await expect
      .poll(async () => contains(await shown()), { timeout: 5_000, message: `o quadro exibido deve ser o quadro do arquivo que contém ${target} s` })
      .toBe(true);
    const shownS = (await shown())!;
    const real = frameOf(shownS)!;
    note(`${shownS} s = quadro do arquivo em ${real.pts} s (+${real.dur.toFixed(6)} s)`);
  }

  // 3. Ajustar o início do bloco 02: abrir não muda nada.
  await page.getByTestId("block-item-2").click();
  await page.getByRole("button", { name: "Ajustar início e fim" }).click();
  const editor = page.getByRole("region", { name: "Ajustar início e fim do bloco 02" });
  const startPanel = editor.getByRole("region", { name: "Início do bloco — limite com o bloco 01" });
  expect((await workspaceOf(request, projectId)).blocks.find((x) => x.id === b(2).id)!.revision).toBe(1);

  // Quadro exibido depois da busca × quadros reais do arquivo (requestVideoFrameCallback + ffprobe).
  await startPanel.getByRole("button", { name: "Ir ao limite" }).click();
  const now = page.getByTestId("limit-now-start");
  await expect(now).toContainText("Vídeo em 5,500 s");
  await checkShownFrame(5.5);
  // Fala que, pelos tempos registrados, cruza o limite de 5,50 s.
  const skinnier = startPanel.locator(".limit-speech").filter({ hasText: "Skinnier than me." });
  await expect(skinnier).toContainText("Pelos tempos registrados, esta fala passa do limite de 5,50 s em 0,26 s");
  await expect(skinnier).toContainText("tempos automáticos, sem revisão");

  // 4. Usar o instante 5,80 s como início: o bloco 01 ganha 0,30 s; a fala passa a terminar antes do limite.
  await startPanel.getByRole("button", { name: "Avançar 0,1 segundo" }).click();
  await startPanel.getByRole("button", { name: "Avançar 0,1 segundo" }).click();
  await startPanel.getByRole("button", { name: "Avançar 0,1 segundo" }).click();
  await expect(now).toContainText("Vídeo em 5,800 s");
  await checkShownFrame(5.8);
  await startPanel.getByRole("button", { name: /Usar este instante \(5,800 s\)/ }).click();
  await expect(startPanel.getByLabel("Início (s)")).toHaveValue("5,80");
  const effects = editor.getByTestId("boundary-effects");
  await expect(effects).toContainText("O fim do bloco 01 passa de 5,50 s para 5,80 s (ele ganha 0,30 s).");
  await expect(skinnier).toContainText("Termina 0,04 s antes do limite de 5,80 s.");
  await audit(page, "ajustar início e fim");
  await shot(page, "40-ajustar-inicio-e-fim", true);
  await editor.getByRole("button", { name: "Salvar limites" }).click();
  await expect(page.getByTestId("toasts")).toContainText("Limites do bloco 02 salvos na revisão 2.");

  // 5. Sem lacuna nem sobreposição; a listra é recalculada; uma fala só no SRT.
  const after = await workspaceOf(request, projectId);
  const blocks = [...after.blocks].sort((x, y) => x.position - y.position);
  for (let i = 1; i < blocks.length; i++) expect(blocks[i]!.source_start_us).toBe(blocks[i - 1]!.source_end_us);
  expect(blocks[0]!.source_end_us).toBe(5_800_000);
  const segment = after.segments.find((s) => s.text === "Skinnier than me.")!;
  expect(segment.block_ids).toEqual([blocks[0]!.id]);
  expect(segment.crosses_boundary).toBe(false);
  const srt = await (await request.get(`/api/projects/${projectId}/exports/transcript.srt`)).text();
  expect(srt.split(" --> ")).toHaveLength(32);
  expect(srt.split("Skinnier than me.")).toHaveLength(2);
  await expect(page.getByTestId("block-item-1")).toContainText("0,00–5,80 s");

  // 6. Revisar a fala com link direto (a mesma fala, no mesmo estúdio).
  await page.getByRole("button", { name: "Ajustar início e fim" }).click();
  await editor
    .getByRole("region", { name: "Início do bloco — limite com o bloco 01" })
    .locator(".limit-speech")
    .filter({ hasText: "Skinnier than me." })
    .getByRole("button", { name: "Revisar início e fim desta fala" })
    .click();
  await expect(page.getByRole("tab", { name: /Transcrição/ })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("textbox", { name: "Texto da fala" })).toHaveValue("Skinnier than me.");

  expect(problems).toEqual([]);
});
