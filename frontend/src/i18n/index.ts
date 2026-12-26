/** Translation keyed by the English text: `t("Score a transaction")`. Missing entries fall back to English. */
import { recall, remember } from "../lib/storage";
import { useSyncExternalStore } from "react";

export const LANGUAGES = {
  en: "English",
  ar: "العربية",
  zh: "简体中文",
  hi: "हिन्दी",
  es: "Español",
  fr: "Français",
  de: "Deutsch",
  it: "Italiano",
  pt: "Português",
  ru: "Русский",
} as const;
export type Language = keyof typeof LANGUAGES;
export type Values = Record<string, string | number>;

const files = import.meta.glob<{ default: Record<string, string> }>("./locales/*.json");
const listeners = new Set<() => void>();
let language: Language = "en";
let words: Record<string, string> = {};

export function t(english: string, values?: Values): string {
  const text = words[english] ?? english;
  return values ? text.replace(/\{(\w+)\}/g, (all, name: string) => String(values[name] ?? all)) : text;
}

/** Marks text that is translated later, where it is shown. */
export const msg = (english: string) => english;

/** For Intl: British day-month order in English, and western digits in Arabic to match the number fields. */
export const locale = () => (language === "en" ? "en-GB" : language === "ar" ? "ar-EG-u-nu-latn" : language);

export async function setLanguage(next: Language) {
  words = next === "en" ? {} : (await files[`./locales/${next}.json`]!()).default;
  language = next;
  remember("language", next);
  document.documentElement.lang = next;
  document.documentElement.dir = next === "ar" ? "rtl" : "ltr";
  listeners.forEach((notify) => notify());
}

export function preferredLanguage(): Language {
  const wanted = [recall("language"), ...navigator.languages].map((tag) => tag?.slice(0, 2));
  return (wanted.find((code) => code && code in LANGUAGES) as Language | undefined) ?? "en";
}

/** Call at the top of a page: it renders again, with its children, when the language changes. */
export const useLanguage = () =>
  useSyncExternalStore(
    (notify) => {
      listeners.add(notify);
      return () => listeners.delete(notify);
    },
    () => language,
  );
