import { ArrowRight, Search, X } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { frequentResults, loadGoToIndex, normalizeSearch, searchGoTo, type GoToResult } from "../lib/goTo";
import { useNavigation } from "../navigation";

export function GoTo({ projectId }: { projectId?: string }) {
  const { navigate } = useNavigation();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState<GoToResult[]>([]);
  const [unavailable, setUnavailable] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);
  const id = useId();
  const frequent = useMemo(() => frequentResults(projectId), [projectId]);
  const results = useMemo(() => normalizeSearch(query) ? searchGoTo([...frequent.filter(result => result.to), ...index], query) : frequent, [frequent, index, query]);
  const active = Math.min(selected, Math.max(0, results.length - 1));

  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (!root.current?.contains(document.activeElement)) returnFocus.current = document.activeElement as HTMLElement | null;
        setOpen(true);
        input.current?.focus();
        input.current?.select();
      }
      if (event.key === "Escape" && root.current?.contains(document.activeElement)) {
        event.preventDefault();
        setOpen(false);
        if (returnFocus.current?.isConnected) returnFocus.current.focus();
        else input.current?.blur();
        returnFocus.current = null;
      }
    };
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false);
    };
    const onHash = () => { setOpen(false); setQuery(""); setSelected(0); };
    document.addEventListener("keydown", shortcut);
    document.addEventListener("pointerdown", outside);
    window.addEventListener("hashchange", onHash);
    return () => {
      document.removeEventListener("keydown", shortcut);
      document.removeEventListener("pointerdown", outside);
      window.removeEventListener("hashchange", onHash);
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    setUnavailable([]);
    void loadGoToIndex().then(data => {
      if (cancelled) return;
      setIndex(data.results);
      setUnavailable(data.unavailable);
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [open]);

  useEffect(() => {
    if (open) document.getElementById(`${id}-option-${active}`)?.scrollIntoView?.({ block: "nearest" });
  }, [active, id, open]);

  function choose(result: GoToResult) {
    if (result.to) {
      // Usa a mesma proteção de texto não salvo que os links do Estúdio.
      setOpen(false);
      input.current?.blur();
      void navigate(result.to);
    } else if (result.query) {
      setQuery(result.query);
      setSelected(0);
      input.current?.focus();
    }
  }

  return <div className="go-to" ref={root} onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  }}>
    <div className="go-to__field">
      <Search size={18} aria-hidden="true" />
      <label className="go-to__label" htmlFor={`${id}-input`}>Ir para…</label>
      <input id={`${id}-input`} ref={input} type="text" role="combobox" aria-autocomplete="list"
        aria-expanded={open} aria-controls={open ? `${id}-list` : undefined}
        aria-activedescendant={open && results.length ? `${id}-option-${active}` : undefined}
        aria-describedby={`${id}-hint`} placeholder="Nome, ficha, ep 4, fila, biblioteca…" autoComplete="off"
        value={query} onFocus={() => { setOpen(true); setSelected(0); }}
        onChange={event => { setQuery(event.target.value); setSelected(0); setOpen(true); }}
        onKeyDown={event => {
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            setOpen(true);
            setSelected(results.length ? (active + (event.key === "ArrowDown" ? 1 : -1) + results.length) % results.length : 0);
          } else if (event.key === "Enter" && open && results[active]) {
            event.preventDefault();
            choose(results[active]);
          }
        }} />
      {query && <button type="button" className="go-to__clear" aria-label="Limpar busca" onClick={() => { setQuery(""); setSelected(0); input.current?.focus(); }}><X size={16} aria-hidden="true" /></button>}
      <kbd>Ctrl+K</kbd>
    </div>
    <span id={`${id}-hint`} className="sr-only">Digite para achar no Estúdio. Setas escolhem, Enter abre, Escape fecha.</span>
    {open && <div className="go-to__panel">
      <div className="go-to__heading">{normalizeSearch(query) ? `${results.length} resultado(s)` : "Ações frequentes"}<span>↑ ↓ escolher · Enter abrir · Esc fechar</span></div>
      {loading && <p className="go-to__notice" role="status">Consultando projetos, influencers, Biblioteca e filas…</p>}
      {!!unavailable.length && <p className="go-to__notice" role="alert">Não foi possível consultar: {unavailable.join(", ")}. Os demais destinos continuam disponíveis; feche e abra a busca para consultar novamente.</p>}
      <ul id={`${id}-list`} role="listbox" aria-label="Destinos do Estúdio" className="go-to__list">
        {results.map((result, i) => <li key={result.id} id={`${id}-option-${i}`} role="option" aria-selected={active === i}
          className="go-to__result" onMouseDown={event => event.preventDefault()} onClick={() => choose(result)} onMouseMove={() => setSelected(i)}>
          <div><strong>{result.label}</strong><span>{result.trail}</span></div><ArrowRight size={16} aria-hidden="true" />
        </li>)}
      </ul>
      {!loading && !results.length && <p className="go-to__notice" role="status">Nenhum destino encontrado. Tente o nome do projeto, personagem ou área.</p>}
    </div>}
  </div>;
}
