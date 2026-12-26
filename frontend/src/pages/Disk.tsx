/** Will this hard disk fail soon, from the report its own tools print. */
import { type FormEvent, useId, useState } from "react";
import { Verdict } from "../components/Verdict";
import { Button, Card, ErrorNote, Field, PageHeader } from "../components/ui";
import { msg, t } from "../i18n";
import { post } from "../lib/api";
import { chance, decimal, whole } from "../lib/format";
import { notify } from "../lib/notify";
import { diskReading } from "../lib/reasons";
import type { DiskResult } from "../lib/types";
import { useCheck } from "../lib/useCheck";
import { exampleFile } from "../components/FileField";

const ADVICE = {
  high: msg("Copy your files to another disk now and plan to replace this one."),
  watch: msg("Back up your files soon, and check this disk again in a few weeks."),
  ok: msg("Disks can fail without warning: keep a copy of your files anyway."),
};

export default function Disk() {
  const id = useId();
  const [report, setReport] = useState("");
  const [asset, setAsset] = useState("");
  const check = useCheck((body: { report: string; asset: string }) => post<DiskResult>("/disks/check", body));
  const result = check.data;

  function submit(event: FormEvent) {
    event.preventDefault();
    check.mutate({ report, asset });
  }

  async function example() {
    try {
      setReport(await (await exampleFile("disk.txt")).text());
    } catch (error) {
      notify({ error });
    }
  }

  return (
    <>
      <PageHeader title={t("Hard disk")} subtitle={t("Is this disk about to fail? Paste the health report it gives about itself.")} />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card>
          <details>
            <summary className="text-sm font-medium">{t("How to get the report")}</summary>
            <ul className="list-disc space-y-1 ps-5 text-sm">
              <li>
                {t("Windows: install the free CrystalDiskInfo, then choose Edit and Copy.")}
              </li>
              <li>
                {t("Linux and macOS: install smartmontools and run this, with your disk's name:")}{" "}
                <bdi dir="ltr" className="font-mono">
                  sudo smartctl -a /dev/sda
                </bdi>
              </li>
              <li>{t("Serial numbers are not kept: only the result is saved.")}</li>
            </ul>
          </details>
          <form onSubmit={submit} className="mt-3 space-y-3">
            <div>
              <label htmlFor={id} className="mb-1 block text-sm font-medium">
                {t("Disk report")}
              </label>
              <textarea
                id={id}
                dir="ltr"
                required
                minLength={20}
                maxLength={100000}
                rows={10}
                value={report}
                onChange={(e) => setReport(e.target.value)}
                className="w-full rounded-lg border border-line bg-surface p-3 font-mono text-xs"
              />
            </div>
            <Field label={t("Disk name (optional)")} maxLength={80} value={asset} onChange={(e) => setAsset(e.target.value)} />
            {check.isError && <ErrorNote error={check.error} />}
            <div className="flex flex-wrap gap-2">
              <Button type="submit" variant="primary" busy={check.isPending}>
                {t("Check this disk")}
              </Button>
              <Button onClick={() => void example()}>{t("Use the example")}</Button>
            </div>
          </form>
        </Card>
        {result && (
          <Verdict id={result.check_id} band={result.band} label={t("Chance of failing within 30 days")} value={chance(result.probability)}>
            <p>
              {result.probability >= 2 * result.usual
                ? t("That is {times} times the risk of a typical disk.", { times: whole(result.probability / result.usual) })
                : t("A disk picked at random: {chance}.", { chance: chance(result.usual) })}
            </p>
            <p className="font-semibold">{t(ADVICE[result.band])}</p>
            <p className="text-ink-soft">
              <bdi>{result.model}</bdi>
              {result.capacity_tb !== null && <> · {t("{size} TB", { size: decimal(result.capacity_tb, 1) })}</>}
            </p>
            <h3 className="font-semibold">{t("What the answer rests on")}</h3>
            <ul className="divide-y divide-line">
              {result.reasons.map((reason) => (
                <li key={reason.feature} className="flex flex-wrap items-baseline justify-between gap-x-3 py-2">
                  <span>
                    {diskReading(reason.feature)}: <span className="font-mono font-semibold">{reason.value === null ? t("Not reported") : decimal(reason.value)}</span>
                  </span>
                  <span className="text-ink-soft">{reason.push > 0 ? t("Raises the risk") : t("Lowers the risk")}</span>
                </li>
              ))}
            </ul>
          </Verdict>
        )}
      </div>
    </>
  );
}
