/** Choose a file, or try the page with a made-up one. */
import { FileText } from "lucide-react";
import { useId, useRef } from "react";
import { t } from "../i18n";
import { AppError } from "../lib/errors";
import { msg } from "../i18n";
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
}

export function FileField({ label, hint, file, onFile, example }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);

  async function load() {
    try {
      onFile(await exampleFile(example));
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
      <input
        ref={input}
        id={id}
        type="file"
        accept=".csv,.txt,text/csv,text/plain"
        aria-describedby={`${id}-hint`}
        onChange={(event) => onFile(event.target.files?.[0] ?? null)}
        className="block min-h-11 w-full min-w-0 text-sm file:me-3 file:min-h-11 file:cursor-pointer file:rounded-lg file:border file:border-line file:bg-surface file:px-4 file:text-sm file:font-medium file:text-ink"
      />
      <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">
        {hint}
      </p>
      {file && (
        <p role="status" className="mt-1 flex items-center gap-2 text-sm">
          <FileText aria-hidden className="size-4 shrink-0" />
          <span className="min-w-0 wrap-anywhere">{t("Chosen: {name}", { name: file.name })}</span>
        </p>
      )}
      <div className="mt-2 flex flex-wrap items-center gap-x-4">
        <Button onClick={() => void load()}>{t("Use the example")}</Button>
        <a href={`/examples/${example}`} download className="flex min-h-11 items-center text-sm font-medium text-brand underline">
          {t("Download the example")}
        </a>
      </div>
    </div>
  );
}
