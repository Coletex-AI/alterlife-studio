// Apoio dos testes da página Produção (etapas 5 e 6): PNGs feitos aqui (não pelo Flow) e o piloto com prompt aprovado.
import { deflateSync } from "node:zlib";
import { expect, type APIRequestContext } from "@playwright/test";

function crc32(buf: Buffer): number {
  let c = ~0;
  for (const byte of buf) {
    c ^= byte;
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return ~c >>> 0;
}

export function png(width: number, height: number, rgb: [number, number, number]): Buffer {
  const chunk = (kind: string, data: Buffer) => {
    const len = Buffer.alloc(4);
    len.writeUInt32BE(data.length);
    const body = Buffer.concat([Buffer.from(kind, "ascii"), data]);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(body));
    return Buffer.concat([len, body, crc]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.set([8, 2, 0, 0, 0], 8);
  const row = Buffer.concat([Buffer.from([0]), Buffer.from(Array.from({ length: width }, () => rgb).flat())]);
  const raw = Buffer.concat(Array.from({ length: height }, () => row));
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk("IHDR", header), chunk("IDAT", deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

/** Piloto vinculado com o bloco 01 aprovado e um prompt aprovado para ele (pela API). */
export async function pilotWithApprovedPrompt(request: APIRequestContext): Promise<string> {
  const packages = (await (await request.get("/api/packages")).json()) as { package_id: string; readable: boolean }[];
  const pilot = packages.find((item) => item.readable)!;
  const imported = await request.post("/api/imports/pilot", {
    data: { package_id: pilot.package_id, mode: "link", name: "Piloto — Flow assistido", allow_duplicate: true },
  });
  expect(imported.ok(), await imported.text()).toBe(true);
  const projectId = ((await imported.json()) as { project_id: string }).project_id;
  const ws = (await (await request.get(`/api/projects/${projectId}`)).json()) as { blocks: { id: string; position: number; revision: number }[] };
  const block = ws.blocks.find((b) => b.position === 1)!;
  const approve = (subject_type: string, subject_id: string, subject_revision: number) =>
    request.post("/api/approvals", { data: { subject_type, subject_id, subject_revision, decision: "approved" } });
  expect((await approve("storyboard_block", block.id, block.revision)).ok()).toBe(true);
  const created = await request.post(`/api/blocks/${block.id}/prompt`, {
    data: { expected_block_revision: block.revision, entity_versions: [], fields: { identity: "Personagem verde em forma do número 6.", camera: "Plano médio, câmera parada.", style: "Animação 3D." } },
  });
  expect(created.ok(), await created.text()).toBe(true);
  const prompt = (await created.json()) as { id: string; revision: number };
  const decided = await approve("prompt", prompt.id, prompt.revision);
  expect(decided.ok(), await decided.text()).toBe(true);
  return projectId;
}
