import { expect } from "vitest";

export function expectDemoVideo(actions: Element | null) {
  const link = Array.from(actions?.querySelectorAll("a") ?? [])
    .find((item) => item.textContent === "Watch the demo video");
  expect(link?.getAttribute("href")).toBe("https://drive.google.com/file/d/1vuRYAQ9qKBGLaP8BQ5FTymaznB70o8tP/view?usp=sharing");
  expect(link?.getAttribute("target")).toBe("_blank");
  expect(link?.getAttribute("rel")).toBe("noreferrer");
}

export function expectFlagsmithStory(section: Element | null) {
  expect(section?.querySelector("h2")?.textContent).toBe("How Flagsmith is used");
  const flags = Array.from(section?.querySelectorAll("table tbody th") ?? [], (cell) => cell.textContent);
  expect(flags).toEqual(["app_flow", "ui_*", "flow_view", "flow_direction", "github_signin", "branch_commit_count", "flagsmith_mode"]);

  const steps = section?.querySelectorAll('ol[aria-labelledby="flagsmith-story-experiment"] > li');
  expect(steps).toHaveLength(6);
  expect(steps?.[0].textContent).toContain("sim-0042 opens the app, Flagsmith assigns app_flow = b");
  expect(steps?.[3].textContent).toContain("99% probability of beating Guided's sign-in, so we kept it.");
  expect(steps?.[5].textContent).toContain("With 30,000 simulated reviewers, 37.0% completed the journey on Mix A, 36.9% on Mix C and 32.5% on Mix B.");

  expect(section?.querySelectorAll('img[loading="lazy"][width][height][alt]')).toHaveLength(9);
  expect(section?.querySelector('a[href="/setup-flagsmith"]')?.textContent).toBe("Set up Flagsmith (Cloud or Docker)");
  expect(section?.querySelector('a[href="https://github.com/P-aveen06/code-flow/blob/main/docs/experiment-results.md"]')?.textContent)
    .toBe("Full results on GitHub");
}
