// Rascunho do roteiro autoral na interface: conferências antes de enviar (as mesmas regras que o servidor aplica) e
// os rascunhos de “Dividir” e “Unir” (D-P3: a estrutura muda por uma revisão do roteiro; a chave da cena fica e a
// origem vai em derived_from). Nada aqui grava: “Propor esta revisão” envia e o servidor confere de novo.
import type {
  AuthoredLine,
  AuthoredScene,
  AuthoredStory,
} from "../../api/types";

export const S = 1_000_000;
export const MIN_SCENE_US = 1 * S;
export const MAX_SCENE_US = 20 * S;
export const MAX_TOTAL_US = 180 * S;

export interface DraftProblem {
  scene: number | null; // índice da cena (null = a obra toda)
  line?: number;
  message: string;
}

export function emptyScene(): AuthoredScene {
  return {
    key: null,
    title: "",
    planned_duration_us: 5 * S,
    where: "",
    what: "",
    starts: "",
    ends: "",
    acting: [],
    objects: "",
    camera: "",
    cast: [],
    setting: null,
    props: [],
    derived_from: [],
    lines: [],
  };
}

export function emptyStory(): AuthoredStory {
  return { title: "", logline: "", synopsis: "", cast: [] };
}

export function totalUs(scenes: AuthoredScene[]): number {
  return scenes.reduce((sum, s) => sum + s.planned_duration_us, 0);
}

export function sceneLabel(scenes: AuthoredScene[], index: number): string {
  const scene = scenes[index];
  return scene?.key ? `Cena ${scene.key}` : `Cena nova ${index + 1}`;
}

/** As mesmas regras do servidor, para avisar antes de enviar (o servidor confere de novo e recusa sem gravar). */
export function validateDraft(
  story: AuthoredStory,
  scenes: AuthoredScene[],
): DraftProblem[] {
  const out: DraftProblem[] = [];
  if (!story.title.trim())
    out.push({ scene: null, message: "Dê um título à história." });
  if (scenes.length === 0)
    out.push({
      scene: null,
      message: "O roteiro precisa de pelo menos uma cena.",
    });
  if (scenes.length > 60)
    out.push({ scene: null, message: "No máximo 60 cenas nesta fase." });
  const total = totalUs(scenes);
  if (total > MAX_TOTAL_US)
    out.push({
      scene: null,
      message: `A obra soma ${(total / S).toFixed(1).replace(".", ",")} s; o máximo é 180 s.`,
    });
  scenes.forEach((scene, i) => {
    const label = sceneLabel(scenes, i);
    if (!scene.title.trim())
      out.push({ scene: i, message: `${label}: falta o título.` });
    if (
      scene.planned_duration_us < MIN_SCENE_US ||
      scene.planned_duration_us > MAX_SCENE_US
    )
      out.push({
        scene: i,
        message: `${label}: a duração precisa ficar entre 1 e 20 s.`,
      });
    const cast = new Set(scene.cast.map((c) => c.entity_id));
    scene.lines.forEach((line, j) => {
      if (!line.text.trim())
        out.push({
          scene: i,
          line: j,
          message: `${label}, fala ${j + 1}: o texto está vazio.`,
        });
      if (!(
        line.start_us >= 0 &&
        line.start_us < line.end_us &&
        line.end_us <= scene.planned_duration_us
      ))
        out.push({
          scene: i,
          line: j,
          message: `${label}, fala ${j + 1}: fica fora da cena (0 a ${(scene.planned_duration_us / S).toFixed(2).replace(".", ",")} s).`,
        });
      if (!line.speaker_entity_id && !line.speaker_label?.trim())
        out.push({
          scene: i,
          line: j,
          message: `${label}, fala ${j + 1}: escolha quem fala.`,
        });
      if (line.speaker_entity_id && !cast.has(line.speaker_entity_id))
        out.push({
          scene: i,
          line: j,
          message: `${label}, fala ${j + 1}: quem fala precisa estar no elenco da cena.`,
        });
    });
  });
  return out;
}

/** Rascunho da divisão em ``atUs``: a primeira parte mantém a chave; a segunda nasce nova, com derived_from. Fala que
 * termina antes do ponto fica na primeira; a que começa depois vai para a segunda (mesmo tempo da obra); a que
 * atravessa o ponto fica na primeira, MARCADA, para a pessoa decidir. */
export function splitScene(
  scenes: AuthoredScene[],
  index: number,
  atUs: number,
): { scenes: AuthoredScene[]; crossing: number[] } {
  const scene = scenes[index];
  if (
    !scene ||
    atUs < MIN_SCENE_US ||
    scene.planned_duration_us - atUs < MIN_SCENE_US
  )
    return { scenes, crossing: [] };
  const first: AuthoredLine[] = [];
  const second: AuthoredLine[] = [];
  const crossing: number[] = [];
  for (const line of scene.lines) {
    if (line.end_us <= atUs) first.push(line);
    else if (line.start_us >= atUs)
      second.push({
        ...line,
        start_us: line.start_us - atUs,
        end_us: line.end_us - atUs,
      });
    else {
      crossing.push(first.length);
      first.push(line);
    }
  }
  const head: AuthoredScene = {
    ...scene,
    planned_duration_us: atUs,
    lines: first,
  };
  const tail: AuthoredScene = {
    ...scene,
    key: null,
    title: `${scene.title} (parte 2)`,
    planned_duration_us: scene.planned_duration_us - atUs,
    lines: second,
    derived_from: scene.key ? [scene.key] : [],
  };
  return {
    scenes: [...scenes.slice(0, index), head, tail, ...scenes.slice(index + 1)],
    crossing,
  };
}

function join(a: string, b: string): string {
  if (!b || a === b) return a;
  if (!a) return b;
  return `${a} ${b}`;
}

/** Rascunho da união com a cena seguinte: a de cima mantém a chave; textos juntos, elenco e objetos somados, falas da
 * de baixo deslocadas pela duração da de cima; derived_from com as duas chaves. */
export function mergeWithNext(
  scenes: AuthoredScene[],
  index: number,
): AuthoredScene[] {
  const a = scenes[index];
  const b = scenes[index + 1];
  if (!a || !b) return scenes;
  const castIds = new Set(a.cast.map((c) => c.entity_id));
  const propIds = new Set(a.props.map((c) => c.entity_id));
  const actingIds = new Set(a.acting.map((c) => c.entity_id));
  const merged: AuthoredScene = {
    ...a,
    planned_duration_us: a.planned_duration_us + b.planned_duration_us,
    what: join(a.what, b.what),
    ends: b.ends || a.ends,
    objects: join(a.objects, b.objects),
    camera: join(a.camera, b.camera),
    where: a.where || b.where,
    cast: [...a.cast, ...b.cast.filter((c) => !castIds.has(c.entity_id))],
    props: [...a.props, ...b.props.filter((c) => !propIds.has(c.entity_id))],
    acting: [
      ...a.acting,
      ...b.acting.filter((c) => !actingIds.has(c.entity_id)),
    ],
    lines: [
      ...a.lines,
      ...b.lines.map((l) => ({
        ...l,
        start_us: l.start_us + a.planned_duration_us,
        end_us: l.end_us + a.planned_duration_us,
      })),
    ],
    derived_from: [a.key, b.key].filter((k): k is string => !!k),
  };
  return [...scenes.slice(0, index), merged, ...scenes.slice(index + 2)];
}
