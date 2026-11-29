# README rewrite spec (for Codex)

Branch: `claude/project-thread-u94srv` (already = main + develop merged; push here, PR into `main`).

Goal: a SUPER simple README. Short plain sentences, no jargon, no irrelevant detail. Keep every existing chart/screenshot image (all `<picture>` blocks and the three flow screenshots) but cut the text around them to one or two sentences each. Long detail moves out: link to `docs/experiment-results.md`, `docs/APP_FLOW_BUILD.md`, `docs/ARCHITECTURE.md`, and `docs/DEVELOPING.md` (new, see below).

Wording rules (hard):
- Never write "luck", "lucky", "by chance", "fluke", or that Flagsmith was wrong. Say "an early result, made more accurate with a larger sample".
- Say "simulated reviewers" every time results are quoted.
- No em dashes.

## Step 0: get real numbers from our Flagsmith (local, http://127.0.0.1:8000, admin key in .env as FLAGSMITH_ADMIN_API_KEY, header `Authorization: Api-Key <key>`)

Read-only. In project `code-flow`:
- `FLAGS_TOTAL`: number of features in the project (`GET /api/v1/projects/<id>/features/?page_size=999`).
- `FLAGS_ON_PROD`: features enabled in the Production environment (environment-level feature states, `GET /api/v1/environments/<prod api key>/featurestates/?page_size=999`, count `enabled: true`; ignore identity/segment overrides). Also list their names.
- `EXPERIMENTS_TOTAL`: number of Flagsmith Experimentation experiments across ALL environments of the project (Development, Production, Lane B, Lane C, Lane B2, Lane C2). Use the same endpoints `scripts/flagsmith_experiment.py` uses. Also count how many are completed.
- `ENVIRONMENTS_TOTAL`: number of environments.
Write the numbers to `/tmp/readme-numbers.json` and print them. Do not change anything in Flagsmith.

Fixed numbers (from docs/charts/experiments.json, already final): 398,500 simulated reviewers; 1,200,000+ flag requests; more than 24x Flagsmith Cloud Free's 50,000 requests a month; final pick Mix A = Guided + Workbench's sign-in (37.0% vs 36.9% vs 32.5% journey completed, 30,000 reviewers).

## Step 1: stats image

Make `docs/charts/stats.svg` and `docs/charts/stats-dark.svg` (hand-written SVG via a tiny script `scripts/charts/stats_card.py` that reads `/tmp/readme-numbers.json` + `docs/charts/experiments.json` totals; commit the SVGs, not the json). 1600x400, 4 or 5 big-number tiles: Feature flags (FLAGS_TOTAL, sub "FLAGS_ON_PROD on in Production"), Experiments (EXPERIMENTS_TOTAL), Simulated reviewers (398,500), Flag requests (1.2M+), Flagsmith environments (ENVIRONMENTS_TOTAL). Use the chart theme from `scripts/charts/SPEC.md` (light/dark tokens, Inter or system sans, flow A purple accent). Text must not overflow; check by rendering to PNG with the existing chart tooling or a headless browser.

## Step 2: README structure (in this order)

