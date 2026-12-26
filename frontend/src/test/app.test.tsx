import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { Toaster } from "../components/feedback";
import { fleetReading } from "../lib/reasons";
import { AuthProvider } from "../lib/auth";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const SESSION = { access_token: "t", username: "mona", role: "analyst" };

type Sent = { url: string; method: string; body: unknown };

/** A server that knows the given answers, keyed by the end of the address; everything sent is kept. */
function server(answers: Record<string, unknown>, signedIn = true) {
  const sent: Sent[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : init?.body;
    sent.push({ url, method: init?.method ?? "GET", body });
    if (url.endsWith("/auth/refresh")) return signedIn ? json(SESSION) : json({}, 401);
    const found = Object.entries(answers).find(([end]) => url.split("?")[0]!.endsWith(end));
    if (!found) return json({ message: "That could not be found. It may have been removed." }, 404);
    return found[1] instanceof Response ? found[1].clone() : typeof found[1] === "string" ? new Response(found[1]) : json(found[1]);
  }));
  return sent;
}

function renderApp(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <App />
          <Toaster />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const CHECK = { id: 7, kind: "tool", asset: "Lathe 4", severity: "high", facts: { probability: 0.83 }, created_by: "mona", created_at: "2026-03-04T10:00:00Z", done_at: null, note: "" };
const LIST = { "/checks/summary": { high: 1, watch: 0, ok: 2 }, "/checks": { items: [CHECK], total: 1 } };
const TOOL = { check_id: 7, probability: 0.83, band: "high", modes: { heat: 0.01, power: 0.02, overstrain: 0.79 }, changes: [{ setting: "wear_min", value: 180 }], unfamiliar: ["speed_rpm"] };

/** Rules a browser without layout can judge; contrast and size are fixed by the styles. */
async function problems() {
  const found = await axe.run(document.body, { rules: { "color-contrast": { enabled: false }, region: { enabled: false } } });
  return found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

describe("signing in", () => {
  it("offers the checks and says what was wrong", async () => {
    server({ "/auth/options": { demo: true, signup: true }, "/auth/login": json({ message: "The username or password is not correct." }, 401) }, false);
    renderApp("/");
    const user = userEvent.setup();
    expect(await screen.findByRole("heading", { name: "Sign in to Foresight" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Spot failures before they happen" })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Try the demo" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Username"), "admin");
    await user.type(screen.getByLabelText("Password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The username or password is not correct.");
    expect(await problems()).toEqual([]);
  });
});

describe("the to-do list", () => {
  it("says what was found and marks it done with a note", async () => {
    const sent = server({ ...LIST, "/checks/7": { ...CHECK, done_at: "2026-03-05T08:00:00Z" } });
    renderApp("/");
    const user = userEvent.setup();
    expect(await screen.findByText("Chance of failure with this setting: 83%")).toBeInTheDocument();
    expect(await problems()).toEqual([]);
    await user.click(screen.getByRole("button", { name: /Mark as done/ }));
    await user.type(screen.getByLabelText("What was done (optional)"), "new insert");
    await user.click(screen.getByRole("button", { name: "Mark as done" }));
    await vi.waitFor(() => expect(sent.find((s) => s.method === "PATCH")?.body).toEqual({ done: true, note: "new insert" }));
  });

  it("asks twice before deleting", async () => {
    const sent = server({ ...LIST, "/checks/7": new Response(null, { status: 204 }) });
    renderApp("/");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Delete\s*#7/ }));
    expect(sent.some((s) => s.method === "DELETE")).toBe(false);
    await user.click(screen.getByRole("button", { name: /Press again to delete/ }));
    await vi.waitFor(() => expect(sent.some((s) => s.method === "DELETE")).toBe(true));
  });
});

describe("the checks", () => {
  it("shows the machine tool answer, what would help, and takes the reader there", async () => {
    const sent = server({ "/tools/check": TOOL });
    renderApp("/tool");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Fill in an example" }));
    await user.click(screen.getByRole("button", { name: "Check this setting" }));
    const heading = await screen.findByRole("heading", { name: "Chance of failure with this setting" });
    expect(heading).toHaveFocus();
    expect(screen.getByText("Change the tool: at most 180 minutes of wear")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Rotation speed");
    expect(sent.find((s) => s.url.endsWith("/tools/check"))?.body).toMatchObject({ torque_nm: "55", grade: "L" });
    expect(await problems()).toEqual([]);
  });

  it("asks for a file, then sends the example one", async () => {
    const sent = server({
      "/examples/log.csv": "a,b\n1,2\n",
      "/logs/check": { check_id: 9, band: "high", rows: 3000, healthy_rows: 900, channels: ["temperature"], ignored: ["operator"], level: 1.5, points: [0, 1], score: [0.2, 9], periods: [{ start: 2100, end: 2999, start_at: null, end_at: "2026-03-03 01:59", channels: [{ name: "temperature", share: 0.9 }] }] },
    });
    renderApp("/log");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Check this log" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Choose a file first.");
    await user.click(screen.getByRole("button", { name: "Use the example" }));
    expect(await screen.findByText("Chosen: log.csv")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Check this log" }));
    const table = await screen.findByRole("table", { name: "Periods of unusual behaviour" });
    expect(within(table).getByText("row 2,101")).toBeInTheDocument();
    const form = sent.find((s) => s.url.endsWith("/logs/check"))!.body as FormData;
    expect((form.get("log") as File).name).toBe("log.csv");
    expect(form.get("healthy_percent")).toBe("30");
    expect(await problems()).toEqual([]);
  });

  it("tells the server's reason when a disk report cannot be read", async () => {
    server({ "/disks/check": json({ message: "This is a solid-state disk. The check learnt from spinning disks only and cannot judge it." }, 422) });
    renderApp("/disk");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Disk report"), "Rotation Rate: Solid State Device");
    await user.click(screen.getByRole("button", { name: "Check this disk" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("solid-state disk");
    expect(await problems()).toEqual([]);
  });

  it("still says the account was deleted after moving to the sign-in page", async () => {
    server({ "/auth/two-step": { enabled: false }, "/auth/keys": [], "/auth/delete": new Response(null, { status: 204 }) });
    renderApp("/account");
    const user = userEvent.setup();
    await screen.findByRole("button", { name: "Delete my account" });
    await user.type(screen.getAllByLabelText("Current password").at(-1)!, "a-long-enough-password");
    await user.click(screen.getByLabelText("I understand this cannot be undone"));
    await user.click(screen.getByRole("button", { name: "Delete my account" }));
    // The form shows before the address changes, and a new page clears messages: look only after both.
    await waitFor(() => expect(document.title).toBe("Sign in · Foresight"));
    expect(screen.getByText("Your account was deleted.")).toBeInTheDocument();
  });

  it("shows one machine's history and its vibration trend", async () => {
    const reading = (id: number, velocity: number, usual?: number) => ({
      ...CHECK, id, kind: "vibration", asset: "Fan 2", facts: { velocity, zone: "B", usual },
    });
    const sent = server({ "/checks": { items: [reading(2, 2.6, 1.1), reading(1, 1)], total: 2 } });
    renderApp("/machine?name=Fan%202");

    expect(await screen.findByText("Vibration 2.6 mm/s, zone B, up from 1.1")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Fan 2" })).toBeInTheDocument();
    expect(screen.getByText("Vibration in mm/s, from the first reading to the latest: 1 to 2.6.")).toBeInTheDocument();
    expect(sent.some((s) => s.url.includes("asset=Fan%202"))).toBe(true);
    // The label: a code on screen and a second copy that only the printer sees.
    expect(screen.getAllByRole("img", { name: "Code that opens the history of Fan 2" })).toHaveLength(2);
    const print = vi.spyOn(window, "print").mockImplementation(() => {});
    await userEvent.setup().click(screen.getByRole("button", { name: "Print the label" }));
    expect(print).toHaveBeenCalledOnce();
    expect(await problems()).toEqual([]);
  });

  it("names the fleet model's inputs in words", () => {
    expect(["vibration", "volt_mean24", "rotate_std72", "error3", "error3_week", "days_since_comp2", "age", "model"].map(fleetReading)).toEqual([
      "Vibration now",
      "Voltage, average of the last 24 hours",
      "Rotation speed, swing over the last 72 hours",
      "Errors of type 3 in the last day",
      "Errors of type 3 in the last week",
      "Days since component 2 was replaced",
      "Machine age",
      "Machine model",
    ]);
  });

  it.each(["/fleet", "/bearing", "/about"])("%s has no accessibility problem an automated check can find", async (path) => {
    server({});
    renderApp(path);
    await screen.findByRole("heading", { level: 1 });
    expect(await problems()).toEqual([]);
  });
});
