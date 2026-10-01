// Peças básicas da interface: botões, avisos, estados vazios, seções e etapas.
// Um conjunto pequeno e consistente, todo baseado nos tokens de styles/tokens.css.
import {
  Check,
  CircleAlert,
  CircleCheck,
  Info,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

type Variant = "primary" | "secondary" | "ghost" | "approve" | "danger";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: "sm" | "md";
  icon?: LucideIcon;
  /** Ícone depois do texto (ex.: seta "Continuar"). */
  trailingIcon?: LucideIcon;
}

export function Button({
  variant = "secondary",
  size = "md",
  icon: Icon,
  trailingIcon: Trailing,
  className,
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  const iconSize = size === "sm" ? 14 : 16;
  return (
    <button type={type} className={cx("btn", `btn--${variant}`, size === "sm" && "btn--sm", className)} {...rest}>
      {Icon && <Icon aria-hidden="true" size={iconSize} strokeWidth={2} />}
      {children !== undefined && children !== null && <span>{children}</span>}
      {Trailing && <Trailing aria-hidden="true" size={iconSize} strokeWidth={2} />}
    </button>
  );
}

interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  icon: LucideIcon;
  label: string;
  tone?: "default" | "approve" | "danger";
}

/** Botão só com ícone: o rótulo vai para aria-label e para a dica (title). */
export function IconButton({ icon: Icon, label, tone = "default", className, type = "button", ...rest }: IconButtonProps) {
  return (
    <button type={type} className={cx("icon-btn", tone !== "default" && `icon-btn--${tone}`, className)} aria-label={label} title={label} {...rest}>
      <Icon aria-hidden="true" size={16} strokeWidth={2} />
    </button>
  );
}

const CALLOUT_ICONS: Record<"info" | "warning" | "error" | "success", LucideIcon> = {
  info: Info,
  warning: TriangleAlert,
  error: CircleAlert,
  success: CircleCheck,
};

interface CalloutProps {
  tone?: "info" | "warning" | "error" | "success";
  title?: ReactNode;
  children?: ReactNode;
  role?: "alert" | "status";
  className?: string;
  testId?: string;
}

export function Callout({ tone = "info", title, children, role, className, testId }: CalloutProps) {
  const Icon = CALLOUT_ICONS[tone];
  return (
    <div className={cx("callout", `callout--${tone}`, className)} role={role} data-testid={testId}>
      <Icon className="callout__icon" aria-hidden="true" size={18} strokeWidth={2} />
      <div className="callout__body">
        {title && <p className="callout__title">{title}</p>}
        {children}
      </div>
    </div>
  );
}

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  children?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

export function EmptyState({ icon: Icon, title, children, actions, className }: EmptyStateProps) {
  return (
    <div className={cx("empty", className)} role="status">
      <span className="empty__icon" aria-hidden="true">
        <Icon size={26} strokeWidth={1.75} />
      </span>
      <p className="empty__title">{title}</p>
      {children && <div className="empty__text">{children}</div>}
      {actions && <div className="empty__actions">{actions}</div>}
    </div>
  );
}

interface SectionProps {
  icon?: LucideIcon;
  title: ReactNode;
  hint?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  labelledBy?: string;
}

/** Seção com título, dica opcional e ações à direita. */
export function Section({ icon: Icon, title, hint, actions, children, className, labelledBy }: SectionProps) {
  return (
    <section className={cx("section", className)} aria-labelledby={labelledBy}>
      <header className="section__header">
        <h3 className="section__title" id={labelledBy}>
          {Icon && <Icon aria-hidden="true" size={16} strokeWidth={2} />}
          {title}
        </h3>
        {actions && <div className="section__actions">{actions}</div>}
      </header>
      {hint && <p className="section__hint">{hint}</p>}
      {children}
    </section>
  );
}

interface StepperProps {
  steps: string[];
  current: number;
}

/** Etapas numeradas de um assistente; as concluídas ganham ✓. */
export function Stepper({ steps, current }: StepperProps) {
  return (
    <ol className="stepper" aria-label="Etapas">
      {steps.map((label, index) => {
        const state = index < current ? "done" : index === current ? "current" : "todo";
        return (
          <li key={label} className={`stepper__step stepper__step--${state}`} aria-current={state === "current" ? "step" : undefined}>
            <span className="stepper__dot" aria-hidden="true">
              {state === "done" ? <Check size={14} strokeWidth={2.5} /> : index + 1}
            </span>
            <span className="stepper__label">
              <span className="sr-only">{state === "done" ? "Concluída: " : state === "current" ? "Atual: " : "Próxima: "}</span>
              {label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="kbd">{children}</kbd>;
}
