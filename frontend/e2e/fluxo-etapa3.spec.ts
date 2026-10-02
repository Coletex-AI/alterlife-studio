import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";
import { videosDir } from "./ferramentas-simuladas";

// Etapa 3 no navegador real, com o servidor real: vídeo do computador e link público viram projetos analisados
// (FFmpeg e ffprobe reais), a página Análise mostra limites com evidência, frames e pontos de atenção, e a
// reanálise do piloto vira uma proposta comparada com o projeto. vTower e TVideo aqui são SIMULADOS
// (e2e/ferramentas-simuladas.ts): a transcrição real só roda no computador do usuário.

const DATA = process.env.ALTERLIFE_E2E_DATA!;

function hasFfmpeg(): boolean {
  try {
    execFileSync("ffmpeg", ["-hide_banner", "-version"], { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

/** Vídeo sintético de 9 s: três cenas (cortes em 3 s e 6 s) e tom nos trechos de "fala". */
function makeVideo(path: string, sources: string[]): string {
  if (existsSync(path)) return path;
  mkdirSync(join(path, ".."), { recursive: true });
  const size = "360x640";
  const inputs = sources.flatMap((src) => ["-f", "lavfi", "-t", "3", "-i", `${src}=size=${size}:rate=30`]);
  const chains = sources.map((_, i) => `[${i}:v]format=yuv420p,setsar=1[v${i}]`);
  chains.push(`${sources.map((_, i) => `[v${i}]`).join("")}concat=n=${sources.length}:v=1:a=0[v]`);
  chains.push(`[${sources.length}:a]volume='if(between(t,0.3,2.6)+between(t,3.4,5.5)+between(t,6.3,8.6),0.6,0)':eval=frame[a]`);
  execFileSync(
    "ffmpeg",
    ["-hide_banner", "-loglevel", "error", "-y", ...inputs, "-f", "lavfi", "-t", "9", "-i", "sine=frequency=330:sample_rate=16000",
     "-filter_complex", chains.join(";"), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
     "-c:a", "aac", "-b:a", "64k", path],  // fmt: skip
    { stdio: "ignore", timeout: 120_000 },
  );
  return path;
}

async function waitJobDone(page: Page) {
  const status = page.getByTestId("job-status").first();
  await expect(status).toHaveText(/Concluída|Falhou|Cancelada|Interrompida/, { timeout: 180_000 });
  await expect(status).toHaveText(/Concluída/);
}

test.beforeAll(() => {
  test.skip(!hasFfmpeg(), "precisa do FFmpeg no PATH para gerar os vídeos sintéticos");
  makeVideo(join(videosDir(DATA), "Cenas de teste.mp4"), ["testsrc2", "smptehdbars", "rgbtestsrc"]);
  makeVideo(join(videosDir(DATA), "link.mp4"), ["rgbtestsrc", "testsrc2", "smptehdbars"]);
});

test("vídeo do computador: envio, análise em segundo plano, Estúdio com rascunho e página Análise", async ({ page }) => {
  const problems = watchProblems(page);
  await page.goto("/#/novo");
  await page.getByRole("radio", { name: /Vídeo do computador/ }).check();
  await page.getByRole("button", { name: "Continuar" }).click();
  await page.getByTestId("video-file").setInputFiles(join(videosDir(DATA), "Cenas de teste.mp4"));
  await expect(page.getByLabel("Nome do projeto")).toHaveValue("Cenas de teste");
  await expect(page.getByText(/TVideo disponível/)).toBeVisible();
  await audit(page, "novo projeto: vídeo e análise");
  await shot(page, "41-novo-projeto-video", true);
  await page.getByRole("button", { name: "Continuar" }).click();
  await expect(page.getByRole("heading", { name: "Confirme o envio" })).toBeVisible();
  await page.getByRole("button", { name: "Enviar e analisar" }).click();
  await expect(page.getByRole("heading", { name: "Vídeo recebido: análise em andamento" })).toBeVisible({ timeout: 60_000 });
  await waitJobDone(page);
  const job = page.getByTestId("job-progress");
  await expect(job).toContainText("Transcrever as falas (TVideo)");
  await audit(page, "tarefa concluída");
  await shot(page, "42-analise-concluida", true);

  await job.getByRole("button", { name: "Abrir o projeto" }).click();
  const blocks = page.getByRole("listbox", { name: "Blocos do storyboard" }).getByRole("option");
  await expect(blocks.first()).toBeVisible();
  const blockCount = await blocks.count();
  expect(blockCount).toBeGreaterThanOrEqual(2);
  await expect(page.getByRole("tab", { name: /Transcrição/ })).toContainText("3");
  const projectId = /#\/projeto\/([0-9a-f-]{36})/.exec(page.url())![1]!;

  await page.getByRole("navigation", { name: "Páginas do projeto" }).getByRole("link", { name: /Análise/ }).click();
  const run = page.getByTestId("analysis-run");
  await expect(run).toContainText("Rascunho no projeto.");
  await expect(run.getByTestId("speech-summary")).toContainText("TVideo · Whisper base (configuração do TVideo)");
  await expect(run.getByTestId("speech-summary")).toContainText("sem tempo por palavra (a ferramenta não oferece)");
  await expect(run.getByTestId("analysis-points")).toContainText("Tempos por palavra indisponíveis");
  // Cabeçalho + um limite entre cada par de blocos.
  await expect(run.getByTestId("analysis-boundaries").getByRole("row")).toHaveCount(blockCount);
  const firstFrame = run.getByTestId("analysis-frames").getByRole("img").first();
  await expect(firstFrame).toBeVisible();
  await expect.poll(() => firstFrame.evaluate((img) => (img as HTMLImageElement).naturalWidth)).toBe(360);
  await audit(page, "análise: rascunho");
  await shot(page, "43-analise-rascunho", true);

  const point = run.getByTestId("analysis-points").getByRole("listitem").filter({ hasText: "Tempos por palavra indisponíveis" });
  await point.getByRole("button", { name: /Ir ao trecho/ }).click();
  await expect(page).toHaveURL(new RegExp(`#/projeto/${projectId}\\?bloco=`));
  await expect(page.getByRole("listbox", { name: "Blocos do storyboard" })).toBeVisible();
  expect(problems).toEqual([]);
});

test("link público pelo vTower (simulado): baixa, registra e analisa; login pedido é explicado", async ({ page, request }) => {
  const problems = watchProblems(page);
  await page.goto("/#/novo");
  await page.getByRole("radio", { name: /Link público/ }).check();
  await page.getByRole("button", { name: "Continuar" }).click();
  await expect(page.getByText(/vTower disponível/)).toBeVisible();
  await page.getByLabel("Link do vídeo").fill("https://www.exemplo.com/@autor/video/123");
  await page.getByRole("button", { name: "Continuar" }).click();
  await expect(page.getByText(/Se a plataforma pedir login ou cookies, o estúdio para e explica/)).toBeVisible();
  await audit(page, "novo projeto: link");
  await shot(page, "44-novo-projeto-link", true);
  await page.getByRole("button", { name: "Baixar e analisar" }).click();
  const job = page.getByTestId("job-progress");
  await expect(job).toContainText("Baixar o vídeo pelo vTower");
  await waitJobDone(page);
  await job.getByRole("button", { name: "Abrir o projeto" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Vídeo do link (simulado)");

  // Link que pede login: a tarefa falha com a explicação, sem contornar.
  const blocked = await request.post("/api/imports/url", { data: { url: "https://www.exemplo.com/login/video/9" } });
  expect(blocked.status()).toBe(202);
  const blockedId = ((await blocked.json()) as { id: string }).id;
  await expect
    .poll(async () => ((await (await request.get(`/api/jobs/${blockedId}`)).json()) as { status: string }).status, { timeout: 60_000 })
    .toBe("failed");
  await page.goto("/#/");
  const tasks = page.getByRole("region", { name: "Tarefas em andamento" });
  await expect(tasks.getByRole("alert")).toContainText("não contorna");
  await audit(page, "projetos com tarefa que falhou");
  await shot(page, "45-tarefa-login-pedido", true);
  expect(problems).toEqual([]);
});

test("piloto: reanálise vira proposta comparada; o Estúdio não muda", async ({ page, request }) => {
  const problems = watchProblems(page);
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: packages.find((p) => p.readable)!.package_id, mode: "link", name: "Piloto — reanálise", allow_duplicate: true },
  });
  const projectId = ((await imported.json()) as { project_id: string }).project_id;
  const before = await (await request.get(`/api/projects/${projectId}`)).json();

  await page.goto(`/#/projeto/${projectId}/analise`);
  await expect(page.getByText("Ainda não há análise deste vídeo.")).toBeVisible();
  await expect(page.getByRole("radio", { name: /Manter as falas atuais/ })).toBeChecked();
  await page.getByRole("button", { name: "Analisar", exact: true }).click();
  // Enquanto roda, a página mostra o progresso; ao terminar, o resultado aparece no lugar dele.
  await expect(page.getByTestId("job-progress")).toBeVisible();
  const run = page.getByTestId("analysis-run");
  await expect(run).toContainText("Proposta para comparar.", { timeout: 180_000 });
  await expect(page.getByTestId("toasts")).toContainText("Análise concluída");
  const comparison = run.getByTestId("comparison");
  await expect(comparison).toContainText("Sem referência humana");
  await expect(comparison.getByTestId("inspection")).toContainText("16,50 s");
  await audit(page, "análise: proposta do piloto");
  await shot(page, "46-analise-piloto-comparacao", true);

  const after = await (await request.get(`/api/projects/${projectId}`)).json();
  expect(after.blocks).toEqual(before.blocks);
  expect(after.segments).toEqual(before.segments);
  expect(problems).toEqual([]);
});

test("piloto: relatório comparativo respeita as aprovações reais e o riso vira anotação fora das falas", async ({ page, request }) => {
  const problems = watchProblems(page);
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: packages.find((p) => p.readable)!.package_id, mode: "link", name: "Piloto — relatório", allow_duplicate: true },
  });
  const projectId = ((await imported.json()) as { project_id: string }).project_id;
  const ws = (await (await request.get(`/api/projects/${projectId}`)).json()) as {
    segments: { id: string; revision: number }[];
    blocks: { id: string; revision: number }[];
  };
  // Só uma fala e um bloco aprovados: a referência é parcial e o resto não é exigido.
  for (const [type, item] of [["transcript_segment", ws.segments[0]!], ["storyboard_block", ws.blocks[1]!]] as const) {
    const response = await request.post("/api/approvals", { data: { subject_type: type, subject_id: item.id, subject_revision: item.revision } });
    expect(response.status()).toBe(200);
  }
  const analysis = await request.post(`/api/projects/${projectId}/analyses`, { data: { analysis: { transcription: "keep" } } });
  expect(analysis.status()).toBe(202);
  const jobId = ((await analysis.json()) as { id: string }).id;
  await expect
    .poll(async () => ((await (await request.get(`/api/jobs/${jobId}`)).json()) as { status: string }).status, { timeout: 180_000 })
    .toBe("succeeded");
  const before = await (await request.get(`/api/projects/${projectId}`)).json();

  await page.goto(`/#/projeto/${projectId}/analise`);
  const report = page.getByTestId("analysis-report");
  await expect(report).toContainText("Referência parcial");
  await expect(report).not.toContainText("Referência humana");
  await expect(report.getByTestId("report-verified")).toContainText("só o que está aprovado por humano");
  await expect(report.getByTestId("report-verified")).toContainText("bloco(s) aprovado(s)");
  await expect(report.getByTestId("report-verified")).toContainText("manteve as falas do projeto");
  await expect(report).toContainText("Tradução sob pedido: adiada formalmente");
  await report.scrollIntoViewIfNeeded();
  await audit(page, "análise: relatório comparativo do piloto");
  await shot(page, "48-relatorio-comparativo-piloto", true);
  const markdown = await request.get(`/api/projects/${projectId}/exports/relatorio-comparativo.md`);
  expect(markdown.status()).toBe(200);
  expect(await markdown.text()).toContain("### Precisão conferida");

  // Estúdio › Sons: o riso perto de 16 s marcado à mão, fora das falas.
  await page.goto(`/#/projeto/${projectId}`);
  await page.getByRole("tab", { name: /Sons/ }).click();
  const sounds = page.getByTestId("sounds");
  await expect(sounds).toContainText("separados da transcrição");
  await sounds.getByRole("button", { name: "Trazer sugestões da última análise" }).click();
  await expect(page.getByTestId("toasts")).toContainText(/sugest|pista/);
  await sounds.getByRole("button", { name: "Marcar um som" }).click();
  const form = page.getByRole("form", { name: "Marcar um som" });
  await form.getByLabel("Início (s)").fill("15,6");
  await form.getByLabel("Fim (s)").fill("16,4");
  await form.getByLabel("Nota (opcional)").fill("riso de fundo");
  await form.getByRole("button", { name: "Marcar" }).click();
  const item = sounds.getByTestId("sound-item").filter({ hasText: "riso de fundo" });
  await expect(item).toContainText("15,60–16,40 s");
  await expect(item).toContainText("conferida");
  await expect(item).toContainText("marcado à mão");
  await audit(page, "estúdio: aba Sons");
  await shot(page, "49-estudio-sons");

  const after = await (await request.get(`/api/projects/${projectId}`)).json();
  expect(after.segments).toEqual(before.segments);
  const srt = await (await request.get(`/api/projects/${projectId}/exports/transcript.srt`)).text();
  expect(srt).not.toContain("[riso]");
  const withSounds = await (await request.get(`/api/projects/${projectId}/exports/transcript.srt?include_sounds=true`)).text();
  expect(withSounds).toContain("00:00:15,600 --> 00:00:16,400\r\n[riso]");

  await page.getByRole("navigation", { name: "Páginas do projeto" }).getByRole("link", { name: /Análise/ }).click();
  await expect(page.getByTestId("analysis-report")).toContainText("Anotações de som perto de 16 s");
  await expect(page.getByTestId("report-sounds")).toContainText("1 marcada(s) à mão");
  expect(problems).toEqual([]);
});

