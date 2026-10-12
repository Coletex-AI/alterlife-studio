import { useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import "../styles/image-viewer.css";

export interface ViewerImage {
  src: string;
  alt: string;
  caption: string;
}

/** A group is supplied by its owner: candidate views, profile references or video frames. */
export function ImagePreview({ src, alt, caption = alt, images, className, style, width, height, children }: {
  src: string; alt: string; caption?: string; images?: ViewerImage[]; className?: string;
  style?: CSSProperties; width?: number; height?: number; children?: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return <>
    <button ref={trigger} type="button" className={`image-preview ${children ? "image-preview--text" : ""} ${className ?? ""}`} style={style}
      aria-label={`Ver imagem: ${alt}`} aria-haspopup="dialog" onClick={event => { event.preventDefault(); event.stopPropagation(); setOpen(true); }}>
      {children ?? <img src={src} alt={alt} loading="lazy" width={width} height={height} />}
    </button>
    {open && <ImageViewer images={images?.length ? images : [{ src, alt, caption }]} initialSrc={src} onClose={() => { setOpen(false); trigger.current?.focus({ preventScroll: true }); }} />}
  </>;
}

export function ImageViewer({ images, initialSrc, onClose }: { images: ViewerImage[]; initialSrc: string; onClose: () => void }) {
  const [index, setIndex] = useState(() => Math.max(0, images.findIndex(image => image.src === initialSrc)));
  const [scale, setScale] = useState(1);
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const drag = useRef<{ pointer: number; x: number; y: number; startX: number; startY: number } | null>(null);
  const suppressClick = useRef(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const id = useId();
  const image = images[index]!;

  useEffect(() => {
    const element = dialog.current!;
    const previous = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    element.showModal();
    closeButton.current?.focus();
    return () => { element.close(); document.body.style.overflow = overflow; if (previous?.isConnected) previous.focus({ preventScroll: true }); };
  }, []);

  function zoom(next: number) {
    const value = Math.max(1, Math.min(8, next));
    setScale(value);
    if (value === 1) setPosition({ x: 0, y: 0 });
  }
  useEffect(() => {
    const element = stage.current!;
    const wheel = (event: WheelEvent) => { event.preventDefault(); zoom(scale * (event.deltaY < 0 ? 1.2 : 1 / 1.2)); };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, [scale]);

  function move(delta: number) {
    setIndex(current => (current + delta + images.length) % images.length);
    zoom(1);
    drag.current = null;
  }

  return createPortal(<dialog ref={dialog} className="image-viewer" aria-label="Visualizador de imagens" aria-modal="true" aria-describedby={id}
    onCancel={event => { event.preventDefault(); onClose(); }}
    onClick={event => { if (event.target === event.currentTarget) onClose(); }}
    onKeyDown={event => {
      event.stopPropagation();
      if (event.key === "Escape") { event.preventDefault(); onClose(); }
      if (event.key === "ArrowLeft" || event.key === "ArrowRight") { event.preventDefault(); move(event.key === "ArrowLeft" ? -1 : 1); }
      if (event.key === "Tab") {
        const controls = [...dialog.current!.querySelectorAll<HTMLElement>(":is(button:not(:disabled), a[href])")];
        const first = controls[0], last = controls[controls.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    }}>
    <section className="image-viewer__panel">
      <header className="image-viewer__toolbar">
        <span>{index + 1} / {images.length}</span>
        <span className="image-viewer__hint">Roda: zoom · duplo clique: ampliar · arraste para mover</span>
        {scale > 1 && <button type="button" onClick={() => zoom(1)} aria-label="Restaurar zoom">{Math.round(scale * 100)}% · restaurar</button>}
        <a href={image.src} target="_blank" rel="noopener noreferrer">Abrir em nova aba</a>
        <button ref={closeButton} type="button" aria-label="Fechar visualizador" onClick={onClose}>✕</button>
      </header>
      <div className="image-viewer__content">
        <button type="button" className="image-viewer__arrow" aria-label="Imagem anterior" disabled={images.length < 2} onClick={() => move(-1)}>←</button>
        <div ref={stage} className={`image-viewer__stage ${scale > 1 ? "is-zoomed" : ""}`}
          onMouseDown={event => event.preventDefault()}
          onClick={event => { if (suppressClick.current) { suppressClick.current = false; return; } if (event.target === event.currentTarget) onClose(); }}
          onDoubleClick={event => { event.preventDefault(); zoom(scale > 1 ? 1 : 2); }}
          onPointerDown={event => {
            if (scale <= 1 || event.button !== 0) return;
            suppressClick.current = event.target !== event.currentTarget;
            event.preventDefault(); event.currentTarget.setPointerCapture(event.pointerId);
            drag.current = { pointer: event.pointerId, x: event.clientX, y: event.clientY, startX: position.x, startY: position.y };
          }}
          onPointerMove={event => { const start = drag.current; if (start?.pointer === event.pointerId) { suppressClick.current = true; setPosition({ x: start.startX + event.clientX - start.x, y: start.startY + event.clientY - start.y }); } }}
          onPointerUp={event => { if (drag.current?.pointer === event.pointerId) { drag.current = null; event.currentTarget.releasePointerCapture(event.pointerId); } }}
          onPointerCancel={() => { drag.current = null; }}>
          <img className="image-viewer__image" src={image.src} alt={image.alt} draggable={false} style={{ transform: `translate(${position.x}px, ${position.y}px) scale(${scale})` }} />
        </div>
        <button type="button" className="image-viewer__arrow" aria-label="Próxima imagem" disabled={images.length < 2} onClick={() => move(1)}>→</button>
      </div>
      <p id={id} className="image-viewer__caption" aria-live="polite">{image.caption}</p>
    </section>
  </dialog>, document.body);
}
