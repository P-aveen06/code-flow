// @vitest-environment happy-dom

import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import type { Repo } from "../types";

vi.mock("../config", () => ({ apiUrl: "https://flow.test" }));

const demo: Repo = {
  id: "Flagsmith__flagsmith", name: "Flagsmith/flagsmith", url: "https://github.com/Flagsmith/flagsmith",
  subdir: "api", branch: "main", commit_count: 50, status: "ready", message: "Ready", warning: null,
};

let root: Root;
let container: HTMLDivElement;
const mockFetch = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubEnv("VITE_HOSTED_DEMO", "");
  vi.stubEnv("VITE_FLAGSMITH_API_URL", "");
  vi.stubEnv("VITE_CODEFLOW_FLAGSMITH_ENV_KEY", "");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", mockFetch);
  mockFetch.mockReset().mockImplementation(async () => Response.json([demo]));
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => root.unmount());
  container.remove();
  vi.useRealTimers();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

async function open() {
  window.history.replaceState(null, "", "/");
  await act(async () => root.render(<App />));
}

describe("landing", () => {
  it("offers the Flagsmith demo link and repository import form", async () => {
    await open();

    const demoLink = container.querySelector('a[href="/repo/Flagsmith__flagsmith?commit=47c774b"]');
    expect(demoLink?.textContent).toBe("Open the Flagsmith demo");
    expect(container.querySelector('a[aria-label="Open Flagsmith/flagsmith"]')?.getAttribute("href"))
      .toBe("/repo/Flagsmith__flagsmith");
    expect(container.querySelector('a[href="#import"]')?.textContent).toBe("Analyze your own repo");
    expect([...container.querySelectorAll("a")]
      .find((link) => /download the mvp fit check skill/i.test(link.textContent ?? ""))?.getAttribute("href"))
      .toBe("/downloads/mvp-fit-check.zip");
    const form = container.querySelector<HTMLFormElement>("#import form");
    expect(form?.querySelector('label[for="import-url"]')?.textContent).toBe("GitHub repository URL");
    expect(form?.querySelector('label[for="import-subdir"]')?.textContent).toBe("Subfolder (optional)");
    expect(form?.querySelector('label[for="import-maxCommits"]')?.textContent).toBe("Number of recent commits");

    await act(async () => form?.requestSubmit());
    expect(form?.querySelector('[role="alert"]')?.textContent).toContain("Enter a public GitHub repository URL");
    expect(document.activeElement?.id).toBe("import-url");
  });

  it("explains the review experiment, UI tests, and flag checks", async () => {
    await open();

    const strip = container.querySelector('section[aria-labelledby="flags-use-title"]');
    expect(strip?.querySelector("h2")?.textContent).toBe("How Flagsmith is used");
    const cards = Array.from(strip?.querySelectorAll("article") ?? [], (card) => card.textContent);
    expect(cards).toHaveLength(3);
    expect(cards[0]).toContain("Overlay + summary saw a 30.6% relative lift");
    expect(cards[0]).toContain("1,300 simulated reviewers and rolled out in Production.");
    expect(cards[1]).toContain("layout, GitHub import, and end-to-end journey variants");
    expect(cards[1]).toContain("Development can preview variants without recording exposures");
    expect(cards[2]).toContain("Flagsmith and OpenFeature checks in Python");
  });

  it("keeps the hosted-demo notice off by default", async () => {
    await open();
    expect(container.textContent).not.toContain("Imports and new commits on this demo are temporary");
  });
});

describe("hosted landing", () => {
  it("shows a countdown in the hero immediately and clears it when the list arrives", async () => {
    vi.stubEnv("VITE_HOSTED_DEMO", "1");
    let finish!: (response: Response) => void;
    mockFetch.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    await open();

    expect(container.querySelector('.landing__hero [role="status"]')?.textContent).toBe("Demo server is starting");
    expect(container.querySelector('.landing__hero [role="timer"]')?.textContent).toBe("~30 s");
    expect(container.querySelector('.repositories [role="status"]')?.textContent).toBe("Loading repositories…");
    expect(container.querySelector('.repo-list[aria-hidden="true"]')).not.toBeNull();
    expect(container.textContent).toContain("Imports and new commits on this demo are temporary");
    await act(async () => vi.advanceTimersByTimeAsync(3000));
    expect(container.querySelector('.landing__hero [role="timer"]')?.textContent).toBe("~27 s");
    expect(container.querySelector('.landing__hero progress')?.getAttribute("value")).toBe("3");
    expect(container.querySelector('.repositories progress')).toBeNull();
    await act(async () => finish(Response.json([demo])));
    expect(container.querySelector('[role="status"]')).toBeNull();
    expect(container.querySelector("progress")).toBeNull();
    expect(container.querySelector('.repo-list[aria-hidden="true"]')).toBeNull();
    expect(container.querySelector('a[aria-label="Open Flagsmith/flagsmith"]')).not.toBeNull();
  });

  it("keeps waiting after the estimate expires", async () => {
    vi.stubEnv("VITE_HOSTED_DEMO", "1");
    mockFetch.mockImplementationOnce(() => new Promise(() => {}));
    await open();

    await act(async () => vi.advanceTimersByTimeAsync(30_000));
    expect(container.querySelector('.landing__hero [role="status"]')?.textContent)
      .toBe("Still waiting for the demo server…");
    expect(container.querySelector('.landing__hero [role="timer"]')).toBeNull();
  });

  it("retries network and server failures with backoff", async () => {
    vi.stubEnv("VITE_HOSTED_DEMO", "1");
    mockFetch.mockRejectedValueOnce(new Error("offline"));
    mockFetch.mockResolvedValueOnce(Response.json({}, { status: 503 }));
    await open();
    expect(mockFetch).toHaveBeenCalledTimes(1);

    await act(async () => vi.advanceTimersByTimeAsync(2000));
    expect(mockFetch).toHaveBeenCalledTimes(2);
    await act(async () => vi.advanceTimersByTimeAsync(4999));
    expect(mockFetch).toHaveBeenCalledTimes(2);
    expect(container.querySelector('.landing__hero [role="timer"]')?.textContent).toBe("~24 s");
    await act(async () => vi.advanceTimersByTimeAsync(1));
    expect(mockFetch).toHaveBeenCalledTimes(3);
    expect(container.querySelector('a[aria-label="Open Flagsmith/flagsmith"]')).not.toBeNull();
  });
});