1. `# code-flow` + ONE sentence: "Git for your code's flow: see how your app's modules and calls change, commit by commit."
2. **Numbers first** (Paveen's order): the stats image (`<picture>` light/dark) + one line: "`FLAGS_TOTAL` feature flags, `FLAGS_ON_PROD` on in Production, `EXPERIMENTS_TOTAL` experiments, 398,500 simulated reviewers."
3. **Links** (a short list, one line each):
   - Live demo: https://code-flow.pages.dev (note: "The API sleeps when idle, so the first load can take a minute. The live site runs without Flagsmith and shows the winning design; connect your own Flagsmith with the setup guide.") Check `VITE_APP_FLOW_FALLBACK` / deploy config in docs/DEPLOY.md and render.yaml and say what the live site actually shows; if unsure, keep only the first sentence.
   - API: https://code-flow-api-y9k1.onrender.com
   - Demo video: `VIDEO_URL` placeholder line `Demo video: (link coming soon)` unless Paveen gave a URL.
   - Flagsmith setup (Cloud or Docker, 10 minutes): `docs/FLAGSMITH_SETUP.md`
   - Run it locally: `docs/DEVELOPING.md`
   - MVP Fit Check skill: `skills/mvp-fit-check`
   - All experiment results: `docs/experiment-results.md`
   - Hackathon: WeMakeDevs x Flagsmith Toggle Wars, Track 01 (https://www.wemakedevs.org/hackathons/flagsmith)
4. **The problem** (3 to 4 short sentences): AI writes a lot of code fast. Reviewing it line by line is slow, and leads, architects and reviewers lose track of how the app actually works. Humans should own the big picture (which modules exist, what calls what); AI can own the lines.
5. **The solution** (3 to 4 short sentences + `docs/screenshots/landing.png` or the Flow A flow-view screenshot): sign in with GitHub, pick a repo, code-flow draws the flow (modules down to functions, TypeScript and Python), keeps a snapshot per commit, switch commits/branches to see what changed. A 1,000-line change becomes a few boxes and arrows. One link for leads, no need to ask the dev.
6. **How we used Flagsmith** (the detailed section, but simple):
   - 6a. "What the flags do" table, 3 columns (Flag | What it does | Example), only these rows: `app_flow` (picks the whole app design A/B/C), `ui_*` (11 flags, one per piece of a screen, e.g. `ui_signin_layout`), `flow_view`, `flow_direction`, `github_signin`, `branch_commit_count`, `flagsmith_mode`. One line each.
   - 6b. "Our experiment, step by step" with a worked example. Short numbered steps, each 1 to 2 sentences, each followed by its existing chart where one exists:
     1. Three whole designs (Guided, Workbench, Canvas) behind one flag, `app_flow`, split 34/33/33. Example: "Reviewer sim-0042 opens the app, Flagsmith answers `app_flow = b`, they see Workbench." Metric: Journey completed (opened a repo, understood the change, switched branch). Result: Workbench lost, Guided and Canvas too close.
     2. Each piece on its own (method-map chart). Early small-sample results were checked again with 30,000 reviewers for a more accurate answer (sample-size chart).
     3. Ablation: turn pieces off one at a time to find which ones make the difference.
     4. Swap-stacking: one Flagsmith environment per design (lanes), side by side. Example: "In lane A (Guided), we tried Workbench's sign-in instead of Guided's. It won with 99% probability, so we kept it." (swap-lanes chart)
     5. Face-off of the three mixed designs, 10,000 then 30,000 reviewers (swap-faceoff chart, rank-bump chart).
     6. Result line: Mix A (Guided + Workbench's sign-in), 37.0% vs 36.9% vs 32.5%. The three flow screenshots table.
   - Keep the experiment-ladder chart right after the step list as "the whole journey on one page".
   - 6c. Earlier experiments, 1 line each with result + link: `flow_view` (overlay + summary, +30.6%), `flow_direction` (vertical for long flows, +10.2%), `github_signin` (+19.4% imports). Keep the side-by-side/overlay screenshot table if it fits, otherwise drop it.
   - 6d. "Why Flagsmith runs in Docker" in 2 sentences: 1.2M+ requests, more than 24x Cloud Free. Cloud is fine to try the app.
   - 6e. Flagsmith mode in 2 sentences (finds Flagsmith flag checks in analyzed code; with `flagsmith_mode` + `live_flag_panel` on, shows live/off/orphan flags).
7. **MVP Fit Check skill** (3 sentences, link): the same method as an agent skill for Claude Code and Codex.
8. Footer: `make test`, `make lint`, architecture link, MIT license.

Move the old "Run locally", "Sign in with GitHub", "Connect Flagsmith", "Replay the experiments in Development" sections out of the README into new `docs/DEVELOPING.md` unchanged (fix relative links). README must stay under ~170 lines.

## Step 3: make docs/FLAGSMITH_SETUP.md super simple

Rewrite the TOP of `docs/FLAGSMITH_SETUP.md` as a "Quick start" that a first-timer can follow without thinking (keep everything below it as "Details", with all screenshots):

- Pick one: Cloud (fastest, free account) or Docker (what we used).
- Cloud, 4 steps: sign up at https://app.flagsmith.com/signup, create project `code-flow`, create an Organisation API key (Organisation Settings > API Access), copy the Development client-side key (SDK Keys).
- Docker, 4 steps: `cp flagsmith/.env.example flagsmith/.env` + the existing one-liner, `docker compose -f flagsmith/compose.yaml up -d --wait`, open http://localhost:8000 and create account + project `code-flow`, create Organisation API key.
- Then one shared block: "Fill these in `.env`" as a table (Variable | Cloud value | Docker value | Where to get it):
  - `FLAGSMITH_API_URL` | `https://api.flagsmith.com/api/v1/` | `http://localhost:8000/api/v1/` | fixed
  - `FLAGSMITH_ADMIN_API_KEY` | your Organisation API key | same | Organisation Settings > API Access
  - `VITE_FLAGSMITH_API_URL` | `https://edge.api.flagsmith.com/api/v1/` | `http://localhost:8000/api/v1/` | fixed
  - `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` | Development client-side key | same | Environment > SDK Keys
  - The rest (`CODEFLOW_FLAGSMITH_ENV_KEY`, `CODEFLOW_FLAGSMITH_SERVER_KEY`, `CODEFLOW_SIM_FLAGSMITH_ENV_KEY`) are written for you by the setup commands.
- Then 3 commands: `make flagsmith-setup`, `make flagsmith-setup-sim`, `make flagsmith-setup-app-flow`, then `make dev`, open http://localhost:5173/?reviewer=test-1, try test-2, test-3 to see different designs.
- One line: "Want the hosted site to use Flagsmith too? Set `VITE_FLAGSMITH_API_URL` and `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` in Cloudflare Pages, and `CODEFLOW_FLAGSMITH_SERVER_KEY` + `FLAGSMITH_API_URL` on Render (see docs/DEPLOY.md). A local Docker Flagsmith is not reachable from the internet, so the hosted site needs Flagsmith Cloud or a public Flagsmith URL."
Verify each variable name and command against `.env.example`, the Makefile and `scripts/flagsmith_setup.py`; fix the spec if it is wrong.

## Step 4: checks and PR

- All README links and image paths resolve (script check over relative paths).
- `grep -rniE "luck|fluke|by chance" README.md docs/FLAGSMITH_SETUP.md docs/DEVELOPING.md` returns nothing.
- Commit in 2 to 3 commits, push to `claude/project-thread-u94srv`, open a PR into `main` titled "Simple README, stats image and quick Flagsmith setup". PR body starts with:
  `<!-- claude-projects-attribution: {"github_login":"P-aveen06"} -->`
  `_Requested by **Paveen** · [project thread](https://claude.ai/code/project/chan_01MgkmBCfwFaWmxu2pCrefRV?thread=cmsg_01MgkmBCfwFaWmxu2pCrefRVJwVp6bnQrkb43drE1x4dhh)_`
  and notes that the branch also brings develop's PR #16 and #17 (final results + charts) into main.
