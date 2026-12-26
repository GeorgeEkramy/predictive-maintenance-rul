import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router";
import { LanguagePicker } from "../components/ui";
import About from "../pages/About";
import { LANGUAGES, setLanguage, useLanguage } from "../i18n";

const sources = import.meta.glob(["../**/*.{ts,tsx}", "!../test/**", "!../i18n/**"], { eager: true, query: "?raw", import: "default" });
const locales = import.meta.glob<Record<string, string>>("../i18n/locales/*.json", { eager: true, import: "default" });
const literal = `("(?:\\\\.|[^"\\\\])*")`;

/** Every literal given to t() or msg(). */
const keys = new Set(
  Object.values(sources).flatMap((source) =>
    [...(source as string).matchAll(new RegExp("(?<![\\w.])(?:t|msg)\\(\\s*" + literal, "g"))].map((found) => JSON.parse(found[1]!) as string),
  ),
);
const slots = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort();

afterAll(() => setLanguage("en"));

describe("languages", () => {
  it.each(Object.keys(LANGUAGES).filter((code) => code !== "en"))("%s has every string, with the same placeholders", (code) => {
    const words = locales[`../i18n/locales/${code}.json`]!;
    expect(keys.size).toBeGreaterThan(350);
    expect([...keys].filter((key) => !words[key])).toEqual([]);
    expect(Object.keys(words).filter((key) => !keys.has(key))).toEqual([]);
    expect([...keys].filter((key) => String(slots(words[key]!)) !== String(slots(key)))).toEqual([]);
  });

  it("switches the page to Arabic, right to left, and remembers it", async () => {
    function Page() {
      useLanguage();
      return (
        <MemoryRouter>
          <LanguagePicker />
          <About />
        </MemoryRouter>
      );
    }
    render(<Page />);
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Language" }), "ar");
    expect(await screen.findByRole("heading", { name: locales["../i18n/locales/ar.json"]!["How good is it"]! })).toBeVisible();
    expect(document.documentElement).toHaveAttribute("dir", "rtl");
    expect(localStorage.getItem("language")).toBe("ar");
  });
});
