/** The models' inputs in words a person knows. */
import { msg, t } from "../i18n";

const SMART: Record<string, string> = {
  smart_3: msg("Spin-up time"),
  smart_4: msg("Start and stop count"),
  smart_5: msg("Reallocated sectors"),
  smart_9: msg("Power-on hours"),
  smart_10: msg("Spin retries"),
  smart_12: msg("Power cycles"),
  smart_187: msg("Uncorrectable errors"),
  smart_188: msg("Command timeouts"),
  smart_192: msg("Emergency head parks"),
  smart_193: msg("Head load cycles"),
  smart_194: msg("Temperature"),
  smart_197: msg("Sectors waiting to be moved"),
  smart_198: msg("Sectors that could not be read"),
  smart_199: msg("Cable transfer errors"),
  capacity_tb: msg("Capacity (TB)"),
};

export const diskReading = (feature: string) => (SMART[feature] ? t(SMART[feature]) : feature);

const SENSORS: Record<string, string> = {
  volt: msg("Voltage"),
  rotate: msg("Rotation speed"),
  pressure: msg("Pressure"),
  vibration: msg("Vibration"),
  age: msg("Machine age"),
};

/** The fleet model's inputs are a sensor, an error or a component, followed by how it was summed up. */
export function fleetReading(feature: string): string {
  const replaced = /^days_since_comp(\d+)$/.exec(feature);
  if (replaced) return t("Days since component {number} was replaced", { number: replaced[1]! });
  const error = /^error(\d+)(_week)?$/.exec(feature);
  if (error) {
    const number = error[1]!;
    return error[2] ? t("Errors of type {number} in the last week", { number }) : t("Errors of type {number} in the last day", { number });
  }
  const [first = feature, summary = ""] = feature.split("_");
  const known = SENSORS[first];
  if (!known) return feature === "model" ? t("Machine model") : feature;
  const sensor = t(known);
  if (first === "age") return sensor;
  const hours = summary.replace(/\D/g, "");
  if (summary.startsWith("mean")) return t("{sensor}, average of the last {hours} hours", { sensor, hours });
  if (summary.startsWith("std")) return t("{sensor}, swing over the last {hours} hours", { sensor, hours });
  return t("{sensor} now", { sensor });
}
