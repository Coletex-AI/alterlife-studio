// Renderização com os mesmos provedores do App (avisos, confirmação, navegação) e, no estúdio, o player.
import { render, screen, within } from "@testing-library/react";
import type { UserEvent } from "@testing-library/user-event";
import type { ReactElement } from "react";
import { ConfirmProvider, ToastProvider } from "../src/components/feedback";
import { PlayerProvider } from "../src/components/player";
import { NavigationProvider } from "../src/navigation";

export function renderApp(ui: ReactElement) {
  return render(
    <ToastProvider>
      <ConfirmProvider>
        <NavigationProvider>{ui}</NavigationProvider>
      </ConfirmProvider>
    </ToastProvider>,
  );
}

export function renderStudio(ui: ReactElement) {
  return renderApp(<PlayerProvider>{ui}</PlayerProvider>);
}

/** Responde ao diálogo de confirmação aberto clicando no botão indicado. */
export async function answerDialog(user: UserEvent, button: string | RegExp) {
  const dialog = await screen.findByRole("dialog");
  await user.click(within(dialog).getByRole("button", { name: button }));
}

/** Texto atual da região de avisos (toasts). */
export function toastText(): string {
  return screen.getByTestId("toasts").textContent ?? "";
}
