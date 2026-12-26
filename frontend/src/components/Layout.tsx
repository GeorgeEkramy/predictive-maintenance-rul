import { Activity, AudioWaveform, CalendarClock, ChartColumn, CircleDot, Factory, HardDrive, ListChecks, LogIn, LogOut, Menu, Plane, TrendingUp, Users, Wrench } from "lucide-react";
import { Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { seesAdmin, useAuth } from "../lib/auth";
import { ErrorBoundary, OfflineBanner } from "./feedback";
import { Button, cx, LanguagePicker, Loading, ThemeToggle } from "./ui";
import { notify } from "../lib/notify";
import { msg, t, useLanguage } from "../i18n";

// Reached from the menu's foot, not listed in it, but they need a title too.
const OTHER_TITLES: Record<string, string> = {
  "/login": msg("Sign in"),
  "/register": msg("Create account"),
  "/reset": msg("Reset your password"),
  "/account": msg("My account"),
  "/machine": msg("Machine history"),
};

const PAGES = [
  { to: "/", label: msg("To-do list"), icon: ListChecks },
  { to: "/engine", label: msg("Jet engine"), icon: Plane },
  { to: "/fleet", label: msg("Machine fleet"), icon: Factory },
  { to: "/tool", label: msg("Machine tool"), icon: Wrench },
  { to: "/disk", label: msg("Hard disk"), icon: HardDrive },
  { to: "/bearing", label: msg("Bearing"), icon: CircleDot },
  { to: "/log", label: msg("Any machine log"), icon: TrendingUp },
  { to: "/vibration", label: msg("Vibration level"), icon: AudioWaveform },
  { to: "/parts", label: msg("Replacement planner"), icon: CalendarClock },
  { to: "/about", label: msg("How good is it"), icon: ChartColumn },
  { to: "/admin", label: msg("Admin"), icon: Users, adminOnly: true },
];

export function Layout() {
  const { session, signOut } = useAuth();
  const { pathname, state } = useLocation();
  const sent: string | undefined = state?.message; // a message sent along with the move
  const language = useLanguage();
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);
  const [open, setOpen] = useState(false); // the menu on small screens

  // Screen reader and keyboard users should land on the new page, not stay in the menu.
  useEffect(() => {
    document.title = `${t(PAGES.find((page) => page.to === pathname)?.label ?? OTHER_TITLES[pathname] ?? msg("Console"))} · Foresight`;
  }, [pathname, language]); // apart from the focus below: choosing a language must not move it

  useEffect(() => {
    // A message belongs to the page it appeared on, or to the page it was sent along to.
    notify(sent ? { message: sent } : null);
    if (first.current) first.current = false;
    else main.current?.focus();
  }, [pathname, sent]);

  const pages = PAGES.filter((page) => !page.adminOnly || !session || seesAdmin(session));

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_1fr]">
      <a href="#main" className="sr-only z-50 rounded bg-brand text-brand-ink focus:not-sr-only focus:fixed focus:top-2 focus:start-2 focus:flex focus:min-h-11 focus:items-center focus:px-4">
        {t("Skip to content")}
      </a>
      <aside className="border-b border-line bg-surface print:hidden lg:sticky lg:top-0 lg:flex lg:h-dvh lg:flex-col lg:border-e lg:border-b-0">
        <div className="flex items-center justify-between gap-3 px-4 py-3">
          <span className="flex items-center gap-2 text-lg font-semibold">
            <Activity aria-hidden className="size-6 text-brand" />
            Foresight
          </span>
          <div className="flex gap-2 lg:hidden">
            <ThemeToggle />
            <Button aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>
              <Menu aria-hidden className="size-4" /> {t("Menu")}
            </Button>
          </div>
        </div>
        {/* Folded away on small screens, so that the page itself is what you see first. */}
        <div id="menu" className={cx("lg:flex lg:min-h-0 lg:flex-1 lg:flex-col", !open && "hidden")}>
          <div className="px-4 pb-2 lg:px-3">
            <LanguagePicker className="w-full" />
          </div>
          <nav aria-label={t("Main")} className="px-2 pb-2 lg:flex-1">
            <ul className="grid grid-cols-2 gap-1 sm:grid-cols-4 lg:flex lg:flex-col">
              {pages.map(({ to, label, icon: Icon }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end={to === "/"}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) =>
                      cx(
                        "flex min-h-11 items-center justify-center gap-2 rounded-lg px-2 text-sm font-medium whitespace-nowrap transition-colors lg:justify-start lg:gap-2.5 lg:px-3",
                        isActive ? "bg-brand text-brand-ink" : "text-ink-soft hover:bg-raised hover:text-ink",
                      )
                    }
                  >
                    <Icon aria-hidden className="size-4 shrink-0" />
                    {t(label)}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className="flex items-center gap-2 border-t border-line p-3">
            {session ? (
              <Link to="/account" onClick={() => setOpen(false)} className="flex min-h-11 min-w-0 flex-1 flex-col justify-center rounded-lg px-1 hover:bg-raised">
                <span className="truncate text-sm font-medium">{session.username}</span>
                <span className="truncate text-xs text-ink-soft underline">{t("My account")}</span>
              </Link>
            ) : (
              <Link to="/login" onClick={() => setOpen(false)} className="flex min-h-11 flex-1 items-center justify-center gap-2 rounded-lg border border-line px-3 text-sm font-medium">
                <LogIn aria-hidden className="size-4 rtl:-scale-x-100" /> {t("Sign in")}
              </Link>
            )}
            <span className="hidden lg:block">
              <ThemeToggle />
            </span>
            {session && (
              <Button aria-label={t("Sign out")} title={t("Sign out")} className="min-w-11 px-0" onClick={() => void signOut()}>
                <LogOut aria-hidden className="size-4" />
              </Button>
            )}
          </div>
        </div>
      </aside>
      <main id="main" ref={main} tabIndex={-1} className="mx-auto w-full max-w-6xl min-w-0 p-4 outline-none sm:p-6 lg:p-8">
        <OfflineBanner />
        {/* One page failing leaves the menu working; moving on clears the fault. */}
        <ErrorBoundary key={pathname}>
          <Suspense fallback={<Loading />}>
            <Outlet />
          </Suspense>
        </ErrorBoundary>
      </main>
    </div>
  );
}
