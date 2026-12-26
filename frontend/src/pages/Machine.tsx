/** Everything that was ever checked about one machine, and how its vibration has moved. */
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { MachineLabel } from "../components/MachineLabel";
import { SeriesChart } from "../components/SeriesChart";
import { BandBadge } from "../components/Verdict";
import { Card, Empty, ErrorNote, Loading, PageHeader } from "../components/ui";
import { t } from "../i18n";
import { get } from "../lib/api";
import { dateTime, decimal } from "../lib/format";
import { found, KINDS } from "../lib/found";
import type { Check } from "../lib/types";

export default function Machine() {
  const name = useSearchParams()[0].get("name") ?? "";
  const history = useQuery({
    queryKey: ["checks", "machine", name],
    queryFn: () => get<{ items: Check[]; total: number }>(`/checks?limit=100&asset=${encodeURIComponent(name)}`),
    enabled: name !== "",
  });
  const items = history.data?.items ?? [];
  const readings = items.flatMap((check) => (check.facts.velocity === undefined ? [] : [check.facts.velocity])).reverse(); // oldest first

  return (
    <>
      <PageHeader title={name ? name : t("Machine history")} subtitle={t("Everything checked about this machine, newest first.")} />
      {history.isError && <ErrorNote error={history.error} />}
      {history.isLoading && <Loading />}
      {(name === "" || history.data?.total === 0) && (
        <Card>
          <Empty title={t("Nothing has been checked under this name.")}>
            <Link to="/" className="inline-flex min-h-11 items-center font-medium text-brand underline">
              {t("To-do list")}
            </Link>
          </Empty>
        </Card>
      )}
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
        {readings.length > 1 && (
          <Card title={t("Vibration over time")}>
            <SeriesChart
              x={readings.map((_, i) => i + 1)}
              y={readings}
              xLabel={t("Reading")}
              summary={t("Vibration in mm/s, from the first reading to the latest: {first} to {last}.", {
                first: decimal(readings[0]!),
                last: decimal(readings.at(-1)!),
              })}
            />
          </Card>
        )}
        {items.length > 0 && (
          <Card>
            <ul className="divide-y divide-line">
              {items.map((check) => (
                <li key={check.id} className="flex flex-wrap items-start justify-between gap-2 py-3">
                  <div className="min-w-0">
                    <h2 className="font-semibold">{t(KINDS[check.kind])}</h2>
                    <p className="text-sm">{found(check)}</p>
                    <p className="text-xs text-ink-soft">
                      {dateTime(check.created_at)} · <bdi>{check.created_by}</bdi>
                    </p>
                    {check.done_at && (
                      <p className="text-sm">
                        {t("Done {date}", { date: dateTime(check.done_at) })}
                        {check.note && (
                          <>
                            : <bdi className="wrap-anywhere">{check.note}</bdi>
                          </>
                        )}
                      </p>
                    )}
                  </div>
                  <BandBadge band={check.severity} />
                </li>
              ))}
            </ul>
          </Card>
        )}
        {items.length > 0 && <MachineLabel name={name} />}
      </div>
    </>
  );
}
