import { deflateSync, crc32 } from "node:zlib";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { audit, shot, watchProblems } from "./apoio";

// Etapa 2 (refino) no navegador real, contra o servidor real e o piloto real: páginas Biblioteca e Prompts do
// projeto, exemplo do piloto, percurso guiado, prompt com pendências resolvidas pelo link, desatualização por
// escolha, agente à parte; e um projeto novo com um personagem de aparência única.
// Roda depois de fluxo-critico.spec.ts (ordem alfabética), que precisa começar com o estúdio vazio.

/** PNG de verdade (cabeçalho, dados comprimidos e CRC), gerado no teste: fundo claro e um disco colorido. */
function png(rgb: [number, number, number], width = 240, height = 320): Buffer {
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
      row.set(inside ? rgb : [236, 240, 234], 1 + x * 3);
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

async function promptOfScene1(request: APIRequestContext, projectId: string) {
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

const projectNav = (page: Page) => page.getByRole("navigation", { name: "Páginas do projeto" });
const steps = (page: Page) => page.getByRole("list", { name: "Passos do cadastro" });

test("piloto: exemplo, percurso, prompt com pendências resolvidas pelo link, desatualização por escolha e agente à parte", async ({
  page,
  request,
}) => {
  const problems = watchProblems(page);
  const projectId = await importPilot(request);
  const toasts = page.getByTestId("toasts");

  // 1. Biblioteca do piloto: página própria, o primeiro passo é claro, o exemplo é um caminho escolhido.
  await page.goto(`/#/projeto/${projectId}/biblioteca`);
  await expect(page.getByRole("heading", { name: "Biblioteca", level: 1 })).toBeVisible();
  await expect(projectNav(page).getByRole("link", { name: /^Biblioteca/ })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("heading", { name: "Por onde começar" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Entenda este exemplo" })).toHaveCount(0);
  await page.getByRole("button", { name: "Ver o exemplo do piloto" }).click();
  const example = page.getByRole("region", { name: "Entenda este exemplo" });
  await expect(example.getByRole("img", { name: /Antes, na história original: frame do vídeo de referência em 40 s/ })).toBeVisible();
  await expect(example.getByRole("img", { name: /Depois, na história original: frame do vídeo de referência em 52 s/ })).toBeVisible();
  // Os frames vêm pela rota de assets (nenhum caminho do disco no navegador).
  for (const src of await example.getByRole("img").evaluateAll((imgs) => imgs.map((img) => img.getAttribute("src")))) {
    expect(src).toMatch(/^\/api\/assets\/[0-9a-f-]{36}\/content$/);
  }
  await audit(page, "biblioteca: exemplo do piloto (escuro)");
  await shot(page, "31-biblioteca-exemplo-do-piloto", true);
  await page.getByRole("checkbox", { name: /^6 verde/ }).check();
  await page.getByRole("button", { name: "Acrescentar 1 como rascunho" }).click();
  await expect(toasts).toContainText("1 item(ns) do exemplo acrescentado(s) como rascunho");
  const card = page.getByTestId("entity-card-6 verde");
  await expect(card).toContainText("Principal + 2 outras aparências");
  await expect(card).toContainText("Ainda sem imagem de referência");

  // 2. Percurso: imagens para o personagem todo e para a aparência “Depois”, aprovação no Conferir.
  await card.getByRole("link", { name: "6 verde" }).click();
  await expect(page).toHaveURL(/\/biblioteca\/[0-9a-f-]{36}\?passo=conferir$/);
  const entityId = /biblioteca\/([0-9a-f-]{36})/.exec(page.url())![1]!;
  await steps(page).getByRole("button", { name: /Imagens de referência/ }).click();
  await expect(page.getByText("Ainda sem imagem de referência.", { exact: false })).toBeVisible();
  const upload = page.locator(".reference-upload");
  await upload.getByRole("textbox", { name: "Legenda (opcional)" }).fill("frente");
  await upload.locator("input[type=file]").setInputFiles({ name: "6-verde-frente.png", mimeType: "image/png", buffer: png([46, 160, 67]) });
  await expect(toasts).toContainText("1 imagem(ns) ligada(s) a 6 verde em rascunho.");
  await upload.getByRole("combobox", { name: "Vale para" }).selectOption({ label: "Aparência “Depois da transformação”" });
  await upload.getByRole("textbox", { name: "Legenda (opcional)" }).fill("vestido preto");
  await upload.locator("input[type=file]").setInputFiles({ name: "6-verde-depois.png", mimeType: "image/png", buffer: png([20, 24, 28]) });
  await expect(page.locator(".reference")).toHaveCount(2);
  await expect(page.locator(".reference").filter({ has: page.getByRole("img", { name: "vestido preto" }) })).toContainText(
    "Vale para: Aparência “Depois da transformação”",
  );
  await page.getByRole("region", { name: "Revisão: Imagem “6-verde-frente.png”" }).getByRole("button", { name: "Aprovar revisão 1" }).click();
  await expect(toasts).toContainText("Imagem “6-verde-frente.png” aprovada (revisão 1).");

  await steps(page).getByRole("button", { name: /Onde aparece/ }).click();
  await expect(page.getByRole("combobox", { name: "Aparência na cena 10" })).toHaveValue(/.+/);
  await shot(page, "33-biblioteca-onde-aparece", true);

  await steps(page).getByRole("button", { name: /Conferir/ }).click();
  const summary = page.getByRole("region", { name: "Resumo do cadastro" });
  await expect(summary.locator(".appearance-card")).toHaveCount(3);
  await expect(summary.locator(".appearance-card").filter({ hasText: "Depois da transformação" }).getByRole("img")).toBeVisible();
  await page.getByRole("region", { name: "Cadastro: Personagem “6 verde”" }).getByRole("button", { name: "Aprovar revisão 1" }).click();
  await expect(toasts).toContainText("Personagem “6 verde” aprovado (revisão 1).");
  await page.getByRole("region", { name: "Aparência “Antes da transformação”" }).getByRole("button", { name: "Aprovar revisão 1" }).click();
  await expect(toasts).toContainText("Aparência “Antes da transformação” aprovada (revisão 1).");
  await expect(page.getByTestId("missing")).toContainText("Aprovar a aparência “Depois da transformação”.");
  await audit(page, "biblioteca: conferir (escuro)");
  await shot(page, "32-biblioteca-duas-aparencias-com-imagens", true);

  // 3. Prompts: página própria; cena 01 com tudo aprovado; preparar, completar a câmera e aprovar.
  await projectNav(page).getByRole("link", { name: /^Prompts/ }).click();
  await expect(page.getByRole("heading", { name: "Prompts", level: 1 })).toBeVisible();
  const panel = page.getByRole("region", { name: "Prompt da cena 01", exact: true });
  await expect(panel.getByText("Cena e itens aprovados.")).toBeVisible();
  await expect(panel.locator(".cast-member")).toContainText("6 verde · Antes da transformação");
  await expect(panel.getByRole("button", { name: /gerar/i })).toHaveCount(0);
  await panel.getByRole("button", { name: "Preparar prompt" }).click();
  await expect(toasts).toContainText("Prompt da cena 01 preparado (revisão 1)");
  const camera = panel.getByRole("textbox", { name: /^Câmera/ });
  await expect(camera).toBeVisible(); // a seção abre sozinha: a câmera está vazia
  await camera.fill("Plano médio frontal, câmera parada na altura dos olhos.");
  await camera.press("Control+s");
  await expect(toasts).toContainText("Prompt salvo na revisão 2.");
  const review = panel.getByRole("region", { name: "Revisão humana: Prompt da cena 01" });
  await review.getByRole("button", { name: "Aprovar revisão 2" }).click();
  await expect(page.getByTestId("scene-item-1")).toContainText("Aprovado");

  // 4. Mudar quem é deixa o prompt desatualizado; atualizar é escolha; a pendência leva à Biblioteca.
  await projectNav(page).getByRole("link", { name: /^Biblioteca/ }).click();
  await page.getByTestId("entity-card-6 verde").getByRole("link", { name: "6 verde" }).click();
  await steps(page).getByRole("button", { name: /Quem é/ }).click();
  const identity = page.getByRole("textbox", { name: "Quem é e o que não pode mudar" });
  await identity.fill(`${await identity.inputValue()} Sardas claras nas bochechas.`);
  await expect(page.getByText(/ficam com a aprovação desatualizada/)).toBeVisible();
  await page.getByRole("button", { name: "Salvar e continuar" }).click();
  await expect(toasts).toContainText("Personagem “6 verde” salvo na revisão 2.");
  await expect(page).toHaveURL(/\?passo=aparencia$/);
  await projectNav(page).getByRole("link", { name: /^Prompts/ }).click();
  await expect(page.getByTestId("scene-item-1")).toContainText("Aprovação desatualizada");
  const changes = panel.getByTestId("prompt-changes");
  await expect(changes).toContainText("Personagem “6 verde”: mudou da revisão 1 para a 2");
  await expect(review).toContainText("a revisão 2 foi aprovada, mas algo que ela usa mudou depois.");
  await changes.getByRole("button", { name: "Usar as versões atuais e manter o texto" }).click();
  await expect(toasts).toContainText("Prompt da cena 01 passou a usar as versões atuais (revisão 3).");
  const issues = panel.getByTestId("scene-issues");
  await expect(issues).toContainText("“6 verde” ainda não foi aprovado na Biblioteca (mudou depois da aprovação).");
  await expect(review.getByRole("button", { name: "Aprovar revisão 3" })).toBeDisabled();
  await audit(page, "prompts: com pendências (escuro)");
  await shot(page, "34-prompts-com-pendencias", true);
  await issues.getByRole("link", { name: "Resolver na Biblioteca" }).first().click();
  await expect(page).toHaveURL(new RegExp(`/biblioteca/${entityId}\\?passo=conferir$`));
  await page.getByRole("region", { name: "Cadastro: Personagem “6 verde”" }).getByRole("button", { name: "Aprovar revisão 2" }).click();
  await expect(toasts).toContainText("Personagem “6 verde” aprovado (revisão 2).");
  await projectNav(page).getByRole("link", { name: /^Prompts/ }).click();
  await expect(panel.getByText("Cena e itens aprovados.")).toBeVisible();
  await expect(review.getByRole("button", { name: "Aprovar revisão 3" })).toBeEnabled();
  await shot(page, "35-prompts-pronto-para-revisao", true);
  await review.getByRole("button", { name: "Aprovar revisão 3" }).click();
  await expect(page.getByTestId("scene-item-1")).toContainText("Aprovado");

  // 5. Agente à parte: pacote e proposta; aceitar só a Câmera cria revisão em rascunho, sem aprovar.
  const zip = await request.get(`/api/projects/${projectId}/exports/prompt-package.zip`);
  expect(zip.status()).toBe(200);
  expect((await zip.body()).subarray(0, 2).toString("latin1")).toBe("PK");
  const before = await promptOfScene1(request, projectId);
  expect(before.revision).toBe(3);
  const agent = page.locator("details.agent-section");
  await agent.locator("summary").click();
  await expect(agent.getByRole("link", { name: "Pacote para o agente (.zip)" })).toBeVisible();
  await agent.locator('input[type=file][accept*="json"]').setInputFiles({
    name: "proposta.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({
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
      }),
      "utf-8",
    ),
  });
  await expect(toasts).toContainText("Proposta de Agente de teste importada");
  await expect(page.getByTestId("proposals-notice")).toContainText("1 proposta(s) do agente aguardando comparação.");
  expect((await promptOfScene1(request, projectId)).revision).toBe(3); // importar não muda o prompt
  const proposalCard = panel.getByTestId("proposal");
  await proposalCard.getByRole("checkbox", { name: "Aceitar Ação" }).uncheck();
  await audit(page, "prompts: proposta (escuro)");
  await proposalCard.getByRole("button", { name: /Aceitar 1 campo/ }).click();
  await expect(toasts).toContainText("1 campo(s) da proposta aceitos: prompt na revisão 4, em rascunho.");
  const after = await promptOfScene1(request, projectId);
  expect(after.revision).toBe(4);
  expect(after.review.state).not.toBe("approved");
  expect(after.fields.camera).toBe("Travelling lento da esquerda para a direita.");
  expect(after.fields.action).not.toBe("Ela acena e sorri para a câmera.");

  // 6. Estúdio continua com a cena escolhida e registra o histórico; tema claro e notebook 1280×720.
  await projectNav(page).getByRole("link", { name: /^Estúdio/ }).click();
  await expect(page.getByRole("tablist", { name: "Áreas de revisão" }).getByRole("tab")).toHaveCount(5);
  await page.getByRole("tab", { name: /Histórico do projeto/ }).click();
  await expect(page.getByText(/6 verde/).first()).toBeVisible();
  await page.getByRole("button", { name: "Tema claro" }).click();
  await page.setViewportSize({ width: 1280, height: 720 });
  await projectNav(page).getByRole("link", { name: /^Prompts/ }).click();
  await expect(panel).toBeVisible();
  await audit(page, "prompts em 1280×720 (claro)");
  await shot(page, "36-prompts-1280-claro");
  await projectNav(page).getByRole("link", { name: /^Biblioteca/ }).click();
  await expect(page.getByTestId("entity-card-6 verde")).toContainText("Falta aprovar: 1 aparência, 1 imagem");
  await audit(page, "biblioteca em 1280×720 (claro)");
  await shot(page, "37-biblioteca-1280-claro");
  await page.getByRole("button", { name: "Tema escuro" }).click();

  // 7. Recarregar preserva tudo.
  await page.goto(`/#/projeto/${projectId}/prompts`);
  // Nada falta preencher: as seções dos campos ficam fechadas e o texto legível vem primeiro.
  await expect(panel.getByTestId("prompt-text")).toContainText("Travelling lento da esquerda para a direita.");
  await expect(panel.getByRole("textbox", { name: /^Câmera/ })).toBeHidden();

  expect(problems).toEqual([]);
});

test("projeto novo: biblioteca vazia, personagem com uma aparência só e proteção de não salvo", async ({ page, request }) => {
  const problems = watchProblems(page);
  const created = await request.post("/api/projects", { data: { name: "Rosinha e o bolo", language: "pt-BR" } });
  expect(created.ok(), await created.text()).toBe(true);
  const projectId = ((await created.json()) as { id: string }).id;
  const toasts = page.getByTestId("toasts");

  await page.goto(`/#/projeto/${projectId}/biblioteca`);
  await expect(page.getByRole("heading", { name: "Por onde começar" })).toBeVisible();
  await expect(page.getByText("Usar o exemplo do piloto")).toHaveCount(0); // não é o piloto
  await audit(page, "biblioteca vazia de projeto novo");
  await shot(page, "38-biblioteca-vazia-projeto-novo");

  await page.getByRole("button", { name: "Criar meu personagem" }).click();
  await expect(page.getByRole("heading", { name: "Novo personagem" })).toBeVisible();
  await page.getByRole("textbox", { name: "Nome" }).fill("Rosinha");
  // Alteração não salva: sair pede confirmação.
  await projectNav(page).getByRole("link", { name: /^Estúdio/ }).click();
  const leave = page.getByRole("dialog", { name: "Sair sem salvar?" });
  await leave.getByRole("button", { name: "Continuar editando" }).click();
  await expect(page.getByRole("textbox", { name: "Nome" })).toHaveValue("Rosinha");
  await page.getByRole("textbox", { name: "Quem é e o que não pode mudar" }).fill("Menina de 8 anos, cabelo cacheado preso com laço amarelo.");
  await page.getByRole("button", { name: "Criar e continuar" }).click();
  await expect(toasts).toContainText("Personagem “Rosinha” criado em rascunho.");
  await expect(page).toHaveURL(/\?passo=aparencia$/);
  await expect(page.getByRole("radio", { name: "Não, uma aparência basta" })).toBeChecked();
  await page.getByRole("textbox", { name: "Aparência principal" }).fill("Desenho 2D de traço limpo; vestido amarelo de bolinhas.");
  await page.getByRole("button", { name: "Salvar e continuar" }).click();
  await expect(page).toHaveURL(/\?passo=imagens$/);
  await expect(page.getByText(/Ainda sem imagem de referência\./)).toBeVisible();
  await page.getByRole("button", { name: "Pular este passo" }).click();
  await expect(page.getByText("Este projeto ainda não tem cenas.")).toBeVisible();
  await page.getByRole("button", { name: /Pular este passo|Continuar: Conferir/ }).first().click();
  const summary = page.getByRole("region", { name: "Resumo do cadastro" });
  await expect(summary).toContainText("Única aparência");
  await expect(summary).toContainText("Sem imagem da adaptação");
  await page.getByRole("region", { name: "Cadastro: Personagem “Rosinha”" }).getByRole("button", { name: "Aprovar revisão 2" }).click();
  await expect(page.getByText("Cadastro pronto para os prompts.")).toBeVisible();
  await audit(page, "personagem de aparência única");
  await shot(page, "39-personagem-aparencia-unica", true);
  const library = (await (await request.get(`/api/projects/${projectId}/library`)).json()) as { entities: { variants: unknown[]; name: string }[] };
  expect(library.entities.map((e) => [e.name, e.variants.length])).toEqual([["Rosinha", 0]]);
  expect(problems).toEqual([]);
});
