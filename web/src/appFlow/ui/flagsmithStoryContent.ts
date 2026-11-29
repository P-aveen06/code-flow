import type { GuideImage } from "./FlagsmithImage";

interface Flag {
  name: string;
  purpose: string;
  example: string;
}

export const flags: Flag[] = [
  { name: "app_flow", purpose: "Picks the whole app design.", example: "a for Guided, b for Workbench, c for Canvas" },
  { name: "ui_*", purpose: "Eleven flags control individual pieces of the app.", example: "ui_signin_layout picks the sign-in layout." },
  { name: "flow_view", purpose: "Picks how changes appear in the diagram.", example: "Overlay with a summary" },
  { name: "flow_direction", purpose: "Picks the direction for long flows.", example: "Vertical" },
  { name: "github_signin", purpose: "Picks how users import a repository.", example: "Sign in with GitHub and pick a repo." },
  { name: "branch_commit_count", purpose: "Sets how many recent commits to analyze on a branch.", example: "20 commits" },
  { name: "flagsmith_mode", purpose: "Turns on flag findings and highlights paths controlled by flags.", example: "Highlight calls that run when a flag is on." },
];

const storyImages = "/flagsmith-story";

function chart(name: string, alt: string): GuideImage {
  return { src: `${storyImages}/${name}.webp`, alt, width: 3840, height: 2160 };
}

interface FlowScreenshot extends GuideImage {
  label: string;
}

const flowScreenshots: FlowScreenshot[] = [
  { label: "A Guided", src: `${storyImages}/app-flow-a-flow-view.png`, alt: "Flow A shows a story column beside the diagram", width: 1600, height: 900 },
  { label: "B Workbench", src: `${storyImages}/app-flow-b-flow-view.webp`, alt: "Flow B shows the commit list, diagram and review panel side by side", width: 1600, height: 900 },
  { label: "C Canvas", src: `${storyImages}/app-flow-c-flow-view.png`, alt: "Flow C shows a full-screen diagram with floating panels", width: 1600, height: 900 },
];

interface ExperimentStep {
  text: string;
  charts?: GuideImage[];
  screenshots?: FlowScreenshot[];
}

export const experimentSteps: ExperimentStep[] = [
  {
    text: "We put Guided, Workbench and Canvas behind one flag, app_flow, with a 34/33/33 split. When simulated reviewer sim-0042 opens the app, Flagsmith assigns app_flow = b and they see Workbench. With simulated reviewers, Workbench finished last. Guided and Canvas were too close to call.",
  },
  {
    text: "We tested each piece on its own. We checked an early result with 30,000 simulated reviewers for a more accurate answer.",
    charts: [
      chart("method-map", "How Flagsmith compared whole designs, tested pieces, swapped them in parallel and compared the mixes with simulated reviewers"),
      chart("sample-size", "A larger sample of simulated reviewers made the early flow-view result more accurate"),
    ],
  },
  {
    text: "We turned pieces off one at a time to see which ones made the difference. That's ablation.",
  },
  {
    text: "In swap stacking, each design started in its own Flagsmith environment and tested other designs' pieces in parallel. Lane A tried Workbench's sign-in. With simulated reviewers, it had a 99% probability of beating Guided's sign-in, so we kept it.",
    charts: [
      chart("swap-lanes", "The three parallel test lanes and the pieces they kept after testing with simulated reviewers"),
    ],
  },
  {
    text: "The face-off with 10,000 simulated reviewers gave an early result, made more accurate with a larger sample of 30,000 simulated reviewers. The rank chart shows the rounds leading up to the face-off.",
    charts: [
      chart("swap-faceoff", "Journey completion rates for the three mixed designs with 10,000 and 30,000 simulated reviewers"),
      chart("rank-bump", "Where Guided, Workbench and Canvas ranked in the rounds with simulated reviewers before swap stacking"),
    ],
  },
  {
    text: "We picked Mix A (Guided with Workbench's sign-in) because more simulated reviewers understood the change. With 30,000 simulated reviewers, 37.0% completed the journey on Mix A, 36.9% on Mix C and 32.5% on Mix B.",
    screenshots: flowScreenshots,
  },
];

export const experimentLadder = chart("experiment-ladder", "Every stage of the experiment, how many simulated reviewers took part and what each stage led to");

interface EarlierExperiment {
  flag: string;
  result: string;
  anchor: string;
}

export const earlierExperiments: EarlierExperiment[] = [
  { flag: "flow_view", result: "improved understanding by 30.6% with an overlay and short summary among simulated reviewers.", anchor: "flow_view-experiment-results-simulated-reviewers" },
  { flag: "flow_direction", result: "improved understanding of long flows by 10.2% with a vertical layout among simulated reviewers.", anchor: "flow_direction-experiment-results-simulated-reviewers-long-flows" },
  { flag: "github_signin", result: "increased completed imports by 19.4% among simulated reviewers.", anchor: "github_signin-experiment-results-simulated-visitors" },
];
