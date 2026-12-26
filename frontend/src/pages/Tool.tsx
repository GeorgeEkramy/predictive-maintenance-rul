/** Will this machine tool setting break something. */
import { type FormEvent, useState } from "react";
import { Verdict } from "../components/Verdict";
import { Bar, Button, Card, ErrorNote, Field, PageHeader, Select, Warning } from "../components/ui";
import { msg, t } from "../i18n";
import { post } from "../lib/api";
import { chance, whole } from "../lib/format";
import type { ToolResult } from "../lib/types";
import { useCheck } from "../lib/useCheck";

const EMPTY = { asset: "", grade: "L", air_c: "", process_c: "", speed_rpm: "", torque_nm: "", wear_min: "" };
const WORN = { asset: "Lathe 4", grade: "L", air_c: "25", process_c: "35", speed_rpm: "1400", torque_nm: "55", wear_min: "230" };
const NAMES: Record<string, string> = {
  air_k: msg("Air temperature"),
  process_k: msg("Process temperature"),
  speed_rpm: msg("Rotation speed"),
  torque_nm: msg("Torque"),
  wear_min: msg("Tool wear"),
  grade: msg("Quality grade"),
};
const MODES = { heat: msg("Overheating"), power: msg("Power failure"), overstrain: msg("Overstrain") };
const CHANGES = {
  speed_rpm: msg("Set the speed to {value} rpm"),
  torque_nm: msg("Set the torque to {value} Nm"),
  wear_min: msg("Change the tool: at most {value} minutes of wear"),
};

export default function Tool() {
  const [values, setValues] = useState(EMPTY);
  const check = useCheck((body: typeof EMPTY) => post<ToolResult>("/tools/check", body));
  const set = (name: keyof typeof EMPTY) => (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value });
  const number = (name: keyof typeof EMPTY, label: string, min: number, max: number) => (
    <Field label={label} type="number" inputMode="decimal" step="any" min={min} max={max} required value={values[name]} onChange={set(name)} />
  );

  function submit(event: FormEvent) {
    event.preventDefault();
    check.mutate(values);
  }

  const result = check.data;
  return (
    <>
      <PageHeader title={t("Machine tool")} subtitle={t("Will this setting break something? Type the readings of your lathe or mill.")} />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card>
          <form onSubmit={submit} className="space-y-3">
            <Field label={t("Machine name (optional)")} maxLength={80} value={values.asset} onChange={set("asset")} />
            <div className="grid gap-3 sm:grid-cols-2">
              <Select label={t("Quality grade of the part")} value={values.grade} onChange={set("grade")}>
                <option value="L">{t("Low")}</option>
                <option value="M">{t("Medium")}</option>
                <option value="H">{t("High")}</option>
              </Select>
              {number("air_c", t("Air temperature (°C)"), -20, 80)}
              {number("process_c", t("Process temperature (°C)"), -20, 150)}
              {number("speed_rpm", t("Rotation speed (rpm)"), 0, 30000)}
              {number("torque_nm", t("Torque (Nm)"), 0, 1000)}
              {number("wear_min", t("Tool wear (minutes of use)"), 0, 10000)}
            </div>
            {check.isError && <ErrorNote error={check.error} />}
            <div className="flex flex-wrap gap-2">
              <Button type="submit" variant="primary" busy={check.isPending}>
                {t("Check this setting")}
              </Button>
              <Button onClick={() => setValues(WORN)}>{t("Fill in an example")}</Button>
            </div>
          </form>
        </Card>
        {result && (
          <Verdict id={result.check_id} band={result.band} label={t("Chance of failure with this setting")} value={chance(result.probability)}>
            {result.unfamiliar.length > 0 && (
              <Warning>
                {t("Outside what the model learnt from, so be careful with this answer: {fields}", {
                  fields: result.unfamiliar.map((name) => t(NAMES[name] ?? name)).join(", "),
                })}
              </Warning>
            )}
            <ul className="space-y-2">
              {(Object.keys(MODES) as (keyof typeof MODES)[]).map((mode) => (
                <li key={mode}>
                  <span className="flex justify-between gap-2">
                    <span>{t(MODES[mode])}</span>
                    <span className="tabular font-mono">{chance(result.modes[mode])}</span>
                  </span>
                  <Bar share={result.modes[mode]} color="var(--series-mark)" />
                </li>
              ))}
            </ul>
            {result.changes.length > 0 && (
              <div>
                <h3 className="font-semibold">{t("Any one of these would make it safe")}</h3>
                <ul className="mt-1 list-disc ps-5">
                  {result.changes.map((change) => (
                    <li key={change.setting}>{t(CHANGES[change.setting], { value: whole(change.value) })}</li>
                  ))}
                </ul>
              </div>
            )}
          </Verdict>
        )}
      </div>
    </>
  );
}
