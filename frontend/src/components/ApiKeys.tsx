/** Keys that let the person's own software run checks. */
import { useQuery } from "@tanstack/react-query";
import { Copy, Trash2 } from "lucide-react";
import { useState } from "react";
import { get, post, remove } from "../lib/api";
import { dateTime } from "../lib/format";
import { copyText } from "../lib/notify";
import { Action, text } from "./Action";
import { Button, Card, ErrorNote, Field, PasswordField } from "./ui";
import { t } from "../i18n";

type Key = { id: number; name: string; prefix: string; created_at: string; last_used_at: string | null };

export function ApiKeys() {
  const keys = useQuery({ queryKey: ["api-keys"], queryFn: () => get<Key[]>("/auth/keys") });
  const [made, setMade] = useState<string | null>(null);
  const [sure, setSure] = useState<number | null>(null); // the key whose delete button was pressed once
  const [error, setError] = useState<unknown>(null);

  async function drop(id: number) {
    if (sure !== id) return setSure(id);
    setError(null);
    try {
      await remove(`/auth/keys/${id}`);
      setSure(null);
      setMade(null);
      await keys.refetch();
    } catch (problem) {
      setError(problem);
    }
  }

  return (
    <Card title={t("API keys")} hint={t("Let your own machines and software run checks without your password. A key can do nothing else.")}>
      <div className="space-y-3">
        {(keys.error ?? error) !== null && <ErrorNote error={keys.error ?? error} />}
        {keys.data && keys.data.length > 0 && (
          <ul className="divide-y divide-line">
            {keys.data.map((key) => (
              <li key={key.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span className="min-w-0 text-sm">
                  <span className="font-medium wrap-anywhere">{key.name}</span>{" "}
                  <bdi dir="ltr" className="font-mono text-ink-soft">
                    {key.prefix}…
                  </bdi>
                  <span className="block text-ink-soft">
                    {key.last_used_at ? t("Last used {date}", { date: dateTime(key.last_used_at) }) : t("Never used")}
                  </span>
                </span>
                <Button variant="danger" onClick={() => void drop(key.id)}>
                  <Trash2 aria-hidden className="size-4" /> {sure === key.id ? t("Press again to delete") : t("Delete")}
                  <span className="sr-only"> {key.name}</span>
                </Button>
              </li>
            ))}
          </ul>
        )}

        {made && (
          <div role="status" className="rounded-lg border-2 border-brand p-3">
            <p className="text-sm">{t("Copy this key now. It is shown only once.")}</p>
            <p dir="ltr" className="mt-2 font-mono font-semibold wrap-anywhere select-all">
              {made}
            </p>
            <div className="mt-2">
              <Button onClick={() => void copyText(made)}>
                <Copy aria-hidden className="size-4" /> {t("Copy")}
              </Button>
            </div>
          </div>
        )}

        <Action
          label={t("Make a key")}
          submit={async (form) => {
            const answer = await post<{ key: string }>("/auth/keys", { name: text(form, "name"), password: text(form, "current") });
            setMade(answer.key);
            await keys.refetch();
          }}
        >
          <Field label={t("Name of the key")} hint={t("For example: line 3 gateway")} name="name" maxLength={40} required autoComplete="off" />
          <PasswordField label={t("Current password")} name="current" required autoComplete="current-password" />
        </Action>
      </div>
    </Card>
  );
}
