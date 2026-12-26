import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import App from "./App";
import { ErrorBoundary, Toaster } from "./components/feedback";
import { AppError } from "./lib/errors";
import { watchForUncaughtErrors } from "./lib/notify";
import { AuthProvider } from "./lib/auth";
import "./index.css";
import { preferredLanguage, setLanguage } from "./i18n";

watchForUncaughtErrors();
const queries = new QueryClient({
  defaultOptions: {
    queries: {
      // Retrying a 4xx only burns the rate limit.
      retry: (count, error) => count < 2 && !(error instanceof AppError && error.status >= 400 && error.status < 500),
      refetchOnWindowFocus: false,
    },
  },
});

void setLanguage(preferredLanguage()).finally(() =>
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <ErrorBoundary>
        <QueryClientProvider client={queries}>
          <BrowserRouter>
            <AuthProvider>
              <App />
              <Toaster />
            </AuthProvider>
          </BrowserRouter>
        </QueryClientProvider>
      </ErrorBoundary>
    </StrictMode>,
  ),
);