test("ambiente: ferramentas locais com função, assinatura e modelos", async ({ page }) => {
  const problems = watchProblems(page);
  await page.goto("/#/ambiente");
  const tvideo = page.getByRole("region", { name: "TVideo (transcrever)" });
  await expect(tvideo).toContainText("Disponível", { timeout: 60_000 });
  // Contratos reais (simulados): o TVideo escolhe o modelo pela configuração dele e não oferece tempos por palavra.
  await expect(tvideo).toContainText("tvideo.core.transcriber.transcribe_audio(audio_path: 'Union[str, Path]', language: 'Optional[str]' = None)");
  await expect(tvideo).toContainText("modelo escolhido pelo estúdio: não · idioma: sim · tempos por palavra: não");
  await expect(tvideo).toContainText("base (configuração do TVideo: tvideo.config.whisper_model; o estúdio não o escolhe)");
  await expect(tvideo).toContainText("base (Hugging Face, menos de 1 MB)");
  await expect(tvideo).toContainText("básico: base (no computador, configuração do TVideo) · preciso: indisponível (o TVideo não recebe o modelo)");
  const vtower = page.getByRole("region", { name: "vTower (baixar link)" });
  await expect(vtower).toContainText("vtower.downloader.baixar(url: 'str', destino: 'Path'");
  await expect(vtower).toContainText("destino: arquivo final (Path) · cookies: o estúdio passa um arquivo vazio");
  await audit(page, "ambiente: ferramentas locais");
  await shot(page, "47-ambiente-ferramentas", true);
  expect(problems).toEqual([]);
});
