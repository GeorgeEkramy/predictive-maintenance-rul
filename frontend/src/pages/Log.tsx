/** Where did a machine stop behaving like itself, from any table of its readings. */
import { type FormEvent, useState } from "react";
import { FileField } from "../components/FileField";
import { SeriesChart } from "../components/SeriesChart";
import { Verdict } from "../components/Verdict";
import { Button, Card, ErrorNote, Field, PageHeader, Table } from "../components/ui";
import { t } from "../i18n";
import { post } from "../lib/api";
import { percent, whole } from "../lib/format";
import type { AlarmPeriod, LogResult } from "../lib/types";
import { useCheck } from "../lib/useCheck";

const when = (row: number, at: string | null) => at ?? t("row {number}", { number: whole(row + 1) });

function Periods({ periods }: { periods: AlarmPeriod[] }) {
  return (
    <Table caption={t("Periods of unusual behaviour")} head={[t("From"), t("To"), t("What moved most")]}>
      {[...periods].reverse().map((period) => (
        <tr key={period.start}>
          <td>
            <bdi>{when(period.start, period.start_at)}</bdi>
          </td>
          <td>
            <bdi>{when(period.end, period.end_at)}</bdi>
          </td>
          <td>
            {period.channels.filter((channel) => channel.share >= 0.01).map((channel) => (
              <span key={channel.name} className="block">
                <bdi className="wrap-anywhere">{channel.name}</bdi> {percent(channel.share)}
              </span>
            ))}
          </td>
        </tr>
      ))}
    </Table>
  );
}

export default function Log() {
  const [file, setFile] = useState<File | null>(null);
  const [missing, setMissing] = useState(false);
  const [healthy, setHealthy] = useState("30");
  const [window, setWindow] = useState("60");
  const [asset, setAsset] = useState("");
  const check = useCheck((body: FormData) => post<LogResult>("/logs/check", body));
  const result = check.data;

  function submit(event: FormEvent) {
    event.preventDefault();
    setMissing(!file);
    if (!file) return;
    const form = new FormData();
    form.append("log", file);
    form.append("healthy_percent", healthy);
    form.append("window", window);
    form.append("asset", asset);
    check.mutate(form);
  }

  return (
    <>
      <PageHeader
        title={t("Any machine log")}
        subtitle={t("Upload readings of any machine. It learns what normal looks like from the first part and shows where that changed.")}
      />
      <div className="space-y-4">
        <Card>
          <form onSubmit={submit} className="max-w-xl space-y-3">
            <FileField
              label={t("Machine log")}
              hint={t("A CSV file with one column per sensor, oldest reading first. A time column is optional.")}
              file={file}
              onFile={(next) => (setFile(next), setMissing(false))}
              example="log.csv"
            />
            {missing && (
              <p role="alert" className="text-sm font-medium text-danger">
                {t("Choose a file first.")}
              </p>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <Field
                label={t("Healthy part at the start (%)")}
                hint={t("The machine must have been working well for this share of the file.")}
                type="number"
                min={5}
                max={90}
                required
                value={healthy}
                onChange={(e) => setHealthy(e.target.value)}
              />
              <Field
                label={t("Smoothing (readings)")}
                hint={t("Larger ignores short blips.")}
                type="number"
                min={1}
                max={1000}
                required
                value={window}
                onChange={(e) => setWindow(e.target.value)}
              />
            </div>
            <Field label={t("Machine name (optional)")} maxLength={64} value={asset} onChange={(e) => setAsset(e.target.value)} />
            {check.isError && <ErrorNote error={check.error} />}
            <Button type="submit" variant="primary" busy={check.isPending}>
              {t("Check this log")}
            </Button>
          </form>
        </Card>
        {result && (
          <Verdict
            id={result.check_id}
            band={result.band}
            label={result.periods.length ? t("Unusual behaviour was found") : t("Behaved normally")}
          >
            <p>
              {result.band === "high"
                ? t("It was still unusual at the end of the file: look at the machine.")
                : result.periods.length
                  ? t("It returned to normal before the end of the file.")
                  : t("Nothing moved away from how it behaved in the healthy part.")}
            </p>
            <p className="text-ink-soft">
              {t("Readings: {rows}. Learnt from the first {healthy}.", { rows: whole(result.rows), healthy: whole(result.healthy_rows) })}
              {result.ignored.length > 0 && (
                <span className="block">
                  {t("Left out because they are not numbers: {columns}", { columns: result.ignored.join(", ") })}
                </span>
              )}
            </p>
            <SeriesChart
              x={result.points}
              y={result.score}
              xLabel={t("Row")}
              summary={t("How unlike its healthy self the machine was, reading by reading.")}
              level={{ value: result.level, label: t("Above the dashed line for long enough raises the alarm.") }}
            />
            {result.periods.length > 0 && <Periods periods={result.periods} />}
          </Verdict>
        )}
      </div>
    </>
  );
}
