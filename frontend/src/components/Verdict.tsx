/** The answer of a check: how urgent, the number behind it, and where it went. */
import { type ReactNode, useEffect, useRef } from "react";
import { Link } from "react-router";
import { msg, t } from "../i18n";
import type { Severity } from "../lib/types";
import { Badge, Card } from "./ui";

const TONE = { ok: "ok", watch: "warn", high: "danger" } as const;
export const BAND_WORDS: Record<Severity, string> = { ok: msg("All right"), watch: msg("Keep an eye on it"), high: msg("Act now") };

export const BandBadge = ({ band }: { band: Severity }) => <Badge tone={TONE[band]}>{t(BAND_WORDS[band])}</Badge>;

export function Verdict({ id, band, label, value, children }: { id: number; band: Severity; label: string; value?: ReactNode; children?: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  // The answer appears below the form: take keyboard and screen reader users to it.
  useEffect(() => heading.current?.focus(), [id]);
  return (
    <Card className="border-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 ref={heading} tabIndex={-1} className="text-base font-semibold">
          {label}
        </h2>
        <BandBadge band={band} />
      </div>
      {value !== undefined && <p className="tabular mt-2 font-mono text-3xl font-semibold wrap-anywhere">{value}</p>}
      {children && <div className="mt-3 space-y-3 text-sm">{children}</div>}
      <p className="mt-2">
        <Link to="/" className="inline-flex min-h-11 items-center text-sm font-medium text-brand underline">
          {t("Saved to your to-do list")}
        </Link>
      </p>
    </Card>
  );
}
