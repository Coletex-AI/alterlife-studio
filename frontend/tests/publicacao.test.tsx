import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { PublicationQueue, PublicationView } from "../src/api/types";
import { PublicationPage } from "../src/pages/publication/PublicationPage";
import { answerDialog, renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const P2 = "22222222-2222-4222-8222-222222222222";
const post: PublicationView = {
  project_id: P, project_name: "A vingança", revision: 1,
  draft: { series: "Herança", episode: 3, hook: "Ela plantou ouro!", caption: "Morango tentou se vingar.", tags: ["#historias", "#frutas", "#drama", "#serie", "#familia"], suggested_time: "11:00", cover: "O relógio com a folha.", cover_seconds: 32 },
  status: "rascunho", file: { path: "C:/producao/edicao/ep03/EP03-edicao-pro.mp4", kind: "edicao_pro", sha256: null, available: true, duration_seconds: 73 },
  ready_by: null, ready_at: null, posted_url: null, posted_at: null, actor: "Coletex", actor_kind: "human", updated_at: "2026-10-08T14:00:00Z", readings: [], warnings: [],
};

let current: PublicationView;
let other: PublicationView[];
function queue(): PublicationQueue {
  return { series: [{ series: "Herança", next_project_id: current.status === "postado" ? null : P, episodes: [...other, current] }],
    goal: { start_date: "2026-09-10", end_date: "2026-10-09", followers: 1200, followers_date: "2026-10-08", followers_target: 10000, views_30_days: 229, views_target: 100000, incomplete: true, notes: ["Diferença de contadores cumulativos, não soma de leituras."] } };
}

beforeEach(() => {
  vi.restoreAllMocks();
  current = structuredClone(post); other = [];
  vi.spyOn(api, "publicationQueue").mockImplementation(async () => queue());
  vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
  vi.spyOn(api, "listProjects").mockResolvedValue([]);
});

it("mostra próximo, últimos números e meta parcial, separando desconhecido de zero", async () => {
  other = [{ ...post, project_id: P2, project_name: "O disfarce", status: "postado", draft: { ...post.draft, episode: 1 }, posted_at: "2026-10-08T14:01:00Z", readings: [{ id: 1, reading_date: "2026-10-08", views: 229, likes: null, comments: null, shares: null, completion_pct: 9.2, average_seconds: 20.9, exit_2s_pct: null, followers: null, actor: "Coletex", created_at: "2026-10-08T14:01:00Z" }] }];
  renderApp(<PublicationPage projectId={P2} />);
  expect(await screen.findByText(/229 views/)).toBeInTheDocument();
  expect(screen.getByText(/Próximo a postar/).closest("li")).toHaveTextContent("Ep. 3");
  expect(screen.getByText("1.200 / 10.000")).toBeInTheDocument();
  expect(screen.getByText("229 / 100.000")).toBeInTheDocument();
  expect(screen.getByText(/parcial\/aproximado/)).toBeInTheDocument();
  const history = screen.getByRole("table");
  expect(within(history).getByText("9,2")).toBeInTheDocument();
  expect(within(history).getByText("20,9")).toBeInTheDocument();
  expect(within(history).getAllByText("não informado")).toHaveLength(5);
});

it("não aprova edição não salva e exige confirmação humana antes de pronto", async () => {
  const user = userEvent.setup();
  vi.spyOn(api, "savePublication").mockImplementation(async (_id, revision, draft) => {
    current = { ...current, draft, revision: revision + 1 }; return current;
  });
  const approve = vi.spyOn(api, "readyPublication").mockImplementation(async () => {
    current = { ...current, status: "pronto_para_postar", revision: 3, ready_by: "Coletex" }; return current;
  });
  renderApp(<PublicationPage projectId={P} />);
  await screen.findByDisplayValue("Morango tentou se vingar.");
  await user.type(screen.getByRole("textbox", { name: "Legenda" }), " Coletex revisou.");
  expect(screen.getByRole("button", { name: "Pronto para postar (humano)" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Salvar rascunho" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Pronto para postar (humano)" })).toBeEnabled());
  await user.click(screen.getByRole("button", { name: "Pronto para postar (humano)" }));
  expect(approve).not.toHaveBeenCalled();
  await answerDialog(user, "Conferido por mim");
  await screen.findByRole("heading", { name: "Já publicou manualmente?" });
  expect(screen.getByRole("textbox", { name: "Legenda" })).toHaveValue("Morango tentou se vingar. Coletex revisou.");
});

