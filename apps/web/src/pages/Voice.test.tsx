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
