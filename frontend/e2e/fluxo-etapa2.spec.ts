import { deflateSync, crc32 } from "node:zlib";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";

// Etapa 2 no navegador real, contra o servidor real e o piloto real: biblioteca (sugestão do piloto, variante,
// imagem da adaptação), prompt do bloco 01 (rascunho, câmera, aprovação), desatualização quando a identidade muda,
// atualização só por escolha, pacote para o agente e proposta aceita campo a campo, sem aprovar.
// Roda depois de fluxo-critico.spec.ts (ordem alfabética), que precisa começar com o estúdio vazio.

/** PNG de verdade (cabeçalho, dados comprimidos e CRC), gerado no teste: fundo claro e um disco verde. */
function greenPng(width = 240, height = 320): Buffer {
  const chunk = (type: string, data: Buffer) => {
    const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(body));
    return Buffer.concat([length, body, crc]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header[8] = 8; // 8 bits por canal
  header[9] = 2; // RGB
  const rows: Buffer[] = [];
  for (let y = 0; y < height; y++) {
    const row = Buffer.alloc(1 + width * 3); // filtro 0 + pixels
    for (let x = 0; x < width; x++) {
      const inside = (x - width / 2) ** 2 + (y - height / 2) ** 2 < (width / 3) ** 2;
      row.set(inside ? [46, 160, 67] : [236, 240, 234], 1 + x * 3);
    }
    rows.push(row);
  }
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", header),
    chunk("IDAT", deflateSync(Buffer.concat(rows))),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

interface PromptEntry {
  position: number;
  prompt: { id: string; revision: number; review: { state: string }; fields: Record<string, unknown> } | null;
}

async function promptOfBlock1(request: APIRequestContext, projectId: string) {
  const board = (await (await request.get(`/api/projects/${projectId}/prompts`)).json()) as { entries: PromptEntry[] };
  const prompt = board.entries.find((entry) => entry.position === 1)?.prompt;
  expect(prompt).toBeTruthy();
  return prompt!;
}

/** Importa o piloto vinculado (somente leitura) e aprova o bloco 01 pela API: o foco aqui é a etapa 2. */
async function importPilot(request: APIRequestContext): Promise<string> {
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const pilot = packages.find((item) => item.readable);
  expect(pilot, "pacote do piloto encontrado").toBeTruthy();
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: pilot!.package_id, mode: "link", name: "Piloto — etapa 2", allow_duplicate: true },
  });
  expect(imported.ok(), await imported.text()).toBe(true);
  const projectId = ((await imported.json()) as { project_id: string }).project_id;
  const workspace = (await (await request.get(`/api/projects/${projectId}`)).json()) as {
    blocks: { id: string; position: number; revision: number }[];
  };
  const block1 = workspace.blocks.find((block) => block.position === 1)!;
  const approved = await request.post("/api/approvals", {
    data: { subject_type: "storyboard_block", subject_id: block1.id, subject_revision: block1.revision, decision: "approved" },
  });
  expect(approved.ok(), await approved.text()).toBe(true);
  return projectId;
}

const tab = (page: Page, name: RegExp) => page.getByRole("tablist", { name: "Áreas de revisão" }).getByRole("tab", { name });

