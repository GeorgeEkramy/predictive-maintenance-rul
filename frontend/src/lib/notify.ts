/** One short message about something that happened, shown until the person closes it. */
import { useSyncExternalStore } from "react";
import { msg } from "../i18n";

export type Notice = { message: string } | { error: unknown } | null;

let notice: Notice = null;
const listeners = new Set<() => void>();

export function notify(next: Notice) {
  notice = next;
  listeners.forEach((listener) => listener());
}

export function useNotice() {
  return useSyncExternalStore(
    (listener) => (listeners.add(listener), () => listeners.delete(listener)),
    () => notice,
  );
}

/** Copy to the clipboard and say whether it worked (browsers may refuse). */
export async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    notify({ message: msg("Copied") });
  } catch {
    notify({ message: msg("Copying did not work. Select the text and copy it yourself.") });
  }
}

/** The last net: whatever no other code caught is still told to the person. */
export function watchForUncaughtErrors() {
  window.addEventListener("unhandledrejection", (event) => notify({ error: event.reason }));
  window.addEventListener("error", (event) => {
    if (event.error) notify({ error: event.error }); // browsers also report harmless layout notices, without one
  });
}
