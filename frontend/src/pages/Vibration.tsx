/** Is this vibration level acceptable, by the zones of the ISO standards. */
import { type FormEvent, useState } from "react";
import { Verdict } from "../components/Verdict";
import { Button, Card, cx, ErrorNote, Field, PageHeader, Select, Warning } from "../components/ui";
import { msg, t } from "../i18n";
import { post } from "../lib/api";
import { decimal } from "../lib/format";
import type { VibrationResult } from "../lib/types";
import { useCheck } from "../lib/useCheck";

const EMPTY = { asset: "", velocity: "", size: "medium", support: "rigid" };
const EXAMPLE = { asset: "Fan 2", velocity: "5.2", size: "medium", support: "rigid" };
const ZONES = {
  A: msg("Like a new machine."),
  B: msg("Fine to keep running for a long time."),
  C: msg("Not fit to run like this for long. Plan a repair."),
  D: msg("High enough to cause damage. Stop it and find the cause."),
};

export default function Vibration() {
  const [values, setValues] = useState(EMPTY);
  const check = useCheck((body: typeof EMPTY) => post<VibrationResult>("/vibration/check", body));
  const set = (name: keyof typeof EMPTY) => (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value });

  function submit(event: FormEvent) {
    event.preventDefault();
    check.mutate(values);
  }

  const result = check.data;
  const ranges = result && [
    t("up to {high}", { high: decimal(result.limits[0]) }),
    t("{low} to {high}", { low: decimal(result.limits[0]), high: decimal(result.limits[1]) }),
    t("{low} to {high}", { low: decimal(result.limits[1]), high: decimal(result.limits[2]) }),
    t("above {low}", { low: decimal(result.limits[2]) }),
  ];
  return (
    <>
      <PageHeader title={t("Vibration level")} subtitle={t("Is this machine shaking too much? Type the reading of your vibration meter.")} />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
        <Card>
          <form onSubmit={submit} className="space-y-3">
            <Field label={t("Machine name (optional)")} maxLength={80} value={values.asset} onChange={set("asset")} />
            <Field
              label={t("Vibration speed (mm/s RMS)")}
              hint={t("The overall value from 10 to 1000 Hz, measured on a bearing housing. Use the highest direction.")}
              type="number"
              inputMode="decimal"
              step="any"
              min={0}
              max={1000}
              required
              value={values.velocity}
              onChange={set("velocity")}
            />
            <Select label={t("Machine size")} value={values.size} onChange={set("size")}>
              <option value="small">{t("Small: up to 15 kW")}</option>
              <option value="medium">{t("Medium: 15 to 300 kW")}</option>
              <option value="large">{t("Large: over 300 kW")}</option>
            </Select>
            <Select label={t("How it is mounted")} value={values.support} onChange={set("support")}>
              <option value="rigid">{t("Bolted to a solid base")}</option>
              <option value="flexible">{t("On springs, rubber mounts or a light frame")}</option>
            </Select>
            {check.isError && <ErrorNote error={check.error} />}
            <div className="flex flex-wrap gap-2">
              <Button type="submit" variant="primary" busy={check.isPending}>
                {t("Check this level")}
              </Button>
              <Button onClick={() => setValues(EXAMPLE)}>{t("Fill in an example")}</Button>
            </div>
          </form>
        </Card>
        {result && ranges && (
          <Verdict id={result.check_id} band={result.band} label={t("Vibration zone")} value={result.zone}>
            <p className="text-base font-semibold">{t(ZONES[result.zone])}</p>
            {result.usual !== null && (
              <Warning>{t("This is well above the {usual} mm/s this machine used to give. Look for the cause now.", { usual: decimal(result.usual) })}</Warning>
            )}
            <table className="w-full text-start">
              <caption className="sr-only">{t("Zones for this machine, in mm/s")}</caption>
              <thead>
                <tr className="border-b border-line">
                  <th scope="col" className="py-2 text-start">{t("Zone")}</th>
                  <th scope="col" className="py-2 text-start">mm/s</th>
                </tr>
              </thead>
              <tbody>
                {(Object.keys(ZONES) as (keyof typeof ZONES)[]).map((zone, i) => (
                  <tr key={zone} aria-current={zone === result.zone || undefined} className={cx("border-b border-line", zone === result.zone && "font-semibold")}>
                    <th scope="row" className="py-2 text-start">
                      {zone}
                      {zone === result.zone && <span className="ms-2 text-xs">({t("yours")})</span>}
                    </th>
                    <td className="tabular py-2 font-mono">{ranges[i]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p>{t("A general guide, not for pumps or piston machines. Check the standard before you accept or stop a machine on these limits.")}</p>
          </Verdict>
        )}
      </div>
    </>
  );
}
