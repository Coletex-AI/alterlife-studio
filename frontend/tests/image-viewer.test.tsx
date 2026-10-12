import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ImagePreview, type ViewerImage } from "../src/components/ImageViewer";

const images: ViewerImage[] = [
  { src: "/frente.png", alt: "Lia de frente", caption: "Lia · frente · Gemini" },
  { src: "/perfil.png", alt: "Lia de perfil", caption: "Lia · perfil · Gemini" },
  { src: "/corpo.png", alt: "Lia corpo inteiro", caption: "Lia · corpo inteiro · Gemini" },
];

describe("visualizador de imagens", () => {
  it("abre na imagem clicada, navega só pelo grupo, fecha com Esc e devolve foco", async () => {
    const user = userEvent.setup();
    render(<><ImagePreview src="/perfil.png" alt="Lia de perfil" images={images} /><ImagePreview src="/outra.png" alt="Outro candidato" /></>);
    const trigger = screen.getByRole("button", { name: "Ver imagem: Lia de perfil" });
    await user.click(trigger);
    const viewer = screen.getByRole("dialog", { name: "Visualizador de imagens" });
    expect(within(viewer).getByRole("img")).toHaveAttribute("src", "/perfil.png");
    await user.keyboard("{ArrowRight}");
    expect(within(viewer).getByRole("img")).toHaveAttribute("src", "/corpo.png");
    await user.click(within(viewer).getByRole("button", { name: "Próxima imagem" }));
    expect(within(viewer).getByRole("img")).toHaveAttribute("src", "/frente.png");
    await user.keyboard("{ArrowLeft}");
    expect(within(viewer).getByRole("img")).toHaveAttribute("src", "/corpo.png");
    expect(within(viewer).getByRole("link", { name: "Abrir em nova aba" })).toHaveAttribute("href", "/corpo.png");
    expect(within(viewer).getByText("Lia · corpo inteiro · Gemini")).toBeVisible();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("prende Tab nos controles e permite fechar pelo fundo sem fechar pela imagem", async () => {
    const user = userEvent.setup();
    render(<ImagePreview src="/frente.png" alt="Lia" images={images} />);
    await user.click(screen.getByRole("button", { name: "Ver imagem: Lia" }));
    const viewer = screen.getByRole("dialog");
    const last = within(viewer).getByRole("button", { name: "Próxima imagem" });
    last.focus();
    fireEvent.keyDown(last, { key: "Tab" });
    expect(within(viewer).getByRole("link")).toHaveFocus();
    fireEvent.keyDown(within(viewer).getByRole("link"), { key: "Tab", shiftKey: true });
    expect(last).toHaveFocus();
    await user.click(within(viewer).getByRole("img"));
    expect(viewer).toBeVisible();
    fireEvent.click(viewer);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("restaura zoom e deslocamento ao trocar a imagem", async () => {
    const user = userEvent.setup();
    render(<ImagePreview src="/frente.png" alt="Lia" images={images} />);
    await user.click(screen.getByRole("button", { name: "Ver imagem: Lia" }));
    const viewer = screen.getByRole("dialog");
    await user.dblClick(within(viewer).getByRole("img"));
    expect(within(viewer).getByRole("img").style.transform).toContain("scale(2)");
    await user.keyboard("{ArrowRight}");
    expect(within(viewer).getByRole("img").style.transform).toBe("translate(0px, 0px) scale(1)");
    expect(within(viewer).queryByRole("button", { name: "Restaurar zoom" })).not.toBeInTheDocument();
  });
});
