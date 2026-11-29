// @vitest-environment happy-dom

import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

let root: Root;
let container: HTMLDivElement;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubEnv("VITE_FLAGSMITH_API_URL", "");
  vi.stubEnv("VITE_CODEFLOW_FLAGSMITH_ENV_KEY", "");
  vi.stubEnv("VITE_APP_FLOW_FALLBACK", "");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => root.unmount());
  container.remove();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

async function open(path = "/setup-flagsmith") {
  window.history.replaceState(null, "", path);
  await act(async () => root.render(<App />));
}

describe("Flagsmith setup page", () => {
  it("opens directly, shows Cloud first and switches to the four Docker steps", async () => {
    await open();

    expect(container.querySelector("h1")?.textContent).toBe("Set up Flagsmith");
    expect(container.querySelector('.topbar a[href="/"]')?.textContent).toContain("code-flow");
    const buttons = Array.from(container.querySelectorAll<HTMLButtonElement>('[aria-label="Flagsmith setup method"] button'));
    expect(buttons.map((button) => button.textContent)).toEqual(["Cloud", "Docker"]);
    const [cloud, docker] = buttons;
    expect(cloud.getAttribute("aria-pressed")).toBe("true");
    expect(docker.getAttribute("aria-pressed")).toBe("false");

    const cloudSteps = 'ol[aria-label="Cloud setup steps"]';
    const dockerSteps = 'ol[aria-label="Docker setup steps"]';
    expect(container.querySelectorAll(`${cloudSteps} > li`)).toHaveLength(4);
    expect(container.querySelector(cloudSteps)?.textContent).toContain("Client-side Environment Key");
    expect(container.querySelector(dockerSteps)).toBeNull();

    await act(async () => docker.click());

    expect(cloud.getAttribute("aria-pressed")).toBe("false");
    expect(docker.getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelector(cloudSteps)).toBeNull();
    const steps = container.querySelectorAll(`${dockerSteps} > li`);
    expect(steps).toHaveLength(4);
    expect(steps[0].textContent).toContain("Install Docker Compose and OpenSSL");
    expect(steps[1].textContent).toContain("docker compose -f flagsmith/compose.yaml up -d --wait");
    expect(steps[2].textContent).toContain("http://localhost:8000/");
    expect(steps[3].textContent).toContain("create an Organisation API key");
  });

  it("lists the four environment variables and links to the full guide", async () => {
    await open("/setup-flagsmith/");

    const variables = Array.from(container.querySelectorAll("table tbody th"), (cell) => cell.textContent);
    expect(variables).toEqual([
      "FLAGSMITH_API_URL", "FLAGSMITH_ADMIN_API_KEY", "VITE_FLAGSMITH_API_URL", "VITE_CODEFLOW_FLAGSMITH_ENV_KEY",
    ]);
    expect(container.querySelector('a[href="https://github.com/P-aveen06/code-flow/blob/main/docs/FLAGSMITH_SETUP.md"]'))
      .not.toBeNull();
  });

  it("keeps the not-found page for paths under the setup route", async () => {
    await open("/setup-flagsmith/extra");
    expect(container.querySelector("h1")?.textContent).toBe("Not found");
  });
});
