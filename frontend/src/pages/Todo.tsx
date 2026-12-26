/** Every check that was run, and what still needs doing about it. */
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check as CheckIcon, Download, RotateCcw, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { Action, text } from "../components/Action";
import { BandBadge, BAND_WORDS } from "../components/Verdict";
import { Button, Card, Empty, ErrorNote, Field, Loading, PageHeader, Select, Stat } from "../components/ui";
import { msg, t } from "../i18n";
import { download, get, post, remove } from "../lib/api";
import { useAuth } from "../lib/auth";
import { chance, dateTime, decimal, whole } from "../lib/format";
import { notify } from "../lib/notify";
import type { Check, Kind, Severity } from "../lib/types";

const PER_PAGE = 25;
const KINDS: Record<Kind, string> = {
  engine: msg("Jet engine"),
  fleet: msg("Machine fleet"),
  tool: msg("Machine tool"),
  disk: msg("Hard disk"),
  bearing: msg("Bearing"),
  log: msg("Any machine log"),
  part: msg("Replacement planner"),
  vibration: msg("Vibration level"),
};
const PARTS = { inner: msg("inner race"), ball: msg("ball"), outer: msg("outer race") };
const START = [
  { to: "/engine", label: msg("Jet engine") },
  { to: "/fleet", label: msg("Machine fleet") },
  { to: "/tool", label: msg("Machine tool") },
  { to: "/disk", label: msg("Hard disk") },
  { to: "/bearing", label: msg("Bearing") },
  { to: "/vibration", label: msg("Vibration level") },
  { to: "/log", label: msg("Any machine log") },
  { to: "/parts", label: msg("Replacement planner") },
];

/** What a check found, as a sentence. */
function found({ kind, facts }: Check): string {
  const p = chance(facts.probability ?? 0);
  if (kind === "tool") return t("Chance of failure with this setting: {chance}", { chance: p });
  if (kind === "part") {
    if (facts.probability === undefined) return t("No part close to failing among {count}", { count: whole(facts.parts ?? 0) });
    if (facts.due) return t("Past the age to replace it. Chance of failing before the next look: {chance}", { chance: p });
    return t("Chance of failing before the next look: {chance}", { chance: p });
  }
  if (kind === "vibration") {
    return t("Vibration {value} mm/s, zone {zone}", { value: decimal(facts.velocity ?? 0), zone: facts.zone ?? "" });
  }
  if (kind === "disk") return t("Chance of failing within 30 days: {chance}", { chance: p });
  if (kind === "bearing") {
    const part = facts.part ? PARTS[facts.part as keyof typeof PARTS] : null;
    return part ? t("Damage likely at the {part}: {chance}", { part: t(part), chance: p }) : t("Chance of damage: {chance}", { chance: p });
  }
  if (kind === "fleet") {
    if (!facts.component) return t("No machine in trouble among {count}", { count: whole(facts.machines ?? 0) });
    return t("Chance that component {number} fails within a day: {chance}", { number: facts.component.replace("comp", ""), chance: p });
  }
  if (kind === "log") return facts.periods ? t("Periods of unusual behaviour: {count}", { count: whole(facts.periods) }) : t("Behaved normally");
  if (facts.engines) return t("No engine close to the end of its life among {count}", { count: whole(facts.engines) });
  return t("Flights left, about {count}", { count: whole(facts.life ?? 0) });
}

function Entry({ check, changed }: { check: Check; changed: () => void }) {
  const [resolving, setResolving] = useState(false);
  const [sure, setSure] = useState(false); // delete was pressed once
  const [error, setError] = useState<unknown>(null);
  const done = check.done_at !== null;

  async function set(next: boolean, note: string) {
    await post(`/checks/${check.id}`, { done: next, note }, "PATCH");
    setResolving(false);
    notify({ message: next ? msg("Marked as done.") : msg("Back on the list.") });
    changed();
  }

  async function attempt(action: () => Promise<void>) {
    setError(null);
    try {
      await action();
    } catch (problem) {
      setError(problem);
    }
  }

  return (
    <li className="py-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="font-semibold wrap-anywhere">
            {check.asset ? <bdi>{check.asset}</bdi> : t(KINDS[check.kind])}
          </h2>
          <p className="text-sm">{found(check)}</p>
          <p className="text-xs text-ink-soft">
            {t(KINDS[check.kind])} · {dateTime(check.created_at)} · <bdi>{check.created_by}</bdi>
          </p>
          {done && (
            <p className="mt-1 text-sm">
              {t("Done {date}", { date: dateTime(check.done_at!) })}
              {check.note && (
                <>
                  : <bdi className="wrap-anywhere">{check.note}</bdi>
                </>
              )}
            </p>
          )}
        </div>
        <BandBadge band={check.severity} />
      </div>
      {error !== null && <ErrorNote error={error} />}
      {resolving ? (
        <div className="mt-2 max-w-md">
          <Action label={t("Mark as done")} submit={(form) => set(true, text(form, "note"))}>
            <Field label={t("What was done (optional)")} name="note" maxLength={500} autoFocus />
          </Action>
        </div>
      ) : (
        <div className="mt-2 flex flex-wrap gap-2">
          {done ? (
            <Button onClick={() => void attempt(() => set(false, ""))}>
              <RotateCcw aria-hidden className="size-4" /> {t("Reopen")}
            </Button>
          ) : (
            <Button onClick={() => setResolving(true)}>
              <CheckIcon aria-hidden className="size-4" /> {t("Mark as done")}
              <span className="sr-only"> #{check.id}</span>
            </Button>
          )}
          <Button
            variant="danger"
            onClick={() =>
              sure
                ? void attempt(async () => {
                    await remove(`/checks/${check.id}`);
                    changed();
                  })
                : setSure(true)
            }
          >
            <Trash2 aria-hidden className="size-4" /> {sure ? t("Press again to delete") : t("Delete")}
            <span className="sr-only"> #{check.id}</span>
          </Button>
        </div>
      )}
    </li>
  );
}

