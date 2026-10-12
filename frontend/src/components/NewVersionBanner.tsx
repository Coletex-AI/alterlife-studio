import { useEffect, useState } from "react";

const CHECK_MS = 60_000;
const BUNDLE = /assets\/index-[\w-]+\.js/;

/** Página aberta antes de uma atualização continua com a tela antiga (Coletex, 12/10: o botão velho da conversa
 *  apareceu depois da INT24). Compara o pacote carregado com o que o Estúdio serve agora e oferece recarregar. */
export function NewVersionBanner() {
  const [stale, setStale] = useState(false);
  useEffect(() => {
    const loaded = Array.from(document.scripts).map(s => s.getAttribute("src") ?? "").find(src => BUNDLE.test(src))?.match(BUNDLE)?.[0];
    if (!loaded) return; // desenvolvimento e testes: sem pacote para comparar
    let alive = true;
    const check = () => fetch("/", { cache: "no-store" }).then(r => r.text()).then(html => {
      const served = html.match(BUNDLE)?.[0];
      if (alive && served && served !== loaded) setStale(true);
    }).catch(() => {});
    const timer = window.setInterval(check, CHECK_MS);
    const onFocus = () => void check();
    window.addEventListener("focus", onFocus);
    return () => { alive = false; window.clearInterval(timer); window.removeEventListener("focus", onFocus); };
  }, []);
  if (!stale) return null;
  return <div className="new-version" role="status">
    O Estúdio foi atualizado. Recarregue para usar a versão nova.
    <button type="button" className="btn btn--primary btn--sm" onClick={() => window.location.reload()}>Recarregar</button>
  </div>;
}
