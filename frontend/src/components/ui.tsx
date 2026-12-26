/** Small, accessible building blocks shared by every page. */
import { AlertTriangle, CheckCircle2, Eye, EyeOff, Inbox, LoaderCircle, Moon, ShieldAlert, Sun } from "lucide-react";
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";
import { useId, useState } from "react";
import { LANGUAGES, type Language, msg, setLanguage, t, useLanguage } from "../i18n";
import { AppError, describe } from "../lib/errors";
import { notify } from "../lib/notify";
import { remember } from "../lib/storage";

export const cx = (...names: (string | false | null | undefined)[]) => names.filter(Boolean).join(" ");

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-soft">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Card({ title, hint, children, className }: { title?: string; hint?: string; children: ReactNode; className?: string }) {
  return (
    <section className={cx("rounded-xl border border-line bg-surface p-4 sm:p-5", className)}>
      {title && <h2 className="text-base font-semibold">{title}</h2>}
      {hint && <p className="mt-0.5 text-sm text-ink-soft">{hint}</p>}
      <div className={cx(Boolean(title) && "mt-4")}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="@container rounded-xl border border-line bg-surface p-4">
      <p className="text-sm text-ink-soft">{label}</p>
      {/* The number shrinks with its card, so that a long sum of money still fits a narrow phone. */}
      <p className="tabular mt-1 font-mono text-[clamp(1rem,14cqi,1.5rem)] font-semibold wrap-anywhere">{value}</p>
      {note && <p className="mt-1 text-xs text-ink-soft">{note}</p>}
    </div>
  );
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger"; busy?: boolean };

export function Button({ variant = "secondary", busy, children, className, disabled, type = "button", ...rest }: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || busy}
      className={cx(
        "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors duration-150",
        "disabled:cursor-not-allowed disabled:opacity-50",
        variant === "primary" && "bg-brand text-brand-ink hover:brightness-110",
        variant === "secondary" && "border border-line bg-surface hover:bg-raised",
        variant === "danger" && "border border-danger text-danger hover:bg-raised",
        className,
      )}
      {...rest}
    >
      {busy && <LoaderCircle aria-hidden className="size-4 animate-spin" />}
      {children}
    </button>
  );
}

const control = "min-h-11 w-full rounded-lg border border-line bg-surface px-3 text-base sm:text-sm";

export function Field({ label, hint, ...rest }: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <input id={id} aria-describedby={hint ? `${id}-hint` : undefined} className={control} {...rest} />
      {hint && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">
          {hint}
        </p>
      )}
    </div>
  );
}

/** A password box whose text can be shown, so that long passwords are easy to type. */
export function PasswordField(props: Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & { label: string; hint?: string }) {
  const [reveal, setReveal] = useState(false);
  const id = useId();
  const { label, hint, ...rest } = props;
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      {/* Beside the box, not over it: nothing may cover part of the focused field. */}
      <div className="flex gap-2">
        <input id={id} type={reveal ? "text" : "password"} aria-describedby={hint ? `${id}-hint` : undefined} className={cx(control, "min-w-0")} maxLength={128} {...rest} />
        <button
          type="button"
          aria-label={reveal ? t("Hide password") : t("Show password")}
          aria-pressed={reveal}
          onClick={() => setReveal(!reveal)}
          className="flex size-11 shrink-0 items-center justify-center rounded-lg border border-line text-ink-soft"
        >
          {reveal ? <EyeOff aria-hidden className="size-4" /> : <Eye aria-hidden className="size-4" />}
        </button>
      </div>
      {hint && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">
          {hint}
        </p>
      )}
    </div>
  );
}

export function Select({ label, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <select id={id} className={control} {...rest}>
        {children}
      </select>
    </div>
  );
}

/** Status is always an icon plus words, never colour alone. */
export function Badge({ tone, children }: { tone: "danger" | "ok" | "warn" | "neutral"; children: ReactNode }) {
  const Icon = { danger: ShieldAlert, ok: CheckCircle2, warn: AlertTriangle, neutral: null }[tone];
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        tone === "danger" && "border-danger text-danger",
        tone === "ok" && "border-ok text-ok",
        tone === "warn" && "border-warn text-warn",
        tone === "neutral" && "border-line text-ink-soft",
      )}
    >
      {Icon && <Icon aria-hidden className="size-3.5" />}
      {children}
    </span>
  );
}

