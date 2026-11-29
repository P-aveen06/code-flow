# Code Flow

Git for your code's flow: see how your app's modules and calls change, commit by commit.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/stats-dark.svg">
  <img alt="22 feature flags, 16 on in Production. 67 experiments, 66 completed. 398,500 simulated reviewers. 1.2M+ flag requests. 6 Flagsmith environments." src="docs/charts/stats.svg">
</picture>

22 feature flags, 16 on in Production, 67 experiments, 398,500 simulated reviewers.

## Links

- [Live demo](https://code-flow.pages.dev). The API sleeps when idle, so the first load can take a minute. The live site is not connected to Flagsmith, so it shows the default design. To see the experiments, connect your own Flagsmith with the setup guide below.
- [Demo video](https://drive.google.com/file/d/1vuRYAQ9qKBGLaP8BQ5FTymaznB70o8tP/view?usp=sharing)
- [Flagsmith setup (Cloud or Docker, 10 minutes)](docs/FLAGSMITH_SETUP.md)
- [Run it locally](docs/DEVELOPING.md)
- [MVP Fit Check skill](skills/mvp-fit-check)
- [All experiment results](docs/experiment-results.md)

## The problem

AI now writes huge amounts of code. Reviewing it line by line is slow, and the wider team (leads, architects, PR reviewers) loses track of how the app actually works / changed by that point in time. Humans should own the high-level design: which modules exist, what calls what, and how the logic flows. The line-by-line detail can be left to AI. This is flow quality check tool while merging the PR.

## The solution

Getting started with CodeFlow is simple. Connect your GitHub account, select a repository, and instantly visualize how your application works—from high-level modules down to individual functions. Python and TypeScript are currently supported in preview.

CodeFlow keeps a snapshot for every commit, so you can switch between commits or branches and see exactly how the flow changed. A 1,000-line code change shows up as a few changed boxes and arrows you can understand in seconds.

Unlike traditional one-time repository analyzers, CodeFlow continuously stays in sync with every commit on your selected branch, ensuring your application flow is always up to date.

![code-flow landing page with a preview of the Flagsmith demo](docs/screenshots/landing.png)

## How we used Flagsmith

### What the flags do

| Flag | What it does | Example |
| --- | --- | --- |
| `app_flow` | Picks the whole app design. | `a` for Guided, `b` for Workbench, `c` for Canvas |
| `ui_*` | Eleven flags control individual pieces of the app. | `ui_signin_layout` picks the sign-in layout. |
| `flow_view` | Picks how changes appear in the diagram. | Overlay with a summary |
| `flow_direction` | Picks the direction for long flows. | Vertical |
| `github_signin` | Picks how users import a repository. | Sign in with GitHub and pick a repo. |
| `branch_commit_count` | Sets how many recent commits to analyze on a branch. | 20 commits |
| `flagsmith_mode` | Turns on flag findings and highlights paths controlled by flags. | Highlight calls that run when a flag is on. |

### Our experiment, step by step

A simulated reviewer completed the journey by opening a repo, understanding the change and reaching another branch's flow view.

1. We put three whole designs (Guided, Workbench, Canvas) behind one flag, `app_flow`, split 34/33/33. Example: simulated reviewer `sim-0042` opens the app, Flagsmith answers `app_flow = b`, and they see Workbench. With simulated reviewers, Workbench finished last, and Guided and Canvas were too close to call.

2. We tested each piece on its own. We checked an early result with 30,000 simulated reviewers for a more accurate answer.

   <picture>
     <source media="(prefers-color-scheme: dark)" srcset="docs/charts/method-map-dark.png">
     <img alt="Method map showing how Flagsmith compares whole designs, tests pieces, swaps them in parallel and compares the mixes with simulated reviewers" src="docs/charts/method-map.png">
   </picture>

   <picture>
     <source media="(prefers-color-scheme: dark)" srcset="docs/charts/sample-size-dark.png">
     <img alt="A larger sample of simulated reviewers made the early flow-view result more accurate" src="docs/charts/sample-size.png">
   </picture>

3. We turned pieces off one at a time to see which ones made the difference. That's ablation.

4. In swap stacking, each design started in its own Flagsmith environment and tested other designs' pieces in parallel. With simulated reviewers, Workbench's sign-in had a 99% probability of beating Guided's in lane A, so we kept it.

   <picture>
     <source media="(prefers-color-scheme: dark)" srcset="docs/charts/swap-lanes-dark.png">
     <img alt="Three parallel test lanes and the pieces each kept after testing with simulated reviewers" src="docs/charts/swap-lanes.png">
   </picture>

5. The face-off with 10,000 simulated reviewers gave an early result, made more accurate with a larger sample of 30,000 simulated reviewers. The rank chart shows the rounds leading up to the face-off.

   <picture>
     <source media="(prefers-color-scheme: dark)" srcset="docs/charts/swap-faceoff-dark.png">
     <img alt="Journey completion rates for the three mixed designs with 10,000 and 30,000 simulated reviewers" src="docs/charts/swap-faceoff.png">
   </picture>

   <picture>
     <source media="(prefers-color-scheme: dark)" srcset="docs/charts/rank-bump-dark.png">
     <img alt="Where Guided, Workbench and Canvas ranked in the rounds with simulated reviewers before swap stacking" src="docs/charts/rank-bump.png">
   </picture>

6. We picked **Mix A (Guided with Workbench's sign-in)** because more simulated reviewers understood the change. With 30,000 simulated reviewers, 37.0% completed the journey on Mix A, 36.9% on Mix C and 32.5% on Mix B.

   | A Guided | B Workbench | C Canvas |
   | --- | --- | --- |
   | ![Flow A's flow view with a story column beside the diagram](docs/screenshots/app-flow-a-flow-view.png) | ![Flow B's flow view with the commit list, diagram and review panel side by side](docs/screenshots/app-flow-b-flow-view.png) | ![Flow C's full-screen diagram with floating panels](docs/screenshots/app-flow-c-flow-view.png) |

The whole journey on one page.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/experiment-ladder-dark.png">
  <img alt="Every stage of the experiment, how many simulated reviewers took part and what each stage led to" src="docs/charts/experiment-ladder.png">
</picture>

[How the rounds run](docs/APP_FLOW_BUILD.md)

### Earlier experiments

- `flow_view` improved understanding by 30.6% with an overlay and short summary among simulated reviewers. [Results](docs/experiment-results.md#flow_view-experiment-results-simulated-reviewers)
- `flow_direction` improved understanding of long flows by 10.2% with a vertical layout among simulated reviewers. [Results](docs/experiment-results.md#flow_direction-experiment-results-simulated-reviewers-long-flows)
- `github_signin` increased completed imports by 19.4% among simulated reviewers. [Results](docs/experiment-results.md#github_signin-experiment-results-simulated-visitors)

| Side by side | Overlay + summary |
| --- | --- |
| ![Before and after diagrams for Flagsmith commit 7052cea](docs/screenshots/flagsmith-7052cea-side_by_side.png) | ![Combined diagram and summary for Flagsmith commit a9b66f5](docs/screenshots/four-sections-overview.png) |

### Why Flagsmith runs in Docker

Our tests with simulated reviewers made 1.2M+ flag requests, more than 24 times the 50,000 monthly requests on Flagsmith Cloud Free. Cloud is fine for trying the app.

### Flagsmith mode

code-flow finds Flagsmith flag checks in the code it analyzes. Turn on `flagsmith_mode` and `live_flag_panel` to see which flags are live, off, or checked in code without a matching flag in Flagsmith.

![Flagsmith panel listing orphan and live flag checks next to a commit's flow diff](docs/screenshots/m3-flagsmith-orphan-and-stale.png)

## MVP Fit Check skill

The [MVP Fit Check skill](skills/mvp-fit-check) brings the same method to Claude Code and Codex. Use it to compare designs, retest close results and try swapping individual pieces. It reports which mix works best and whether it meets the goal you set.

Run `make test` and `make lint`. [Architecture](docs/ARCHITECTURE.md) · [MIT license](LICENSE)
