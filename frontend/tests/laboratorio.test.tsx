import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type {
  AuthoredScriptView,
  EstatisticasLaboratorio,
  ExercicioReutilizacaoView,
  ExportarIdeiaAutoralOut,
  MecanismoView,
  ReferenciaResumo,
} from "../src/api/types";
import { parseHash, paths } from "../src/navigation";
import { LaboratoryPage } from "../src/pages/laboratory/LaboratoryPage";
import { renderApp } from "./render";

const MOCK_STATS: EstatisticasLaboratorio = {
  total_referencias: 307,
  so_link: 301,
  analise_disponivel: 6,
  ficha_proposta: 3,
  ficha_revisada: 0,
  total_mecanismos: 9,
  total_exercicios: 1,
  importacao_automatica_pendente: true,
  mensagem_status: "307 referências catalogadas: 6 com material de análise, 3 com fichas propostas.",
};

const MOCK_REFS: ReferenciaResumo[] = [
  {
    id: 1,
    codigo: "ref_filhas_diferentes",
    titulo: "He raised both daughters differently",
    origem_notion: "Página 1",
    url_publica: "https://example.com/1",
    estado: "analise_disponivel",
    metricas_publicas: "1.2M",
    tem_analise: true,
    tem_ficha: true,
    estado_ficha: "proposta",
    criado_em: "2026-10-07T00:00:00Z",
  },
  {
    id: 2,
    codigo: "ref_drika7020",
    titulo: "Drika 7020 piloto curto",
    origem_notion: "Página 2",
    url_publica: "https://example.com/2",
    estado: "analise_disponivel",
    metricas_publicas: "800k",
    tem_analise: true,
    tem_ficha: true,
    estado_ficha: "proposta",
    criado_em: "2026-10-07T00:00:00Z",
  },
];

const MOCK_MECS: MecanismoView[] = [
  {
    id: 1,
    nome: "Escuta Secreta Involuntária / Overhearing (Virada)",
    categoria: "Virada",
    definicao: "Personagem escuta sem querer conversa que revela a verdade.",
    como_reaproveitar: "Colocar aprendiz atrás da porta.",
    origem_exemplo: "filhas_diferentes",
  },
  {
    id: 2,
    nome: "Treino Secreto / Prova Assimétrica de Valor (Escalada)",
    categoria: "Escalada",
    definicao: "Teste oculto para avaliar competência.",
    como_reaproveitar: "Dar tarefa aparentemente injusta.",
    origem_exemplo: "filhas_diferentes",
  },
];

const MOCK_IDEAS: ExercicioReutilizacaoView[] = [
  {
    id: 1,
    mecanismo_nome: "Escuta Secreta Involuntária / Overhearing (Virada)",
    titulo_exercicio: "A peça desaparecida",
    premissa_autoral: "Aprendiz descobre que a colega deu a própria peça.",
    personagens_alocados: "Mentora, aprendiz e colega",
    cenarios_previstos: "Oficina mecânica",
    grade_batidas: [
      { numero: 1, tempo_estimado_s: 10, titulo: "O sumiço", descricao: "A peça não está no armário.", personagens: ["Aprendiz"] },
    ],
    criado_em: "2026-10-07T12:00:00Z",
  },
];

const MOCK_EXPORT: ExportarIdeiaAutoralOut = {
  titulo: "A peça desaparecida",
  logline: "Aprendiz descobre que a colega deu a própria peça.",
  sinopse: "Sinopse completa com o mecanismo aplicado.",
  mecanismo_origem: "Escuta Secreta Involuntária / Overhearing (Virada)",
  personagens_provisorios: [{ nome: "Mentora", papel_provisorio: "Papel autoral 1", nota: "" }],
  cenarios_provisorios: [{ nome: "Oficina mecânica", tipo: "cenário planejado" }],
  cenas_planejadas: [
    { title: "Cena 1: O sumiço", planned_duration_us: 10_000_000, where: "Oficina", what: "Conflito inicial", acting: [], lines: [] },
  ],
  proposta_roteiro_nativo: {
    expected_revision: 0,
    story: {
      title: "A peça desaparecida",
      logline: "Aprendiz descobre que a colega deu a própria peça.",
      synopsis: "Sinopse completa com o mecanismo aplicado.",
      cast: [],
    },
    scenes: [
      {
        key: null,
        title: "Cena 1: O sumiço",
        planned_duration_us: 10_000_000,
        where: "Oficina mecânica",
        what: "Conflito inicial",
        starts: "Início da batida 1",
        ends: "Fim da batida 1",
        acting: [],
        objects: "",
        camera: "",
        cast: [],
        setting: null,
        props: [],
        derived_from: [],
        lines: [],
      },
    ],
    sources_read: [],
    note: "Ideia autoral gerada no Laboratório",
  },
};

