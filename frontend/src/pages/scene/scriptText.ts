// Leitura do roteiro de produção para a Área de Trabalho da Cena (protótipo Antigravity rev. 4): separa o texto que o
// estúdio já grava (Ação e Falas do prompt) nos blocos do layout — onde, o que acontece, começa/termina, atuação por
// personagem, objetos, falas com os tempos. Só quando o texto já vem nessa forma: o que não se encaixa fica como está
// (em “outras indicações” ou no texto integral), nada é inventado, resumido ou preenchido com dados de outra cena.

export interface ActingEntry {
  name: string;
  look: string | null;
  seen: string | null;
  emotion: string | null;
  intention: string | null;
  change: string | null;
  /** Trechos da linha que não têm rótulo conhecido (ficam visíveis, sem interpretação). */
  other: string[];
}

export interface ParsedAction {
  where: string | null;
  what: string | null;
  starts: string | null;
  ends: string | null;
  acting: ActingEntry[];
  objects: string | null;
  /** Linhas fora da forma conhecida (ex.: direção escrita à mão), na ordem. */
  extra: string[];
}

export interface DialogueLine {
  speaker: string;
  text: string;
  time: string | null;
  note: string | null;
}

export interface ParsedDialogue {
  lines: DialogueLine[];
  /** Avisos de continuidade sonora e instruções gerais (ex.: fala gerada em outra cena). */
  notices: string[];
}

const PREFIXES: [keyof Pick<ParsedAction, "where" | "what" | "starts" | "ends" | "objects">, string][] = [
  ["where", "Onde:"],
  ["what", "O que acontece:"],
  ["starts", "Começa:"],
  ["ends", "Termina:"],
  ["objects", "Objetos:"],
];

function actingLine(line: string): ActingEntry | null {
  const match = /^[•·-]\s*(.+?)(?:\s\[([^\]]+)\])?:\s(.+)$/.exec(line);
  if (!match) return null;
  const entry: ActingEntry = { name: match[1]!.trim(), look: match[2]?.trim() ?? null, seen: null, emotion: null, intention: null, change: null, other: [] };
  const body = match[3]!.trim().replace(/\.$/, "");
  for (const part of body.split(" · ")) {
    const piece = part.trim();
    const value = (label: RegExp) => piece.replace(label, "").trim();
    if (/^o que se vê:/i.test(piece)) entry.seen = value(/^o que se vê:/i);
    else if (/^emoção[^:]*:/i.test(piece)) entry.emotion = value(/^emoção[^:]*:/i);
    else if (/^intenção:/i.test(piece)) entry.intention = value(/^intenção:/i);
    else if (/^muda:/i.test(piece)) entry.change = value(/^muda:/i);
    else if (piece) entry.other.push(piece);
  }
  return entry;
}

/** Ação do prompt nos blocos do layout; ``null`` quando o texto não está na forma gravada pelo estúdio. */
export function parseAction(text: string | null | undefined): ParsedAction | null {
  if (!text?.trim()) return null;
  const out: ParsedAction = { where: null, what: null, starts: null, ends: null, acting: [], objects: null, extra: [] };
  let known = 0;
  let inActing = false;
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    const prefix = PREFIXES.find(([, p]) => line.startsWith(p));
    if (prefix && out[prefix[0]] === null) {
      out[prefix[0]] = line.slice(prefix[1].length).trim();
      known++;
      inActing = false;
      continue;
    }
    if (line === "Atuação:") {
      inActing = true;
      known++;
      continue;
    }
    const acting = inActing ? actingLine(line) : null;
    if (acting) out.acting.push(acting);
    else out.extra.push(line);
  }
  return known > 0 ? out : null;
}

const SPEECH = /^(.+?):\s*“(.+)”\s*\((.+?\ss)\snesta cena(?:;\s*(.+))?\)\s*\.?$/;

/** Falas do prompt (uma por linha, com o tempo na cena); ``null`` quando nenhuma linha está nessa forma. */
export function parseDialogue(text: string | null | undefined): ParsedDialogue | null {
  if (!text?.trim()) return null;
  const out: ParsedDialogue = { lines: [], notices: [] };
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    const match = SPEECH.exec(line);
    if (match) out.lines.push({ speaker: match[1]!.trim(), text: match[2]!.trim(), time: match[3]!.trim(), note: match[4]?.trim() ?? null });
    else out.notices.push(line);
  }
  return out.lines.length ? out : null;
}
