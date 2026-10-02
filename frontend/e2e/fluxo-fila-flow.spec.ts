import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, expect, test, type APIRequestContext, type BrowserContext, type Page } from "@playwright/test";
import { installFakeFlow, sha256 } from "./flow-simulado";
import { png } from "./producao-apoio";

// Complemento da etapa 5 no navegador real: a extensão AlterLife Flow CARREGADA de verdade no Chromium, o estúdio
// real e um Flow SIMULADO (página servida pelo Playwright em labs.google; nada sai para o Google, nenhum crédito é
// gasto). Cobre: vínculo pedido pela extensão e autorizado no estúdio (outra origem não vincula), escolha de quem
// envia e do projeto do Flow, conferência com miniaturas, Iniciar com confirmação de gasto, duas cenas com
// referências diferentes (2 e 1), limpeza do anexo que sobrou, texto multilinha como um item, imagens de volta como
// "a revisar" com o nome AL-<código>-B<nn>_tentativa<n>, nenhuma aprovação automática. NÃO valida o Flow real.

const EXTENSION = resolve(dirname(fileURLToPath(import.meta.url)), "../../extensao/alterlife-flow");

async function approve(request: APIRequestContext, subject_type: string, subject_id: string, subject_revision: number) {
  const r = await request.post("/api/approvals", { data: { subject_type, subject_id, subject_revision, decision: "approved" } });
  expect(r.ok(), await r.text()).toBe(true);
}

/** Piloto com biblioteca aprovada, uma imagem aprovada para 6 verde e outra para 7 dourado, blocos 01 e 02 com prompt aprovado. */
async function scene(request: APIRequestContext) {
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: packages.find((p) => p.readable)!.package_id, mode: "link", name: "Piloto — fila do Flow", allow_duplicate: true },
  });
  expect(imported.ok(), await imported.text()).toBe(true);
  const projectId = ((await imported.json()) as { project_id: string }).project_id;
  const applied = await request.post(`/api/projects/${projectId}/library/suggestions`, {
    data: { keys: ["6-verde", "7-dourado", "cartaz"], link_blocks: true },
  });
  expect(applied.ok(), await applied.text()).toBe(true);

  type Lib = {
    entities: { id: string; name: string; revision: number; variants: { id: string; revision: number }[]; references: { id: string; revision: number }[] }[];
  };
  const lib = (await (await request.get(`/api/projects/${projectId}/library`)).json()) as Lib;
  for (const e of lib.entities) {
    await approve(request, "library_entity", e.id, e.revision);
    for (const v of e.variants) await approve(request, "library_variant", v.id, v.revision);
    for (const r of e.references) await approve(request, "library_reference", r.id, r.revision);
  }
  const images: Record<string, Buffer> = { "6 verde": png(40, 40, [200, 30, 30]), "7 dourado": png(40, 40, [30, 30, 200]) };
  for (const [name, bytes] of Object.entries(images)) {
    const entity = lib.entities.find((e) => e.name === name)!;
    const up = await request.post(`/api/projects/${projectId}/library/uploads`, {
      data: bytes,
      headers: { "content-type": "application/octet-stream", "x-nome-arquivo": `${name}.png` },
    });
    expect(up.ok(), await up.text()).toBe(true);
    const asset = ((await up.json()) as { asset: { id: string } }).asset;
    const ref = await request.post(`/api/library/entities/${entity.id}/references`, { data: { asset_id: asset.id, caption: `${name} de frente` } });
    expect(ref.ok(), await ref.text()).toBe(true);
    const created = (await ref.json()) as { id: string; revision: number };
    await approve(request, "library_reference", created.id, created.revision);
  }

  type Board = {
    entries: {
      block_id: string;
      position: number;
      revision: number;
      cast: { entity_id: string; entity_revision: number; variant_id?: string | null; variant_revision?: number | null }[];
    }[];
  };
  const board = (await (await request.get(`/api/projects/${projectId}/prompts`)).json()) as Board;
  for (const entry of board.entries.filter((e) => e.position <= 2)) {
    await approve(request, "storyboard_block", entry.block_id, entry.revision);
    const created = await request.post(`/api/blocks/${entry.block_id}/prompt`, {
      data: {
        expected_block_revision: entry.revision,
        entity_versions: entry.cast.map((c) => ({
          entity_id: c.entity_id,
          entity_revision: c.entity_revision,
          variant_id: c.variant_id ?? null,
          variant_revision: c.variant_revision ?? null,
        })),
        fields: { camera: "Plano médio, câmera parada.", style: "Animação 3D." },
      },
    });
    expect(created.ok(), await created.text()).toBe(true);
    const prompt = (await created.json()) as { id: string; revision: number };
    await approve(request, "prompt", prompt.id, prompt.revision);
  }
  return { projectId, sha: { six: sha256(images["6 verde"]!), seven: sha256(images["7 dourado"]!) } };
}

