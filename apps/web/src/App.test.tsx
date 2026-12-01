import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { safeLink } from "./api";
beforeEach(() => history.replaceState({}, "", "/"));
afterEach(() => vi.unstubAllGlobals());
describe("workspace authentication", () => {
  it("renders login when API denies access and sends credentials only to login", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Sign in" }), { status: 401 }),
      )
      .mockResolvedValueOnce(new Response('{"ok":true}', { status: 200 }))
      .mockResolvedValue(new Response("{}", { status: 500 }));
    vi.stubGlobal("fetch", fetcher);
    render(<App />);
    expect(
      await screen.findByText("Make room for what matters."),
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Workspace password"), {
      target: { value: "local-password" },
    });
    fireEvent.click(screen.getByText("Enter workspace"));
    await waitFor(() =>
      expect(fetcher).toHaveBeenCalledWith(
        "/api/login",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            username: "ayllin",
            password: "local-password",
          }),
        }),
      ),
    );
  });
  it("shows a recoverable API failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response('{"detail":"Storage unavailable"}', { status: 503 }),
        ),
    );
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Storage unavailable",
    );
    expect(screen.getByText("Try again")).toBeInTheDocument();
  });
});
describe("imported links", () => {
  it("rejects executable and local file URLs", () => {
    expect(safeLink("javascript:alert(1)")).toBeUndefined();
    expect(safeLink("file:///private/data")).toBeUndefined();
    expect(safeLink("https://example.org/job")).toBe("https://example.org/job");
    expect(safeLink("/connections")).toContain("/connections");
  });
});
