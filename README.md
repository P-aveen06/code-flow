# code-flow

code-flow turns Python commits into diagrams of the functions and calls that
changed. Import a public GitHub repository, pick a commit in the timeline, and
click a function to read its source diff. The demo uses the `api/` folder of
Flagsmith/flagsmith. The viewer also shows where the code checks feature flags
and which calls those checks guard.

**Live demo** [code-flow.pages.dev](https://code-flow.pages.dev) (the API can take up to a minute to wake) · [Deploy guide](docs/DEPLOY.md)

Built for the WeMakeDevs × Flagsmith Toggle Wars hackathon, Track 01
(**Test Something Real**).

[Run an MVP Fit Check on your own app](skills/mvp-fit-check) with Codex or Claude Code.

![code-flow landing page with a Flagsmith demo preview and the How Flagsmith is used section](docs/screenshots/landing.png)

## How code-flow uses Flagsmith

- **Experiments decide the product.** Four experiments ran through Flagsmith
  Experimentation, each with a hypothesis, a multivariate flag, exposure from
  `getExperimentFlag`, and metrics from the app's own events: the whole app
  (`app_flow` plus eleven `ui_*` switches), the diff style (`flow_view`), the
  layout for long flows (`flow_direction`), and Sign in with GitHub
  (`github_signin`). Each winner was rolled out from Flagsmith.
- **Flagsmith mode reads your flags.** The analyzer finds Flagsmith and
  OpenFeature checks in the analyzed code, and the viewer asks Flagsmith which
  of those flags are on, so it can highlight live paths and mark checks with
  no matching flag as orphans (`flagsmith_mode`, `live_flag_panel`).
- **Flags run the app.** `variant_preview` lets the team preview any variant,
  `branch_commit_count` sets how many commits a branch import analyzes, and
  each `ui_*` switch can be turned off to fall back to the earlier UI.
- **Self-hosted, at simulation scale.** The experiments sent about 400,000
  simulated reviewers through Flagsmith and made over 1.2 million flag
  requests, about 25 times the 50,000 requests a month of Flagsmith Cloud's
  Free plan. So we run Flagsmith 2.295.2 ourselves in Docker, with Experimentation
  turned on. The count per run is in
  [docs/experiment-results.md](docs/experiment-results.md#scale-why-flagsmith-is-self-hosted).
- **Without Flagsmith,** code-flow falls back to the earlier UI with fixed
  defaults, no experiment runs, and the diagrams lose their live paths.

## The experiment journey

Every stage asked one question of simulated reviewers sent through our
self-hosted Flagsmith, and its result decided the next stage. The charts are
drawn from [docs/charts/experiments.json](docs/charts/experiments.json) by
`make charts`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/method-map-dark.png">
  <img alt="Concept map of the method: each flow is a cylinder of 11 pieces; feature flags test ideas inside a piece, app_flow compares whole cylinders, ui flags switch single pieces off and on, three lanes swap pieces in parallel, each in its own Flagsmith environment, and the three mixed flows meet in a face-off: Guided with Workbench's sign-in wins" src="docs/charts/method-map.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/experiment-ladder-dark.png">
  <img alt="Eleven experiment stages from 26 to 29 November with the simulated reviewers in each, from 1,000 for the first app_flow round to 40,000 each for ablation and stacking, and the result of each stage that led to the next" src="docs/charts/experiment-ladder.png">
</picture>

## Which whole app helps reviewers finish? · `app_flow`

We built three complete versions of the reviewer journey (landing, sign-in,
repositories, repository, flow view, branch switch): **A Guided**, **B
Workbench** and **C Canvas**. One multivariate flag, `app_flow`, picks the
version (34/33/33). Eleven `ui_*` switches let each piece (each screen's
layout, colours, fonts, buttons) follow the flow, be pinned, or be split as its
own experiment. The main metric is Journey completed: the reviewer understood
the diff, then switched to a second branch and reached its flow view.

Every run used simulated reviewers in the Development environment, and every
number is Flagsmith's own analysis:

1. **Best of three, 1,000 reviewers.** Workbench lost: 29.3% finished, against
   36.0% for Guided (2% chance to beat it). Guided and Canvas (38.7%) were too
   close to call.
2. **Ablation, 10,000 reviewers per round.** With the flows still split, we
   switched one piece back to the earlier UI each round. The three flows tied
   (31.2%, 30.7%, 30.3%) once four pieces were off: the flow view, the branch
   switch, repo details and the repos page. That is where the difference lives.
3. **Stacking, 10,000 reviewers per round.** We added those four pieces back one
   at a time as a/b/c experiments. Guided's version won or held every one, and
   Workbench's flow view was clearly worse.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/rank-bump-dark.png">
  <img alt="Bump chart of the rank of A Guided, B Workbench and C Canvas on Journey completed in each of 21 rounds: the order shuffles in the 1,000-reviewer rounds, then Guided ranks first in the larger confirmation round and in all four ablation rounds" src="docs/charts/rank-bump.png">
</picture>

Along the way, a quicker pass of eleven 1,000-reviewer rounds gave two early
results at 98% that differed from our own assumptions. For a more accurate
answer we re-ran the bigger one, the flow view, with 30,000 reviewers, and
Guided came out ahead (Guided 36.0%, Canvas 33.8%, Workbench 31.2%).
The lesson we kept: size each round for the gap you need to see, and confirm a
narrow result with a larger sample before rolling it out.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/sample-size-dark.png">
  <img alt="Lift against control for every comparison against reviewers per variant on a log scale: intervals are wide at a few hundred reviewers per variant and narrow at thousands, and Canvas's flow view moves from an early +28% at 1,000 reviewers to -6% in the larger confirmation round" src="docs/charts/sample-size.png">
</picture>

4. **Swap stacking, three lanes in parallel, 10,000 reviewers per round.** Each
   lane starts from one whole flow and, piece by piece, tries the other two
   flows' version of that piece inside it. A swap stays only when Flagsmith is
   at least 95% sure it beats the lane's own piece. Each lane is its own
   Flagsmith environment (Development, plus copies for Workbench and Canvas),
   so the three ran at the same time without mixing reviewers, in about half
   the time. Guided's flow view won in every lane, and Workbench's sign-in won
   in two. No colour, font or button swap reached 95%.
5. **Face-off of the three mixed flows.** At 10,000 reviewers the Canvas mix led
   Guided's (37.9% against 35.7%) at 96.3%, just past the bar. Following our own
   lesson, we confirmed it with 30,000: the two finish level (37.0% and 36.9%),
   and Guided's mix is ahead on understanding the diff and on dead clicks.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/swap-lanes-dark.png">
  <img alt="Three swap-stacking lanes, one per starting flow, with one tile per piece showing whose version each lane kept: lane A kept Guided's pieces except Workbench's sign-in, and lanes B and C took Guided's flow view" src="docs/charts/swap-lanes.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/swap-faceoff-dark.png">
  <img alt="The three mixed flows side by side, each with the pieces its lane kept, and their Journey completed rates: at 10,000 reviewers Canvas's mix led, and with 30,000 Guided's and Canvas's mixes are level at 37.0% and 36.9%, with Guided's mix ahead on understanding the diff and on dead clicks, so it is the pick" src="docs/charts/swap-faceoff.png">
</picture>

**The pick is Guided with Workbench's sign-in screen**, and it is pinned in Development.
[Full results, every round](docs/experiment-results.md#app_flow-experiment-which-whole-app-helps-reviewers-finish-simulated-reviewers) · [How the rounds run](docs/APP_FLOW_BUILD.md)

| A Guided | B Workbench | C Canvas |
| --- | --- | --- |
| ![Flow A's flow view: story column on the left, diagram on the right](docs/screenshots/app-flow-a-flow-view.png) | ![Flow B's flow view: commit list, diagram and review panel side by side](docs/screenshots/app-flow-b-flow-view.png) | ![Flow C's flow view: the diagram fills the screen with floating panels](docs/screenshots/app-flow-c-flow-view.png) |

## Diff style · `flow_view`

We hypothesized that reviewers would understand changes more often and faster
with an overlay and a one-line summary than with side-by-side diagrams.
Flagsmith assigned reviewers to `side_by_side` (34%), `overlay` (33%), or
`overlay_summary` (33%). The viewer records exposure when it reads the
experiment flag and sends a timed `diff_understood` or `diff_confusing` event
when the reviewer answers.

In the Production run with 1,300 simulated reviewers, Flagsmith Experimentation
reported 66.5% understanding with `overlay_summary` and 50.9% with
`side_by_side`. That was a 30.6% relative lift (95% credible interval 15.6% to
45.6%). The mean time per exposure was 20.7% lower. We rolled out
`overlay_summary` to 100% in Production. The simulator's assumptions encode
the hypothesis. A study with real reviewers would test it. [Full results and metric definitions](docs/experiment-results.md)

| Side by side | Overlay + summary |
| --- | --- |
| ![Before and after diagrams for Flagsmith commit 7052cea](docs/screenshots/flagsmith-7052cea-side_by_side.png) | ![Combined diagram and summary for Flagsmith commit a9b66f5](docs/screenshots/four-sections-overview.png) |

## Long flows · `flow_direction`

We tested horizontal and vertical layouts for changes with at least four call
layers. At 1,300 simulated reviewers, Flagsmith reported 67.0% understanding
for vertical and 60.8% for horizontal. The time result was inconclusive.
Production uses vertical for long flows and horizontal for short flows.
[Full results](docs/experiment-results.md#flow_direction-experiment-results-simulated-reviewers-long-flows)

## Sign in with GitHub · `github_signin`

We tested whether more visitors finish an import when they can sign in with
GitHub and pick any repository they allow, including private ones, instead of
pasting a public URL. With 1,300 simulated visitors in the Development
environment, Flagsmith reported 62.3% completed imports with sign-in and 52.1%
without, a 19.4% lift (95% credible interval 8.1% to 30.8%). The cost is time:
visitors who reached a flow waited about twice as long, because of the trip to
GitHub. Abandonment was inconclusive. Sign-in is rolled out in Development.
[Full results](docs/experiment-results.md#github_signin-experiment-results-simulated-visitors)

## Run this method on your own app · MVP Fit Check skill

The [MVP Fit Check skill](skills/mvp-fit-check) packages the experiment
method for Codex and Claude Code. Bundle three versions of a user journey behind
a Flagsmith flag, confirm close results with fresh cohorts, reset pieces to see
what affects the gap, and test swaps in parallel lanes. A final face-off reports
which mix to use and whether it is **Fit**, **Close**, or **Not yet** against
your agreed MVP bar. Rehearse offline with `--dry-run` or build the standalone
archive with `make skill-zip`.

## Run locally

Install Git, [uv](https://docs.astral.sh/uv/), Python 3.11+, and Node.js 22.12+.
Run these commands from the repo root.

```sh
cp .env.example .env
make install
make analyze-flagsmith
make dev
```

Open <http://localhost:5173/> and choose **Open the Flagsmith demo**.
The analysis script selects 50 recent first-parent commits that touch `api/`.
To import another repo, choose **Analyze your own repo**.
For GitHub imports, **Check for new commits** fetches the default
branch and keeps existing history up to the configured cap. The viewer keeps
your selected commit while it remains in that history. [Refresh screenshot](docs/screenshots/check-for-new-commits.png)

### Sign in with GitHub

To analyze private repositories, create a read-only GitHub App and set its
`GITHUB_*` values and `VITE_API_URL=/` in `.env`. Signed-in visitors pick a
repository and a branch, then analyze its latest commits (20 by default, set
by the `branch_commit_count` flag). code-flow can only clone the repositories
each person allows, and only that person sees a private import. Sign-in is the `github_signin` arm of a Flagsmith experiment against
the URL form. [Setup, security model and experiment](docs/GITHUB_SIGNIN.md)

### Connect Flagsmith

[Step-by-step setup with screenshots](docs/FLAGSMITH_SETUP.md), for Flagsmith Cloud or Docker.

Start a self-hosted Flagsmith instance with Docker Compose and set
`EXPERIMENTATION_ENABLED=true` on its API and task processor. Create a
`code-flow` project with Production and Development environments, then put
your admin API key in the local `.env` as `FLAGSMITH_ADMIN_API_KEY`.
[code-flow Flagsmith Compose file](flagsmith/compose.yaml) · [Environment template](.env.example)

```sh
make flagsmith-setup-dry-run
make flagsmith-setup
```

Setup provisions the app flags under `code-flow` and writes the Production SDK
keys and a scope file based on existing project tags. Restart `make dev` to
load the keys. If setup requests warehouse configuration, enable **Flagsmith
database** under **Environment Settings → Warehouse**. Development enables
the view and direction previews. Preview reviews stay local.

The app-flow test has its own flags: `app_flow` and eleven `ui_*` switches, tagged
`app-flow`. Create them in Development with `make flagsmith-setup-app-flow-dry-run`,
then `make flagsmith-setup-app-flow`. That command writes only these flags, and it
writes Production only with `--environment Production --only app-flow`. A flag that
already exists keeps its values and only gets the tag, so create them in Development first.

The demo project has no repo flags, so the Flagsmith and OpenFeature checks in
Flagsmith/flagsmith appear as **orphan** when connected with both
`flagsmith_mode` and `live_flag_panel` on. To see live, off, or stale findings
and live-path highlighting, create a flag with the exact name of a detected
check in your Flagsmith project and tag it `repo:flagsmith-api`. Rerun
`make flagsmith-setup` to refresh the scope file.

[Earlier demo with repo flags configured](docs/screenshots/m3-flagsmith-orphan-and-stale.png)

### Replay the experiments in Development

```sh
make simulate-dry-run
make flagsmith-setup-sim
python3 scripts/flagsmith_experiment.py --experiment flow_view create
make simulate
python3 scripts/flagsmith_experiment.py refresh --wait 120
python3 scripts/flagsmith_experiment.py status
```

For the layout experiment, pass `--experiment flow_direction` to the
experiment script and run
`uv run --project simulator python simulator/simulate.py --experiment flow_direction`.
For the sign-in experiment, pass `--experiment github_signin` and run
`make simulate-signin`, which simulates the whole import journey.
The simulator uses the fixed 1,300-reviewer panel. The simulator and experiment
CLI default to Development. Production writes require explicit
`--environment Production`. [Reviewer panel](simulator/panels/default.csv) · [Simulator configurations](simulator/experiments/)

Run `make test` and `make lint` to verify the project.
[Architecture and JSON schemas](docs/ARCHITECTURE.md) · [MIT license](LICENSE)