async function extensionId(context: BrowserContext): Promise<string> {
  let [worker] = context.serviceWorkers();
  worker ??= await context.waitForEvent("serviceworker", { timeout: 15_000 });
  return new URL(worker.url()).host;
}

test("fila do Flow: extensão real + Flow simulado + estúdio — duas cenas com referências diferentes, tudo a revisar", async ({ request, baseURL }) => {
  test.skip(!existsSync(join(EXTENSION, "manifest.json")), "extensão não encontrada");
  const { projectId, sha } = await scene(request);

  let context: BrowserContext;
  try {
    // A extensão só carrega no Chromium de teste (Chrome/Edge de marca recusam --load-extension).
    context = await chromium.launchPersistentContext("", {
      headless: true,
      channel: "chromium",
      locale: "pt-BR",
      viewport: { width: 1366, height: 900 },
      args: [`--disable-extensions-except=${EXTENSION}`, `--load-extension=${EXTENSION}`],
    });
  } catch (failure) {
    test.skip(true, `Chromium de teste indisponível para carregar a extensão: ${String(failure).slice(0, 200)}`);
    return;
  }
  try {
    const flow = await installFakeFlow(context);
    const id = await extensionId(context);

    // 1. Estúdio: página Produção, extensão ainda não vinculada.
    const studio = await context.newPage();
    await studio.goto(`${baseURL}/#/projeto/${projectId}/producao`);
    const status = studio.getByTestId("bridge-status");
    await expect(status).toContainText("Extensão não vinculada");

    // 2. Flow simulado aberto, com um anexo que "sobrou" de outra cena.
    const flowPage = await context.newPage();
    await flowPage.goto(flow.url);
    await flowPage.evaluate(() =>
      (window as unknown as { __addChip: (u: string, s: string) => void }).__addChip(
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='48' height='48'/%3E",
        "sobra",
      ),
    );
    await expect(flowPage.locator(".chip")).toHaveCount(1);

    // 3. Painel da extensão (aberto como aba): pede o vínculo; só vale depois de Autorizar no estúdio.
    const panel = await context.newPage();
    await panel.goto(`chrome-extension://${id}/sidepanel/sidepanel.html`);
    await expect(panel.getByRole("heading", { name: "AlterLife Flow" })).toBeVisible();
    await expect(panel.getByText("Baseada na ELTON FLOW 1.5.3")).toBeVisible();
    // Abrir o painel não pede vínculo sozinho.
    await studio.waitForTimeout(1500);
    await expect(studio.getByTestId("bridge-request")).toHaveCount(0);
    await panel.getByText("Configurações manuais").click();
    await panel.getByLabel("Endereço do estúdio").fill("http://exemplo.com:8742");
    await panel.getByRole("button", { name: "Conectar ao Estúdio" }).click();
    await expect(panel.locator("#fila-situacao")).toContainText("precisa estar neste computador");
    await panel.getByLabel("Endereço do estúdio").fill(baseURL!);
    await panel.getByRole("button", { name: "Conectar ao Estúdio" }).click();
    await expect(panel.locator("#pedido-codigo")).toHaveText(/^[A-Z0-9]{4}$/);
    const check = (await panel.locator("#pedido-codigo").textContent())!.trim();
    await expect(panel.locator("#pedido-id-extensao")).toHaveText(id);
    // Outra extensão (origem diferente) também pode pedir, mas não vincula sem o clique.
    const foreignAsk = await request.post("/api/ponte/pedidos", {
      headers: { origin: `chrome-extension://${"b".repeat(32)}` },
      data: { label: "Outra extensão" },
    });
    expect(foreignAsk.status()).toBe(202);
    const foreignReq = (await foreignAsk.json()) as { request_id: string; secret: string };
    const pedido = studio.getByTestId("bridge-request").filter({ hasText: id });
    await expect(pedido).toContainText(check);
    await pedido.getByRole("button", { name: "Autorizar esta extensão" }).click();
    await expect(panel.locator("#fila-situacao")).toContainText("Vinculada ao AlterLife Studio");
    const foreignToken = await request.post(`/api/ponte/pedidos/${foreignReq.request_id}/token`, {
      headers: { origin: `chrome-extension://${"b".repeat(32)}` },
      data: { secret: foreignReq.secret },
    });
    expect(((await foreignToken.json()) as { state: string; token: string | null }).token).toBeNull();
    await studio.getByTestId("bridge-request").filter({ hasText: "b".repeat(32) }).getByRole("button", { name: "Recusar" }).click();
    await panel.getByText("Ativar escuta da fila do estúdio").click(); // o input fica sob o interruptor estilizado
    await expect(panel.getByLabel("Ativar escuta da fila do estúdio")).toBeChecked();
    await expect(panel.locator("#flow-situacao")).toContainText("Projeto do Flow aberto");
    await expect(status).toContainText("Extensão disponível");
    await expect(status).toContainText("Flow aberto");

    // 4. Conferência: miniaturas e nomes antes de criar a fila; criar não envia.
    await studio.getByRole("checkbox", { name: /Bloco 01 ·/ }).check();
    await studio.getByRole("checkbox", { name: /Bloco 02 ·/ }).check();
    await studio.getByRole("button", { name: "Conferir referências" }).click();
    const checks = studio.getByTestId("preflight-item");
    await expect(checks).toHaveCount(2);
    await expect(checks.nth(0).getByRole("img")).toHaveCount(2);
    await expect(checks.nth(0)).toContainText("6 verde");
    await expect(checks.nth(0)).toContainText("7 dourado");
    await expect(checks.nth(1).getByRole("img")).toHaveCount(1);
    await expect(checks.nth(1)).toContainText("7 dourado");
    await studio.getByRole("button", { name: "Criar fila (não envia)" }).click();
    await expect(studio.getByTestId("queue-status")).toHaveText("pronta (nada enviado)");
    await studio.waitForTimeout(4000); // a extensão está conectada e esperando: nada pode sair antes de Iniciar
    expect(flow.submissions).toHaveLength(0);

    // 5. Iniciar exige escolher quem envia e o projeto do Flow; depois pede confirmação de gasto.
    await expect(studio.getByRole("button", { name: "Iniciar", exact: true })).toBeDisabled();
    await studio.getByLabel("Quem envia").selectOption("extension");
    await studio.getByLabel("Projeto do Flow").selectOption(flow.projectId);
    await studio.getByRole("button", { name: "Iniciar", exact: true }).click();
    const dialog = studio.getByRole("dialog");
    await expect(dialog).toContainText("Cada envio gasta créditos da sua conta.");
    await dialog.getByRole("button", { name: "Iniciar e gastar créditos" }).click();

    // 6. As duas cenas vão, uma de cada vez, e voltam como "a revisar".
    const items = studio.getByTestId("queue-item");
    await expect(items.nth(0).getByTestId("queue-item-label")).toHaveText("concluído (a revisar)", { timeout: 90_000 });
    await expect(items.nth(1).getByTestId("queue-item-label")).toHaveText("concluído (a revisar)", { timeout: 90_000 });
    await expect(studio.getByTestId("queue-status")).toHaveText("concluída", { timeout: 20_000 });

    expect(flow.submissions).toHaveLength(2);
    const [first, second] = flow.submissions;
    expect(first!.attachments.sort()).toEqual([sha.six, sha.seven].sort()); // a sobra foi removida
    expect(second!.attachments).toEqual([sha.seven]); // os anexos da cena 1 foram removidos
    expect(first!.text).toContain("\n"); // prompt multilinha foi UM item
    expect(first!.text.startsWith("Bloco 01")).toBe(true);
    expect(second!.text.startsWith("Bloco 02")).toBe(true);
    expect(flow.blocked).toEqual([]);

    type Result = { original_name: string; status: string; association: string; item_code: string; association_note: string | null };
    const results = (await (await request.get(`/api/projects/${projectId}/flow/results`)).json()) as Result[];
    expect(results).toHaveLength(4);
    for (const r of results) {
      expect(r.status).toBe("needs_review");
      expect(r.association).toBe("matched");
      expect(r.original_name).toMatch(new RegExp(`^AL-[0-9a-f]{6}-${r.item_code}_tentativa1_[12]\\.png$`));
      expect(r.association_note).toContain("Recuperado pela extensão");
    }
    await expect(studio.getByTestId("result-card")).toHaveCount(4);
    await expect(studio.getByTestId("result-card").filter({ hasText: "aprovado" })).toHaveCount(0);
    await studio.screenshot({ path: "test-results/fila-flow-estudio.png", fullPage: true });
    await panel.screenshot({ path: "test-results/fila-flow-painel.png", fullPage: true });

    // 7. Outra origem não entra na ponte; a página do estúdio também não.
    const foreign = await request.post("/api/ponte/proxima", { headers: { origin: "https://labs.google" } });
    expect(foreign.status()).toBe(403);
    const studioOrigin = await request.post("/api/ponte/proxima", { headers: { origin: baseURL! } });
    expect(studioOrigin.status()).toBe(403);
    const noToken = await request.post("/api/ponte/proxima", { headers: { origin: `chrome-extension://${id}` } });
    expect(noToken.status()).toBe(401);
    await checkNoErrors(panel);
  } finally {
    await context.close();
  }
});

async function checkNoErrors(panel: Page) {
  await expect(panel.locator("#registro li.erro")).toHaveCount(0);
}
