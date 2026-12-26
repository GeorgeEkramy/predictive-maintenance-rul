/** Which machines of a fleet are about to lose a component. */
import { type FormEvent, useState } from "react";
import { FileField } from "../components/FileField";
import { BandBadge } from "../components/Verdict";
import { Button, Card, ErrorNote, Field, PageHeader } from "../components/ui";
import { msg, t } from "../i18n";
import { post } from "../lib/api";
import { chance, dateTime, decimal, whole } from "../lib/format";
import { fleetReading } from "../lib/reasons";
import type { Machine } from "../lib/types";
import { useCheck } from "../lib/useCheck";

const FILES = [
  { name: "telemetry", label: msg("Sensor readings (required)"), hint: msg("Hourly. Columns: datetime, machineID, volt, rotate, pressure, vibration.") },
  { name: "errors", label: msg("Error log (optional)"), hint: msg("Columns: datetime, machineID, errorID (error1 to error5).") },
  { name: "maintenance", label: msg("Maintenance log (optional)"), hint: msg("Columns: datetime, machineID, comp (comp1 to comp4).") },
  { name: "machines", label: msg("Machine list (optional)"), hint: msg("Columns: machineID, model, age in years.") },
] as const;
const SHOWN = 50;

function Row({ machine }: { machine: Machine }) {
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">{t("Machine {number}", { number: machine.machine })}</h3>
        <BandBadge band={machine.band} />
      </div>
      <p className="text-xs text-ink-soft">{t("As of {date}", { date: dateTime(machine.at) })}</p>
      <dl className="mt-1 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
        {Object.entries(machine.risks).map(([component, risk]) => (
          <div key={component} className={machine.alarms.includes(component) ? "rounded-lg border border-danger px-2 py-1" : "rounded-lg border border-line px-2 py-1"}>
            <dt>{t("Component {number}", { number: component.replace("comp", "") })}</dt>
            <dd className="tabular font-mono font-semibold">
              {chance(risk)}
              {machine.alarms.includes(component) && <span className="sr-only"> {t("Act now")}</span>}
            </dd>
          </div>
        ))}
      </dl>
      {machine.band !== "ok" && machine.reasons.length > 0 && (
        <p className="mt-1 text-sm">
          {t("Speaks for it:")}{" "}
          {machine.reasons.map((r) => `${fleetReading(r.feature)}${r.value === null ? "" : `: ${decimal(r.value, 1)}`}`).join(" · ")}
        </p>
      )}
    </li>
  );
}

export default function Fleet() {
  const [files, setFiles] = useState<Record<string, File | null>>({});
  const [missing, setMissing] = useState(false);
  const [asset, setAsset] = useState("");
  const check = useCheck((body: FormData) => post<{ machines: Machine[] }>("/fleet/check", body));
  const result = check.data;

  function submit(event: FormEvent) {
    event.preventDefault();
    setMissing(!files.telemetry);
    if (!files.telemetry) return;
    const form = new FormData();
    for (const [name, file] of Object.entries(files)) if (file) form.append(name, file);
    form.append("asset", asset);
    check.mutate(form);
  }

  return (
    <>
      <PageHeader title={t("Machine fleet")} subtitle={t("Which machines are likely to lose a component in the next 24 hours?")} />
      <Card>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            {FILES.map(({ name, label, hint }) => (
              <FileField
                key={name}
                label={t(label)}
                hint={t(hint)}
                file={files[name] ?? null}
                onFile={(file) => (setFiles((now) => ({ ...now, [name]: file })), setMissing(false))}
                example={`${name}.csv`}
              />
            ))}
          </div>
          {missing && (
            <p role="alert" className="text-sm font-medium text-danger">
              {t("Choose a file first.")}
            </p>
          )}
          <div className="max-w-sm">
            <Field label={t("Site or line name (optional)")} maxLength={64} value={asset} onChange={(e) => setAsset(e.target.value)} />
          </div>
          {check.isError && <ErrorNote error={check.error} />}
          <Button type="submit" variant="primary" busy={check.isPending}>
            {t("Check the fleet")}
          </Button>
        </form>
      </Card>
      {result && (
        <Card title={t("Riskiest first")} hint={t("Machines checked: {count}", { count: whole(result.machines.length) })} className="mt-4">
          <p role="status" className="text-sm">
            {t("In need of attention: {count}", { count: whole(result.machines.filter((m) => m.band !== "ok").length) })}
          </p>
          <ul className="divide-y divide-line">
            {result.machines.slice(0, SHOWN).map((machine) => (
              <Row key={machine.machine} machine={machine} />
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