export function Loading({ label = t("Loading") }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 py-8 text-sm text-ink-soft">
      <LoaderCircle aria-hidden className="size-5 animate-spin" />
      {label}…
    </div>
  );
}

export function ErrorNote({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { title, message, details } = describe(error);
  return (
    <div role="alert" className="flex flex-wrap items-start gap-3 rounded-lg border border-danger bg-surface p-3 text-sm">
      <AlertTriangle aria-hidden className="mt-0.5 size-5 shrink-0 text-danger" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold text-danger">{title}</p>
        <p className="mt-0.5">{message}</p>
        {details.length > 0 && (
          <ul className="mt-1 list-disc ps-5">
            {details.map((detail) => (
              <li key={detail}>{detail}</li>
            ))}
          </ul>
        )}
      </div>
      {onRetry && <Button onClick={onRetry}>{t("Try again")}</Button>}
    </div>
  );
}

/** Not a failure, but something to know before trusting what is on screen. */
export function Warning({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-lg border border-warn bg-surface p-3 text-sm">
      <AlertTriangle aria-hidden className="mt-0.5 size-5 shrink-0 text-warn" />
      <p className="flex-1">{children}</p>
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 py-10 text-center">
      <Inbox aria-hidden className="size-8 text-ink-soft" />
      <p className="font-medium">{title}</p>
      {children && <div className="max-w-sm text-sm text-ink-soft">{children}</div>}
    </div>
  );
}

export function Table({ caption, head, children, className }: { caption: string; head: string[]; children: ReactNode; className?: string }) {
  return (
    // Focusable so keyboard users can scroll a wide table.
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={caption}>
      <table className={cx("w-full text-start text-sm [&_td]:px-3 [&_td]:py-2.5 [&_tbody_tr]:border-t [&_tbody_tr]:border-line", className)}>
        <caption className="sr-only">{caption}</caption>
        <thead className="text-xs text-ink-soft uppercase">
          <tr>
            {head.map((column) => (
              <th key={column} scope="col" className="px-3 py-2 text-start font-medium whitespace-nowrap">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="tabular">{children}</tbody>
      </table>
    </div>
  );
}

/** A labelled horizontal bar; `share` is 0-1. */
export function Bar({ share, color }: { share: number; color: string }) {
  return (
    <div className="h-2 w-full rounded-full bg-raised" aria-hidden>
      <div className="h-2 rounded-full" style={{ width: `${Math.max(Math.min(share, 1) * 100, 1)}%`, background: color }} />
    </div>
  );
}

export function LanguagePicker({ className }: { className?: string }) {
  const language = useLanguage();
  return (
    <select
      aria-label={t("Language")}
      value={language}
      onChange={(event) =>
        setLanguage(event.target.value as Language).catch(() =>
          notify({ error: new AppError(msg("That language could not be loaded. Check your connection and try again."), {}, 0) }),
        )
      }
      className={cx("min-h-11 rounded-lg border border-line bg-surface px-2 text-base sm:text-sm", className)}
    >
      {Object.entries(LANGUAGES).map(([code, name]) => (
        <option key={code} value={code} lang={code}>
          {name}
        </option>
      ))}
    </select>
  );
}

export function ThemeToggle() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme ?? "light");
  const next = theme === "dark" ? "light" : "dark";
  return (
    <Button
      aria-label={next === "dark" ? t("Switch to dark theme") : t("Switch to light theme")}
      title={next === "dark" ? t("Switch to dark theme") : t("Switch to light theme")}
      className="min-w-11 px-0"
      onClick={() => {
        document.documentElement.dataset.theme = next;
        remember("theme", next);
        setTheme(next);
      }}
    >
      {theme === "dark" ? <Sun aria-hidden className="size-4" /> : <Moon aria-hidden className="size-4" />}
    </Button>
  );
}
