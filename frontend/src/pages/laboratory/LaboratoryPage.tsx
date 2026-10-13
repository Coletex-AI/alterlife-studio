import {
  BookOpen,
  Check,
  Copy,
  ExternalLink,
  Eye,
  FileSearch,
  FileText,
  FlaskConical,
  FolderOpen,
  Image as ImageIcon,
  Info,
  Mic,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type {
  EstatisticasLaboratorio,
  EvidenciaDetalhe,
  ExercicioReutilizacaoIn,
  ExercicioReutilizacaoView,
  ExportarIdeiaAutoralOut,
  FichaDramaticaView,
  MecanismoView,
  OrigemFicha,
  ProjectSummary,
  ReferenciaDetalhe,
  ReferenciaResumo,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, cx, EmptyState } from "../../components/ui";
import { paths, useLeaveGuard, useNavigation } from "../../navigation";
import { LinkAnalysis } from "./LinkAnalysis";

// Papéis e cenas vêm de vários formatos de ficha (agente, Gemini, ClaudeOMP/Codex): leitura tolerante.
type ItemFicha = Record<string, unknown>;
const textoDe = (v: unknown): string => (typeof v === "string" ? v.trim() : typeof v === "number" ? String(v) : "");
const segundos = (n: number) => n.toLocaleString("pt-BR", { maximumFractionDigits: 2 });

function seloDaFicha(estado: string | null | undefined, origem: string | null | undefined): string {
  const normalizado = estado?.toLowerCase();
  const proposta = !normalizado || normalizado === "proposta" || normalizado.startsWith("ficha proposta");
  return `${proposta ? "Ficha proposta" : estado} · ${origem?.trim() || "sem origem registrada"}`;
}

/** Intervalo da cena, ou null quando a ficha gravou o tempo como nulo (ou não gravou). */
function tempoDaCena(cena: ItemFicha): string | null {
  const inicio = cena.inicio_s ?? cena.segundo;
  if (typeof inicio !== "number") return null;
  return typeof cena.fim_s === "number" ? `${segundos(inicio)}–${segundos(cena.fim_s)} s` : `${segundos(inicio)} s`;
}

function atributosDoPapel(papel: ItemFicha): Array<[string, string]> {
  const fala = typeof papel.fala === "boolean" ? (papel.fala ? "sim" : "não") : "";
  const pares: Array<[string, string]> = [
    ["Função", textoDe(papel.funcao)],
    ["Gênero", textoDe(papel.genero_personagem)],
    ["Visual", textoDe(papel.identidade_visual) || textoDe(papel.descricao_visual)],
    ["Emoções", textoDe(papel.emocoes)],
    ["Fala", fala],
  ];
  return pares.filter(([, valor]) => valor);
}

const TODAS_ORIGENS = "__todas__";

interface Props {
  refCode?: string;
  mechanismName?: string;
  ideaId?: number;
  subview?: "acervo" | "mecanismos" | "oficina";
}

const EMPTY_IDEA_FORM: ExercicioReutilizacaoIn = {
  mecanismo_nome: "",
  titulo_exercicio: "",
  premissa_autoral: "",
  personagens_alocados: "Mentora, jovem aprendiz e cliente (2 a 3 personagens sugeridos)",
  cenarios_previstos: "Oficina principal, sala de atendimento",
  grade_batidas: [
    { numero: 1, tempo_estimado_s: 8, titulo: "Estabelecimento", descricao: "Apresentação da situação e papéis.", personagens: ["Mentora", "Aprendiz"] },
    { numero: 2, tempo_estimado_s: 14, titulo: "Aplicação do Mecanismo", descricao: "Momento chave da reviravolta ou teste.", personagens: ["Aprendiz"] },
    { numero: 3, tempo_estimado_s: 8, titulo: "Desfecho e Consequência", descricao: "Resolução do dilema e novo equilíbrio.", personagens: ["Mentora", "Aprendiz", "Cliente"] },
  ],
};

export function LaboratoryPage({ refCode, mechanismName, ideaId, subview: initialSubview }: Props) {
  const { navigate } = useNavigation();
  const toast = useToast();

  const [currentSubview, setCurrentSubview] = useState<"acervo" | "mecanismos" | "oficina">(
    initialSubview ?? (mechanismName ? "oficina" : "acervo")
  );

  // Filtros e busca do Acervo
  const [search, setSearch] = useState("");
  const referenceSearch = useRef<HTMLInputElement>(null);
  const [filterMode, setFilterMode] = useState<"todos" | "analise_disponivel" | "com_ficha" | "sem_ficha" | "so_link">("todos");
  const [hookFilter, setHookFilter] = useState<string>("todos");
  // Origem da ficha (texto de origem_sessao); "" é uma origem real: ficha sem origem registrada.
  const [originFilter, setOriginFilter] = useState<string>(TODAS_ORIGENS);
  const [origins, setOrigins] = useState<OrigemFicha[]>([]);
  const [selectedCode, setSelectedCode] = useState<string>(refCode ?? "ref_filhas_diferentes");
  const [detailTab, setDetailTab] = useState<"evidencias" | "ficha">("evidencias");

  // Dados do backend
  const [stats, setStats] = useState<EstatisticasLaboratorio | null>(null);
  const [references, setReferences] = useState<ReferenciaResumo[]>([]);
  const [loadingRefs, setLoadingRefs] = useState(false);

  // Detalhe da referência selecionada
  const [selectedRef, setSelectedRef] = useState<ReferenciaDetalhe | null>(null);
  const [evidence, setEvidence] = useState<EvidenciaDetalhe | null>(null);
  const [ficha, setFicha] = useState<FichaDramaticaView | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailVersion, setDetailVersion] = useState(0);
  const completedAnalyses = useRef(new Set<string>());

  // Mecanismos e Ideias
  const [mechanisms, setMechanisms] = useState<MecanismoView[]>([]);
  const [ideas, setIdeas] = useState<ExercicioReutilizacaoView[]>([]);
  const [loadingMechanisms, setLoadingMechanisms] = useState(false);

  // Formulário da Oficina de Ideia Autoral
  const [form, setForm] = useState<ExercicioReutilizacaoIn>(() => ({
    ...EMPTY_IDEA_FORM,
    mecanismo_nome: mechanismName ?? "",
  }));
  const [baselineForm, setBaselineForm] = useState<ExercicioReutilizacaoIn>(() => ({
    ...EMPTY_IDEA_FORM,
    mecanismo_nome: mechanismName ?? "",
  }));
  const [editingIdeaId, setEditingIdeaId] = useState<number | null>(ideaId ?? null);
  const [savingIdea, setSavingIdea] = useState(false);
  const ideaTitle = useRef<HTMLInputElement>(null);

  function focusIdea() {
    setCurrentSubview("oficina");
    window.requestAnimationFrame(() => ideaTitle.current?.focus());
  }

  // Carregamento de ideia por URL (P1)
  const [loadingIdeaUrl, setLoadingIdeaUrl] = useState(false);
  const [ideaUrlError, setIdeaUrlError] = useState<string | null>(null);

  // Guarda de alterações não salvas cobrindo formulário completo incl. batidas (P2)
  const isDirty = useMemo(() => {
    return JSON.stringify(form) !== JSON.stringify(baselineForm);
  }, [form, baselineForm]);
  useLeaveGuard(isDirty);

  const confirmDiscard = useCallback(() => {
    if (!isDirty) return true;
    return window.confirm("Há alterações não salvas no rascunho da ideia. Deseja descartar?");
  }, [isDirty]);

  // Handoff de projeto e exportação
  const [projectsList, setProjectsList] = useState<ProjectSummary[]>([]);
  const [targetProjectId, setTargetProjectId] = useState<string>("");
  const [applyingToProject, setApplyingToProject] = useState(false);
  const [creatingProject, setCreatingProject] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  // Trava compartilhada de escrita no modal (P2)
  const isTransferring = creatingProject || applyingToProject;
  // Mapeia ideaId -> project_id criado para permitir retry no mesmo projeto sem duplicar vazios
  const createdProjectByIdeaRef = useRef<Map<number, string>>(new Map());

  // Token compartilhado para proteção contra corridas no modal de exportação (P2)
  const exportTokenRef = useRef(0);
  const [exportModalIdea, setExportModalIdea] = useState<ExercicioReutilizacaoView | null>(null);
  const [exportScriptPayload, setExportScriptPayload] = useState<ExportarIdeiaAutoralOut | null>(null);
  const [loadingExport, setLoadingExport] = useState(false);
  // Carregamento de estatísticas honesto
  const [loadingStats, setLoadingStats] = useState(false);
  const [statsError, setStatsError] = useState<string | null>(null);
  const [originsError, setOriginsError] = useState<string | null>(null);

  const refreshStats = useCallback(async () => {
    setLoadingStats(true);
    setStatsError(null);
    try {
      const s = await api.getLaboratoryStats();
      setStats(s);
    } catch (e) {
      setStatsError(errorMessage(e));
    } finally {
      setLoadingStats(false);
    }
  }, []);

  // Origens das fichas para o filtro; falha aparece ao lado do filtro, sem bloquear o acervo.
  useEffect(() => {
    let active = true;
    api.listLaboratoryFichaOrigins()
      .then((list) => { if (active) setOrigins(list); })
      .catch((e) => { if (active) setOriginsError(errorMessage(e)); });
    return () => {
      active = false;
    };
  }, []);

  // Efeito: Carrega ideia por URL se ideaId informado (P1)
  useEffect(() => {
    if (!ideaId) return;
    let active = true;
    setLoadingIdeaUrl(true);
    setIdeaUrlError(null);

    api.getLaboratoryIdea(ideaId)
      .then((item) => {
        if (!active) return;
        const loaded: ExercicioReutilizacaoIn = {
          mecanismo_nome: item.mecanismo_nome,
          titulo_exercicio: item.titulo_exercicio,
          premissa_autoral: item.premissa_autoral,
          personagens_alocados: item.personagens_alocados,
          cenarios_previstos: item.cenarios_previstos,
          grade_batidas: item.grade_batidas.length > 0 ? item.grade_batidas : EMPTY_IDEA_FORM.grade_batidas,
        };
        setForm(loaded);
        setBaselineForm(loaded);
        setEditingIdeaId(item.id);
        setCurrentSubview("oficina");
        setLoadingIdeaUrl(false);
      })
      .catch((err) => {
        if (!active) return;
        setLoadingIdeaUrl(false);
        setEditingIdeaId(null);
        setIdeaUrlError(`Ideia #${ideaId} não encontrada no laboratório: ${errorMessage(err)}`);
        toast(`Ideia #${ideaId} não encontrada.`, "error");
      });

    return () => {
      active = false;
    };
  }, [ideaId, toast]);
  // Carrega lista de referências com filtro
  const refreshReferences = useCallback(async () => {
    setLoadingRefs(true);
    try {
      const params: { estado?: string; com_ficha?: boolean; origem_ficha?: string; tipo_gancho?: string; busca?: string } = {};
      if (filterMode === "analise_disponivel" || filterMode === "so_link") {
        params.estado = filterMode;
      } else if (filterMode === "com_ficha" || filterMode === "sem_ficha") {
        params.com_ficha = filterMode === "com_ficha";
      }
      if (originFilter !== TODAS_ORIGENS) {
        params.origem_ficha = originFilter;
      }
      if (hookFilter && hookFilter !== "todos") {
        params.tipo_gancho = hookFilter;
      }
      if (search.trim()) {
        params.busca = search.trim();
      }
      const list = await api.listLaboratoryReferences(params);
      setReferences(list);

      // Se a selecionada não estiver na lista e a lista tiver itens, seleciona o primeiro
      if (list.length > 0 && !list.some((r) => r.codigo === selectedCode)) {
        const first = list[0];
        if (first) setSelectedCode(first.codigo);
      }
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setLoadingRefs(false);
    }
  }, [filterMode, originFilter, hookFilter, search, selectedCode, toast]);

  // Carrega mecanismos
  const refreshMechanisms = useCallback(async () => {
    setLoadingMechanisms(true);
    try {
      const ms = await api.listLaboratoryMechanisms();
      setMechanisms(ms);
    } catch (e) {
      console.error("Falha ao carregar mecanismos:", e);
    } finally {
      setLoadingMechanisms(false);
    }
  }, []);

  // Carrega ideias salvas
  const refreshIdeas = useCallback(async () => {
    try {
      const ids = await api.listLaboratoryIdeas();
      setIdeas(ids);
    } catch (e) {
      console.error("Falha ao carregar ideias:", e);
    }
  }, []);

  // Carrega detalhe da referência escolhida
  useEffect(() => {
    if (!selectedCode) return;
    let active = true;
    setLoadingDetail(true);

    Promise.allSettled([
      api.getLaboratoryReference(selectedCode),
      api.getLaboratoryEvidence(selectedCode),
      api.getLaboratoryFicha(selectedCode),
    ]).then(([refRes, evRes, fichaRes]) => {
      if (!active) return;
      if (refRes.status === "fulfilled") {
        setSelectedRef(refRes.value);
      } else {
        setSelectedRef(null);
      }

      if (evRes.status === "fulfilled") {
        setEvidence(evRes.value);
      } else {
        setEvidence(null);
      }

      if (fichaRes.status === "fulfilled") {
        setFicha(fichaRes.value);
      } else {
        setFicha(null);
      }
      setLoadingDetail(false);
    });

    return () => {
      active = false;
    };
  }, [selectedCode, detailVersion]);

  useEffect(() => {
    void refreshStats();
    void refreshMechanisms();
    void refreshIdeas();
  }, [refreshStats, refreshMechanisms, refreshIdeas]);

  useEffect(() => {
    void refreshReferences();
  }, [refreshReferences]);

  // Ação: Reutilizar mecanismo na oficina
  const handleReuseMechanism = (mechName: string) => {
    if (!confirmDiscard()) return;
    const label = mechName.split("/")[0]?.trim() || mechName;
    const nextForm: ExercicioReutilizacaoIn = {
      ...EMPTY_IDEA_FORM,
      mecanismo_nome: mechName,
      titulo_exercicio: `Ideia inspirada em: ${label}`,
    };
    setForm(nextForm);
    setBaselineForm(nextForm);
    setEditingIdeaId(null);
    setCurrentSubview("oficina");
    toast(`Mecanismo "${mechName}" pronto para reutilização na Oficina.`, "info");
  };

  // Ação: Salvar ideia autoral
  const handleSaveIdea = async () => {
    if (!form.mecanismo_nome.trim()) {
      toast("Selecione um mecanismo dramático antes de salvar.", "error");
      return;
    }
    if (!form.titulo_exercicio.trim()) {
      toast("Informe um título para a ideia autoral.", "error");
      return;
    }
    if (!form.premissa_autoral.trim()) {
      toast("Escreva a premissa autoral do exercício.", "error");
      return;
    }

    const invalidBeat = form.grade_batidas.find((b) => b.tempo_estimado_s > 20 || b.tempo_estimado_s < 1);
    if (invalidBeat) {
      toast(
        `A batida #${invalidBeat.numero} ('${invalidBeat.titulo || "Sem título"}') tem ${invalidBeat.tempo_estimado_s}s. O limite nativo por cena é de 20s. Decomponha explicitamente a batida em cenas menores.`,
        "error"
      );
      return;
    }

    setSavingIdea(true);
    try {
      if (editingIdeaId) {
        await api.updateLaboratoryIdea(editingIdeaId, form);
        toast(`"${form.titulo_exercicio}" atualizada no laboratório.`, "success");
      } else {
        const nova = await api.createLaboratoryIdea(form);
        setEditingIdeaId(nova.id);
        toast(`"${form.titulo_exercicio}" gravada no laboratório.`, "success");
      }
      setBaselineForm(form);
      void refreshIdeas();
      void refreshStats();
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setSavingIdea(false);
    }
  };

  // Ação: Reabrir ideia salva
  const handleOpenIdea = (item: ExercicioReutilizacaoView) => {
    if (!confirmDiscard()) return;
    const loaded: ExercicioReutilizacaoIn = {
      mecanismo_nome: item.mecanismo_nome,
      titulo_exercicio: item.titulo_exercicio,
      premissa_autoral: item.premissa_autoral,
      personagens_alocados: item.personagens_alocados,
      cenarios_previstos: item.cenarios_previstos,
      grade_batidas: item.grade_batidas.length > 0 ? item.grade_batidas : EMPTY_IDEA_FORM.grade_batidas,
    };
    setForm(loaded);
    setBaselineForm(loaded);
    setEditingIdeaId(item.id);
    setCurrentSubview("oficina");
    toast(`Exercício "${item.titulo_exercicio}" carregado para edição.`, "info");
  };

  // Ação: Excluir ideia
  const handleDeleteIdea = async (id: number) => {
    if (!confirm("Excluir esta ideia do laboratório?")) return;
    try {
      await api.deleteLaboratoryIdea(id);
      if (editingIdeaId === id) {
        setEditingIdeaId(null);
        setForm(EMPTY_IDEA_FORM);
        setBaselineForm(EMPTY_IDEA_FORM);
      }
      toast("Ideia removida do laboratório.", "info");
      void refreshIdeas();
      void refreshStats();
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

  const closeExportModal = useCallback(() => {
    if (isTransferring) return; // Trava fechamento durante escrita ativa
    exportTokenRef.current++;
    setExportModalIdea(null);
    setExportScriptPayload(null);
    setExportError(null);
    setLoadingExport(false);
  }, [isTransferring]);

  // Ação: Abrir modal de exportação para obra autoral
  const handleOpenExportModal = async (idea: ExercicioReutilizacaoView) => {
    const invalidBeat = idea.grade_batidas.find((b) => b.tempo_estimado_s > 20 || b.tempo_estimado_s < 1);
    if (invalidBeat) {
      toast(
        `A batida #${invalidBeat.numero} ('${invalidBeat.titulo || "Sem título"}') tem ${invalidBeat.tempo_estimado_s}s. O limite nativo por cena é de 20s. Edite a ideia e decomponha explicitamente a batida em cenas menores.`,
        "error"
      );
      return;
    }

    const currentToken = ++exportTokenRef.current;
    setExportModalIdea(idea);
    setExportScriptPayload(null);
    setExportError(null);
    setLoadingExport(true);

    void api.listProjects()
      .then((p) => {
        if (exportTokenRef.current !== currentToken) return;
        const compativeis = p.filter((proj) => proj.origin_kind === "autoral" || proj.origin_kind === "vazio");
        setProjectsList(compativeis);
        if (compativeis.length > 0) {
          setTargetProjectId((prev) => (compativeis.some((cp) => cp.id === prev) ? prev : compativeis[0]?.id || ""));
        } else {
          setTargetProjectId("");
        }
      })
      .catch((err) => {
        if (exportTokenRef.current !== currentToken) return;
        setProjectsList([]);
        setTargetProjectId("");
        toast(`Erro ao carregar lista de projetos: ${errorMessage(err)}`, "error");
      });

    try {
      const exp = await api.exportLaboratoryIdeaScript(idea.id);
      if (exportTokenRef.current !== currentToken) return;
      setExportScriptPayload(exp);
    } catch (e) {
      if (exportTokenRef.current !== currentToken) return;
      setExportError(errorMessage(e));
      toast(errorMessage(e), "error");
    } finally {
      if (exportTokenRef.current === currentToken) {
        setLoadingExport(false);
      }
    }
  };

  // Ação: Transferir como rascunho de Roteiro Autoral para projeto existente
  const handleApplyToProject = async () => {
    if (!exportModalIdea || !targetProjectId || isTransferring) return;
    const currentToken = exportTokenRef.current;
    setApplyingToProject(true);
    try {
      await api.applyLaboratoryIdeaToProject(exportModalIdea.id, targetProjectId);
      if (exportTokenRef.current !== currentToken) return;
      toast("Proposta de roteiro autoral criada com sucesso no projeto! Redirecionando...", "success");
      setApplyingToProject(false);
      closeExportModal();
      void navigate(paths.script(targetProjectId));
    } catch (e) {
      if (exportTokenRef.current === currentToken) {
        toast(errorMessage(e), "error");
      }
    } finally {
      if (exportTokenRef.current === currentToken) {
        setApplyingToProject(false);
      }
    }
  };

  // Ação: Criar NOVO projeto autoral pré-populado com a proposta em rascunho
  const handleCreateNewProjectWithProposal = async () => {
    if (!exportModalIdea || !exportScriptPayload || isTransferring) return;
    const currentIdeaId = exportModalIdea.id;
    const currentToken = exportTokenRef.current;
    setCreatingProject(true);
    try {
      // Se já criamos um projeto vazio nesta tentativa de handoff para esta ideia, reusa o mesmo ID (retry seguro sem duplicar)
      let targetId = createdProjectByIdeaRef.current.get(currentIdeaId);
      if (!targetId) {
        const newProj = await api.createProject({
          name: exportScriptPayload.titulo,
          language: "pt-BR",
          aspect_ratio: "9:16",
        });
        targetId = newProj.id;
        createdProjectByIdeaRef.current.set(currentIdeaId, targetId);
      }

      if (exportTokenRef.current !== currentToken) return;

      await api.applyLaboratoryIdeaToProject(currentIdeaId, targetId);

      if (exportTokenRef.current !== currentToken) return;

      // Sucesso completo: remove o ID mapeado da tentativa
      createdProjectByIdeaRef.current.delete(currentIdeaId);
      toast("Novo projeto autoral criado com proposta de roteiro em rascunho!", "success");
      setCreatingProject(false);
      closeExportModal();
      void navigate(paths.script(targetId));
    } catch (e) {
      if (exportTokenRef.current === currentToken) {
        toast(errorMessage(e), "error");
      }
    } finally {
      if (exportTokenRef.current === currentToken) {
        setCreatingProject(false);
      }
    }
  };
  return (
    <div className="lab-page">
      {/* Cabeçalho */}
      <header className="lab-header">
        <div className="lab-header__title-group">
          <h1>
            <FlaskConical size={24} strokeWidth={2.2} />
            Laboratório Narrativo
          </h1>
          <p className="lab-header__subtitle">
            Acervo de referências com evidências reais, catálogo de mecanismos dramáticos e oficina autoral conectada ao Estúdio.
          </p>
        </div>
        <div style={{ display: "flex", gap: "8px" }}>
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => { void refreshStats(); void refreshReferences(); void refreshIdeas(); }}>
            Recarregar
          </Button>
          <Button
            variant="primary"
            size="sm"
            icon={Sparkles}
            onClick={() => {
              if (!confirmDiscard()) return;
              setEditingIdeaId(null);
              setForm(EMPTY_IDEA_FORM);
              setBaselineForm(EMPTY_IDEA_FORM);
              setCurrentSubview("oficina");
            }}
          >
            Nova ideia autoral
          </Button>
        </div>
      </header>

      {/* Aviso de Transparência e Estatísticas de Estado */}
      {statsError ? (
        <Callout tone="error" title="Erro ao carregar estatísticas do acervo">
          {statsError}
        </Callout>
      ) : (
        <Callout tone="info" title="Transparência e limites do acervo">
          <p style={{ margin: "0 0 6px 0", fontSize: "12px", lineHeight: "1.4" }}>
            {loadingStats
              ? "Carregando catálogo de referências..."
              : stats?.mensagem_status ?? "Catálogo de referências disponível."}
          </p>
          <div className="lab-stat-bar">
            <span className="lab-stat-pill">
              Total catalogado: <strong>{stats ? stats.total_referencias : "—"}</strong>
            </span>
            <span className="lab-stat-pill lab-stat-pill--accent">
              Evidências disponíveis: <strong>{stats ? stats.analise_disponivel : "—"}</strong>
            </span>
            <span className="lab-stat-pill lab-stat-pill--purple">
              Fichas propostas (IA): <strong>{stats ? stats.ficha_proposta : "—"}</strong>
            </span>
            <span className="lab-stat-pill lab-stat-pill--warn">
              Fichas revisadas por humano: <strong>{stats ? stats.ficha_revisada : "—"}</strong>
            </span>
            <span className="lab-stat-pill">
              Apenas link: <strong>{stats ? stats.so_link : "—"}</strong>
            </span>
            <span className="lab-stat-pill lab-stat-pill--ok">
              Mecanismos catalogados: <strong>{stats ? stats.total_mecanismos : "—"}</strong>
            </span>
            <span className="lab-stat-pill lab-stat-pill--accent">
              Ideias salvas: <strong>{stats ? stats.total_exercicios : ideas.length}</strong>
            </span>
          </div>
        </Callout>
      )}

      {/* Subnavegação da página */}
      <nav className="lab-subnav" aria-label="Abas do laboratório">
        <button
          type="button"
          className={cx("lab-subnav__btn", currentSubview === "acervo" && "is-active")}
          onClick={() => setCurrentSubview("acervo")}
        >
          <FileSearch size={16} strokeWidth={2} />
          Acervo & Evidências {stats ? `(${stats.total_referencias})` : ""}
        </button>
        <button
          type="button"
          className={cx("lab-subnav__btn", currentSubview === "mecanismos" && "is-active")}
          onClick={() => setCurrentSubview("mecanismos")}
        >
          <Sparkles size={16} strokeWidth={2} />
          Mecanismos de Repertório {stats ? `(${stats.total_mecanismos})` : `(${mechanisms.length})`}
        </button>
        <button
          type="button"
          className={cx("lab-subnav__btn", currentSubview === "oficina" && "is-active")}
          onClick={() => setCurrentSubview("oficina")}
        >
          <BookOpen size={16} strokeWidth={2} />
          Oficina de Ideias Autorais ({ideas.length})
        </button>
      </nav>

      {/* SUBVIEW 1: ACERVO & EVIDÊNCIAS */}
      {currentSubview === "acervo" && (
        <div className="lab-layout">
          {/* Coluna da esquerda: Lista de Referências */}
          <section className="lab-panel" aria-label="Lista de referências">
            <div className="lab-list-controls">
              <div style={{ position: "relative" }}>
                <Search size={14} style={{ position: "absolute", left: 8, top: 10, color: "var(--text-muted)" }} />
                <input
                  ref={referenceSearch}
                  type="text"
                  placeholder="Buscar referência por título ou código..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "6px 8px 6px 28px",
                    borderRadius: "var(--radius-sm)",
                    border: "1px solid var(--border)",
                    fontSize: "12px",
                    background: "var(--surface-1)",
                    color: "var(--text)",
                  }}
                />
              </div>

              {/* Filtros rápidos de estado */}
              <div className="lab-filter-row">
                <button
                  type="button"
                  className={cx("lab-chip", filterMode === "todos" && "is-active")}
                  onClick={() => setFilterMode("todos")}
                >
                  Todas ({stats?.total_referencias ?? 307})
                </button>
                <button
                  type="button"
                  className={cx("lab-chip", filterMode === "analise_disponivel" && "is-active")}
                  onClick={() => setFilterMode("analise_disponivel")}
                >
                  Com Evidências ({stats?.analise_disponivel ?? "—"})
                </button>
                <button
                  type="button"
                  className={cx("lab-chip", filterMode === "com_ficha" && "is-active")}
                  onClick={() => setFilterMode("com_ficha")}
                >
                  Com Ficha ({stats?.ficha_proposta ? stats.ficha_proposta + stats.ficha_revisada : "—"})
                </button>
                <button
                  type="button"
                  className={cx("lab-chip", filterMode === "sem_ficha" && "is-active")}
                  onClick={() => setFilterMode("sem_ficha")}
                >
                  Sem ficha ({stats ? stats.total_referencias - stats.ficha_proposta - stats.ficha_revisada : "—"})
                </button>
                <button
                  type="button"
                  className={cx("lab-chip", filterMode === "so_link" && "is-active")}
                  onClick={() => setFilterMode("so_link")}
                >
                  Só link ({stats?.so_link ?? "—"})
                </button>
              </div>

              {/* Filtro por tipo de gancho */}
              <div style={{ display: "flex", alignItems: "center", gap: "6px", marginTop: "6px", fontSize: "11px" }}>
                <span style={{ color: "var(--text-muted)" }}>Gancho:</span>
                <select
                  value={hookFilter}
                  onChange={(e) => setHookFilter(e.target.value)}
                  style={{
                    fontSize: "11px",
                    padding: "2px 6px",
                    borderRadius: "var(--radius-sm)",
                    border: "1px solid var(--border)",
                    background: "var(--surface-1)",
                    color: "var(--text)",
                    maxWidth: "200px",
                  }}
                >
                  <option value="todos">Todos os tipos de gancho</option>
                  <option value="choque_visual">Choque visual</option>
                  <option value="quebra_expectativa">Quebra de expectativa</option>
                  <option value="dilema_imediato">Dilema imediato</option>
                  <option value="pergunta_direta">Pergunta direta</option>
                  <option value="texto_impacto">Texto de impacto</option>
                  <option value="pendente">Pendente</option>
                  <option value="outro">Outro</option>
                </select>
              </div>

              {/* Filtro por origem da ficha (texto gravado em origem_sessao) */}
              <div style={{ display: "flex", alignItems: "center", gap: "6px", marginTop: "6px", fontSize: "11px" }}>
                <label htmlFor="lab-origem-ficha" style={{ color: "var(--text-muted)" }}>Origem da ficha:</label>
                <select
                  id="lab-origem-ficha"
                  value={originFilter}
                  onChange={(e) => setOriginFilter(e.target.value)}
                  style={{
                    fontSize: "11px",
                    padding: "2px 6px",
                    borderRadius: "var(--radius-sm)",
                    border: "1px solid var(--border)",
                    background: "var(--surface-1)",
                    color: "var(--text)",
                    maxWidth: "200px",
                  }}
                >
                  <option value={TODAS_ORIGENS}>Todas as origens</option>
                  {origins.map((o) => (
                    <option key={o.origem} value={o.origem}>
                      {o.origem || "sem origem registrada"} ({o.total})
                    </option>
                  ))}
                </select>
                {originsError && (
                  <span role="alert" style={{ color: "var(--stale)" }}>Origens indisponíveis: {originsError}</span>
                )}
              </div>
            </div>

            {loadingRefs ? (
              <p style={{ fontSize: "12px", color: "var(--text-muted)", padding: "12px 0" }}>Carregando referências...</p>
            ) : references.length === 0 ? (
              <EmptyState icon={Search} title="Nenhuma referência encontrada"
                actions={search || filterMode !== "todos" || hookFilter !== "todos" || originFilter !== TODAS_ORIGENS
                  ? <Button size="sm" onClick={() => { setSearch(""); setFilterMode("todos"); setHookFilter("todos"); setOriginFilter(TODAS_ORIGENS); }}>Limpar filtros</Button>
                  : <Button size="sm" icon={Plus} onClick={focusIdea}>Escrever uma ideia</Button>}>
                {search || filterMode !== "todos" || hookFilter !== "todos" || originFilter !== TODAS_ORIGENS ? "Limpe os filtros para ver o acervo." : "O acervo está vazio. Você pode começar pela sua própria ideia."}
              </EmptyState>
            ) : (
              <div className="lab-ref-list">
                {references.map((r) => {
                  const isSelected = r.codigo === selectedCode;
                  return (
                    <button
                      key={r.id}
                      type="button"
                      className={cx("lab-ref-card", isSelected && "is-selected")}
                      onClick={() => setSelectedCode(r.codigo)}
                    >
                      <div className="lab-ref-card__header">
                        <div className="lab-ref-card__title-group">
                          <h4 className="lab-ref-card__title">{r.titulo}</h4>
                          <span className="lab-ref-card__code">{r.codigo}</span>
                        </div>
                        {r.estado === "analise_disponivel" ? (
                          <span className="lab-badge lab-badge--evidence">Evidências</span>
                        ) : (
                          <span className="lab-badge lab-badge--link">Só link</span>
                        )}
                      </div>
                      <div className="lab-ref-card__footer">
                        <span>{r.origem_notion}</span>
                        {r.tem_ficha && (
                          <span className="lab-badge lab-badge--ficha-prop">
                            {seloDaFicha(r.estado_ficha, r.origem_ficha)}
                          </span>
                        )}
                        {r.tipo_gancho && r.tipo_gancho !== "pendente" && (
                          <span className="lab-badge lab-badge--gancho" title={r.tipo_gancho}>
                            {r.tipo_gancho}
                          </span>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          {/* Coluna da direita: Detalhe da Referência */}
          <section className="lab-panel" aria-label="Detalhes da referência">
            {loadingDetail ? (
              <p style={{ fontSize: "12px", color: "var(--text-muted)", padding: "20px" }}>Carregando detalhes da referência...</p>
            ) : !selectedRef ? (
              <EmptyState icon={FileSearch} title="Selecione uma referência"
                actions={references[0]
                  ? <Button size="sm" onClick={() => referenceSearch.current?.focus()}>Buscar uma referência</Button>
                  : <Button size="sm" icon={Plus} onClick={focusIdea}>Escrever uma ideia</Button>}>
                Escolha uma referência para ver seus quadros, transcrição e ficha dramática.
              </EmptyState>
            ) : (
              <div>
                <header className="lab-detail-header">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "12px" }}>
                    <div className="lab-detail-title-group">
                      <h2 className="lab-detail-title">{selectedRef.titulo}</h2>
                      <span className="lab-detail-code">{selectedRef.codigo}</span>
                    </div>
                    {selectedRef.estado === "analise_disponivel" ? (
                      <span className="lab-badge lab-badge--evidence" style={{ fontSize: "12px", padding: "3px 8px" }}>
                        Evidências Disponíveis
                      </span>
                    ) : (
                      <span className="lab-badge lab-badge--link" style={{ fontSize: "12px", padding: "3px 8px" }}>
                        Apenas Link no Notion
                      </span>
                    )}
                  </div>
                  <div className="lab-detail-meta">
                    <span>Origem: <strong>{selectedRef.origem_notion}</strong></span>
                    {selectedRef.url_publica ? (
                      <a href={selectedRef.url_publica} target="_blank" rel="noopener noreferrer">
                        <ExternalLink size={12} />
                        Ver link público original
                      </a>
                    ) : (
                      <span style={{ color: "var(--text-muted)" }}>Sem URL externa direta</span>
                    )}
                    {selectedRef.caminho_dados_analise && (
                      <span style={{ fontFamily: "var(--font-mono)", fontSize: "11px", color: "var(--text-muted)" }}>
                        Pasta: {selectedRef.caminho_dados_analise.split("\\").slice(-2).join("\\")}
                      </span>
                    )}
                  </div>
                </header>
                <LinkAnalysis key={selectedRef.codigo} codigo={selectedRef.codigo} url={selectedRef.url_publica}
                  temFicha={selectedRef.tem_ficha} onProposed={(jobId) => {
                    if (completedAnalyses.current.has(jobId)) return;
                    completedAnalyses.current.add(jobId);
                    setDetailVersion((v) => v + 1);
                    setDetailTab("ficha");
                    void refreshStats();
                    void refreshReferences();
                    void api.listLaboratoryFichaOrigins().then(setOrigins).catch((e) => setOriginsError(errorMessage(e)));
                  }} />

                {/* Se a referência só tem link */}
                {selectedRef.estado === "so_link" && !ficha && (
                  <Callout tone="info" title="Referência catalogada sem extração local">
                    <p style={{ margin: "0 0 6px 0", fontSize: "12px" }}>
                      Esta referência faz parte do catálogo Notion importado, mas não possui vídeo baixado, quadros extraídos ou transcrição ASR no disco.
                    </p>
                    <p style={{ margin: 0, fontSize: "12px", color: "var(--text-muted)" }}>
                      Use “Analisar este link” para baixar e produzir evidências locais e uma ficha proposta, sem aprovação automática.
                    </p>
                  </Callout>
                )}

                {/* A ficha aparece sempre que existir; quadros e transcrição dependem do material de análise salvo */}
                {(selectedRef.estado === "analise_disponivel" || ficha) && (
                  <div>
                    {selectedRef.estado !== "analise_disponivel" ? (
                      <p style={{ margin: "0 0 10px 0", fontSize: "12px", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: "6px" }}>
                        <Info size={13} />
                        Sem material de análise salvo; ficha feita a partir do vídeo baixado na hora.
                      </p>
                    ) : (
                    <nav className="lab-section-tabs" aria-label="Seções de detalhe">
                      <button
                        type="button"
                        className={cx("lab-tab-btn", detailTab === "evidencias" && "is-active")}
                        onClick={() => setDetailTab("evidencias")}
                      >
                        Quadros & Transcrição ({evidence?.frames.length ?? 0} frames, {evidence?.segmentos.length ?? 0} falas)
                      </button>
                      <button
                        type="button"
                        className={cx("lab-tab-btn", detailTab === "ficha" && "is-active")}
                        onClick={() => setDetailTab("ficha")}
                      >
                        Ficha Dramática Proposta {ficha ? "(Disponível)" : "(Pendente)"}
                      </button>
                    </nav>
                    )}

                    {/* Conteúdo da aba: EVIDÊNCIAS */}
                    {selectedRef.estado === "analise_disponivel" && detailTab === "evidencias" && (
                      <div>
                        {evidence?.aviso_ambiguidade && (
                          <Callout tone="warning" title="Aviso de vinculação">
                            {evidence.aviso_ambiguidade}
                          </Callout>
                        )}

                        {/* Quadros amostrados */}
                        <div style={{ marginBottom: "16px" }}>
                          <h4 style={{ fontSize: "13px", fontWeight: 700, margin: "0 0 8px 0", display: "flex", alignItems: "center", gap: "6px" }}>
                            <ImageIcon size={14} />
                            Quadros Observados do Vídeo ({evidence?.frames.length ?? 0})
                          </h4>
                          {evidence?.frames && evidence.frames.length > 0 ? (
                            <div className="lab-frames-grid">
                              {evidence.frames.map((frame, idx) => (
                                <div key={idx} className="lab-frame-card">
                                  <img
                                    src={urls.laboratoryFrame(frame.caminho_relativo, selectedRef.codigo)}
                                    alt={`Quadro ${frame.nome}`}
                                    loading="lazy"
                                  />
                                  <div className="lab-frame-card__meta">
                                    <span>{frame.nome}</span>
                                    <span>{frame.rotulo_tempo || (frame.tempo_s != null ? `${frame.tempo_s.toFixed(2)}s` : "tempo n/d")}</span>
                                  </div>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                              Nenhum quadro extraído individualmente na pasta.
                            </p>
                          )}

                          {/* Folhas de contato se houver */}
                          {evidence?.folhas_contato && evidence.folhas_contato.length > 0 && (
                            <div style={{ marginTop: "12px" }}>
                              <h5 style={{ fontSize: "12px", fontWeight: 600, margin: "0 0 6px 0" }}>
                                Folhas de Contato ({evidence.folhas_contato.length}):
                              </h5>
                              <div style={{ display: "flex", gap: "8px", overflowX: "auto", paddingBottom: "4px" }}>
                                {evidence.folhas_contato.map((folha, idx) => (
                                  <img
                                    key={idx}
                                    src={urls.laboratoryFrame(folha, selectedRef.codigo)}
                                    alt={`Folha de contato ${idx + 1}`}
                                    style={{ height: "140px", borderRadius: "var(--radius-sm)", border: "1px solid var(--border-subtle)" }}
                                  />
                                ))}
                              </div>
                            </div>
                          )}
                        </div>

                        {/* Transcrição ASR */}
                        <div>
                          <h4 style={{ fontSize: "13px", fontWeight: 700, margin: "0 0 8px 0", display: "flex", alignItems: "center", gap: "6px" }}>
                            <Mic size={14} />
                            Transcrição de Áudio (ASR) ({evidence?.segmentos.length ?? 0} trechos)
                          </h4>
                          {evidence?.segmentos && evidence.segmentos.length > 0 ? (
                            <div className="lab-transcript-box">
                              {evidence.segmentos.map((seg, idx) => (
                                <div key={idx} className="lab-transcript-seg">
                                  <span className="lab-transcript-time">
                                    {seg.inicio_s != null ? `${seg.inicio_s.toFixed(1)}s` : `#${idx + 1}`}
                                  </span>
                                  <span className="lab-transcript-text">
                                    {seg.locutor && <strong style={{ color: "var(--text-secondary)", marginRight: "4px" }}>[{seg.locutor}]</strong>}
                                    {seg.texto}
                                  </span>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                              {evidence?.transcricao_texto || "Nenhuma transcrição ASR encontrada para esta referência."}
                            </p>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Conteúdo da aba: FICHA DRAMÁTICA */}
                    {(detailTab === "ficha" || selectedRef.estado !== "analise_disponivel") && (
                      <div>
                        {!ficha ? (
                          <EmptyState icon={FileText} title="Sem ficha dramática associada"
                            actions={<Button size="sm" onClick={() => setDetailTab("evidencias")}>Ver evidências</Button>}>
                            Confira os quadros e a transcrição disponíveis desta referência.
                          </EmptyState>
                        ) : (
                          <div>
                            <Callout tone="warning" title="Ficha Proposta (Geração por Modelo — Não é Revisão Humana)">
                              <p style={{ margin: "0 0 4px 0", fontSize: "12px" }}>
                                Esta análise foi produzida de forma sintética/assistida por IA a partir das evidências e transcrição. Nenhuma aprovação humana definitiva foi efetuada.
                              </p>
                              <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                                Gênero identificado: <strong>{ficha.genero}</strong> · Estado: <strong>{seloDaFicha(ficha.estado_revisao, ficha.origem_sessao)}</strong>
                              </span>
                            </Callout>

                            {/* Bloco Prioritário: 2 Primeiros Segundos (Retenção e Gancho) */}
                            <div style={{
                              marginTop: "12px",
                              marginBottom: "16px",
                              padding: "12px 14px",
                              borderRadius: "var(--radius-md)",
                              background: "var(--accent-soft)",
                              border: "1px solid var(--accent-border)",
                            }}>
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                                <h4 style={{ margin: 0, fontSize: "13px", fontWeight: 700, color: "var(--accent)", display: "flex", alignItems: "center", gap: "6px" }}>
                                  <Sparkles size={14} /> Análise dos 2 Primeiros Segundos (Ganchos & Retenção)
                                </h4>
                                <div style={{ display: "flex", gap: "6px" }}>
                                  <span className="lab-chip" style={{ fontSize: "10px", padding: "2px 8px" }}>
                                    Tipo: <strong>{ficha.tipo_gancho || "pendente"}</strong>
                                  </span>
                                  <span className="lab-chip" style={{ fontSize: "10px", padding: "2px 8px" }}>
                                    Texto na tela: <strong>{ficha.texto_na_tela || "pendente"}</strong>
                                  </span>
                                </div>
                              </div>
                              <p style={{ margin: "0 0 6px 0", fontSize: "12px", lineHeight: 1.5, color: "var(--text)" }}>
                                <strong>Visto e ouvido (0 a 2s):</strong> {ficha.gancho_2s_detalhe || "pendente"}
                              </p>
                              {ficha.origem_arquivo && (
                                <div style={{ fontSize: "10px", color: "var(--text-muted)", marginTop: "4px" }}>
                                  Origem da ficha: <strong>{ficha.origem_sessao || "sem origem registrada"}</strong> · Arquivo: <code>{ficha.origem_arquivo}</code>
                                  {ficha.origem_hash ? ` · SHA256: ${ficha.origem_hash.slice(0, 10)}...` : ""}
                                </div>
                              )}
                            </div>

                            <h3 style={{ fontSize: "15px", fontWeight: 700, margin: "16px 0 12px 0" }}>
                              {ficha.titulo_ficha}
                            </h3>

                            {/* Divisão Epistemológica: Observado, Dito, Inferido, Lacunas */}
                            <h4 style={{ fontSize: "12px", fontWeight: 700, color: "var(--text-secondary)", textTransform: "uppercase", marginBottom: "8px" }}>
                              Divisão Epistemológica da Análise
                            </h4>
                            <div className="lab-epist-grid">
                              <div className="lab-epist-card">
                                <span className="lab-epist-card__label lab-epist-card__label--obs">
                                  <Eye size={12} /> Observado (O que se vê)
                                </span>
                                <p className="lab-epist-card__text">{ficha.observado_resumo || "Sem registro visual."}</p>
                              </div>
                              <div className="lab-epist-card">
                                <span className="lab-epist-card__label lab-epist-card__label--dito">
                                  <Mic size={12} /> Dito (O que se ouve no ASR)
                                </span>
                                <p className="lab-epist-card__text">{ficha.dito_resumo || "Sem falas transcritas."}</p>
                              </div>
                              <div className="lab-epist-card">
                                <span className="lab-epist-card__label lab-epist-card__label--inf">
                                  <Sparkles size={12} /> Inferido (Hipóteses narrativas)
                                </span>
                                <p className="lab-epist-card__text">{ficha.inferido_resumo || "Sem inferências adicionais."}</p>
                              </div>
                              <div className="lab-epist-card">
                                <span className="lab-epist-card__label lab-epist-card__label--lac">
                                  <Info size={12} /> Lacunas e Incertezas
                                </span>
                                <p className="lab-epist-card__text">{ficha.lacunas || "Nenhuma lacuna registrada."}</p>
                              </div>
                            </div>

                            {/* Estrutura Dramática (Gancho -> Conflito -> Escalada -> Virada -> Desfecho) */}
                            <h4 style={{ fontSize: "12px", fontWeight: 700, color: "var(--text-secondary)", textTransform: "uppercase", marginBottom: "8px" }}>
                              Estrutura Dramática da Referência
                            </h4>
                            <div className="lab-structure-flow">
                              <div className="lab-structure-step">
                                <div className="lab-structure-step__title">
                                  <span>1. Gancho ({ficha.gancho_tempo})</span>
                                  <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{ficha.gancho_base}</span>
                                </div>
                                <p className="lab-structure-step__desc">{ficha.gancho_desc}</p>
                              </div>

                              <div className="lab-structure-step">
                                <div className="lab-structure-step__title">
                                  <span>2. Conflito Estabelecido</span>
                                  <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{ficha.conflito_base}</span>
                                </div>
                                <p className="lab-structure-step__desc">{ficha.conflito_desc}</p>
                              </div>

                              <div className="lab-structure-step">
                                <div className="lab-structure-step__title">
                                  <span>3. Escalada de Tensão ({ficha.escalada_tempo})</span>
                                  <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{ficha.escalada_base}</span>
                                </div>
                                <p className="lab-structure-step__desc">{ficha.escalada_desc}</p>
                              </div>

                              <div className="lab-structure-step" style={{ borderLeftColor: "var(--draft)" }}>
                                <div className="lab-structure-step__title">
                                  <span style={{ color: "var(--draft)" }}>4. Virada Principal ({ficha.virada_tempo})</span>
                                  <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{ficha.virada_base}</span>
                                </div>
                                <p className="lab-structure-step__desc">{ficha.virada_desc}</p>
                              </div>

                              <div className="lab-structure-step">
                                <div className="lab-structure-step__title">
                                  <span>5. Desfecho ({ficha.desfecho_tempo} · {ficha.desfecho_tipo})</span>
                                  <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{ficha.desfecho_base}</span>
                                </div>
                                <p className="lab-structure-step__desc">{ficha.desfecho_desc}</p>
                              </div>
                            </div>

                            {/* Papéis da obra */}
                            <h4 style={{ fontSize: "12px", fontWeight: 700, color: "var(--text-secondary)", textTransform: "uppercase", margin: "16px 0 8px 0" }}>
                              Papéis ({ficha.papeis_json?.length ?? 0})
                            </h4>
                            {ficha.papeis_json && ficha.papeis_json.length > 0 ? (
                              <div className="lab-epist-grid">
                                {ficha.papeis_json.map((papel, idx) => (
                                  <div key={idx} className="lab-epist-card">
                                    <strong style={{ fontSize: "13px", color: "var(--text)" }}>
                                      {textoDe(papel.papel) || `Papel ${idx + 1}`}
                                    </strong>
                                    {atributosDoPapel(papel).map(([rotulo, valor]) => (
                                      <p key={rotulo} className="lab-epist-card__text" style={{ margin: "4px 0 0 0" }}>
                                        <strong>{rotulo}:</strong> {valor}
                                      </p>
                                    ))}
                                  </div>
                                ))}
                              </div>
                            ) : (
                              <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>Nenhum papel registrado nesta ficha.</p>
                            )}

                            {/* Cenas: tempo e o que acontece */}
                            <h4 style={{ fontSize: "12px", fontWeight: 700, color: "var(--text-secondary)", textTransform: "uppercase", margin: "16px 0 8px 0" }}>
                              Cenas ({ficha.cenas_json?.length ?? 0})
                            </h4>
                            {ficha.cenas_json && ficha.cenas_json.length > 0 ? (
                              <div className="lab-transcript-box">
                                {ficha.cenas_json.map((cena, idx) => {
                                  const tempo = tempoDaCena(cena);
                                  const detalhe = textoDe(cena.base) || textoDe(cena.segmentos_asr_texto);
                                  return (
                                    <div key={idx} className="lab-transcript-seg lab-transcript-seg--cena">
                                      <span className={cx("lab-transcript-time", tempo === null && "lab-transcript-time--sem-tempo")}>
                                        {tempo ?? "sem tempo"}
                                      </span>
                                      <span className="lab-transcript-text">
                                        {textoDe(cena.texto) || textoDe(cena.titulo) || "Sem descrição registrada."}
                                        {tempo === null && (
                                          <span style={{ display: "block", fontSize: "11px", color: "var(--stale)" }}>
                                            Sem tempo: {textoDe(cena.motivo_tempo_nulo) || textoDe(cena.motivo) || "motivo não registrado na ficha"}
                                          </span>
                                        )}
                                        {detalhe && (
                                          <span style={{ display: "block", fontSize: "11px", color: "var(--text-muted)" }}>{detalhe}</span>
                                        )}
                                      </span>
                                    </div>
                                  );
                                })}
                              </div>
                            ) : (
                              <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>Nenhuma cena registrada nesta ficha.</p>
                            )}

                            {/* Mecanismos Identificados na Ficha */}
                            {ficha.mecanismos_json && ficha.mecanismos_json.length > 0 && (
                              <div style={{ marginTop: "16px" }}>
                                <h4 style={{ fontSize: "12px", fontWeight: 700, color: "var(--text-secondary)", textTransform: "uppercase", marginBottom: "8px" }}>
                                  Mecanismos Extraídos Desta Obra
                                </h4>
                                <div style={{ display: "grid", gap: "8px" }}>
                                  {ficha.mecanismos_json.map((m, idx) => (
                                    <div
                                      key={idx}
                                      style={{
                                        display: "flex",
                                        justifyContent: "space-between",
                                        alignItems: "center",
                                        padding: "8px 12px",
                                        background: "var(--surface-1)",
                                        border: "1px solid var(--border)",
                                        borderRadius: "var(--radius-sm)",
                                      }}
                                    >
                                      <div>
                                        <strong style={{ fontSize: "13px", color: "var(--text)" }}>
                                          {String(m.nome || m.mecanismo || `Mecanismo ${idx + 1}`)}
                                        </strong>
                                        <p style={{ margin: "2px 0 0 0", fontSize: "11px", color: "var(--text-muted)" }}>
                                          {String(m.funcao || m.descricao || "")}
                                        </p>
                                      </div>
                                      <Button
                                        variant="secondary"
                                        size="sm"
                                        icon={Sparkles}
                                        onClick={() => handleReuseMechanism(String(m.nome || m.mecanismo || ""))}
                                      >
                                        Reutilizar na Oficina
                                      </Button>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      )}

      {/* SUBVIEW 2: MECANISMOS DE REPERTÓRIO */}
      {currentSubview === "mecanismos" && (
        <section aria-label="Mecanismos de repertório narrativo">
          <div style={{ marginBottom: "16px" }}>
            <h2 style={{ fontSize: "16px", fontWeight: 700, margin: "0 0 4px 0" }}>
              Catálogo de Mecanismos Dramáticos ({mechanisms.length})
            </h2>
            <p style={{ fontSize: "13px", color: "var(--text-muted)", margin: 0 }}>
              Padrões estruturais e de virada identificados nas obras de referência para reutilização em ideias autorais originais.
            </p>
          </div>

          {loadingMechanisms ? (
            <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>Carregando mecanismos...</p>
          ) : mechanisms.length === 0 ? (
            <EmptyState icon={BookOpen} title="Nenhum mecanismo disponível"
              actions={<Button size="sm" onClick={() => setCurrentSubview("acervo")}>Explorar referências</Button>}>
              Estude as referências para encontrar ideias de conflito e virada.
            </EmptyState>
          ) : (
            <div className="lab-mechanisms-grid">
              {mechanisms.map((m) => (
                <article key={m.id} className="lab-mechanism-card">
                  <div className="lab-mechanism-card__header">
                    <span className="lab-badge lab-badge--evidence" style={{ marginBottom: "6px" }}>
                      {m.categoria}
                    </span>
                    <h3>{m.nome}</h3>
                    <p className="lab-mechanism-card__desc">{m.definicao}</p>
                    <div className="lab-mechanism-card__reuse">
                      <strong>Como reaproveitar:</strong> {m.como_reaproveitar}
                    </div>
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderTop: "1px solid var(--border-subtle)", paddingTop: "10px" }}>
                    <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                      Origem: {m.origem_exemplo}
                    </span>
                    <Button
                      variant="primary"
                      size="sm"
                      icon={Sparkles}
                      onClick={() => handleReuseMechanism(m.nome)}
                    >
                      Reutilizar em Ideia Autoral
                    </Button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {/* SUBVIEW 3: OFICINA DE IDEIAS AUTORAIS */}
      {currentSubview === "oficina" && (
        <div className="lab-workshop-container">
          {/* Formulário de Criação/Edição */}
          <section className="lab-panel" aria-label="Editor de ideia autoral">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "10px" }}>
              <div>
                <h2 style={{ fontSize: "16px", fontWeight: 700, margin: 0 }}>
                  {editingIdeaId ? `Editando Ideia #${editingIdeaId}` : "Nova Ideia Autoral na Oficina"}
                </h2>
                <p style={{ fontSize: "12px", color: "var(--text-muted)", margin: "2px 0 0 0" }}>
                  Separe o aprendizado da referência da nova autoria: crie uma premissa original com 2 a 3 personagens.
                </p>
              </div>
              {editingIdeaId && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    if (!confirmDiscard()) return;
                    setEditingIdeaId(null);
                    setForm(EMPTY_IDEA_FORM);
                    setBaselineForm(EMPTY_IDEA_FORM);
                  }}
                >
                  Criar nova em branco
                </Button>
              )}
            </div>

            {loadingIdeaUrl && (
              <Callout tone="info" title="Carregando ideia autoral" className="mb-3">
                Buscando dados da ideia #{ideaId} no laboratório...
              </Callout>
            )}
            {ideaUrlError && (
              <Callout tone="error" title="Erro ao carregar ideia" className="mb-3">
                {ideaUrlError}
              </Callout>
            )}

            {/* Mecanismo Escolhido */}
            <div className="lab-form-group">
              <label htmlFor="lab-mec-select">Mecanismo Dramático Utilizado:</label>
              <select
                id="lab-mec-select"
                value={form.mecanismo_nome}
                disabled={loadingIdeaUrl}
                onChange={(e) => setForm((prev) => ({ ...prev, mecanismo_nome: e.target.value }))}
                style={{
                  padding: "6px 10px",
                  borderRadius: "var(--radius-sm)",
                  border: "1px solid var(--border)",
                  background: "var(--surface-1)",
                  color: "var(--text)",
                  fontSize: "13px",
                }}
              >
                <option value="">Selecione um mecanismo dramático...</option>
                {mechanisms.map((m) => (
                  <option key={m.id} value={m.nome}>
                    {m.nome} ({m.categoria})
                  </option>
                ))}
              </select>
              <p className="field-hint">
                O mecanismo guia a virada ou escalada da nova história sem copiar falas ou identidades da referência.
              </p>
            </div>

            {/* Título da Ideia */}
            <div className="lab-form-group">
              <label htmlFor="lab-title-input">Título da Ideia Autoral:</label>
              <input
                id="lab-title-input"
                ref={ideaTitle}
                type="text"
                disabled={loadingIdeaUrl}
                placeholder="Ex.: A Prova de Honra na Marcenaria"
                value={form.titulo_exercicio}
                onChange={(e) => setForm((prev) => ({ ...prev, titulo_exercicio: e.target.value }))}
                style={{
                  padding: "7px 10px",
                  borderRadius: "var(--radius-sm)",
                  border: "1px solid var(--border)",
                  background: "var(--surface-1)",
                  color: "var(--text)",
                  fontSize: "13px",
                  fontWeight: 600,
                }}
              />
            </div>

            {/* Premissa Autoral */}
            <div className="lab-form-group">
              <label htmlFor="lab-premise-input">Premissa Autoral (Situação, Conflito e Virada):</label>
              <textarea
                id="lab-premise-input"
                rows={4}
                disabled={loadingIdeaUrl}
                placeholder="Descreva a história original, quem quer o quê, e como o mecanismo entra em ação..."
                value={form.premissa_autoral}
                onChange={(e) => setForm((prev) => ({ ...prev, premissa_autoral: e.target.value }))}
                style={{
                  padding: "8px 10px",
                  borderRadius: "var(--radius-sm)",
                  border: "1px solid var(--border)",
                  background: "var(--surface-1)",
                  color: "var(--text)",
                  fontSize: "13px",
                  lineHeight: "1.4",
                }}
              />
            </div>

            {/* Personagens Alocados (2 a 3 personagens) */}
            <div className="lab-form-group">
              <label htmlFor="lab-chars-input">Personagens Provisórios Alocados (sugerido: 2 a 3):</label>
              <input
                id="lab-chars-input"
                type="text"
                disabled={loadingIdeaUrl}
                placeholder="Ex.: Mentora experiente, aprendiz jovem, cliente exigente"
                value={form.personagens_alocados}
                onChange={(e) => setForm((prev) => ({ ...prev, personagens_alocados: e.target.value }))}
                style={{
                  padding: "6px 10px",
                  borderRadius: "var(--radius-sm)",
                  border: "1px solid var(--border)",
                  background: "var(--surface-1)",
                  color: "var(--text)",
                  fontSize: "13px",
                }}
              />
              <p className="field-hint">
                Os 4 personagens do piloto serão definidos posteriormente; não vincule atores reais ainda.
              </p>
            </div>

            {/* Cenários Previstos */}
            <div className="lab-form-group">
              <label htmlFor="lab-locs-input">Cenários Previstos:</label>
              <input
                id="lab-locs-input"
                type="text"
                disabled={loadingIdeaUrl}
                placeholder="Ex.: Galpão de ferramentas, escritório antigo"
                value={form.cenarios_previstos}
                onChange={(e) => setForm((prev) => ({ ...prev, cenarios_previstos: e.target.value }))}
                style={{
                  padding: "6px 10px",
                  borderRadius: "var(--radius-sm)",
                  border: "1px solid var(--border)",
                  background: "var(--surface-1)",
                  color: "var(--text)",
                  fontSize: "13px",
                }}
              />
            </div>

            {/* Grade de Batidas */}
            <div className="lab-form-group">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <label>Grade de Batidas / Cenas Planejadas ({form.grade_batidas.length}):</label>
                <Button
                  variant="ghost"
                  size="sm"
                  icon={Plus}
                  onClick={() => {
                    const nextNum = form.grade_batidas.length + 1;
                    setForm((prev) => ({
                      ...prev,
                      grade_batidas: [
                        ...prev.grade_batidas,
                        { numero: nextNum, tempo_estimado_s: 10, titulo: `Batida ${nextNum}`, descricao: "", personagens: [] },
                      ],
                    }));
                  }}
                  disabled={loadingIdeaUrl}
                >
                  Adicionar batida
                </Button>
              </div>

              <div className="lab-beats-editor">
                {form.grade_batidas.map((b, idx) => (
                  <div key={idx} className="lab-beat-row">
                    <div>
                      <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", display: "block" }}># {b.numero}</span>
                      <input
                        type="number"
                        min={1}
                        disabled={loadingIdeaUrl}
                        value={b.tempo_estimado_s}
                        title="Duração planejada em segundos (máximo nativo: 20s)"
                        onChange={(e) => {
                          const val = Number(e.target.value) || 0;
                          setForm((prev) => {
                            const current = prev.grade_batidas[idx];
                            if (!current) return prev;
                            const copy = [...prev.grade_batidas];
                            copy[idx] = { ...current, tempo_estimado_s: val };
                            return { ...prev, grade_batidas: copy };
                          });
                        }}
                        style={{
                          width: "50px",
                          padding: "4px",
                          fontSize: "11px",
                          borderColor: b.tempo_estimado_s > 20 || b.tempo_estimado_s < 1 ? "#ef4444" : undefined,
                        }}
                      />
                      <span style={{ fontSize: "10px", color: "var(--text-muted)" }}>s</span>
                      {b.tempo_estimado_s > 20 && (
                        <span style={{ color: "#ef4444", fontSize: "10px", display: "block" }}>
                          Máx 20s (decomponha)
                        </span>
                      )}
                    </div>

                    <div>
                      <input
                        type="text"
                        disabled={loadingIdeaUrl}
                        placeholder="Título da cena"
                        value={b.titulo}
                        onChange={(e) => {
                          const val = e.target.value;
                          setForm((prev) => {
                            const current = prev.grade_batidas[idx];
                            if (!current) return prev;
                            const copy = [...prev.grade_batidas];
                            copy[idx] = { ...current, titulo: val };
                            return { ...prev, grade_batidas: copy };
                          });
                        }}
                        style={{ width: "100%", padding: "4px", fontSize: "12px", fontWeight: 600 }}
                      />
                    </div>

                    <div>
                      <input
                        type="text"
                        disabled={loadingIdeaUrl}
                        placeholder="O que acontece nesta cena..."
                        value={b.descricao}
                        onChange={(e) => {
                          const val = e.target.value;
                          setForm((prev) => {
                            const current = prev.grade_batidas[idx];
                            if (!current) return prev;
                            const copy = [...prev.grade_batidas];
                            copy[idx] = { ...current, descricao: val };
                            return { ...prev, grade_batidas: copy };
                          });
                        }}
                        style={{ width: "100%", padding: "4px", fontSize: "12px" }}
                      />
                    </div>

                    <button
                      type="button"
                      title="Remover batida"
                      aria-label={`Remover a batida ${idx + 1}`}
                      disabled={loadingIdeaUrl || form.grade_batidas.length <= 1}
                      onClick={() => {
                        setForm((prev) => ({
                          ...prev,
                          grade_batidas: prev.grade_batidas.filter((_, i) => i !== idx),
                        }));
                      }}
                      style={{
                        background: "transparent",
                        border: "none",
                        color: "var(--text-muted)",
                        cursor: "pointer",
                        padding: "4px",
                      }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
              <p className="field-hint" style={{ marginTop: "6px" }}>
                Limite nativo do estúdio: máximo de 20s por cena. Decomponha explicitamente cenas maiores para preservar a intenção narrativa.
              </p>
            </div>

            {/* Botões de Ação do Formulário */}
            <div style={{ display: "flex", gap: "10px", marginTop: "16px", borderTop: "1px solid var(--border-subtle)", paddingTop: "12px" }}>
              <Button
                variant="primary"
                icon={Check}
                disabled={savingIdea || loadingIdeaUrl}
                onClick={() => void handleSaveIdea()}
              >
                {savingIdea ? "Gravando..." : editingIdeaId ? "Salvar alterações" : "Gravar ideia no laboratório"}
              </Button>
              <Button
                variant="secondary"
                disabled={loadingIdeaUrl}
                onClick={() => {
                  if (!confirmDiscard()) return;
                  setEditingIdeaId(null);
                  setForm(EMPTY_IDEA_FORM);
                  setBaselineForm(EMPTY_IDEA_FORM);
                }}
              >
                Limpar
              </Button>
            </div>
          </section>

          {/* Coluna da Direita: Ideias Gravadas no Laboratório */}
          <aside className="lab-panel" aria-label="Ideias autorais gravadas">
            <h3 style={{ fontSize: "14px", fontWeight: 700, margin: "0 0 10px 0" }}>
              Ideias Salvas no Laboratório ({ideas.length})
            </h3>
            <p style={{ fontSize: "11px", color: "var(--text-muted)", margin: "0 0 12px 0" }}>
              Exercícios preservados para reabrir, editar ou exportar para Roteiro Autoral nativo.
            </p>

            {ideas.length === 0 ? (
              <EmptyState icon={BookOpen} title="Nenhuma ideia escrita ainda"
                actions={<Button variant="primary" size="sm" icon={Plus} onClick={focusIdea}>Escrever uma ideia</Button>}>
                Comece pelo título e pela premissa no formulário. Só será gravada quando você salvar.
              </EmptyState>
            ) : (
              <div style={{ display: "grid", gap: "10px", maxHeight: "640px", overflowY: "auto" }}>
                {ideas.map((item) => (
                  <article key={item.id} className="lab-saved-idea-card">
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "8px" }}>
                      <h4 className="lab-saved-idea-card__title">{item.titulo_exercicio}</h4>
                      <span className="lab-badge lab-badge--evidence" style={{ fontSize: "10px" }}>
                        #{item.id}
                      </span>
                    </div>

                    <span style={{ fontSize: "11px", color: "var(--accent)", fontWeight: 600 }}>
                      {item.mecanismo_nome.split("/")[0]?.trim() || item.mecanismo_nome}
                    </span>

                    <p className="lab-saved-idea-card__premise">{item.premissa_autoral}</p>

                    <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                      <span>Elenco: {item.personagens_alocados.split(",").slice(0, 2).join(",")}...</span>
                    </div>

                    <div style={{ display: "flex", gap: "6px", borderTop: "1px solid var(--border-subtle)", paddingTop: "8px", marginTop: "4px" }}>
                      <Button variant="secondary" size="sm" onClick={() => handleOpenIdea(item)}>
                        Reabrir
                      </Button>
                      <Button variant="ghost" size="sm" icon={FolderOpen} onClick={() => void handleOpenExportModal(item)}>
                        Exportar
                      </Button>
                      {/* E2E 12/10: a lixeira não tinha nome para leitor de tela nem dica. */}
                      <Button variant="danger" size="sm" icon={Trash2} aria-label={`Excluir a ideia “${item.titulo_exercicio}”`}
                        title="Excluir ideia" onClick={() => void handleDeleteIdea(item.id)} />
                    </div>
                  </article>
                ))}
              </div>
            )}
          </aside>
        </div>
      )}

      {/* MODAL: EXPORTAR PARA ROTEIRO AUTORAL NATIVO */}
      {exportModalIdea && (
        <div className="lab-modal-backdrop" onClick={() => { if (!isTransferring) closeExportModal(); }}>
          <div className="lab-modal" onClick={(e) => e.stopPropagation()}>
            <header className="lab-modal__header">
              <h2>Conexão com Fluxo de Obra Autoral (Roteiro Autoral)</h2>
              <button
                type="button"
                disabled={isTransferring}
                onClick={() => { if (!isTransferring) closeExportModal(); }}
                style={{ background: "transparent", border: "none", cursor: isTransferring ? "not-allowed" : "pointer", color: "var(--text-muted)" }}
              >
                <X size={20} />
              </button>
            </header>

            <Callout tone="info" title="Contrato nativo preservado">
              <p style={{ margin: "0 0 4px 0", fontSize: "12px", lineHeight: "1.4" }}>
                Esta ideia autoral é convertida diretamente na estrutura do <strong>Roteiro Autoral (AuthoredScript)</strong>:
                título, premissa como logline/sinopse, personagens provisórios e cenas planejadas a partir da grade de batidas.
              </p>
              <p style={{ margin: 0, fontSize: "12px", color: "var(--text-secondary)" }}>
                Não encaixa ficha de história à força em perfil de personagem. Mantém a separação entre a referência de aprendizado e a autoria nova.
              </p>
            </Callout>

            {loadingExport && (
              <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>Gerando proposta de roteiro nativo...</p>
            )}
            {exportError && (
              <Callout tone="error" title="Erro ao exportar">
                {exportError}
              </Callout>
            )}
            {!loadingExport && !exportError && exportScriptPayload && (
              <div>
                <h4 style={{ fontSize: "13px", fontWeight: 700, margin: "0 0 6px 0" }}>
                  Estrutura Gerada para o Roteiro Autoral:
                </h4>
                <div style={{ display: "grid", gap: "4px", fontSize: "12px", marginBottom: "12px" }}>
                  <div><strong>Título:</strong> {exportScriptPayload.titulo}</div>
                  <div><strong>Mecanismo de Origem:</strong> {exportScriptPayload.mecanismo_origem}</div>
                  <div>
                    <strong>Personagens Provisórios ({exportScriptPayload.personagens_provisorios.length}):</strong>{" "}
                    {exportScriptPayload.personagens_provisorios.map((p) => p.nome).join(", ")}
                  </div>
                  <div>
                    <strong>Cenas Planejadas ({exportScriptPayload.cenas_planejadas.length}):</strong>{" "}
                    {exportScriptPayload.cenas_planejadas.map((c) => String(c.title)).join(" · ")}
                  </div>
                </div>

                <h4 style={{ fontSize: "12px", fontWeight: 600, margin: "0 0 4px 0", color: "var(--text-muted)" }}>
                  Contrato Nativo (AuthoredScriptPropose — Rascunho para Obra Autoral):
                </h4>
                <pre className="lab-payload-preview">
                  {JSON.stringify(exportScriptPayload.proposta_roteiro_nativo, null, 2)}
                </pre>

                {/* Handoff para Projeto Existente */}
                <div style={{ marginTop: "12px", padding: "12px", background: "var(--surface-2)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border)", display: "grid", gap: "8px" }}>
                  <h4 style={{ fontSize: "12px", fontWeight: 700, margin: 0 }}>
                    Transferir como Proposta de Roteiro para Projeto Existente:
                  </h4>
                  {projectsList.length > 0 ? (
                    <div style={{ display: "flex", gap: "8px" }}>
                      <select
                        value={targetProjectId}
                        disabled={isTransferring}
                        onChange={(e) => setTargetProjectId(e.target.value)}
                        style={{ flex: 1, padding: "6px 8px", fontSize: "12px", borderRadius: "var(--radius-sm)", border: "1px solid var(--border)", background: "var(--surface-1)", color: "var(--text)" }}
                      >
                        {projectsList.map((p) => (
                          <option key={p.id} value={p.id}>{p.name} ({p.origin_kind})</option>
                        ))}
                      </select>
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={!targetProjectId || isTransferring || !exportScriptPayload}
                        onClick={() => void handleApplyToProject()}
                      >
                        {applyingToProject ? "Transferindo..." : "Criar Rascunho no Projeto"}
                      </Button>
                    </div>
                  ) : (
                    <p style={{ fontSize: "11px", color: "var(--text-muted)", margin: 0 }}>
                      Nenhum projeto encontrado. Você pode copiar o JSON ou criar um novo projeto.
                    </p>
                  )}
                  <p style={{ margin: 0, fontSize: "11px", color: "var(--text-muted)" }}>
                    Apenas projetos vazios ou autorais aceitam propostas de roteiro autoral. Cria a proposta em rascunho (revisão 1), pronta para revisão humana, sem aprovação nem geração de mídia.
                  </p>
                </div>
              </div>
            )}

            <footer style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderTop: "1px solid var(--border-subtle)", paddingTop: "12px" }}>
              <Button
                variant="secondary"
                icon={Copy}
                disabled={!exportScriptPayload || loadingExport || !!exportError || isTransferring}
                onClick={() => {
                  if (exportScriptPayload) {
                    void navigator.clipboard.writeText(JSON.stringify(exportScriptPayload.proposta_roteiro_nativo, null, 2));
                    toast("Payload JSON da proposta copiado para a área de transferência.", "success");
                  }
                }}
              >
                Copiar JSON da Proposta
              </Button>

              <div style={{ display: "flex", gap: "8px" }}>
                <Button variant="ghost" disabled={isTransferring} onClick={() => { if (!isTransferring) closeExportModal(); }}>
                  Fechar
                </Button>
                <Button
                  variant="primary"
                  icon={Sparkles}
                  disabled={isTransferring || !exportScriptPayload || loadingExport || !!exportError}
                  onClick={() => void handleCreateNewProjectWithProposal()}
                >
                  {creatingProject ? "Criando projeto..." : "Criar Novo Projeto com esta Proposta"}
                </Button>
              </div>
            </footer>
          </div>
        </div>
      )}
    </div>
  );
}
