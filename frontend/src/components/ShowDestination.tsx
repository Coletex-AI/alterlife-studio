import { useEffect, useRef, useState } from "react";

export interface DestinationTarget { selector: string; text?: string; scopeText?: string }
const EVENT = "dramatika:show-destination";
const REVEAL = "dramatika:reveal";
const REVEAL_DESTINATION = "dramatika:reveal-destination";
export function showDestination(to: string, target: DestinationTarget) {
  window.dispatchEvent(new CustomEvent(EVENT, { detail: { to, target } }));
}

/** Aba ou filtro escondido (`hidden` + `data-reveal="<grupo>:<valor>"`): o destino dentro dele pede para abri-lo.
 *  O dono da aba põe o ref devolvido no elemento que contém as abas e recebe só os valores do próprio grupo. */
export function useReveal<T extends string>(group: string, reveal: (value: T) => void) {
  const [element, setElement] = useState<HTMLElement | null>(null);
  const latest = useRef(reveal);
  latest.current = reveal;
  useEffect(() => {
    if (!element) return;
    const listener = (event: Event) => {
      const value = String((event as CustomEvent).detail ?? "");
      if (value.startsWith(`${group}:`)) latest.current(value.slice(group.length + 1) as T);
    };
    element.addEventListener(REVEAL, listener);
    return () => element.removeEventListener(REVEAL, listener);
  }, [element, group]);
  return setElement;
}

/** Pede a cada aba/filtro escondido em volta do elemento que se abra; true se havia algum. */
function reveal(element: HTMLElement): boolean {
  let veiled = false;
  for (let parent: HTMLElement | null = element; parent; parent = parent.parentElement) {
    if (parent.hidden && parent.dataset.reveal) {
      veiled = true;
      parent.dispatchEvent(new CustomEvent(REVEAL, { bubbles: true, detail: parent.dataset.reveal }));
    }
  }
  return veiled;
}

/** Páginas com abas ou paginação: quando o destino não está na tela, a página troca de aba/página para mostrá-lo. */
export function useRevealDestination(reveal: (target: DestinationTarget) => void) {
  const latest = useRef(reveal);
  latest.current = reveal;
  useEffect(() => {
    const listener = (event: Event) => latest.current((event as CustomEvent<DestinationTarget>).detail);
    window.addEventListener(REVEAL_DESTINATION, listener);
    return () => window.removeEventListener(REVEAL_DESTINATION, listener);
  }, []);
}

/** Espera a página real carregar; nunca clica, aprova ou envia pelo usuário. */
export function ShowDestination() {
  const [request, setRequest] = useState<{ to: string; target: DestinationTarget } | null>(null);
  const [message, setMessage] = useState("");
  useEffect(() => {
    const show = (event: Event) => { setMessage(""); setRequest((event as CustomEvent).detail); };
    window.addEventListener(EVENT, show);
    return () => window.removeEventListener(EVENT, show);
  }, []);
  useEffect(() => {
    if (!request) return;
    let highlighted: HTMLElement | null = null;
    let expiry: number | undefined;
    let revealed = false;
    function find() {
      if (window.location.hash !== request!.to || highlighted) return;
      const { target } = request!;
      const element = [...document.querySelectorAll<HTMLElement>(target.selector)].find(candidate =>
        (!target.text || candidate.textContent?.trim().startsWith(target.text)) &&
        (!target.scopeText || candidate.closest(".callout")?.textContent?.includes(target.scopeText)));
      if (!element) {
        // Uma vez por pedido: a página que tem abas/páginas mostra o destino; o observador acha quando renderizar.
        if (!revealed) { revealed = true; window.dispatchEvent(new CustomEvent(REVEAL_DESTINATION, { detail: target })); }
        return;
      }
      // Aba ou filtro fechado: abre e espera a tela mostrar (o observador chama de novo).
      if (reveal(element)) return;
      highlighted = element;
      for (let parent = element.parentElement; parent; parent = parent.parentElement) if (parent instanceof HTMLDetailsElement) parent.open = true;
      element.classList.add("show-destination");
      element.scrollIntoView({ block: "center", behavior: "smooth" });
      if (!element.matches(":disabled")) element.focus({ preventScroll: true });
      setMessage(element.matches(":disabled") ? "O controle destacado ainda precisa das informações desta página." : "Confira a área destacada para continuar.");
      expiry = window.setTimeout(() => { element.classList.remove("show-destination"); setMessage(""); setRequest(null); }, 5000);
    }
    const observer = new MutationObserver(find);
    observer.observe(document.getElementById("conteudo") ?? document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
    const changed = () => { if (window.location.hash !== request.to) { setRequest(null); setMessage(""); } };
    window.addEventListener("hashchange", changed);
    find();
    const deadline = window.setTimeout(() => {
      if (!highlighted) { setMessage("O destino não está disponível agora. Confira as informações desta página."); setRequest(null); }
    }, 15000);
    return () => {
      observer.disconnect(); window.removeEventListener("hashchange", changed);
      window.clearTimeout(deadline); window.clearTimeout(expiry);
      highlighted?.classList.remove("show-destination");
    };
  }, [request]);
  return message ? <p className="show-destination-message" role="status">{message}</p> : null;
}
