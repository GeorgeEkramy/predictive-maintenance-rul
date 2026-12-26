/** Is a bearing damaged, from a vibration recording. */
import { type FormEvent, useState } from "react";
import { FileField } from "../components/FileField";
import { SeriesChart } from "../components/SeriesChart";
import { Verdict } from "../components/Verdict";
import { Button, Card, ErrorNote, Field, PageHeader, Select, Table } from "../components/ui";
import { msg, t } from "../i18n";
import { post } from "../lib/api";
import { chance, decimal } from "../lib/format";
import type { BearingResult } from "../lib/types";
import { useCheck } from "../lib/useCheck";

const PARTS = { inner: msg("inner race"), ball: msg("ball"), outer: msg("outer race") };
const SHAPE: Record<string, string> = {
  rms: msg("Overall level (RMS)"),
  peak: msg("Highest peak"),
  crest: msg("Crest factor"),
  kurtosis: msg("Kurtosis (spikiness)"),
  skewness: msg("Skewness (lopsidedness)"),
  impulse: msg("Impulse factor"),
};

export default function Bearing() {
  const [file, setFile] = useState<File | null>(null);
  const [missing, setMissing] = useState(false);
  const [values, setValues] = useState({ rate: "12000", rpm: "1750", bearing: "6205", balls: "", ball_mm: "", pitch_mm: "", contact_deg: "0", asset: "" });
  const check = useCheck((body: FormData) => post<BearingResult>("/bearings/check", body));
  const result = check.data;
  const set = (name: keyof typeof values) => (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value });
  const number = (name: keyof typeof values, label: string, min: number, max: number) => (
    <Field label={label} type="number" inputMode="decimal" step="any" min={min} max={max} required value={values[name]} onChange={set(name)} />
  );

  function submit(event: FormEvent) {
    event.preventDefault();
    setMissing(!file);
    if (!file) return;
    const form = new FormData();
    form.append("recording", file);
    for (const [name, value] of Object.entries(values)) {
      const custom = ["balls", "ball_mm", "pitch_mm", "contact_deg"].includes(name);
      if (value && (!custom || values.bearing === "custom")) form.append(name, value);
    }
    check.mutate(form);
  }

  return (
    <>
      <PageHeader title={t("Bearing")} subtitle={t("Is a motor or fan bearing damaged? Upload a recording from a vibration sensor.")} />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card>
          <form onSubmit={submit} className="space-y-3">
            <FileField
              label={t("Vibration recording")}
              hint={t("A CSV or text file of accelerations, one reading per line, at least a third of a second long.")}
              file={file}
              onFile={(next) => (setFile(next), setMissing(false))}
              example="bearing.csv"
            />
            {missing && (
              <p role="alert" className="text-sm font-medium text-danger">
                {t("Choose a file first.")}
              </p>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              {number("rate", t("Readings per second"), 12000, 200000)}
              {number("rpm", t("Shaft speed (rpm)"), 60, 30000)}
              <Select label={t("Bearing")} value={values.bearing} onChange={set("bearing")}>
                <option value="6205">6205</option>
                <option value="6203">6203</option>
                <option value="custom">{t("Other: enter its sizes")}</option>
              </Select>
              {values.bearing === "custom" && (
                <>
                  {number("balls", t("Number of balls"), 3, 60)}
                  {number("ball_mm", t("Ball diameter (mm)"), 0.1, 500)}
                  {number("pitch_mm", t("Pitch diameter (mm)"), 0.1, 5000)}
                  {number("contact_deg", t("Contact angle (degrees)"), 0, 60)}
                </>
              )}
            </div>
            <Field label={t("Machine name (optional)")} maxLength={80} value={values.asset} onChange={set("asset")} />
            {check.isError && <ErrorNote error={check.error} />}
            <Button type="submit" variant="primary" busy={check.isPending}>
              {t("Check this bearing")}
            </Button>
          </form>
        </Card>
        {result && (
          <Verdict id={result.check_id} band={result.band} label={t("Chance of damage")} value={chance(result.probability)}>
            {result.part && (
              <p>
                {result.probability >= 0.5
                  ? t("The knocks repeat at the rate of the {part}. Naming the part is right about two times in three, so inspect the whole bearing.", { part: t(PARTS[result.part]) })
                  : t("The model, which learnt on one test rig, sees little damage, but knocks repeat clearly at the rate of the {part}. Have the bearing inspected.", { part: t(PARTS[result.part]) })}
              </p>
            )}
            <SeriesChart
              x={result.spectrum_hz}
              y={result.spectrum}
              xLabel="Hz"
              summary={t("How strongly knocks repeat, by times per second. A damaged part stands out as a peak at its dashed line and at multiples of it.")}
              marks={(Object.keys(PARTS) as (keyof typeof PARTS)[]).map((part) => ({ x: result.marks[part], label: part === result.part ? t(PARTS[part]) : undefined }))}
            />
            <Table caption={t("Where each fault would show")} head={[t("Part"), "Hz"]}>
              {(Object.keys(PARTS) as (keyof typeof PARTS)[]).map((part) => (
                <tr key={part}>
                  <td>{t(PARTS[part])}</td>
                  <td className="font-mono">{decimal(result.marks[part], 1)}</td>
                </tr>
              ))}
            </Table>
            <Table caption={t("Shape of the recording")} head={[t("Measure"), t("Value")]}>
              {Object.entries(SHAPE)
                .filter(([name]) => name in result.shape)
                .map(([name, label]) => (
                  <tr key={name}>
                    <td>{t(label)}</td>
                    <td className="font-mono">{decimal(result.shape[name]!, 3)}</td>
                  </tr>
                ))}
            </Table>
          </Verdict>
        )}
      </div>
    </>
  );
}
