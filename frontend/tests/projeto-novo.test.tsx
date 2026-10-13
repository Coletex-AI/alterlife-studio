import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import { ProjectPicker } from "../src/components/ProjectPicker";

afterEach(() => vi.restoreAllMocks());

function Harness({ onPick }: { onPick: (id: string) => void }) {
  const [value, setValue] = useState("p1");
  return <ProjectPicker label="Biblioteca de qual projeto?" value={value} projects={[{ id: "p1", name: "Influencer — candidatos" }]}
    onChange={id => { setValue(id); onPick(id); }} suggestedName="Georginho" />;
}

it("cria um projeto novo ali mesmo e já o escolhe para a aprovação", async () => {
  const create = vi.spyOn(api, "createProject").mockResolvedValue({ id: "p2", name: "Georginho" } as never);
  const pick = vi.fn();
  render(<Harness onPick={pick} />);
  fireEvent.change(screen.getByRole("combobox", { name: "Biblioteca de qual projeto?" }), { target: { value: "__novo_projeto__" } });
  expect(screen.getByRole("textbox", { name: "Nome do projeto novo" })).toHaveValue("Georginho");
  expect(create).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Criar projeto" }));
  await waitFor(() => expect(pick).toHaveBeenCalledWith("p2"));
  expect(create).toHaveBeenCalledWith({ name: "Georginho", language: "pt-BR", aspect_ratio: "9:16" });
  expect(screen.getByRole("combobox", { name: "Biblioteca de qual projeto?" })).toHaveValue("p2");
  expect(screen.getByRole("option", { name: "Georginho" })).toBeInTheDocument();
});
