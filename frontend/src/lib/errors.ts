/** Every failure reaches the person as a sentence in their language. Raw technical text is never shown. */
import { msg, t } from "../i18n";

export type Values = Record<string, string | number>;
export type Problem = { message: string; values?: Values };

/** A failure already worded for people: an English sentence, so it can be translated, and what fills it. */
export class AppError extends Error {
  constructor(
    message: string,
    readonly values: Values = {},
    readonly status = 400,
    readonly details: Problem[] = [],
  ) {
    super(message);
  }
}

function heading(status: number) {
  if (status === 0) return msg("No connection");
  if (status === 401) return msg("Please sign in");
  if (status === 403) return msg("Not allowed");
  if (status === 404) return msg("Not found");
  if (status === 408) return msg("This is taking too long");
  if (status === 429) return msg("Too many requests");
  if (status >= 500) return msg("Server problem");
  return msg("Please check this");
}

const say = ({ message, values = {} }: Problem) =>
  t(message, typeof values.field === "string" ? { ...values, field: t(values.field) } : values);

export function describe(error: unknown): { title: string; message: string; details: string[] } {
  if (error instanceof AppError) {
    return { title: t(heading(error.status)), message: say(error), details: error.details.map(say) };
  }
  // Part of the app is gone from the server: a newer version was published while this tab was open.
  if (error instanceof Error && /dynamically imported module|module script failed/i.test(error.message)) {
    if (!navigator.onLine) {
      const offline = t("The server cannot be reached. Check your internet connection and try again.");
      return { title: t("No connection"), message: offline, details: [] };
    }
    return { title: t("The app was updated"), message: t("Reload the page to get the new version."), details: [] };
  }
  return {
    title: t("Something went wrong"),
    message: t("Please try again. If it happens again, reload the page."),
    details: [],
  };
}
