/** When to replace a kind of part, learnt from your own record of how long yours lasted. */
import { CalendarPlus } from "lucide-react";
import { type FormEvent, useState } from "react";
import { FileField } from "../components/FileField";
import { SeriesChart } from "../components/SeriesChart";
import { BandBadge, Verdict } from "../components/Verdict";
import { Button, Card, ErrorNote, Field, PageHeader, Table } from "../components/ui";
import { msg, t } from "../i18n";
import { post, saveFile } from "../lib/api";
import { chance, dayOf, decimal, percent, whole } from "../lib/format";
import { calendar, dueDate } from "../lib/schedule";
import type { PartsResult } from "../lib/types";
import { useCheck } from "../lib/useCheck";

const WHY_NONE = {
  early: msg("These parts fail mostly when they are new. Replacing working ones early would make things worse: check how they are fitted and their quality."),
  unclear: msg("The record does not yet show that these parts wear out, so no schedule is suggested. It will get clearer as more failures are recorded."),
  wearout: msg("These parts do wear out, but at these costs replacing them early would not save money: replace them when they fail."),
};

/** An age in the user's own unit: tenths only where they matter. */
const age = (value: number) => decimal(value, value < 100 ? 1 : 0);

export default function Parts() {
  const [file, setFile] = useState<File | null>(null);
  const [missing, setMissing] = useState(false);
  const [values, setValues] = useState({ planned_cost: "", failure_cost: "", look_ahead: "", asset: "" });
  const check = useCheck((body: FormData) => post<PartsResult>("/parts/check", body));
  const result = check.data;
  const [perWeek, setPerWeek] = useState("");
  const replaceAt = result?.replace_at ?? null;
  const rate = Number(perWeek);
  const dates = result && replaceAt !== null && rate > 0 ? result.in_service.map((part) => dueDate(part.age, replaceAt, rate)) : null;
  const set = (name: keyof typeof values) => (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value });
  const amount = (name: keyof typeof values, label: string) => (
    <Field label={label} type="number" inputMode="decimal" step="any" min={0.000001} required value={values[name]} onChange={set(name)} />
  );

  function when(date: Date | null) {
    if (!date) return t("Not within 100 years");
    return date <= new Date() ? t("Replace now") : t("Replace by {date}", { date: dayOf(date) });
  }

  function download() {
    const prefix = values.asset ? `${values.asset} ` : "";
    const entries = result!.in_service.flatMap((part, row) => {
      const date = dates![row];
      return date ? [{ title: t("Replace {name}", { name: prefix + part.name }), date }] : [];
    });
    saveFile(new Blob([calendar(entries)], { type: "text/calendar;charset=utf-8" }), "replacements.ics");
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    setMissing(!file);
    if (!file) return;
    const form = new FormData();
    form.append("history", file);
    for (const [name, value] of Object.entries(values)) if (value) form.append(name, value);
    check.mutate(form);
  }

  return (
    <>
      <PageHeader title={t("Replacement planner")} subtitle={t("When should a part be replaced? Learnt from your own record of how long yours lasted. No sensors needed.")} />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
        <Card>
          <form onSubmit={submit} className="space-y-3">
            <FileField
              label={t("Record of parts")}
              hint={t("A CSV file with one row per part: age (how long it has run), failed (yes or no) and, if you like, name. Use one unit for every age, such as hours, kilometres or cycles.")}
              file={file}
              onFile={(next) => (setFile(next), setMissing(false))}
              onExample={() => setValues((old) => ({ ...old, planned_cost: "200", failure_cost: "1500", look_ahead: "500" }))}
              example="parts.csv"
            />
            {missing && (
              <p role="alert" className="text-sm font-medium text-danger">
                {t("Choose a file first.")}
              </p>
            )}
            {amount("planned_cost", t("Cost of replacing one as planned"))}
            {amount("failure_cost", t("Cost when one fails (part, damage, lost work)"))}
            {amount("look_ahead", t("How far ahead to look, in the unit of your ages"))}
            <Field label={t("Kind of part (optional)")} maxLength={64} value={values.asset} onChange={set("asset")} />
            {check.isError && <ErrorNote error={check.error} />}
            <Button type="submit" variant="primary" busy={check.isPending}>
              {t("Plan replacements")}
            </Button>
          </form>
        </Card>
        {result && (
          <Verdict
            id={check.submittedAt}
            band={result.in_service[0]?.band ?? "ok"}
            label={result.replace_at === null ? t("Replacement schedule") : t("Replace each part when it reaches")}
            value={result.replace_at === null ? t("None suggested") : age(result.replace_at)}
          >
            <p>
              {result.saving === null
                ? t(WHY_NONE[result.pattern])
                : t("Compared with waiting for each one to fail, this saves about {share} of the cost of keeping them running.", { share: percent(result.saving) })}
            </p>
            <Table caption={t("What the record says")} head={[t("Measure"), t("Value")]}>
              {[
                [t("Failures recorded"), whole(result.failures)],
                [t("Parts still running"), whole(result.running)],
                [t("Half have failed by"), age(result.typical_life)],
                [t("One in ten has failed by"), age(result.early_life)],
                [t("That age is likely between"), `${age(result.early_life_low)} – ${age(result.early_life_high)}`],
              ].map(([name, value]) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td className="font-mono">
                    <bdi>{value}</bdi>
                  </td>
                </tr>
              ))}
            </Table>
            <SeriesChart
              x={result.ages}
              y={result.working.map((share) => Math.round(share * 1000) / 10)}
              xLabel={t("Age")}
              summary={t("Share of parts still working, in percent, by age.")}
              marks={result.replace_at === null ? [] : [{ x: result.replace_at, label: t("Replace") }]}
            />
            {result.replace_at !== null && <p>{t("A part that has reached this age is marked to act on, however small its chance of failing just yet.")}</p>}
            {replaceAt !== null && result.in_service.length > 0 && (
              <Field
                label={t("How much does one run in a week? (same unit as the ages)")}
                hint={t("Fill this in to see a date for each part.")}
                type="number"
                inputMode="decimal"
                step="any"
                min={0.000001}
                value={perWeek}
                onChange={(event) => setPerWeek(event.target.value)}
              />
            )}
            {dates && (
              <Button onClick={download}>
                <CalendarPlus aria-hidden className="size-4" /> {t("Add these dates to a calendar")}
              </Button>
            )}
            {result.in_service.length === 0 ? (
              <p>{t("No part in the record is still running.")}</p>
            ) : (
              <Table className="[&_th]:whitespace-normal" caption={t("Parts still running, most at risk first")} head={[t("Part"), t("Age"), t("Chance of failing before the next look")]}>
                {result.in_service.map((part, row) => (
                  <tr key={row}>
                    <td className="space-y-1 wrap-break-word">
                      <bdi className="block">{part.name}</bdi>
                      <BandBadge band={part.band} />
                      {dates && <span className="block text-xs">{when(dates[row] ?? null)}</span>}
                    </td>
                    <td className="font-mono">{age(part.age)}</td>
                    <td className="font-mono">{chance(part.chance)}</td>
                  </tr>
                ))}
              </Table>
            )}
          </Verdict>
        )}
      </div>
    </>
  );
}