test("biblioteca e prompts: cadastrar, aprovar, desatualizar, atualizar por escolha e aceitar proposta sem aprovar", async ({
  page,
  request,
}) => {
  const problems = watchProblems(page);
  const projectId = await importPilot(request);
  const toasts = page.getByTestId("toasts");

  // 1. Estúdio do piloto, com a biblioteca vazia.
  await page.goto(`/#/projeto/${projectId}`);
  await expect(page.getByRole("listbox", { name: "Blocos do storyboard" }).getByRole("option")).toHaveCount(12);
  await expect(tab(page, /^Biblioteca/)).toHaveAccessibleName("Biblioteca vazia");
  await tab(page, /^Biblioteca/).click();
  await expect(page.getByText("Biblioteca vazia.", { exact: true })).toBeVisible();

  // 2. Sugestões do piloto: só a escolhida entra, em rascunho, ligada aos blocos sugeridos; aprovar o item.
  await page.getByText(/Sugestões do piloto:/).click();
  await expect(page.getByText("São rascunhos para você adaptar")).toBeVisible();
  await audit(page, "biblioteca: sugestões (escuro)");
  await shot(page, "21-biblioteca-sugestoes");
  await page.getByRole("checkbox", { name: /^6 verde/ }).check();
  await page.getByRole("button", { name: "Acrescentar 1 como rascunho" }).click();
  await expect(toasts).toContainText("1 sugestão(ões) acrescentada(s) como rascunho");
  await expect(page.getByRole("checkbox", { name: /^6 verde/ })).toHaveCount(0); // já está na biblioteca
  await expect(page.locator(".suggestions summary")).toContainText("4 itens descritos");
  const item = page.getByRole("region", { name: "Personagem “6 verde”", exact: true });
  await expect(item.getByRole("heading", { name: /6 verde\s+revisão 1/ })).toBeVisible();
  await expect(item.getByText("Personagem · sugestão do piloto, adaptável")).toBeVisible();
  await expect(page.getByTestId("entity-item-6 verde")).toContainText("2 var · 0 img");
  await item.getByRole("region", { name: "Revisão humana: Personagem “6 verde”" }).getByRole("button", { name: "Aprovar revisão 1" }).click();
  await expect(toasts).toContainText("Personagem “6 verde” aprovado (revisão 1).");

  // O mesmo personagem tem variantes, com revisão própria: aprovar a usada no bloco 01.
  const variant = item.locator("li.variant").filter({ hasText: "Antes da transformação" });
  await expect(variant).toContainText("blocos 01");
  await variant.locator("summary").click();
  await variant
    .getByRole("region", { name: "Revisão da variante: Variante “Antes da transformação”" })
    .getByRole("button", { name: "Aprovar revisão 1" })
    .click();
  await expect(toasts).toContainText("Variante “Antes da transformação” aprovada (revisão 1).");

  // 3. Imagem da adaptação (PNG gerado no teste): carregar com legenda e aprovar a revisão exata.
  await item.getByRole("textbox", { name: "Legenda (opcional)" }).fill("frente");
  await item.locator(".reference-upload input[type=file]").setInputFiles({
    name: "6-verde-frente.png",
    mimeType: "image/png",
    buffer: greenPng(),
  });
  await expect(toasts).toContainText("1 imagem(ns) ligada(s) a 6 verde em rascunho.");
  const reference = item.getByRole("region", { name: "Revisão: Imagem “6-verde-frente.png”" });
  await expect(item.getByRole("img", { name: "frente" })).toBeVisible();
  await expect(item.locator(".reference")).toContainText("240×320");
  await reference.getByRole("button", { name: "Aprovar revisão 1" }).click();
  await expect(toasts).toContainText("Imagem “6-verde-frente.png” aprovada (revisão 1).");
  // Pendente só a variante “Depois da transformação”.
  await expect(tab(page, /^Biblioteca/)).toHaveAccessibleName("Biblioteca 1 pendente");
  await audit(page, "biblioteca: item (escuro)");
  await shot(page, "22-biblioteca-item", true);

  // 4. Prompts: bloco 01 com o elenco e as duas guias separadas; criar o rascunho, completar a câmera, aprovar.
  await tab(page, /^Prompts/).click();
  await page.getByTestId("prompt-item-1").click();
  const panel = page.getByRole("region", { name: "Prompt do bloco 01", exact: true });
  await expect(panel.locator(".cast-member")).toContainText("6 verde · Antes da transformação");
  const guides = panel.getByRole("region", { name: "Guias visuais" });
  await expect(guides.getByRole("img", { name: "Frame do vídeo original no bloco 01" })).toBeVisible();
  await expect(guides.getByRole("img", { name: "frente" })).toBeVisible();
  await expect(guides.getByText("vídeo original", { exact: true })).toBeVisible();
  await expect(guides.getByText("adaptação", { exact: true })).toBeVisible();
  await panel.getByRole("button", { name: "Criar rascunho do prompt" }).click();
  await expect(toasts).toContainText("Prompt do bloco 01 criado (revisão 1)");
  const review = panel.getByRole("region", { name: "Revisão humana: Prompt do bloco 01" });
  await expect(review.getByTestId("review-blockers")).toContainText("câmera");
  await expect(review.getByRole("button", { name: "Aprovar revisão 1" })).toBeDisabled();
  await panel.getByText("Versões usadas nesta revisão").click();
  await expect(panel.locator(".deps")).toContainText("Personagem “6 verde” · rev 1");
  await expect(panel.locator(".deps")).toContainText("variante “Antes da transformação” rev 1");
  await expect(panel.locator(".deps")).toContainText("Imagem “frente” rev 1");
  const camera = panel.getByRole("textbox", { name: /^Câmera/ });
  await camera.fill("Plano médio frontal, câmera parada na altura dos olhos.");
  await expect(review.getByText(/Salve ou descarte as alterações antes de decidir/)).toBeVisible();
  await camera.press("Control+s");
  await expect(toasts).toContainText("Prompt salvo na revisão 2.");
  await review.getByRole("button", { name: "Aprovar revisão 2" }).click();
  await expect(toasts).toContainText("Prompt do bloco 01 aprovado (revisão 2).");
  await expect(page.getByTestId("prompt-item-1")).toContainText("Aprovado");
  await expect(panel.getByTestId("prompt-text")).toContainText("Plano médio frontal");
  await audit(page, "prompts: aprovado (escuro)");
  await shot(page, "23-prompts-aprovado", true);

  // 5. Mudar a identidade na biblioteca deixa o prompt aprovado desatualizado, com o motivo.
  await tab(page, /^Biblioteca/).click();
  const identity = item.getByRole("textbox", { name: /^Identidade/ });
  await identity.fill(`${await identity.inputValue()} Sardas claras nas bochechas.`);
  await expect(item.getByText(/prompts que usam este item e já estavam aprovados ficam com a aprovação desatualizada/)).toBeVisible();
  await identity.press("Control+s");
  await expect(toasts).toContainText("Personagem “6 verde” salvo na revisão 2.");
  await expect(tab(page, /^Prompts/)).toContainText("desatualizado(s)");
  await tab(page, /^Prompts/).click();
  await expect(page.getByTestId("prompt-item-1")).toContainText("Aprovação desatualizada");
  const changes = panel.getByTestId("prompt-changes");
  await expect(changes).toContainText("Personagem “6 verde”: mudou da revisão 1 para a 2");
  await expect(changes).toContainText("Nada é atualizado sozinho.");
  await expect(review).toContainText("a revisão 2 foi aprovada, mas algo que ela usa mudou depois.");
  await shot(page, "24-prompts-desatualizado");
  // Atualizar só por escolha: usa as versões atuais e mantém o texto; continua pedindo nova decisão.
  await changes.getByRole("button", { name: "Usar as versões atuais e manter o texto" }).click();
  await expect(toasts).toContainText("Prompt do bloco 01 passou a usar as versões atuais (revisão 3).");
  await expect(panel.getByTestId("prompt-changes")).toHaveCount(0);
  await expect(page.getByTestId("prompt-item-1")).not.toContainText("Aprovado");
  await expect(review.getByRole("button", { name: "Aprovar revisão 3" })).toBeDisabled();
  await expect(review.getByTestId("review-blockers")).toContainText("Aprove “6 verde” na biblioteca");
  await expect(panel.getByTestId("prompt-text")).toContainText("Plano médio frontal");

  // 6. Pacote para o agente: link na tela e o .zip servido pela API.
  await expect(page.getByRole("link", { name: "Pacote para o agente (.zip)" })).toHaveAttribute(
    "href",
    `/api/projects/${projectId}/exports/prompt-package.zip`,
  );
  const zip = await request.get(`/api/projects/${projectId}/exports/prompt-package.zip`);
  expect(zip.status()).toBe(200);
  expect(zip.headers()["content-type"]).toContain("zip");
  expect((await zip.body()).subarray(0, 2).toString("latin1")).toBe("PK");

  // 7. Proposta do agente: importar não aplica nada; aceitar só a Câmera cria revisão em rascunho, sem aprovar.
  const before = await promptOfBlock1(request, projectId);
  expect(before.revision).toBe(3);
  const proposal = {
    format: "alterlife.prompt_proposal/1",
    project_id: projectId,
    agent: "Agente de teste",
    proposals: [
      {
        prompt_id: before.id,
        base_revision: before.revision,
        fields: { camera: "Travelling lento da esquerda para a direita.", action: "Ela acena e sorri para a câmera." },
        rationale: "Mais movimento no começo.",
      },
    ],
  };
  await page.locator('input[type=file][accept*="json"]').setInputFiles({
    name: "proposta.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(proposal), "utf-8"),
  });
  await expect(toasts).toContainText("Proposta de Agente de teste importada: 1 prompt(s) com sugestões pendentes. Nada foi aplicado.");
  await expect(tab(page, /^Prompts/)).toContainText("1 proposta");
  const card = panel.getByTestId("proposal");
  await expect(card).toContainText("Mais movimento no começo.");
  expect((await promptOfBlock1(request, projectId)).revision).toBe(3); // importar não mudou o prompt
  await expect(card.getByRole("checkbox", { name: "Aceitar Câmera" })).toBeChecked();
  await card.getByRole("checkbox", { name: "Aceitar Ação" }).uncheck();
  await audit(page, "prompts: proposta (escuro)");
  await shot(page, "25-prompts-proposta", true);
  // Tela estreita: a comparação vira uma coluna, com “Atual” e “Proposto” rotulados.
  await page.setViewportSize({ width: 700, height: 900 });
  await card.scrollIntoViewIfNeeded();
  await expect(card.locator(".proposal__row.is-different .proposal__proposed").first()).toBeVisible();
  await audit(page, "prompts: proposta em 700 px (escuro)");
  await shot(page, "25b-prompts-proposta-700");
  await page.setViewportSize({ width: 1366, height: 768 });
  await card.getByRole("button", { name: /Aceitar 1 campo/ }).click();
  await expect(toasts).toContainText("1 campo(s) da proposta aceitos: prompt na revisão 4, em rascunho.");
  await expect(panel.getByTestId("proposal")).toHaveCount(0);
  await expect(panel.getByRole("textbox", { name: /^Câmera/ })).toHaveValue("Travelling lento da esquerda para a direita.");
  const after = await promptOfBlock1(request, projectId);
  expect(after.revision).toBe(4);
  expect(after.review.state).not.toBe("approved");
  expect(after.fields.camera).toBe("Travelling lento da esquerda para a direita.");
  expect(after.fields.action).not.toBe("Ela acena e sorri para a câmera.");

  // 8. Histórico do projeto registra a biblioteca e os prompts.
  await tab(page, /^Histórico do projeto/).click();
  await expect(page.getByText(/6 verde/).first()).toBeVisible();
  await shot(page, "26-historico-etapa2");

  // 9. Tema claro e largura menor: mesma auditoria e capturas para a conferência visual.
  await page.getByRole("button", { name: "Tema claro" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await tab(page, /^Biblioteca/).click();
  await expect(item).toBeVisible();
  await audit(page, "biblioteca (claro)");
  await shot(page, "27-biblioteca-claro", true);
  await tab(page, /^Prompts/).click();
  await expect(panel).toBeVisible();
  await audit(page, "prompts (claro)");
  await shot(page, "28-prompts-claro", true);
  await page.setViewportSize({ width: 900, height: 900 });
  await audit(page, "prompts em 900 px (claro)");
  await shot(page, "29-prompts-900-claro", true);
  await page.getByRole("button", { name: "Tema escuro" }).click();
  await tab(page, /^Biblioteca/).click();
  await shot(page, "30-biblioteca-900-escuro", true);
  await page.setViewportSize({ width: 1366, height: 768 });

  // 10. Recarregar preserva tudo (o estado vive no banco local).
  await page.reload();
  await tab(page, /^Prompts/).click();
  await page.getByTestId("prompt-item-1").click();
  await expect(panel.getByRole("textbox", { name: /^Câmera/ })).toHaveValue("Travelling lento da esquerda para a direita.");

  expect(problems).toEqual([]);
});
