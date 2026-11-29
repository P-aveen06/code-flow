---
name: mvp-fit-check
description: Run a Flagsmith A/B/C experiment on an app's main user journey and assess it against an MVP completion target and step drop-off limit. Use for whole-flow bundle tests, confirmation, piece ablation, swap-stacking, or a face-off of recombined flows. Can rehearse offline with simulated visitors or evaluate observed app traffic.
---

# MVP Fit Check with Flagsmith

Run from the app repository. Resolve bundled paths relative to this skill's directory. Produce a `fitcheck.yaml` and an `mvp-fit-report.md` with the tested mix, evidence, and verdict. Use Python 3.10+ with [the bundled requirements](scripts/requirements.txt). Use the app's existing Flagsmith integration when possible.

## 1. Agree on the experiment

Inspect the app's entry points, routes, components, and telemetry. Return a short proposed map and ask the user to confirm missing or inferred decisions together:

- Who enters the journey, what qualifies as one eligible exposure, which ordered steps count, what observable event completes the journey, and how long an exposed visitor has to convert.
- Which pieces change, which implementation is today's baseline, and which three implemented choices belong to A, B, and C. Use the app's existing screens and behaviour as evidence. A design description by itself cannot be run.
- The minimum completion rate, maximum conditional drop-off at any step, meaningful lift, and whether to use simulated or live traffic. Agree on live sample sizes and decision points before enrollment.

Carry forward answers the user already provided. For a requested offline rehearsal, use the choices the user gave you and label any missing variant designs or model inputs as provisional hypotheses. The bundled example can run without intake. Require implemented variants and confirmed choices before changing app code or running remotely. For a new app, generate the [config template](templates/fitcheck.yaml), populate it with agreed values, and describe each variation under `notes`. Keep real credentials outside the config. [Simulation model](references/simulation.md)

## 2. Rehearse, then wire and verify

Run `budget` and rehearse offline before any network write. Use an isolated run directory for each plan. Hold the config fixed once a round starts. The CLI keeps offline, SDK simulation and live evidence separate.

For an app implementation, use [wiring](references/wiring.md) to resolve the Flagsmith assignment once per eligible identity, pin the cohort and mix through the journey, and emit unique step and completion outcomes. Validate baseline, all three arms, one-piece swaps, and face-off mixes in the app. Preview traffic stays outside the experiment.

For a remote run, verify the project, exact environment, active app instrumentation, credential scope, and request allowance before changing Flagsmith or sending traffic. Use a dedicated non-production base for experiments. Production changes require an explicit user instruction and an explicitly supplied `--environment Production`. Never deploy or roll out a winner from this workflow without separate authorization. [Flagsmith setup and operation](references/flagsmith-setup.md)

## 3. Advance using the latest finalized round

Read [the method](references/method.md) for comparisons, stopping conditions, and verdict rules.

1. **Bundle** starts A/B/C at 34/33/33. Each flow starts with its own version of every piece. Default 1,000 eligible visitors.
2. **Confirm** with 10,000, then 30,000 fresh visitors if the comparison remains inconclusive. Preserve the early result and the result refined with larger samples. Retain A if the conclusion stays tied.
3. **Ablate** by resetting one piece to `today` across all arms per round. Record each change to the observed gap. Keep previous removals in place and stop at the first inconclusive comparison. Skip ablation when there is no established bundle gap. Default 10,000 per round.
4. **Swap-stack** one piece at a time inside each independent lane. Each lane compares its own version with the other two using its current mix as control. Pin the point-estimate leader only when its chance to beat that lane's control is at least 95%. Keep control on inconclusive evidence. Lanes can run in parallel. Default 10,000 per round per lane.
5. **Face off** the resulting mixes in one environment against 30,000 fresh visitors. A unique winner must clear 95% probability against the runner-up and the designated control when they differ. Otherwise retain control and record an inconclusive face-off.
6. **Report** point estimates, intervals, probabilities, changes from confirmation, ablation findings, current mixes, and the exact verdict. Use Fit, Close or Not yet only after a finalized face-off. Label simulations on every results table and keep simulated results conditional on their assumptions.

With active live traffic, collect until the planned sample is reached, stop enrollment, let already enrolled outcomes finish within the agreed conversion window, then finalize. When a better-supported result differs from an early one, keep both with their provenance. If a required round is pending, report what is missing and take the next authorized step when it is available.

## Commands

In these examples, `$FITCHECK` is the absolute path to `scripts/fitcheck.py`. Supply the same `--config` and `--run-dir` across commands for a given experiment. Each command accepts `--dry-run`, which prevents network calls.

| Action | Example |
| --- | --- |
| Copy the intake template | `python "$FITCHECK" init --dry-run` |
| Estimate the budget | `python "$FITCHECK" budget --phase all --dry-run` |
| Preview flags and lane isolation | `python "$FITCHECK" setup --lanes --dry-run` |
| Rehearse all phases permitted by the evidence | `python "$FITCHECK" run --phase all --n 2000 --dry-run` |
| Run one round | `python "$FITCHECK" run --phase swap --piece onboarding --lane B --dry-run` |
| Read one round | `python "$FITCHECK" results --round swap-b-onboarding --dry-run` |
| Record a qualified swap | `python "$FITCHECK" pin --lane B --piece onboarding --value a --dry-run` |
| Write the report | `python "$FITCHECK" report --dry-run` |

Use `--live` consistently for observed cohorts. Omit both traffic switches only for an authorized SDK simulation in a test environment. See [the worked code-flow fixture](examples/code-flow.yaml) and [its recorded experiments](https://github.com/P-aveen06/code-flow/blob/main/docs/experiment-results.md#app_flow-experiment-which-whole-app-helps-reviewers-finish-simulated-reviewers).
