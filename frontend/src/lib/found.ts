/** A check in words: what kind it was and what it found. */
import { msg, t } from "../i18n";
import { chance, decimal, whole } from "./format";
import type { Check, Kind } from "./types";

export const KINDS: Record<Kind, string> = {
  engine: msg("Jet engine"),
  fleet: msg("Machine fleet"),
  tool: msg("Machine tool"),
  disk: msg("Hard disk"),
  bearing: msg("Bearing"),
  log: msg("Any machine log"),
  part: msg("Replacement planner"),
  vibration: msg("Vibration level"),
};
const PARTS = { inner: msg("inner race"), ball: msg("ball"), outer: msg("outer race") };
/** What a check found, as a sentence. */
export function found({ kind, facts }: Check): string {
  const p = chance(facts.probability ?? 0);
  if (kind === "tool") return t("Chance of failure with this setting: {chance}", { chance: p });
  if (kind === "part") {
    if (facts.probability === undefined) return t("No part close to failing among {count}", { count: whole(facts.parts ?? 0) });
    if (facts.due) return t("Past the age to replace it. Chance of failing before the next look: {chance}", { chance: p });
    return t("Chance of failing before the next look: {chance}", { chance: p });
  }
  if (kind === "vibration") {
    const reading = { value: decimal(facts.velocity ?? 0), zone: facts.zone ?? "" };
    if (facts.usual === undefined) return t("Vibration {value} mm/s, zone {zone}", reading);
    return t("Vibration {value} mm/s, zone {zone}, up from {usual}", { ...reading, usual: decimal(facts.usual) });
  }
  if (kind === "disk") return t("Chance of failing within 30 days: {chance}", { chance: p });
  if (kind === "bearing") {
    const part = facts.part ? PARTS[facts.part as keyof typeof PARTS] : null;
    return part ? t("Damage likely at the {part}: {chance}", { part: t(part), chance: p }) : t("Chance of damage: {chance}", { chance: p });
  }
  if (kind === "fleet") {
    if (!facts.component) return t("No machine in trouble among {count}", { count: whole(facts.machines ?? 0) });
    return t("Chance that component {number} fails within a day: {chance}", { number: facts.component.replace("comp", ""), chance: p });
  }
  if (kind === "log") return facts.periods ? t("Periods of unusual behaviour: {count}", { count: whole(facts.periods) }) : t("Behaved normally");
  if (facts.engines) return t("No engine close to the end of its life among {count}", { count: whole(facts.engines) });
  return t("Flights left, about {count}", { count: whole(facts.life ?? 0) });
}
