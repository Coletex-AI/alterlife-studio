// T67: "Arquivar" no mesmo lugar e com o mesmo texto em todo tipo que a pessoa cria (Coletex, 12/10: "não tem nenhuma
// opção de remover nada"). Arquivar só tira das listas e de Para aprovar; nada é apagado e Mais → Arquivados devolve.
import { useState } from "react";
import { Archive } from "lucide-react";
import { api, errorMessage, type ArchiveKind } from "../api/client";
import { announcePendingCounts } from "../lib/pendingCount";
import { useConfirm, useToast } from "./feedback";
import { Button } from "./ui";

const WHAT: Record<ArchiveKind, string> = {
  projeto: "o projeto",
  influencer: "o influencer",
  movimento: "o vídeo de referência",
  pedido_video: "o pedido de vídeo",
  post: "o post",
  publicacao: "o rascunho de publicação",
  ficha_gemini: "o pedido de ficha",
  voz: "a voz",
};

interface Props {
  kind: ArchiveKind;
  itemId: string;
  /** Nome que a pessoa reconhece (vai na pergunta e no aviso). */
  name: string;
  /** Depois de arquivar: recarregar a lista (ou sair da página do item). */
  onArchived: () => void;
  className?: string;
}

export function ArchiveButton({ kind, itemId, name, onArchived, className }: Props) {
  const confirm = useConfirm();
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  async function run() {
    const ok = await confirm({
      title: `Arquivar ${WHAT[kind]} “${name}”?`,
      body: "Sai das listas e de Para aprovar. Nada é apagado: Mais → Arquivados mostra tudo e Restaurar devolve.",
      confirmLabel: "Arquivar",
    });
    if (!ok) return;
    setBusy(true);
    try {
      await api.archiveItem(kind, itemId);
      notify(`“${name}” foi para Mais → Arquivados. Nada foi apagado.`, "success");
      onArchived();
      // O que foi arquivado sai de Para aprovar: o número do topo acompanha (falha de leitura mantém o último).
      void api.pendingDecisions().then(data => announcePendingCounts(data), () => undefined);
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      setBusy(false);
    }
  }
  return (
    <Button size="sm" variant="ghost" icon={Archive} className={className} disabled={busy} aria-label={`Arquivar ${name}`}
      data-archive-kind={kind} onClick={() => void run()}>
      {busy ? "Arquivando…" : "Arquivar"}
    </Button>
  );
}
