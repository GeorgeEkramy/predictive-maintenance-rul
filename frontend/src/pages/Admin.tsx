import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useRef } from "react";
import { get, post } from "../lib/api";
import { useAuth } from "../lib/auth";
import { dateTime } from "../lib/format";
import type { AuditEvent, UserAccount } from "../lib/types";
import { Badge, Button, Card, ErrorNote, Field, Loading, PageHeader, Select, Table } from "../components/ui";
import { t } from "../i18n";

export default function Admin() {
  const { session } = useAuth();
  const queries = useQueryClient();
  const form = useRef<HTMLFormElement>(null);
  const users = useQuery({ queryKey: ["users"], queryFn: () => get<UserAccount[]>("/users") });
  const audit = useQuery({ queryKey: ["audit"], queryFn: () => get<AuditEvent[]>("/audit?limit=100") });
  const create = useMutation({
    mutationFn: (body: Record<string, string>) => post<UserAccount>("/users", body),
    onSuccess: () => {
      form.current?.reset();
      void queries.invalidateQueries({ queryKey: ["users"] });
      void queries.invalidateQueries({ queryKey: ["audit"] });
    },
  });

  const change = useMutation({
    mutationFn: (user: UserAccount) => post<UserAccount>(`/users/${user.id}`, { active: !user.active }, "PATCH"),
    onSuccess: () => {
      void queries.invalidateQueries({ queryKey: ["users"] });
      void queries.invalidateQueries({ queryKey: ["audit"] });
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create.mutate(Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>);
  }

  return (
    <>
      <PageHeader title={t("Administration")} subtitle={t("Accounts and the audit trail")} />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <Card title={t("New account")}>
          {session?.role !== "admin" && <p className="text-sm">{t("The demo can look here but not change anything.")}</p>}
          <form hidden={session?.role !== "admin"} ref={form} onSubmit={submit} className="space-y-3">
            <Field label={t("Username")} name="username" required pattern="[A-Za-z0-9_.\-]{3,32}" hint={t("3-32 letters, numbers, _ . -")} autoComplete="off" />
            <Field label={t("Password")} name="password" type="password" required minLength={12} maxLength={128} hint={t("At least 12 characters")} autoComplete="new-password" />
            <Select label={t("Role")} name="role" defaultValue="analyst">
              <option value="analyst">{t("Analyst")}</option>
              <option value="admin">{t("Administrator")}</option>
            </Select>
            {create.isError && <ErrorNote error={create.error} />}
            {create.isSuccess && (
              <p role="status" className="text-sm text-ok">
                {t("Account “{name}” created.", { name: create.data.username })}
              </p>
            )}
            <Button type="submit" variant="primary" busy={create.isPending} className="w-full">
              {t("Create account")}
            </Button>
          </form>
        </Card>
        <Card title={t("Accounts")}>
          {users.isPending ? (
            <Loading />
          ) : users.isError ? (
            <ErrorNote error={users.error} onRetry={() => void users.refetch()} />
          ) : (
            <>
            {change.isError && <ErrorNote error={change.error} />}
            <Table caption={t("Accounts")} head={[t("Username"), t("Role"), t("State")]}>
              {users.data.map((u) => (
                <tr key={u.id}>
                  <td>{u.username}</td>
                  <td>{u.role === "admin" ? t("Administrator") : t("Analyst")}</td>
                  <td>
                    <span className="flex flex-wrap items-center justify-between gap-2">
                      <Badge tone={u.active ? "ok" : "neutral"}>{u.active ? t("Active") : t("Disabled")}</Badge>
                      {session?.role === "admin" && u.username !== session.username && (
                        <Button variant={u.active ? "danger" : "secondary"} busy={change.isPending && change.variables.id === u.id} onClick={() => change.mutate(u)}>
                          {u.active ? t("Turn off") : t("Turn on")}
                          <span className="sr-only"> {u.username}</span>
                        </Button>
                      )}
                    </span>
                  </td>
                </tr>
              ))}
            </Table>
            </>
          )}
        </Card>
      </div>
      <Card title={t("Audit trail")} hint={t("The 100 most recent security-relevant events")} className="mt-4">
        {audit.isPending ? (
          <Loading />
        ) : audit.isError ? (
          <ErrorNote error={audit.error} onRetry={() => void audit.refetch()} />
        ) : (
          <Table caption={t("Audit events")} head={[t("When"), t("Who"), t("Action"), t("Detail"), t("Address")]}>
            {audit.data.map((e, i) => (
              <tr key={`${e.at}-${i}`}>
                <td className="whitespace-nowrap">{dateTime(e.at)}</td>
                <td>{e.actor}</td>
                <td className="font-mono text-xs">{e.action}</td>
                <td>{e.detail}</td>
                <td className="font-mono text-xs">{e.ip}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
