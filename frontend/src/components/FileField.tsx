/** Choose a file, or try the page with a made-up one. */
import { FileText, Upload } from "lucide-react";
import { useId, useRef } from "react";
import { msg, t } from "../i18n";
import { AppError } from "../lib/errors";
import { notify } from "../lib/notify";
import { Button } from "./ui";

export async function exampleFile(name: string): Promise<File> {
  const response = await fetch(`/examples/${name}`).catch(() => null);
  if (!response?.ok) throw new AppError(msg("The example could not be loaded. Check your connection and try again."), {}, 0);
  return new File([await response.blob()], name);
}

interface Props {
  label: string;
  hint: string;
  file: File | null;
  onFile: (file: File | null) => void;
  example: string;
  onExample?: () => void; // fill in the values that go with the example
}

export function FileField({ label, hint, file, onFile, example, onExample }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);

  async function load() {
    try {
      onFile(await exampleFile(example));
      onExample?.();
      if (input.current) input.current.value = ""; // it would otherwise still name an earlier file
    } catch (error) {
      notify({ error });
    }
  }

  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      {/* The browser's own file button speaks the browser's language, so it is replaced by one that is translated. */}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface px-4 text-sm font-medium hover:bg-raised has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-brand">
          <Upload aria-hidden className="size-4" /> {t("Choose a file")}
          <input
            ref={input}
            id={id}
            type="file"
            accept=".csv,.txt,text/csv,text/plain"
            aria-describedby={`${id}-hint`}
            onChange={(event) => onFile(event.target.files?.[0] ?? null)}
            className="sr-only"
          />
        </label>
        <span role="status" className="flex min-w-0 items-center gap-2 text-sm">
          {file && <FileText aria-hidden className="size-4 shrink-0" />}
          <span className="min-w-0 wrap-anywhere">{file ? t("Chosen: {name}", { name: file.name }) : t("No file chosen")}</span>
        </span>
      </div>
      <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">
        {hint}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-x-4">
        <Button onClick={() => void load()}>{t("Use the example")}</Button>
        <a href={`/examples/${example}`} download className="flex min-h-11 items-center text-sm font-medium text-brand underline">
          {t("Download the example")}
        </a>
      </div>
    </div>
  );
}
