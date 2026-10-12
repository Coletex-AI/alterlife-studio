import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { NewVersionBanner } from "../src/components/NewVersionBanner";

afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers(); document.querySelectorAll("script[data-teste]").forEach(s => s.remove()); });

function loaded(src: string) {
  const s = document.createElement("script");
  s.setAttribute("src", src); s.dataset.teste = "1"; s.type = "text/plain";
  document.head.appendChild(s);
}

it("avisa e oferece recarregar quando o Estúdio passa a servir outro pacote", async () => {
  loaded("/assets/index-ANTIGO1.js");
  vi.spyOn(window, "fetch").mockResolvedValue(new Response('<script type="module" src="/assets/index-NOVO22.js"></script>'));
  render(<NewVersionBanner />);
  window.dispatchEvent(new Event("focus"));
  expect(await screen.findByRole("button", { name: "Recarregar" })).toBeVisible();
});

it("mesmo pacote: nada aparece", async () => {
  loaded("/assets/index-IGUAL33.js");
  const fetch = vi.spyOn(window, "fetch").mockResolvedValue(new Response('<script src="/assets/index-IGUAL33.js"></script>'));
  render(<NewVersionBanner />);
  window.dispatchEvent(new Event("focus"));
  await waitFor(() => expect(fetch).toHaveBeenCalled());
  expect(screen.queryByRole("button", { name: "Recarregar" })).not.toBeInTheDocument();
});
