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

// ---------------------------------------------------------------- união de cenas (AF2 do parecer 199d3eb)

export type MergeChoice = "a" | "b" | "ambos";

/** O que não cabe numa cena única: a pessoa escolhe; nada é descartado em silêncio. ``a`` e ``b`` são os valores da
 * cena de cima e da de baixo (texto, ou "item|aparência" para cenário e aparências). */
export interface MergeConflict {
  id: string;
  kind: "texto" | "cenario" | "aparencia" | "atuacao";
  label: string;
  entity_id?: string;
  a: string;
  b: string;
  options: MergeChoice[];
}

function joinText(a: string, b: string, sep = " "): string {
  if (!b || a === b) return a;
  if (!a) return b;
  return `${a}${sep}${b}`;
}

const ref = (r: { entity_id: string; variant_id?: string | null } | null) =>
  r ? `${r.entity_id}|${r.variant_id ?? ""}` : "";

/** Conflitos da união da cena ``index`` com a seguinte. Vazio = tudo é compatível (a união não perde nada). */
export function mergeConflicts(
  scenes: AuthoredScene[],
  index: number,
): MergeConflict[] {
  const a = scenes[index];
  const b = scenes[index + 1];
  if (!a || !b) return [];
  const out: MergeConflict[] = [];
  const text = (id: string, label: string, x: string, y: string) => {
    if (x && y && x !== y)
      out.push({
        id,
        kind: "texto",
        label,
        a: x,
        b: y,
        options: ["a", "b", "ambos"],
      });
  };
  text("title", "Título", a.title, b.title);
  text("where", "Onde", a.where, b.where);
  text("camera", "Câmera", a.camera, b.camera);
  if (a.setting && b.setting && ref(a.setting) !== ref(b.setting)) {
    out.push({
      id: "setting",
      kind: "cenario",
      label: "Cenário (uma cena tem um cenário)",
      a: ref(a.setting),
      b: ref(b.setting),
      options: ["a", "b"],
    });
  }
  for (const [field, label] of [
    ["cast", "Aparência"],
    ["props", "Aparência do objeto"],
  ] as const) {
    for (const x of a[field]) {
      const y = b[field].find((c) => c.entity_id === x.entity_id);
      if (y && (x.variant_id ?? null) !== (y.variant_id ?? null)) {
        out.push({
          id: `${field}:${x.entity_id}`,
          kind: "aparencia",
          label,
          entity_id: x.entity_id,
          a: ref(x),
          b: ref(y),
          options: ["a", "b"],
        });
      }
    }
  }
  for (const x of a.acting) {
    const y = b.acting.find((c) => c.entity_id === x.entity_id);
    if (
      y &&
      (x.visible !== y.visible || x.emotion !== y.emotion) &&
      (y.visible || y.emotion) &&
      (x.visible || x.emotion)
    ) {
      out.push({
        id: `acting:${x.entity_id}`,
        kind: "atuacao",
        label: "Atuação",
        entity_id: x.entity_id,
        a: [x.visible, x.emotion].filter(Boolean).join(" · "),
        b: [y.visible, y.emotion].filter(Boolean).join(" · "),
        options: ["a", "b", "ambos"],
      });
    }
  }
  return out;
}

function pick<T>(
  choice: MergeChoice | undefined,
  x: T,
  y: T,
  both: () => T,
): T {
  return choice === "b" ? y : choice === "ambos" ? both() : x;
}

/** Une a cena ``index`` à seguinte. Com conflito sem escolha, nada muda: devolve as cenas como estavam e a lista do que
 * falta decidir (as duas cenas ficam preservadas até a decisão). O que é compatível é conservado: textos somados, a
 * passagem do meio (Termina da de cima, Começa da de baixo) guardada no O que acontece, elencos e objetos unidos, falas
 * da de baixo deslocadas pela duração da de cima; derived_from com as duas chaves. */
export function mergeWithNext(
  scenes: AuthoredScene[],
  index: number,
  choices: Record<string, MergeChoice> = {},
): { scenes: AuthoredScene[]; pending: MergeConflict[] } {
  const a = scenes[index];
  const b = scenes[index + 1];
  if (!a || !b) return { scenes, pending: [] };
  const pending = mergeConflicts(scenes, index).filter((c) => !choices[c.id]);
  if (pending.length) return { scenes, pending };
  const passage = [a.ends, b.starts].filter(Boolean).join(" → ");
  const what = [
    a.what,
    passage ? `Passagem no meio da cena: ${passage}.` : "",
    b.what,
  ]
    .filter(Boolean)
    .join(" ");
  const mergeRefs = (field: "cast" | "props") => [
    ...a[field].map((x) => {
      const y = b[field].find((c) => c.entity_id === x.entity_id);
      return y && choices[`${field}:${x.entity_id}`] === "b" ? y : x;
    }),
    ...b[field].filter(
      (y) => !a[field].some((x) => x.entity_id === y.entity_id),
    ),
  ];
  const acting = [
    ...a.acting.map((x) => {
      const y = b.acting.find((c) => c.entity_id === x.entity_id);
      if (!y) return x;
      if (!x.visible && !x.emotion) return y;
      return pick(choices[`acting:${x.entity_id}`], x, y, () => ({
        entity_id: x.entity_id,
        visible: joinText(x.visible, y.visible, "; depois, "),
        emotion: joinText(x.emotion, y.emotion, " → "),
      }));
    }),
    ...b.acting.filter(
      (y) => !a.acting.some((x) => x.entity_id === y.entity_id),
    ),
  ];
  const merged: AuthoredScene = {
    ...a,
    title:
      pick(choices.title, a.title, b.title, () => `${a.title} / ${b.title}`) ||
      b.title,
    where:
      pick(choices.where, a.where, b.where, () =>
        joinText(a.where, b.where, "; depois, "),
      ) || b.where,
    camera:
      pick(choices.camera, a.camera, b.camera, () =>
        joinText(a.camera, b.camera, "; depois, "),
      ) || b.camera,
    planned_duration_us: a.planned_duration_us + b.planned_duration_us,
    what,
    starts: a.starts || b.starts,
    ends: b.ends || a.ends,
    objects: joinText(a.objects, b.objects),
    setting:
      a.setting && b.setting
        ? pick(choices.setting, a.setting, b.setting, () => a.setting)
        : (a.setting ?? b.setting),
    cast: mergeRefs("cast"),
    props: mergeRefs("props"),
    acting,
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
  return {
    scenes: [...scenes.slice(0, index), merged, ...scenes.slice(index + 2)],
    pending: [],
  };
}
