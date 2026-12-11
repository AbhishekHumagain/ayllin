import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { NetryxaDownload } from "./NetryxaDownload";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("asks for a name before requesting any archive and downloads that exact filename", async () => {
  const fetcher = vi.fn().mockResolvedValue(
    new Response("PK-test", {
      headers: { "Content-Type": "application/zip" },
    }),
  );
  vi.stubGlobal("fetch", fetcher);
  vi.stubGlobal("URL", {
    createObjectURL: vi.fn(() => "blob:project"),
    revokeObjectURL: vi.fn(),
  });
  const names: string[] = [];
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    names.push(this.download);
  });
  render(<NetryxaDownload />);
  expect(
    screen.getByRole("button", { name: "Download project ZIP" }),
  ).toBeDisabled();
  expect(fetcher).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText("Project name"), {
    target: { value: "Inventory" },
  });
  expect(fetcher).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Download project ZIP" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Inventory.zip");
  expect(fetcher).toHaveBeenCalledWith(
    "/api/projects/netryxa/download",
    expect.objectContaining({
      method: "POST",
      credentials: "same-origin",
      body: JSON.stringify({ project_name: "Inventory" }),
    }),
  );
  expect(names).toEqual(["Inventory.zip"]);
});

it("rejects invalid names before fetching", async () => {
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  render(<NetryxaDownload />);
  const field = screen.getByLabelText("Project name");
  fireEvent.change(field, { target: { value: "../Bad" } });
  fireEvent.submit(field.closest("form")!);
  expect(await screen.findByRole("alert")).toHaveTextContent("Use 2–50");
  expect(fetcher).not.toHaveBeenCalled();
});

it("keeps the name and offers a retry when generation fails", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response('{"detail":"Template unavailable. Please try again."}', {
        status: 503,
      }),
    ),
  );
  render(<NetryxaDownload />);
  fireEvent.change(screen.getByLabelText("Project name"), {
    target: { value: "Inventory" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Download project ZIP" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Template unavailable",
  );
  expect(screen.getByLabelText("Project name")).toHaveValue("Inventory");
  expect(
    screen.getByRole("button", { name: "Download project ZIP" }),
  ).toBeEnabled();
});
