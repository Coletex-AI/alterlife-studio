/** Rola só o contêiner direto do elemento (nunca a janela) até ele ficar visível. */
export function revealInContainer(element: HTMLElement | null | undefined, axis: "x" | "y"): void {
  const container = element?.parentElement;
  if (!element || !container) return;
  const box = container.getBoundingClientRect();
  const item = element.getBoundingClientRect();
  if (axis === "y") {
    if (item.top < box.top) container.scrollTop -= box.top - item.top;
    else if (item.bottom > box.bottom) container.scrollTop += item.bottom - box.bottom;
  } else if (item.left < box.left) {
    container.scrollLeft -= box.left - item.left;
  } else if (item.right > box.right) {
    container.scrollLeft += item.right - box.right;
  }
}
