import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ErrorBoundary } from "../components/feedback";
import { get } from "../lib/api";
import { AppError, describe as explain } from "../lib/errors";

afterEach(() => vi.unstubAllGlobals());

const answer = (status: number, body: string) => vi.stubGlobal("fetch", vi.fn(async () => new Response(body, { status })));
const failure = () => get("/anything").catch((error: unknown) => explain(error));

describe("failures are told in plain words", () => {
  it("when the server cannot be reached or is too slow", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))));
    expect(await failure()).toMatchObject({ title: "No connection", message: expect.stringContaining("cannot be reached") });

    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new DOMException("signal", "TimeoutError"))));
    expect(await failure()).toMatchObject({ title: "This is taking too long" });
  });

  it("when a proxy answers with a web page instead of the server", async () => {
    answer(502, "<html>502 Bad Gateway</html>");
    expect(await failure()).toMatchObject({ title: "Server problem", message: expect.not.stringContaining("html") });
  });

  it("when the server rejects what was typed, field by field", () => {
    const error = new AppError("Please check what you entered.", {}, 422, [
      { message: "{field} is too short. It needs at least {limit} characters.", values: { field: "Password", limit: 12 } },
    ]);
    expect(explain(error).details).toEqual(["Password is too short. It needs at least 12 characters."]);
  });

  it("never showing raw technical text", () => {
    expect(explain(new SyntaxError("Unexpected token < in JSON at position 0")).message).not.toContain("token");
    expect(explain("boom").title).toBe("Something went wrong");
  });

  it("keeps a way out when a page crashes", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const Broken = () => {
      throw new Error("cannot read properties of undefined");
    };
    render(
      <ErrorBoundary>
        <Broken />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    expect(screen.getByRole("button", { name: "Reload the page" })).toBeVisible();
    vi.restoreAllMocks();
  });
});
