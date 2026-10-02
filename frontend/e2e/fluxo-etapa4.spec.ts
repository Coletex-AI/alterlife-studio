import { execFileSync } from "node:child_process";
import { expect, test, type APIRequestContext } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";

// Etapa 4 (voz) no navegador real, contra o servidor real: grava pelo microfone FALSO do Chromium (tom de teste),
// a transcrição local roda pelo TVideo SIMULADO e só preenche um rascunho. O texto é corrigido e confirmado; nada
// é gerado. A transcrição real só roda no computador do usuário.

test.use({
  permissions: ["microphone"],
  launchOptions: { args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"] },
});

function hasFfmpeg(): boolean {
  try {
    execFileSync("ffmpeg", ["-hide_banner", "-version"], { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

async function importPilot(request: APIRequestContext): Promise<string> {
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const pilot = packages.find((item) => item.readable)!;
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: pilot.package_id, mode: "link", name: "Piloto — direção por voz", allow_duplicate: true },
  });
  expect(imported.ok(), await imported.text()).toBe(true);
  return ((await imported.json()) as { project_id: string }).project_id;
}

test("direção por voz: gravar, conferir o rascunho da transcrição local, corrigir e confirmar sem gerar nada", async ({ page, request }) => {
  test.skip(!hasFfmpeg(), "precisa do FFmpeg no PATH para converter a gravação");
  const problems = watchProblems(page);
  const projectId = await importPilot(request);
  const jobsBefore = ((await (await request.get("/api/jobs")).json()) as unknown[]).length;

  await page.goto(`/#/projeto/${projectId}`);
  await page.getByRole("tab", { name: /Direção/ }).click();
  const panel = page.getByRole("tabpanel");
  await expect(panel.getByText(/nada é gerado nem executado/)).toBeVisible();

  await panel.getByRole("button", { name: "Gravar" }).click();
  await expect(panel.getByText(/Gravando…/)).toBeVisible();
  await page.waitForTimeout(1500);
  await panel.getByRole("button", { name: "Parar" }).click();
  await expect(panel.getByLabel("Ouvir a gravação")).toBeVisible();
  await panel.getByLabel("Vale para").first().selectOption({ index: 2 });
  await panel.getByRole("button", { name: "Enviar para transcrever" }).click();

  const note = panel.getByTestId("direction-note");
  await expect(note).toHaveCount(1);
  // O TVideo SIMULADO devolve falas fixas (0,3–2,6 s; 3,4–5,5 s...); numa gravação de ~1,5 s só a primeira cabe na
  // duração do áudio (as de fora são descartadas na normalização) e vira o rascunho editável.
  const field = note.getByLabel(/Texto da instrução/);
  await expect(field).toHaveValue("Primeira fala.", { timeout: 60_000 });
  await expect(note).toHaveText(/rascunho \(ainda não é instrução\)/);
  await expect(note.getByRole("button", { name: "Confirmar como instrução" })).toBeEnabled();
  await audit(page, "direção: rascunho da transcrição");
  await shot(page, "50-direcao-rascunho-da-voz");

  await field.fill("Deixe o bloco 2 mais lento, sem cortar a fala.");
  await expect(note.getByRole("button", { name: "Confirmar como instrução" })).toBeDisabled();
  await note.getByRole("button", { name: "Salvar texto" }).click();
  const saved = panel.getByTestId("direction-note");
  await expect(saved).toHaveText(/Transcrição original: “Primeira fala.”/);
  await saved.getByRole("button", { name: "Confirmar como instrução" }).click();
  await expect(panel.getByTestId("direction-note")).toHaveText(/instrução confirmada/);
  await expect(panel.getByTestId("direction-note")).toHaveText(/Nada foi gerado/);
  await audit(page, "direção: instrução confirmada");
  await shot(page, "51-direcao-instrucao-confirmada");

  // Só a tarefa de transcrição foi criada; confirmar não disparou nada.
  const jobs = (await (await request.get("/api/jobs")).json()) as { kind: string }[];
  expect(jobs.length).toBe(jobsBefore + 1);
  expect(jobs[0]!.kind).toBe("transcribe_voice");
  expect(problems).toEqual([]);
});

test("direção: texto não salvo pede confirmação ao trocar de aba e é preservado se você ficar", async ({ page, request }) => {
  const problems = watchProblems(page);
  const projectId = await importPilot(request);
  await page.goto(`/#/projeto/${projectId}`);
  await page.getByRole("tab", { name: /Direção/ }).click();
  await page.getByRole("button", { name: "Escrever instrução" }).click();
  const form = page.getByRole("region", { name: "Escrever instrução" });
  await form.getByLabel("Instrução").fill("Texto que ainda não salvei");

  await page.getByRole("tab", { name: /Storyboard/ }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Descartar alterações não salvas?");
  await dialog.getByRole("button", { name: "Continuar editando" }).click();
  await expect(page.getByRole("tab", { name: /Direção/ })).toHaveAttribute("aria-selected", "true");
  await expect(form.getByLabel("Instrução")).toHaveValue("Texto que ainda não salvei");

  await page.getByRole("tab", { name: /Storyboard/ }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Descartar e continuar" }).click();
  await expect(page.getByRole("tab", { name: /Storyboard/ })).toHaveAttribute("aria-selected", "true");
  const notes = (await (await request.get(`/api/projects/${projectId}/direction-notes`)).json()) as unknown[];
  expect(notes).toEqual([]); // nada foi salvo nem confirmado sozinho
  expect(problems).toEqual([]);
});
