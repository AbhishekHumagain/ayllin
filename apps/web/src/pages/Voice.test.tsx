import { render, screen, fireEvent } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Voice } from "./Voice";

afterEach(() => vi.unstubAllGlobals());

it("keeps speech disabled until the server voice becomes ready", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(new Response('{"ready":false,"name":"Ryan"}'))
    .mockResolvedValueOnce(new Response('{"ready":true,"name":"Ryan"}'));
  vi.stubGlobal("fetch", fetcher);
  render(<Voice />);
  expect(await screen.findByText(/Voice is not set up/)).toBeInTheDocument();
  expect(screen.getByRole("checkbox")).toBeDisabled();
  fireEvent.click(screen.getByText("Refresh voice status"));
  expect(
    await screen.findByText(/English male server voice is ready/),
  ).toBeInTheDocument();
  expect(screen.getByRole("checkbox")).toBeEnabled();
});

it("asks for the project name after a Netryxa request without downloading automatically", async () => {
  const fetcher = vi.fn().mockImplementation((url: string) =>
    Promise.resolve(
      new Response(
        JSON.stringify(
          url === "/api/voice/status"
            ? { ready: false, name: "Ryan" }
            : {
                answer: "What would you like to name your project?",
                action: "netryxa_project",
              },
        ),
      ),
    ),
  );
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
