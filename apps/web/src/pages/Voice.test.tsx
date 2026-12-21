import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Voice } from "./Voice";

afterEach(() => vi.unstubAllGlobals());
const thread = "11111111-1111-4111-8111-111111111111";
const json = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status });
function initial(path: string) {
  if (path === "/api/voice/status") return json({ ready: false });
  if (path === "/api/chat/status")
    return json({
      ready: true,
      model: "qwen3:4b",
      message: "Ollama is ready.",
    });
  if (path === "/api/conversations")
    return json({ conversations: [{ id: thread, title: "My priorities" }] });
  if (path === "/api/memories") return json({ memories: [] });
  if (path === `/api/conversations/${thread}`)
    return json({
      messages: [
        {
          id: "previous",
          role: "assistant",
          content: "Finish the migration report.",
          sources: [],
        },
      ],
    });
  return json({}, 404);
}

it("restores saved history and sends a follow-up to the same server conversation", async () => {
  const fetcher = vi.fn((path: string, options?: RequestInit) => {
    if (path.endsWith("/messages"))
      return Promise.resolve(
        json({
          messages: [
            { id: "question", role: "user", content: "Why?", sources: [] },
            {
              id: "reply",
              role: "assistant",
              content: "It is due tomorrow.",
              sources: [
                {
                  id: "S1",
                  title: "Report deadline",
                  provider: "canvas",
                  url: "https://example.org/deadline",
                },
              ],
            },
          ],
        }),
      );
    return Promise.resolve(initial(path));
  });
  vi.stubGlobal("fetch", fetcher);
  render(<Voice />);
  expect(
    await screen.findByText("Finish the migration report."),
  ).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Ask Ayllin"), {
    target: { value: "Why?" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("It is due tomorrow.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Report deadline" })).toHaveAttribute(
    "href",
    "https://example.org/deadline",
  );
  expect(fetcher).toHaveBeenCalledWith(
    `/api/conversations/${thread}/messages`,
    expect.objectContaining({ body: JSON.stringify({ content: "Why?" }) }),
  );
});

it("shows inference failures without losing the existing conversation", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) =>
      Promise.resolve(
        path.endsWith("/messages")
          ? json({ detail: "Ollama is unavailable." }, 503)
          : initial(path),
      ),
    ),
  );
  render(<Voice />);
  await screen.findByText("Finish the migration report.");
  fireEvent.change(screen.getByLabelText("Ask Ayllin"), {
    target: { value: "What next?" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Ollama is unavailable.",
  );
  expect(screen.getByText("Finish the migration report.")).toBeInTheDocument();
});

it("saves and forgets explicit preferences and refreshes voice readiness", async () => {
  let ready = false;
  const fetcher = vi.fn((path: string, options?: RequestInit) => {
    if (path === "/api/voice/status") return Promise.resolve(json({ ready }));
    if (path === "/api/memories" && options?.method === "POST")
      return Promise.resolve(
        json({ id: "note", content: "Remote roles please" }),
      );
    if (options?.method === "DELETE")
      return Promise.resolve(json({ ok: true }));
    return Promise.resolve(initial(path));
  });
  vi.stubGlobal("fetch", fetcher);
  render(<Voice />);
  await screen.findByText("Finish the migration report.");
  expect(screen.getByRole("checkbox")).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Remember a preference"), {
    target: { value: "Remote roles please" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Remember" }));
  expect(await screen.findByText("Remote roles please")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Forget preference"));
  await waitFor(() =>
    expect(screen.queryByText("Remote roles please")).not.toBeInTheDocument(),
  );
  ready = true;
  fireEvent.click(screen.getByText("Refresh voice status"));
  expect(
    await screen.findByText(/English male server voice is ready/),
  ).toBeInTheDocument();
  expect(screen.getByRole("checkbox")).toBeEnabled();
});

it("asks for the project name after a Netryxa request without downloading automatically", async () => {
  const fetcher = vi.fn((path: string) => Promise.resolve(initial(path)));
  vi.stubGlobal("fetch", fetcher);
  render(<Voice />);
  fireEvent.click(screen.getByRole("button", { name: "Download Netryxa" }));
  const field = await screen.findByLabelText("Project name");
  expect(field).toHaveFocus();
  expect(
    screen.getByText("What would you like to name your project?"),
  ).toBeInTheDocument();
  expect(
    fetcher.mock.calls.some(
      ([url]) => url === "/api/projects/netryxa/download",
    ),
  ).toBe(false);
});