describe("Rotas e navegação do Laboratório", () => {
  it("faz o parse correto de hash para #/laboratorio", () => {
    const r1 = parseHash("#/laboratorio");
    expect(r1).toEqual({
      page: "laboratory",
      refCode: undefined,
      mechanismName: undefined,
      ideaId: undefined,
      subview: undefined,
    });

    const r2 = parseHash("#/laboratorio?ref=ref_drika7020&mecanismo=Escuta+Secreta&aba=oficina");
    expect(r2).toEqual({
      page: "laboratory",
      refCode: "ref_drika7020",
      mechanismName: "Escuta Secreta",
      ideaId: undefined,
      subview: "oficina",
    });

    expect(paths.laboratory({ refCode: "ref_test", subview: "mecanismos" })).toBe(
      "#/laboratorio?ref=ref_test&aba=mecanismos"
    );
  });
});

describe("Interface da aba Laboratório", () => {
  it("renderiza o cabeçalho, estatísticas transparentes e permite alternar abas", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    const ref0 = MOCK_REFS[0]!;
    vi.spyOn(api, "getLaboratoryReference").mockResolvedValue({
      ...ref0,
      caminho_dados_analise: "pesquisa/teste",
      dados_analise_json: {},
      atualizado_em: "2026-10-07T00:00:00Z",
    });
    vi.spyOn(api, "getLaboratoryEvidence").mockResolvedValue({
      valido: true,
      codigo: "ref_filhas_diferentes",
      titulo: "He raised both daughters differently",
      caminho: "pesquisa/teste",
      transcricao_texto: "Fala de teste",
      segmentos: [{ inicio_s: 0, fim_s: 5, texto: "Primeira fala" }],
      folhas_contato: [],
      frames: [],
    });
    vi.spyOn(api, "getLaboratoryFicha").mockResolvedValue({
      id: 1,
      referencia_id: 1,
      codigo_referencia: "ref_filhas_diferentes",
      titulo_ficha: "Criação Assimétrica",
      genero: "Drama familiar",
      gancho_tempo: "0-5s",
      gancho_desc: "Pai dá tarefas diferentes",
      gancho_base: "observado",
      conflito_desc: "Injustiça percebida",
      conflito_base: "observado",
      escalada_tempo: "5-15s",
      escalada_desc: "Filha treina escondido",
      escalada_base: "observado",
      virada_tempo: "15-20s",
      virada_desc: "Filha demonstra habilidade",
      virada_base: "observado",
      desfecho_tempo: "20-25s",
      desfecho_desc: "Pai reconhece esforço",
      desfecho_base: "observado",
      desfecho_tipo: "fechado_moral",
      papeis_json: [],
      mecanismos_json: [{ nome: "Escuta Secreta" }],
      cenas_json: [],
      observado_resumo: "Duas filhas recebem instruções opostas",
      dito_resumo: "Diálogos sobre treinamento",
      inferido_resumo: "Pai queria testar resiliência",
      lacunas: "Não há continuação da Parte 2",
      estado_revisao: "proposta",
      revisado_por: "",
      revisado_em: "",
    });

    renderApp(<LaboratoryPage />);

    // Cabeçalho e transparência
    expect(await screen.findByText("Laboratório Narrativo")).toBeInTheDocument();
    expect(screen.getByText("Transparência e limites do acervo")).toBeInTheDocument();
    expect(screen.getAllByText(/307/).length).toBeGreaterThan(0);

    // Alternar para aba Mecanismos
    const tabMecs = screen.getByRole("button", { name: /Mecanismos de Repertório/i });
    fireEvent.click(tabMecs);

    expect(await screen.findByText("Catálogo de Mecanismos Dramáticos (2)")).toBeInTheDocument();
    expect(screen.getByText("Escuta Secreta Involuntária / Overhearing (Virada)")).toBeInTheDocument();

    // Clicar em Reutilizar em Ideia Autoral
    const btnReutilizar = screen.getAllByRole("button", { name: /Reutilizar em Ideia Autoral/i })[0]!;
    fireEvent.click(btnReutilizar);
    // Deve transicionar para a Oficina
    expect(screen.getByText("Nova Ideia Autoral na Oficina")).toBeInTheDocument();
    const inputTitulo = screen.getByLabelText(/Título da Ideia Autoral/i) as HTMLInputElement;
    expect(inputTitulo.value).toContain("Escuta Secreta");
  });

  it("permite abrir modal de exportação para Roteiro Autoral", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue(MOCK_IDEAS);
    vi.spyOn(api, "exportLaboratoryIdeaScript").mockResolvedValue(MOCK_EXPORT);
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    renderApp(<LaboratoryPage subview="oficina" />);

    expect(await screen.findByText("Ideias Salvas no Laboratório (1)")).toBeInTheDocument();
    expect(screen.getByText("A peça desaparecida")).toBeInTheDocument();

    // E2E 12/10: a lixeira não tinha nome para leitor de tela.
    expect(screen.getByRole("button", { name: "Excluir a ideia “A peça desaparecida”" })).toHaveAttribute("title", "Excluir ideia");

    const btnExport = screen.getByRole("button", { name: "Exportar" });
    fireEvent.click(btnExport);

    expect(
      await screen.findByText("Conexão com Fluxo de Obra Autoral (Roteiro Autoral)")
    ).toBeInTheDocument();
    expect(screen.getByText("Copiar JSON da Proposta")).toBeInTheDocument();
  });

  it("carrega ideia ao abrir por URL com ideaId antes de permitir salvar", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue(MOCK_IDEAS);
    vi.spyOn(api, "getLaboratoryIdea").mockResolvedValue(MOCK_IDEAS[0]!);

    renderApp(<LaboratoryPage ideaId={1} subview="oficina" />);

    // Deve carregar o título da ideia ID 1 e não os defaults vazios
    expect(await screen.findByDisplayValue("A peça desaparecida")).toBeInTheDocument();
    expect(screen.getByDisplayValue(/Aprendiz descobre que a colega deu a própria peça/)).toBeInTheDocument();
    expect(screen.getByText("Editando Ideia #1")).toBeInTheDocument();
  });

  it("impede salvar ideia com mecanismo vazio", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue([]);
    const spyCreate = vi.spyOn(api, "createLaboratoryIdea");

    renderApp(<LaboratoryPage subview="oficina" />);

    // Preenche título e premissa, mas deixa mecanismo vazio
    const inputTitulo = screen.getByLabelText(/Título da Ideia Autoral/i);
    fireEvent.change(inputTitulo, { target: { value: "Teste Sem Mecanismo" } });

    const inputPremissa = screen.getByLabelText(/Premissa Autoral/i);
    fireEvent.change(inputPremissa, { target: { value: "Uma premissa de teste válida." } });

    const selectMec = screen.getByLabelText(/Mecanismo Dramático Utilizado/i);
    fireEvent.change(selectMec, { target: { value: "" } });

    const btnSalvar = screen.getByRole("button", { name: /Gravar ideia no laboratório/i });
    fireEvent.click(btnSalvar);

    // Não deve chamar a API com mecanismo vazio
    expect(spyCreate).not.toHaveBeenCalled();
  });

  it("valida duracao maxima de 20s e impede salvar sem decomposicao explicita", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue([]);
    const spyCreate = vi.spyOn(api, "createLaboratoryIdea");

    renderApp(<LaboratoryPage subview="oficina" />);

    const inputTitulo = screen.getByLabelText(/Título da Ideia Autoral/i);
    fireEvent.change(inputTitulo, { target: { value: "Teste Duracao Longa" } });

    const inputPremissa = screen.getByLabelText(/Premissa Autoral/i);
    fireEvent.change(inputPremissa, { target: { value: "Uma premissa de teste." } });

    const selectMec = screen.getByLabelText(/Mecanismo Dramático Utilizado/i);
    fireEvent.change(selectMec, { target: { value: MOCK_MECS[0]!.nome } });

    // Altera a duração da primeira batida para 60s
    const inputDuracao = screen.getAllByTitle(/Duração planejada em segundos/i)[0]!;
    fireEvent.change(inputDuracao, { target: { value: "60" } });

    // Deve exibir aviso inline de excesso
    expect(screen.getByText(/Máx 20s/)).toBeInTheDocument();

    // Clica em salvar
    const btnSalvar = screen.getByRole("button", { name: /Gravar ideia no laboratório/i });
    fireEvent.click(btnSalvar);

    // Não deve chamar API com batida de 60s
    expect(spyCreate).not.toHaveBeenCalled();
  });

  it("permite criar novo projeto autoral com a proposta preenchida no modal", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue(MOCK_IDEAS);
    vi.spyOn(api, "exportLaboratoryIdeaScript").mockResolvedValue(MOCK_EXPORT);
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    const spyCreateProj = vi.spyOn(api, "createProject").mockResolvedValue({
      id: "proj-novo-123",
      name: "A peça desaparecida",
      language: "pt-BR",
      aspect_ratio: "9:16",
      revision: 1,
      speech_rate: 2.5,
      storyboard_revision: 0,
      transcript_revision: 0,
      created_at: "2026-10-07T00:00:00Z",
      updated_at: "2026-10-07T00:00:00Z",
      block_count: 0,
      segment_count: 0,
      frame_count: 0,
      blocks_approved: 0,
      segments_approved: 0,
      has_media: false,
      origin_kind: "vazio",
      storyboard_counts: { draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 },
      transcript_counts: { draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 },
    });
    const mockView: AuthoredScriptView = {
      project_id: "proj-novo-123",
      project_revision: 1, speech_rate: 2.5, speech_budgets: [],
      origin_kind: "vazio",
      current: null,
      approved: null,
      shown: null,
      changes: [],
      needs_review: false,
      shown_changes: [],
      shown_needs_review: false,
      current_sources: [],
      revisions: [],
    };
    const spyApply = vi.spyOn(api, "applyLaboratoryIdeaToProject").mockResolvedValue(mockView);

    renderApp(<LaboratoryPage subview="oficina" />);

    const btnExport = await screen.findByRole("button", { name: "Exportar" });
    fireEvent.click(btnExport);

    const btnNovoProj = await screen.findByRole("button", { name: /Criar Novo Projeto com esta Proposta/i });
    fireEvent.click(btnNovoProj);

    await waitFor(() => {
      expect(spyCreateProj).toHaveBeenCalledWith({
        name: "A peça desaparecida",
        language: "pt-BR",
        aspect_ratio: "9:16",
      });
      expect(spyApply).toHaveBeenCalledWith(1, "proj-novo-123");
    });
  });

  it("cancela exportacao e descarta resposta tardia ao fechar o modal", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue(MOCK_IDEAS);
    vi.spyOn(api, "listProjects").mockResolvedValue([]);

    let resolveExport!: (val: ExportarIdeiaAutoralOut) => void;
    const promise = new Promise<ExportarIdeiaAutoralOut>((res) => {
      resolveExport = res;
    });
    vi.spyOn(api, "exportLaboratoryIdeaScript").mockReturnValue(promise);

    renderApp(<LaboratoryPage subview="oficina" />);

    const btnExport = await screen.findByRole("button", { name: "Exportar" });
    fireEvent.click(btnExport);

    // Modal está em estado de carregamento
    expect(screen.getByText(/Gerando proposta de roteiro nativo/)).toBeInTheDocument();

    // Usuário fecha o modal antes de a requisição responder
    const btnFechar = screen.getByRole("button", { name: "Fechar" });
    fireEvent.click(btnFechar);

    // Resposta tardia chega
    resolveExport(MOCK_EXPORT);

    // Modal deve estar fechado e não reaberto pela resposta tardia
    expect(screen.queryByText(/Conexão com Fluxo de Obra Autoral/)).not.toBeInTheDocument();
  });

  it("se criar projeto funcionar mas aplicar falhar, retry reusa o MESMO projeto sem duplicar", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue(MOCK_IDEAS);
    vi.spyOn(api, "exportLaboratoryIdeaScript").mockResolvedValue(MOCK_EXPORT);
    vi.spyOn(api, "listProjects").mockResolvedValue([]);

    const spyCreate = vi.spyOn(api, "createProject").mockResolvedValue({
      id: "proj-persistido-456",
      name: "A peça desaparecida",
      language: "pt-BR",
      aspect_ratio: "9:16",
      revision: 1,
      speech_rate: 2.5,
      storyboard_revision: 0,
      transcript_revision: 0,
      created_at: "2026-10-07T00:00:00Z",
      updated_at: "2026-10-07T00:00:00Z",
      block_count: 0,
      segment_count: 0,
      frame_count: 0,
      blocks_approved: 0,
      segments_approved: 0,
      has_media: false,
      origin_kind: "vazio",
      storyboard_counts: { draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 },
      transcript_counts: { draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 },
    });

    const mockView: AuthoredScriptView = {
      project_id: "proj-persistido-456",
      project_revision: 1, speech_rate: 2.5, speech_budgets: [],
      origin_kind: "vazio",
      current: null,
      approved: null,
      shown: null,
      changes: [],
      needs_review: false,
      shown_changes: [],
      shown_needs_review: false,
      current_sources: [],
      revisions: [],
    };

    // Primeira tentativa de apply falha, segunda sucede
    const spyApply = vi
      .spyOn(api, "applyLaboratoryIdeaToProject")
      .mockRejectedValueOnce(new Error("Falha temporária de rede"))
      .mockResolvedValueOnce(mockView);

    renderApp(<LaboratoryPage subview="oficina" />);

    const btnExport = await screen.findByRole("button", { name: "Exportar" });
    fireEvent.click(btnExport);

    const btnNovoProj = await screen.findByRole("button", { name: /Criar Novo Projeto com esta Proposta/i });

    // 1ª tentativa: falha no apply
    fireEvent.click(btnNovoProj);
    await waitFor(() => {
      expect(spyCreate).toHaveBeenCalledTimes(1);
      expect(spyApply).toHaveBeenCalledTimes(1);
    });

    // 2ª tentativa (retry): clica novamente no botão
    fireEvent.click(btnNovoProj);
    await waitFor(() => {
      // NÃO pode ter criado outro projeto vazio! Continua 1 chamada
      expect(spyCreate).toHaveBeenCalledTimes(1);
      // Apply chamado uma segunda vez, reutilizando o MESMO projeto
      expect(spyApply).toHaveBeenCalledTimes(2);
      expect(spyApply).toHaveBeenLastCalledWith(1, "proj-persistido-456");
    });
  });

  it("bloqueia fechamento do modal durante transferencia ativa", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "listLaboratoryMechanisms").mockResolvedValue(MOCK_MECS);
    vi.spyOn(api, "listLaboratoryIdeas").mockResolvedValue(MOCK_IDEAS);
    vi.spyOn(api, "exportLaboratoryIdeaScript").mockResolvedValue(MOCK_EXPORT);
    vi.spyOn(api, "listProjects").mockResolvedValue([
      {
        id: "proj-compativel-789",
        name: "Projeto Autoral Compatível",
        language: "pt-BR",
        aspect_ratio: "9:16",
        revision: 1,
        speech_rate: 2.5,
        storyboard_revision: 0,
        transcript_revision: 0,
        created_at: "2026-10-07T00:00:00Z",
        updated_at: "2026-10-07T00:00:00Z",
        block_count: 0,
        segment_count: 0,
        frame_count: 0,
        blocks_approved: 0,
        segments_approved: 0,
        has_media: false,
        origin_kind: "autoral",
        storyboard_counts: { draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 },
        transcript_counts: { draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 },
      },
    ]);

    let resolveApply!: (val: AuthoredScriptView) => void;
    const applyPromise = new Promise<AuthoredScriptView>((res) => {
      resolveApply = res;
    });
    vi.spyOn(api, "applyLaboratoryIdeaToProject").mockReturnValue(applyPromise);

    renderApp(<LaboratoryPage subview="oficina" />);

    const btnExport = await screen.findByRole("button", { name: "Exportar" });
    fireEvent.click(btnExport);

    const btnTransferir = await screen.findByRole("button", { name: /Criar Rascunho no Projeto/i });
    fireEvent.click(btnTransferir);

    // Operação está ativa ("Transferindo...")
    expect(screen.getByText(/Transferindo/)).toBeInTheDocument();

    // Tentativa de fechar pelo botão "Fechar" ou backdrop não deve fechar o modal
    const btnFechar = screen.getByRole("button", { name: "Fechar" });
    expect(btnFechar).toBeDisabled();
    fireEvent.click(btnFechar);

    // Modal continua aberto
    expect(screen.getByText("Conexão com Fluxo de Obra Autoral (Roteiro Autoral)")).toBeInTheDocument();

    // Conclui a operação
    resolveApply({
      project_id: "proj-compativel-789",
      project_revision: 1, speech_rate: 2.5, speech_budgets: [],
      origin_kind: "autoral",
      current: null,
      approved: null,
      shown: null,
      changes: [],
      needs_review: false,
      shown_changes: [],
      shown_needs_review: false,
      current_sources: [],
      revisions: [],
    });
  });

  it("exibe bloco dos 2 primeiros segundos e origem na aba de ficha", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);
    vi.spyOn(api, "getLaboratoryReference").mockResolvedValue({
      ...MOCK_REFS[0]!,
      caminho_dados_analise: "pesquisa/amostra",
      dados_analise_json: {},
      atualizado_em: "2026-10-07T00:00:00Z",
    });
    vi.spyOn(api, "getLaboratoryEvidence").mockResolvedValue({
      valido: true,
      codigo: "ref_filhas_diferentes",
      titulo: "He raised both daughters differently",
      caminho: "pesquisa/amostra",
      transcricao_texto: "Texto",
      segmentos: [],
      folhas_contato: [],
      frames: [],
    });
    vi.spyOn(api, "getLaboratoryFicha").mockResolvedValue({
      id: 1,
      referencia_id: 1,
      codigo_referencia: "ref_filhas_diferentes",
      titulo_ficha: "Criação Assimétrica e a Virada do Treino Secreto",
      genero: "Drama familiar",
      gancho_tempo: "0-5s",
      gancho_desc: "Pai dá tarefas diferentes",
      gancho_base: "observado",
      gancho_2s_detalhe: "0-2s: Pai entrega espada de ouro a uma filha e cabo de vassoura a outra.",
      tipo_gancho: "quebra_expectativa",
      texto_na_tela: "sim",
      origem_sessao: "a",
      origem_arquivo: "7663853286755241247.json",
      origem_hash: "abcdef1234567890",
      conflito_desc: "Injustiça percebida",
      conflito_base: "observado",
      escalada_tempo: "5-15s",
      escalada_desc: "Filha treina escondido",
      escalada_base: "observado",
      virada_tempo: "15-20s",
      virada_desc: "Filha demonstra habilidade",
      virada_base: "observado",
      desfecho_tempo: "20-25s",
      desfecho_desc: "Pai reconhece esforço",
      desfecho_base: "observado",
      desfecho_tipo: "fechado_moral",
      papeis_json: [],
      mecanismos_json: [],
      cenas_json: [],
      observado_resumo: "Resumo observado",
      dito_resumo: "Resumo dito",
      inferido_resumo: "Resumo inferido",
      lacunas: "Nenhuma lacuna",
      estado_revisao: "ficha proposta (estudo Gemini)",
      revisado_por: "",
      revisado_em: "",
    });

    renderApp(<LaboratoryPage subview="acervo" />);

    // Clica na sub-aba "Ficha Dramática"
    const btnFichaTab = await screen.findByRole("button", { name: /Ficha Dramática Proposta/i });
    fireEvent.click(btnFichaTab);

    // Deve exibir o bloco de 2 segundos com dados do gancho e da origem
    expect(await screen.findByText(/Análise dos 2 Primeiros Segundos/i)).toBeInTheDocument();
    expect(screen.getByText(/Pai entrega espada de ouro/i)).toBeInTheDocument();
    expect(screen.getByText(/quebra_expectativa/i)).toBeInTheDocument();
  });

  it("permite filtrar referências por tipo de gancho", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    const listSpy = vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);

    renderApp(<LaboratoryPage subview="acervo" />);

    const selectGancho = await screen.findByDisplayValue("Todos os tipos de gancho");
    expect(selectGancho).toBeInTheDocument();

    fireEvent.change(selectGancho, { target: { value: "choque_visual" } });

    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledWith(
        expect.objectContaining({ tipo_gancho: "choque_visual" })
      );
    });
  });

  it("mostra a ficha de referência só com link, com aviso, papéis e cenas (tempo nulo com motivo)", async () => {
    const soLink: ReferenciaResumo = {
      ...MOCK_REFS[0]!,
      codigo: "notion_199",
      estado: "so_link",
      tem_analise: false,
      origem_ficha: "ClaudeOMP4 E06",
    };
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryFichaOrigins").mockResolvedValue([]);
    vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue([soLink]);
    vi.spyOn(api, "getLaboratoryReference").mockResolvedValue({
      ...soLink,
      caminho_dados_analise: "",
      dados_analise_json: {},
      atualizado_em: "2026-10-07T00:00:00Z",
    });
    vi.spyOn(api, "getLaboratoryEvidence").mockRejectedValue(new Error("sem material"));
    vi.spyOn(api, "getLaboratoryFicha").mockResolvedValue({
      id: 9, referencia_id: 1, codigo_referencia: "notion_199", titulo_ficha: "Teste da sogra", genero: "Drama",
      gancho_tempo: "0-2s", gancho_desc: "", gancho_base: "", conflito_desc: "", conflito_base: "",
      escalada_tempo: "", escalada_desc: "", escalada_base: "", virada_tempo: "", virada_desc: "", virada_base: "",
      desfecho_tempo: "", desfecho_desc: "", desfecho_base: "", desfecho_tipo: "outro",
      papeis_json: [
        { papel: "Sogra", funcao: "juíza", identidade_visual: "xale vermelho", emocoes: "desconfiança" },
        { papel: "nora", descricao_visual: "uniforme azul", fala: false },
      ],
      mecanismos_json: [],
      cenas_json: [
        { inicio_s: 0, fim_s: 6.5, texto: "Sogra anuncia a prova", base: "dito (0-6s)" },
        { inicio_s: null, fim_s: null, texto: "Resultado da prova", motivo_tempo_nulo: "virada não observada" },
        { segundo: 14, texto: "Nora sai de casa" },
      ],
      observado_resumo: "", dito_resumo: "", inferido_resumo: "", lacunas: "",
      estado_revisao: "ficha proposta (estudo Gemini)", revisado_por: "", revisado_em: "",
    });

    renderApp(<LaboratoryPage subview="acervo" refCode="notion_199" />);

    expect(await screen.findByText("Sem material de análise salvo; ficha feita a partir do vídeo baixado na hora.")).toBeInTheDocument();
    expect(screen.queryByText("Referência catalogada sem extração local")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Quadros & Transcrição/ })).not.toBeInTheDocument();
    expect(screen.getByText("Papéis (2)")).toBeInTheDocument();
    expect(screen.getByText("Sogra")).toBeInTheDocument();
    expect(screen.getByText("uniforme azul")).toBeInTheDocument();
    expect(screen.getByText("Cenas (3)")).toBeInTheDocument();
    expect(screen.getByText("0–6,5 s")).toBeInTheDocument();
    expect(screen.getByText("14 s")).toBeInTheDocument();
    expect(screen.getByText("sem tempo")).toBeInTheDocument();
    expect(screen.getByText("Sem tempo: virada não observada")).toBeInTheDocument();
  });

  it("filtra por sem ficha e por origem da ficha, inclusive a origem vazia", async () => {
    vi.spyOn(api, "getLaboratoryStats").mockResolvedValue(MOCK_STATS);
    vi.spyOn(api, "listLaboratoryFichaOrigins").mockResolvedValue([
      { origem: "", total: 3 },
      { origem: "ClaudeOMP5 E07", total: 19 },
    ]);
    const listSpy = vi.spyOn(api, "listLaboratoryReferences").mockResolvedValue(MOCK_REFS);

    renderApp(<LaboratoryPage subview="acervo" />);

    fireEvent.click(await screen.findByRole("button", { name: /Sem ficha \(304\)/ }));
    await waitFor(() => expect(listSpy).toHaveBeenLastCalledWith(expect.objectContaining({ com_ficha: false })));

    const origem = await screen.findByLabelText("Origem da ficha:");
    await screen.findByRole("option", { name: "ClaudeOMP5 E07 (19)" });
    fireEvent.change(origem, { target: { value: "ClaudeOMP5 E07" } });
    await waitFor(() => expect(listSpy).toHaveBeenLastCalledWith(expect.objectContaining({ origem_ficha: "ClaudeOMP5 E07" })));
    fireEvent.change(origem, { target: { value: "" } });
    await waitFor(() => expect(listSpy).toHaveBeenLastCalledWith(expect.objectContaining({ origem_ficha: "" })));
  });
});
