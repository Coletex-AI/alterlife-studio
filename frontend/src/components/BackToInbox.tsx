import { ArrowLeft } from "lucide-react";
import { useEffect, useState } from "react";
import { cameFromInbox, forgetInbox } from "../lib/returnToInbox";
import { NavLink, paths, type Route } from "../navigation";

/** Aparece na ficha ou item aberto a partir de Para aprovar; some quando a pessoa vai para outro lugar. */
export function BackToInbox({ route }: { route: Route }) {
  const [show, setShow] = useState(false);
  useEffect(() => {
    if (route.page === "inbox") { setShow(false); return; } // Para aprovar consome a origem ao abrir.
    const came = cameFromInbox(window.location.hash);
    if (!came) forgetInbox();
    setShow(came);
  }, [route]);
  if (!show) return null;
  return <nav className="back-to-inbox" aria-label="Voltar">
    <NavLink to={paths.inbox} className="btn btn--secondary btn--sm">
      <ArrowLeft aria-hidden="true" size={14} strokeWidth={2} /> Voltar para Para aprovar
    </NavLink>
  </nav>;
}