export default function Todo() {
  const { session } = useAuth();
  const queries = useQueryClient();
  const [open, setOpen] = useState(true);
  const [severity, setSeverity] = useState<Severity | "">("");
  const [page, setPage] = useState(0);
  const [error, setError] = useState<unknown>(null);
  const summary = useQuery({ queryKey: ["checks", "summary"], queryFn: () => get<Record<Severity, number>>("/checks/summary") });
  const query = `open_only=${open}&offset=${page * PER_PAGE}&limit=${PER_PAGE}${severity && `&severity=${severity}`}`;
  const list = useQuery({
    queryKey: ["checks", query],
    queryFn: () => get<{ items: Check[]; total: number }>(`/checks?${query}`),
    placeholderData: keepPreviousData,
  });
  const changed = () => void queries.invalidateQueries({ queryKey: ["checks"] });

  return (
    <>
      <PageHeader
        title={t("To-do list")}
        subtitle={t("Everything that was checked, and what still needs doing")}
        actions={
          <Button onClick={() => void download("/checks/export.csv", "checks.csv").catch(setError)}>
            <Download aria-hidden className="size-4" /> {t("Download as a spreadsheet")}
          </Button>
        }
      />
      {error !== null && <ErrorNote error={error} />}
      <div className="grid gap-3 sm:grid-cols-3">
        {(["high", "watch", "ok"] as const).map((band) => (
          <Stat key={band} label={t(BAND_WORDS[band])} value={summary.data ? whole(summary.data[band]) : "–"} note={t("Still open")} />
        ))}
      </div>
      <Card className="mt-4">
        <div className="flex flex-wrap gap-3">
          <Select label={t("Show")} value={open ? "open" : "all"} onChange={(e) => (setOpen(e.target.value === "open"), setPage(0))}>
            <option value="open">{t("Still open")}</option>
            <option value="all">{t("Everything")}</option>
          </Select>
          <Select label={t("Urgency")} value={severity} onChange={(e) => (setSeverity(e.target.value as Severity | ""), setPage(0))}>
            <option value="">{t("Any")}</option>
            {(["high", "watch", "ok"] as const).map((band) => (
              <option key={band} value={band}>
                {t(BAND_WORDS[band])}
              </option>
            ))}
          </Select>
        </div>
        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorNote error={list.error} onRetry={() => void list.refetch()} />
        ) : list.data.items.length === 0 ? (
          <Empty title={t("Nothing here")}>
            <p>{t("Run a check and it appears on this list.")}</p>
            <ul className="mt-2 flex flex-wrap justify-center gap-x-4">
              {START.map(({ to, label }) => (
                <li key={to}>
                  <Link to={to} className="flex min-h-11 items-center font-medium text-brand underline">
                    {t(label)}
                  </Link>
                </li>
              ))}
            </ul>
          </Empty>
        ) : (
          <>
            <ul className="mt-2 divide-y divide-line">
              {list.data.items.map((check) => (
                <Entry key={check.id} check={check} changed={changed} />
              ))}
            </ul>
            {list.data.total > PER_PAGE && (
              <nav aria-label={t("Pages")} className="flex flex-wrap items-center justify-between gap-2">
                <Button disabled={page === 0} onClick={() => setPage(page - 1)}>
                  {t("Previous")}
                </Button>
                <span className="text-sm">{t("Page {page} of {pages}", { page: page + 1, pages: Math.ceil(list.data.total / PER_PAGE) })}</span>
                <Button disabled={(page + 1) * PER_PAGE >= list.data.total} onClick={() => setPage(page + 1)}>
                  {t("Next")}
                </Button>
              </nav>
            )}
          </>
        )}
      </Card>
      {session?.username === "demo-visitor" && <p className="mt-3 text-sm text-ink-soft">{t("This is the shared demo: other visitors see the same list.")}</p>}
    </>
  );
}
