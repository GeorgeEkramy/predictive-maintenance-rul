import { lazy, type ReactNode, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router";
import { seesAdmin, useAuth } from "./lib/auth";
import { Layout } from "./components/Layout";
import { NotFound } from "./components/feedback";
import { Loading } from "./components/ui";
import Login from "./pages/Login";
import { t, useLanguage } from "./i18n";

// Pages load on demand so the first screen stays small.
const Todo = lazy(() => import("./pages/Todo"));
const Engine = lazy(() => import("./pages/Engine"));
const Fleet = lazy(() => import("./pages/Fleet"));
const Tool = lazy(() => import("./pages/Tool"));
const Disk = lazy(() => import("./pages/Disk"));
const Bearing = lazy(() => import("./pages/Bearing"));
const Log = lazy(() => import("./pages/Log"));
const Parts = lazy(() => import("./pages/Parts"));
const Vibration = lazy(() => import("./pages/Vibration"));
const Machine = lazy(() => import("./pages/Machine"));
const About = lazy(() => import("./pages/About"));
const Admin = lazy(() => import("./pages/Admin"));
const Account = lazy(() => import("./pages/Account"));

export default function App() {
  const { session, restoring } = useAuth();
  useLanguage(); // every page renders again when it changes

  if (restoring) return <Loading label={t("Restoring your session")} />;
  // The menu shows every page; one that needs an account asks for it where the page would be.
  const account = (page: ReactNode) => (session ? page : <Login />);

  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={account(<Todo />)} />
          {(["login", "register", "reset"] as const).map((mode) => (
            <Route key={mode} path={mode} element={session ? <Navigate to="/" replace /> : <Login key={mode} start={mode} />} />
          ))}
          <Route path="account" element={account(<Account />)} />
          <Route path="engine" element={account(<Engine />)} />
          <Route path="fleet" element={account(<Fleet />)} />
          <Route path="tool" element={account(<Tool />)} />
          <Route path="disk" element={account(<Disk />)} />
          <Route path="bearing" element={account(<Bearing />)} />
          <Route path="log" element={account(<Log />)} />
          <Route path="parts" element={account(<Parts />)} />
          <Route path="vibration" element={account(<Vibration />)} />
          <Route path="machine" element={account(<Machine />)} />
          {/* The server enforces the role; this only hides a page that would fail. */}
          <Route path="admin" element={account(seesAdmin(session) ? <Admin /> : <NotFound />)} />
          <Route path="about" element={<About />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
