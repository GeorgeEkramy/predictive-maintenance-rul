/** How many more flights each turbofan engine can make, from its sensor history. */
import { type FormEvent, useState } from "react";
import { FileField } from "../components/FileField";
import { SeriesChart } from "../components/SeriesChart";
import { BandBadge } from "../components/Verdict";
import { Button, Card, ErrorNote, Field, PageHeader } from "../components/ui";
import { t } from "../i18n";
import { post } from "../lib/api";
import { decimal, whole } from "../lib/format";
import type { EngineLife, EnginesResult } from "../lib/types";
import { useCheck } from "../lib/useCheck";

const SHOWN = 50;
const SOON = 30; // cycles: at or below this an engine needs attention now

function left(engine: EngineLife, clip: number): string {
  // the model cannot see further ahead than `clip`: beyond it, it only knows "at least that"
  if (engine.remaining >= clip - 0.5) return t("At least {count} flights left", { count: whole(clip) });
  return t("About {count} flights left", { count: whole(engine.remaining) });
}

export default function Engine() {
  const [file, setFile] = useState<File | null>(null);
  const [missing, setMissing] = useState(false);
  const [asset, setAsset] = useState("");
  const [picked, setPicked] = useState<number | null>(null);
  const check = useCheck((body: FormData) => post<EnginesResult>("/engines/check", body));
  const result = check.data;
  const drawn = result?.engines.find((e) => e.engine === picked) ?? result?.engines[0];

  function submit(event: FormEvent) {
    event.preventDefault();
    setMissing(!file);
    if (!file) return;
    const form = new FormData();
    form.append("readings", file);
    form.append("asset", asset);
    setPicked(null);
    check.mutate(form);
  }

  return (
    <>
      <PageHeader title={t("Jet engine")} subtitle={t("How many more flights can each turbofan engine make? Upload its sensor history.")} />
      <Card>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <FileField
              label={t("Engine readings")}
              hint={t("One line per flight: engine, flight number, 3 operating settings, 21 sensors, as in NASA's C-MAPSS files.")}
              file={file}
              onFile={(chosen) => (setFile(chosen), setMissing(false))}
              example="engines.txt"
            />
            <Field label={t("Fleet or aircraft name (optional)")} maxLength={80} value={asset} onChange={(e) => setAsset(e.target.value)} />
          </div>
          {missing && (
            <p role="alert" className="text-sm font-medium text-danger">
              {t("Choose a file first.")}
            </p>
          )}
          {check.isError && <ErrorNote error={check.error} />}
          <Button type="submit" variant="primary" busy={check.isPending}>
            {t("Check the engines")}
          </Button>
        </form>
      </Card>
      {result && drawn && (
        <div className="mt-4 grid items-start gap-4 lg:grid-cols-2">
          <Card title={t("Least life left first")} hint={t("Engines checked: {count}", { count: whole(result.engines.length) })}>
            <ul className="divide-y divide-line">
              {result.engines.slice(0, SHOWN).map((engine) => (
                <li key={engine.engine} className="py-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-semibold">{t("Engine {number}", { number: engine.engine })}</h3>
                    <BandBadge band={engine.band} />
                  </div>
                  <p className="text-lg font-semibold">{left(engine, result.clip)}</p>
                  <p className="text-sm text-ink-soft">
                    {t("8 times in 10 the truth is between {low} and {high}. Flown so far: {cycles}.", {
                      low: whole(engine.low),
                      high: whole(engine.high),
                      cycles: whole(engine.cycles),
                    })}
                  </p>
                  {engine.unfamiliar && (
                    <p className="text-sm font-medium text-danger">{t("These readings are unlike the engines the model learnt from. Do not rely on this number.")}</p>
                  )}
                  <Button className="mt-2" aria-pressed={engine.engine === drawn.engine} onClick={() => setPicked(engine.engine)}>
                    {t("Show the trend")}
                    <span className="sr-only"> {t("Engine {number}", { number: engine.engine })}</span>
                  </Button>
                </li>
              ))}
            </ul>
          </Card>
          <Card title={t("Engine {number}", { number: drawn.engine })}>
            <SeriesChart
              x={drawn.at}
              y={drawn.history}
              xLabel={t("Flight")}
              summary={t("The estimate of flights left after each flight so far, from {first} to {last}.", {
                first: decimal(drawn.history[0] ?? 0, 0),
                last: decimal(drawn.history.at(-1) ?? 0, 0),
              })}
              level={{ value: SOON, label: t("Below the dashed line: act now.") }}
            />
          </Card>
        </div>
      )}
    </>
  );
}