it("não oferece decisão/postagem nem leituras no modo agente, preserva ficha pronta", async () => {
  vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Agente", kind: "agent" });
  current = { ...post, status: "pronto_para_postar" };
  renderApp(<PublicationPage projectId={P} />);
  expect(await screen.findByText(/Modo agente\/leitura/)).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "Legenda" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: /Pronto para postar \(humano\)/ })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Registrar como postado/ })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Salvar rascunho (retira pronto)" })).not.toBeInTheDocument();
});

it("mantém o formulário e informa erro quando a postagem falha", async () => {
  const user = userEvent.setup();
  current = { ...post, status: "pronto_para_postar", revision: 2 };
  vi.spyOn(api, "postedPublication").mockRejectedValue(new Error("O MP4 mudou. Revise antes de postar."));
  renderApp(<PublicationPage projectId={P} />);
  await screen.findByRole("textbox", { name: "URL do post" });
  await user.type(screen.getByRole("textbox", { name: "URL do post" }), "https://www.tiktok.com/@teste/video/123");
  const dateInput = screen.getByLabelText("Data e hora do post (Brasília)");
  await user.type(dateInput, "2026-10-08T11:01");
  await user.click(screen.getByRole("button", { name: "Registrar como postado (humano)" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("O MP4 mudou.");
  expect(screen.getByRole("textbox", { name: "URL do post" })).toHaveValue("https://www.tiktok.com/@teste/video/123");
  expect(screen.queryByRole("button", { name: "Guardar leitura" })).not.toBeInTheDocument();
});

it("preserva histórico e mostra zeros como zeros ao guardar uma leitura parcial", async () => {
  const user = userEvent.setup();
  const initial = { id: 1, reading_date: "2026-10-08", views: 229, likes: null, comments: null, shares: null, completion_pct: 9.2, average_seconds: 20.9, exit_2s_pct: null, followers: null, actor: "Coletex", created_at: "2026-10-08T14:01:00Z" };
  current = { ...post, status: "postado", posted_at: "2026-10-08T14:01:00Z", readings: [initial] };
  vi.spyOn(api, "addPublicationReading").mockImplementation(async (_id, body) => {
    current = { ...current, readings: [{ ...body, id: 2, actor: "Coletex", created_at: "2026-10-09T12:00:00Z" }, initial] }; return current;
  });
  renderApp(<PublicationPage projectId={P} />);
  await screen.findByRole("button", { name: "Guardar leitura" });
  await user.type(screen.getByRole("spinbutton", { name: "Views" }), "500");
  await user.type(screen.getByRole("spinbutton", { name: "Curtidas" }), "0");
  await user.type(screen.getByRole("spinbutton", { name: "Seguidores da conta no dia" }), "1200");
  await user.click(screen.getByRole("button", { name: "Guardar leitura" }));
  await waitFor(() => expect(within(screen.getByRole("table")).getByText("500")).toBeInTheDocument());
  const history = within(screen.getByRole("table"));
  expect(history.getByText("229")).toBeInTheDocument();
  expect(history.getByText("0")).toBeInTheDocument();
  expect(history.getByText("1.200")).toBeInTheDocument();
});

it("não descarta números ainda digitados ao corrigir o registro do post", async () => {
  const user = userEvent.setup();
  current = { ...post, status: "postado", posted_at: "2026-10-08T14:01:00Z", posted_url: "https://www.tiktok.com/@teste/video/123" };
  renderApp(<PublicationPage projectId={P} />);
  await screen.findByRole("button", { name: "Guardar leitura" });
  await user.type(screen.getByRole("spinbutton", { name: "Views" }), "900");
  await user.clear(screen.getByRole("textbox", { name: "URL do post" }));
  await user.type(screen.getByRole("textbox", { name: "URL do post" }), "https://www.tiktok.com/@teste/video/456");
  expect(screen.getByRole("button", { name: "Salvar registro" })).toBeDisabled();
  expect(screen.getByRole("spinbutton", { name: "Views" })).toHaveValue(900);
  await user.clear(screen.getByRole("spinbutton", { name: "Views" }));
  expect(screen.getByRole("button", { name: "Salvar registro" })).toBeEnabled();
});
