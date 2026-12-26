/** Numbers and dates in the reader's language. */
import { locale } from "../i18n";

const number = (value: number, options?: Intl.NumberFormatOptions) => new Intl.NumberFormat(locale(), options).format(value);

export const whole = (value: number) => number(value, { maximumFractionDigits: 0 });
export const decimal = (value: number, digits = 2) => number(value, { maximumFractionDigits: digits });
export const percent = (value: number, digits = 0) =>
  number(value, { style: "percent", minimumFractionDigits: digits, maximumFractionDigits: digits });
export const dateTime = (iso: string) =>
  new Intl.DateTimeFormat(locale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));

/** A probability: tiny ones must not all read "0%". The mark keeps "<" on the left in right-to-left text. */
export const chance = (p: number) => (p > 0 && p < 0.001 ? `\u200e<${percent(0.001, 1)}` : percent(p, p < 0.1 ? 1 : 0));
