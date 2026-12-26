import { Activity, AudioWaveform, CalendarClock, CircleDot, Factory, HardDrive, Plane, TrendingUp, Wrench } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useLocation } from "react-router";
import * as api from "../lib/api";
import { AppError } from "../lib/errors";
import { useAuth } from "../lib/auth";
import type { Session } from "../lib/types";
import { RecoveryCode } from "../components/RecoveryCode";
import { CodeField } from "../components/TwoStep";
import { Button, ErrorNote, Field, PasswordField } from "../components/ui";
import { msg, t } from "../i18n";

type Mode = "login" | "register" | "reset";

const TITLES: Record<Mode, string> = {
  login: msg("Sign in to Foresight"),
  register: msg("Create your account"),
  reset: msg("Reset your password"),
};

const link = "flex min-h-11 items-center text-sm font-medium text-brand underline";

const OFFERS = [
  { icon: Plane, title: msg("Jet engine"), text: msg("How many more flights can each turbofan engine make? Upload its sensor history.") },
  { icon: Factory, title: msg("Machine fleet"), text: msg("Which machines are likely to lose a component in the next 24 hours?") },
  { icon: Wrench, title: msg("Machine tool"), text: msg("Will this setting break something? Type the readings of your lathe or mill.") },
  { icon: HardDrive, title: msg("Hard disk"), text: msg("Is this disk about to fail? Paste the health report it gives about itself.") },
  { icon: CircleDot, title: msg("Bearing"), text: msg("Is a motor or fan bearing damaged? Upload a recording from a vibration sensor.") },
  { icon: TrendingUp, title: msg("Any machine log"), text: msg("Upload readings of any machine. It learns what normal looks like from the first part and shows where that changed.") },
  { icon: AudioWaveform, title: msg("Vibration level"), text: msg("Is this machine shaking too much? Type the reading of your vibration meter.") },
  { icon: CalendarClock, title: msg("Replacement planner"), text: msg("When should a part be replaced? Learnt from your own record of how long yours lasted. No sensors needed.") },
];

/** Sign in, create an account or reset a password: at /login, and in place of pages that need an account. */
export default function Login({ start = "login" }: { start?: Mode }) {
  const { signIn, signInDemo, enter, notice } = useAuth();
  const options = useQuery({ queryKey: ["auth-options"], queryFn: api.authOptions, retry: false });
  const { pathname } = useLocation();
  const elsewhere = !["/login", "/register", "/reset"].includes(pathname);
  const [mode, setMode] = useState<Mode>(start);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [needsCode, setNeedsCode] = useState(false); // the password was right, and the account has two-step sign-in
  const [made, setMade] = useState<Session | null>(null); // signed up or reset: the code is shown first

  async function attempt(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (problem) {
      setError(problem);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const [username, password, code, otp] = ["username", "password", "code", "otp"].map((name) => String(form.get(name) ?? ""));
    void attempt(async () => {
      if (mode !== "login") {
        setMade(mode === "register" ? await api.register(username!, password!) : await api.resetPassword(username!, code!, password!));
        return;
      }
      try {
        await signIn(username!, password!, otp || undefined);
      } catch (problem) {
        if (!(problem instanceof AppError && problem.values.needs === "code")) throw problem;
        setNeedsCode(true); // not a failure: show the box and wait
      }
    });
  }

  function change(next: Mode) {
    setError(null);
    setNeedsCode(false);
    setMode(next);
  }

  return (
    <div className="grid items-start justify-center gap-8 sm:pt-8 lg:grid-cols-[minmax(0,24rem)_minmax(0,28rem)]">
      <div className="mx-auto w-full max-w-sm rounded-2xl border border-line bg-surface p-6 sm:p-8">
        <Activity aria-hidden className="size-10 text-brand" />
        <h1 className="mt-4 text-2xl font-semibold">{made ? t("You are in") : t(TITLES[mode])}</h1>

        {made ? (
          <div className="mt-4 space-y-4">
            <RecoveryCode code={made.recovery_code ?? ""} username={made.username} />
            <Button variant="primary" className="w-full" onClick={() => enter(made)}>
              {t("I saved it, continue")}
            </Button>
          </div>
        ) : (
          <>
            {elsewhere && <p className="mt-1 text-sm text-ink-soft">{t("This page needs an account.")}</p>}
            {mode === "register" && <p className="mt-1 text-sm text-ink-soft">{t("Free. No email needed. What you check is visible only to you.")}</p>}
            {mode === "reset" && <p className="mt-1 text-sm text-ink-soft">{t("Use the recovery code you saved when you created the account.")}</p>}

            {options.data?.demo && mode !== "reset" && (
              <div className="mt-6 border-b border-line pb-6">
                <Button variant="primary" busy={busy} className="w-full" onClick={() => void attempt(signInDemo)}>
                  {t("Try the demo")}
                </Button>
                <p className="mt-2 text-sm text-ink-soft">{t("No account needed. Other visitors can see what you type there.")}</p>
              </div>
            )}

            {/* A form of its own for each mode, so that typing does not carry over. */}
            <form key={mode} onSubmit={submit} className="mt-6 space-y-4">
              <Field label={t("Username")} name="username" autoComplete="username" required maxLength={32}
                {...(mode === "register" ? { pattern: "[A-Za-z0-9_.\\-]{3,32}", hint: t("3-32 letters, numbers, _ . -") } : {})} />
              {mode === "reset" && <Field label={t("Recovery code")} name="code" autoComplete="off" required maxLength={64} dir="ltr" />}
              <PasswordField
                label={mode === "reset" ? t("New password") : t("Password")}
                name="password"
                required
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                {...(mode !== "login" ? { minLength: 12, hint: t("At least 12 characters") } : {})}
              />
              {needsCode && mode === "login" && <CodeField focus hint={t("Enter the code your authenticator app shows.")} />}
              {(error ?? notice) !== null && <ErrorNote error={error ?? notice} />}
              <Button type="submit" variant={options.data?.demo && mode !== "reset" ? "secondary" : "primary"} busy={busy} className="w-full">
                {mode === "login" ? t("Sign in") : mode === "register" ? t("Create account") : t("Set new password")}
              </Button>
            </form>

            <div className="mt-2 flex flex-wrap justify-between gap-x-4">
              {mode !== "login" && <button type="button" className={link} onClick={() => change("login")}>{t("Sign in instead")}</button>}
              {mode !== "register" && options.data?.signup && <button type="button" className={link} onClick={() => change("register")}>{t("Create an account")}</button>}
              {mode === "login" && <button type="button" className={link} onClick={() => change("reset")}>{t("Forgot your password?")}</button>}
            </div>
          </>
        )}
      </div>
      <section aria-labelledby="offers" className="mx-auto w-full max-w-sm lg:max-w-none">
        <h2 id="offers" className="text-lg font-semibold">
          {t("Spot failures before they happen")}
        </h2>
        <ul className="mt-3 space-y-4">
          {OFFERS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex gap-3">
              <Icon aria-hidden className="mt-0.5 size-6 shrink-0 text-brand" />
              <div>
                <h3 className="font-medium">{t(title)}</h3>
                <p className="text-sm text-ink-soft">{t(text)}</p>
              </div>
            </li>
          ))}
        </ul>
        <Link to="/about" className={link}>
          {t("See how good each check is")}
        </Link>
      </section>
    </div>
  );
}
