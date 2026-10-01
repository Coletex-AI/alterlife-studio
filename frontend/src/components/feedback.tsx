// Diálogo de confirmação (<dialog> nativo: foco preso, Esc cancela) e avisos temporários (toasts).
import { CircleAlert, CircleCheck, Info, X } from "lucide-react";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Button, IconButton } from "./ui";

// ------------------------------------------------------------------ confirmação

export interface ConfirmOptions {
  title: string;
  body?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  tone?: "default" | "danger" | "approve";
}

type ConfirmFn = (options: ConfirmOptions) => Promise<boolean>;

const ConfirmContext = createContext<ConfirmFn | null>(null);

interface Pending {
  options: ConfirmOptions;
  resolve: (value: boolean) => void;
}

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [pending, setPending] = useState<Pending | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);

  const confirm = useCallback<ConfirmFn>(
    (options) =>
      new Promise<boolean>((resolve) => {
        setPending({ options, resolve });
      }),
    [],
  );

  useEffect(() => {
    const element = dialog.current;
    if (pending && element && !element.open) element.showModal();
  }, [pending]);

  const finish = useCallback(
    (value: boolean) => {
      pending?.resolve(value);
      setPending(null);
      if (dialog.current?.open) dialog.current.close();
    },
    [pending],
  );

  const options = pending?.options;
  const tone = options?.tone ?? "default";
  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      <dialog
        ref={dialog}
        className="dialog"
        aria-labelledby="confirm-title"
        aria-describedby="confirm-body"
        onCancel={(event) => {
          event.preventDefault();
          finish(false);
        }}
      >
        {options && (
          <div className="dialog__panel">
            <h2 id="confirm-title" className="dialog__title">
              {options.title}
            </h2>
            <div id="confirm-body" className="dialog__body">
              {options.body}
            </div>
            <div className="dialog__actions">
              <Button onClick={() => finish(false)} autoFocus={tone === "danger"}>
                {options.cancelLabel ?? "Cancelar"}
              </Button>
              <Button
                variant={tone === "danger" ? "danger" : tone === "approve" ? "approve" : "primary"}
                onClick={() => finish(true)}
                autoFocus={tone !== "danger"}
              >
                {options.confirmLabel ?? "Confirmar"}
              </Button>
            </div>
          </div>
        )}
      </dialog>
    </ConfirmContext.Provider>
  );
}

export function useConfirm(): ConfirmFn {
  const context = useContext(ConfirmContext);
  if (!context) throw new Error("useConfirm fora de ConfirmProvider");
  return context;
}

// ------------------------------------------------------------------ avisos

type ToastTone = "success" | "info" | "error";

interface Toast {
  id: number;
  message: string;
  tone: ToastTone;
}

type Notify = (message: string, tone?: ToastTone) => void;

const ToastContext = createContext<Notify | null>(null);
const ICONS = { success: CircleCheck, info: Info, error: CircleAlert } as const;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);
  const timers = useRef(new Map<number, number>());

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
    window.clearTimeout(timers.current.get(id));
    timers.current.delete(id);
  }, []);

  const notify = useCallback<Notify>(
    (message, tone = "success") => {
      const id = next.current++;
      setToasts((current) => [...current.slice(-2), { id, message, tone }]);
      timers.current.set(id, window.setTimeout(() => dismiss(id), tone === "error" ? 8000 : 4500));
    },
    [dismiss],
  );

  useEffect(() => {
    const pending = timers.current;
    return () => pending.forEach((timer) => window.clearTimeout(timer));
  }, []);

  return (
    <ToastContext.Provider value={notify}>
      {children}
      <div className="toasts" role="status" aria-live="polite" data-testid="toasts">
        {toasts.map((toast) => {
          const Icon = ICONS[toast.tone];
          return (
            <div key={toast.id} className={`toast toast--${toast.tone}`}>
              <Icon aria-hidden="true" size={18} strokeWidth={2} />
              <span className="toast__text">{toast.message}</span>
              <IconButton icon={X} label="Fechar aviso" onClick={() => dismiss(toast.id)} />
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): Notify {
  const context = useContext(ToastContext);
  if (!context) throw new Error("useToast fora de ToastProvider");
  return context;
}
