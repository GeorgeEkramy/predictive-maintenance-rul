/** What the app says when things happen: a crash, a lost connection, a result, a page that is not there. */
import { CheckCircle2, CloudOff, X } from "lucide-react";
import { Component, type ErrorInfo, type ReactNode, useSyncExternalStore } from "react";
import { Link } from "react-router";
import { t, useLanguage } from "../i18n";
import { notify, useNotice } from "../lib/notify";
import { Button, Card, Empty, ErrorNote } from "./ui";

/** A fault while drawing a page shows a message and a way out, instead of a blank screen. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: unknown }> {
  state = { error: null as unknown };

  static getDerivedStateFromError(error: unknown) {
    return { error };
  }

  componentDidCatch(error: unknown, info: ErrorInfo) {
    console.error(error, info.componentStack); // for whoever fixes it
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="mx-auto max-w-xl space-y-3 p-4">
        <ErrorNote error={this.state.error} />
        <Button variant="primary" onClick={() => location.reload()}>
          {t("Reload the page")}
        </Button>
      </div>
    );
  }
}

const connection = (changed: () => void) => {
  window.addEventListener("online", changed);
  window.addEventListener("offline", changed);
  return () => {
    window.removeEventListener("online", changed);
    window.removeEventListener("offline", changed);
  };
};

export function OfflineBanner() {
  const online = useSyncExternalStore(connection, () => navigator.onLine);
  return (
    <div role="status">
      {!online && (
        <p className="mb-4 flex items-center gap-2 rounded-lg border border-warn bg-surface p-3 text-sm font-medium">
          <CloudOff aria-hidden className="size-5 shrink-0 text-warn" />
          {t("You are offline. This will work again when your connection returns.")}
        </p>
      )}
    </div>
  );
}

export function Toaster() {
  useLanguage();
  const notice = useNotice();
  return (
    <>
      {/* Room to scroll the end of the page clear of the message. */}
      {notice && <div aria-hidden className="h-40" />}
      <div aria-live="polite" className="fixed inset-x-3 bottom-3 z-40 sm:start-auto sm:w-96">
        {notice && (
          <div className="flex items-start gap-2 rounded-xl border border-line bg-surface p-2 shadow-lg">
            <div className="min-w-0 flex-1">
              {"error" in notice ? (
                <ErrorNote error={notice.error} />
              ) : (
                <p className="flex items-center gap-2 p-2 text-sm font-medium">
                  <CheckCircle2 aria-hidden className="size-5 shrink-0 text-ok" />
                  {t(notice.message)}
                </p>
              )}
            </div>
            <Button aria-label={t("Close")} className="min-w-11 px-0" onClick={() => notify(null)}>
              <X aria-hidden className="size-4" />
            </Button>
          </div>
        )}
      </div>
    </>
  );
}

export function NotFound() {
  return (
    <Card>
      <Empty title={t("Page not found")}>{t("This page does not exist, or your account cannot open it.")}</Empty>
      <p className="flex justify-center">
        <Link to="/" className="flex min-h-11 items-center font-medium text-brand underline">
          {t("Go to the overview")}
        </Link>
      </p>
    </Card>
  );
}
