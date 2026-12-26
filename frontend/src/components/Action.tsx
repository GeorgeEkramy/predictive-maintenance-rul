/** A small form: its fields, a button, and its own waiting and failure states. */
import { type FormEvent, type ReactNode, useState } from "react";
import { Button, ErrorNote } from "./ui";

export const text = (form: FormData, name: string) => String(form.get(name) ?? "");

export function Action({ submit, label, danger, children }: { submit: (form: FormData) => Promise<void>; label: string; danger?: boolean; children: ReactNode }) {
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget;
    setBusy(true);
    setError(null);
    try {
      await submit(new FormData(element));
      element.reset();
    } catch (problem) {
      setError(problem);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(event) => void run(event)} className="space-y-3">
      {children}
      {error !== null && <ErrorNote error={error} />}
      <Button type="submit" variant={danger ? "danger" : "primary"} busy={busy}>
        {label}
      </Button>
    </form>
  );
}
