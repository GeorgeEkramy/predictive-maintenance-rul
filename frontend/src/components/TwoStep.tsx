/** Turn the authenticator-app code on or off. */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { get, post } from "../lib/api";
import { notify } from "../lib/notify";
import { Action, text } from "./Action";
import { Badge, Card, ErrorNote, Field, PasswordField } from "./ui";
import { msg, t } from "../i18n";

export type Setup = { secret: string; qr: string };

/** `focus` moves the cursor here when the box appears in answer to something the person just did. */
export const CodeField = ({ hint, focus }: { hint?: string; focus?: boolean }) => (
  <Field label={t("6-digit code")} hint={hint} name="otp" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} required dir="ltr" autoFocus={focus} />
);

export function TwoStep() {
  const status = useQuery({ queryKey: ["two-step"], queryFn: () => get<{ enabled: boolean }>("/auth/two-step") });
  const [setup, setSetup] = useState<Setup | null>(null);
  const password = <PasswordField label={t("Current password")} name="current" required autoComplete="current-password" />;

  async function changed(message: string) {
    setSetup(null);
    await status.refetch();
    notify({ message });
  }

  return (
    <Card title={t("Two-step sign-in")} hint={t("After your password, a code from an app on your phone. A stolen password alone is then useless.")}>
      {status.error && <ErrorNote error={status.error} />}
      {status.data && (
        <div className="space-y-3">
          <Badge tone={status.data.enabled ? "ok" : "neutral"}>{status.data.enabled ? t("On") : t("Off")}</Badge>

          {status.data.enabled ? (
            <Action
              danger
              label={t("Turn off two-step sign-in")}
              submit={async (form) => {
                await post("/auth/two-step/off", { password: text(form, "current"), code: text(form, "otp") });
                await changed(msg("Two-step sign-in is off."));
              }}
            >
              {password}
              <CodeField />
            </Action>
          ) : setup ? (
            <Action
              label={t("Turn on two-step sign-in")}
              submit={async (form) => {
                await post("/auth/two-step/confirm", { code: text(form, "otp") });
                await changed(msg("Two-step sign-in is on. Signing in now asks for a code."));
              }}
            >
              <p className="text-sm">{t("Scan this picture with an authenticator app, such as Google or Microsoft Authenticator, then type the code it shows.")}</p>
              <img src={setup.qr} alt={t("QR code for your authenticator app")} className="mx-auto w-full max-w-56 rounded-lg" />
              <p className="text-sm">
                {t("Or type this key into the app:")}
                <bdi dir="ltr" className="mt-1 block text-start font-mono">
                  {setup.secret.match(/.{1,4}/g)!.join(" ")}
                </bdi>
              </p>
              <CodeField />
            </Action>
          ) : (
            <Action label={t("Set it up")} submit={async (form) => setSetup(await post<Setup>("/auth/two-step/start", { password: text(form, "current") }))}>
              {password}
            </Action>
          )}
          <p className="text-sm text-ink-soft">{t("Lost your phone? Resetting your password with your recovery code turns this off.")}</p>
        </div>
      )}
    </Card>
  );
}
