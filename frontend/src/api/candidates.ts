// Personagens novos (G01): candidato do Colab, Gemini ou Fenaky, como o servidor devolve (GET /api/candidatos).
export type CandidateState = "pending" | "variation" | "approved" | "rejected" | "withdrawn";
export type CandidateKind = "character" | "setting" | "prop";
export type CandidateOrigin = "colab" | "gemini" | "fenaky" | "gemini-web";

/** X01/X02: lote “Gerar ficha pelo Gemini” (frente, folha 16:9 recortada, close e expressões; uma por vez). */
export type GeminiSheetState = "queued" | "done" | "failed" | "cancelled";
export interface GeminiSheetRequest {
  id: string;
  view: string;
  label: string;
  /** review: parado para Coletex conferir (download falhou, folha sem 4 figuras, vista igual à frente duas vezes). */
  state: "queued" | "sending" | "done" | "failed" | "cancelled" | "refused" | "review";
  attempts: number;
  account: number | null;
  duration_ms: number | null;
  sha256: string | null;
  width: number | null;
  height: number | null;
  last_error: string | null;
  prompt: string;
  refusal_text: string | null;
  prompt_history: { prompt: string; refusal_text: string | null; at: string; motivo?: string }[];
  image_url: string | null;
  /** Semelhança de pose com a frente (0–1); a partir de 0,12 a vista é “repetida”. */
  pose_similarity: number | null;
  /** Correspondências locais por vista com a frente; null exige conferência humana. */
  identity_scores?: Record<string, number | null>;
}
export interface GeminiSheet {
  id: string;
  name: string;
  kind: CandidateKind;
  style: string;
  description: string;
  state: GeminiSheetState;
  variation_of: string | null;
  candidate_id: string | null;
  created_at: string;
  finished_at: string | null;
  message: string | null;
  requested_by: string;
  conversation_url: string | null;
  conversation_images: number;
  requests: GeminiSheetRequest[];
}
export interface GeminiSheetCreate {
  name: string;
  kind: CandidateKind;
  style: string;
  description: string;
  reference_base64?: string | null;
  reference_note?: string;
  /** Só estas vistas (a frente sempre entra). Sem o campo: as 8 do plano. */
  views?: string[];
}

export interface CandidateView {
  view: string;
  label: string;
  file: string;
  url: string;
  sha256: string;
  width: number;
  height: number;
  seed: number | null;
  prompt: string;
}

export interface Candidate {
  id: string;
  external_id: string;
  origin: CandidateOrigin;
  origin_label: string;
  kind: CandidateKind;
  kind_label: string;
  style: string;
  name: string;
  identity_spec: string;
  style_spec: string;
  model: string;
  lora: string | null;
  seed: number | null;
  prompt: string;
  license: string;
  reference: { descricao: string; arquivo: string | null; sha256: string | null; url: string | null };
  views: CandidateView[];
  provenance_line: string;
  state: CandidateState;
  submitted_by: string;
  submitted_kind: "agent" | "human";
  created_at: string;
  decided_by: string | null;
  decided_at: string | null;
  decision_note: string | null;
  variation_of: string | null;
  variation_request_id: string | null;
  suggested_project_id: string | null;
  project_id: string | null;
  entity_id: string | null;
}

export interface CandidateSubmission {
  created: boolean;
  candidate: Candidate;
}

// O navegador lê somente os PNGs nomeados pelo manifesto; o backend converte e valida o candidato.
export async function antigravityFolder(files: FileList | File[]): Promise<File> {
  const list = [...files];
  const manifests = list.filter((file) => file.name === "pacote.json");
  const manifest = manifests[0];
  if (manifests.length !== 1 || !manifest) throw new Error("Selecione a pasta de um personagem, com um único pacote.json.");
  const bundle = JSON.parse((await manifest.text()).replace(/^\uFEFF/, ""));
  if (bundle?.schema !== "antigravity.character-candidate/1" || !Array.isArray(bundle.vistas)) {
    throw new Error("pacote.json deve usar antigravity.character-candidate/1 e trazer vistas.");
  }
  const parent = manifest.webkitRelativePath.slice(0, -manifest.name.length);
  const images: Record<string, string> = {};
  let size = manifest.size;
  for (const view of bundle.vistas) {
    const name = view?.arquivo;
    if (typeof name !== "string" || /[/\\]/.test(name) || !/\.png$/i.test(name)) {
      throw new Error("Cada vista deve citar um PNG pelo nome, na mesma pasta de pacote.json.");
    }
    if (name in images) continue;
    const image = list.find((file) => (file.webkitRelativePath || file.name) === parent + name);
    if (!image) throw new Error(`Falta o arquivo ${name} na pasta selecionada.`);
    size += Math.ceil(image.size / 3) * 4;
    if (image.size > 20 * 1024 * 1024 || size > 96 * 1024 * 1024) {
      throw new Error("Limite: 20 MB por PNG e 96 MB para o pacote com imagens.");
    }
    images[name] = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error(`Não foi possível ler ${name}.`));
      reader.onload = () => resolve(String(reader.result).slice(String(reader.result).indexOf(",") + 1));
      reader.readAsDataURL(image);
    });
  }
  return new File([JSON.stringify({ ...bundle, files: images })], "antigravity.json", { type: "application/json" });
}
