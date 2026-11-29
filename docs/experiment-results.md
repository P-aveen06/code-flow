# Scale: why Flagsmith is self-hosted

Every experiment ran on our own Flagsmith 2.295.2 in Docker (project `code-flow`), because the simulated traffic is far past what Flagsmith Cloud's Free plan covers.

| Experiment | Environment | Simulated reviewers |
|---|---|---:|
| `flow_view` | Production | 1,300 |
| `flow_direction` (long flows) | Production | 1,300 |
| `flow_view` replay | Development | 1,300 |
| `flow_direction` replay | Development | 1,300 |
| `github_signin` | Development | 1,300 |
| `app_flow` round 1 | Development | 1,000 |
| `app_flow` 11 per-piece rounds | Development | 11,000 |
| `app_flow` confirmation | Development | 30,000 |
| `app_flow` ablation, 4 rounds | Development | 40,000 |
| `app_flow` stacking, 4 rounds | Development | 40,000 |
| `app_flow` swap stacking, lane A (11 rounds) | Development | 110,000 |
| `app_flow` swap stacking, lanes B and C (5 rounds each) | Lane B, Lane C | 100,000 |
| `app_flow` swap stacking, lanes B2 and C2 (combined round each) | Lane B2, Lane C2 | 20,000 |
| `app_flow` face-off | Development | 10,000 |
| `app_flow` face-off confirmation | Development | 30,000 |
| **Total** | | **398,500** |

- **About 400,000 simulated reviewers (about 4 lakh)** counted in Flagsmith's analyses, from the run sizes recorded in this file. About 25,000 more were sent in rounds that were stopped or counted nobody (see swap stacking).
- **Over 1.2 million flag requests.** The simulator evaluates flags remotely, so every flag fetch is one call to Flagsmith's identities endpoint: one per reviewer in the earlier experiments, two in every `app_flow` round (`getExperimentFlag("app_flow")`, then the identity's other flags), three when a `ui_*` piece is split as its own experiment, and eight in the combined swap rounds (six `ui_*` experiments at once). That adds up to over 1.2 million. On top of that, each reviewer tracks about 15 events, sent in batches.
- **Flagsmith Cloud's Free plan** covers up to 50,000 requests a month and up to 100,000 users in experiments ([pricing](https://www.flagsmith.com/pricing), checked 29 Nov 2026). Our runs needed about 25 times those requests (more than even the Start-Up plan's 1,000,000 a month), and the `app_flow` rounds alone used about 390,000 fresh identities. Swap stacking also ran experiments in three environments at a time, five in all. Self-hosting also let us turn on Experimentation with `EXPERIMENTATION_ENABLED`.

# flow_view experiment: results (simulated reviewers)

Run on 26 Nov 2026 in Paveen's self-hosted Flagsmith 2.295.2 (project `code-flow`, environment Production, Experimentation with the "Flagsmith database" warehouse). Numbers below are Flagsmith's own analysis, read from the experiment results endpoint (`python3 scripts/flagsmith_experiment.py status`).

**The reviewers are simulated.** Their behaviour comes from the assumptions in [`simulator/behaviour.yaml`](../simulator/behaviour.yaml) (understanding probability and decision time per variant, diff sizes sampled from 14 real flow-changing Flagsmith commits, and personas: role, experience, codebase familiarity, reading style). The model encodes our hypothesis, so this run demonstrates the experiment pipeline and Flagsmith's analysis; it is not evidence about real users.

- **Hypothesis:** reviewers understand a code change more often with an overlay flow diff plus a one-line summary than with before/after diagrams side by side.
- **Flag:** `flow_view` (multivariate): `side_by_side` (control) 34 %, `overlay` 33 %, `overlay_summary` 33 %.
- **Exposure:** `getExperimentFlag` / `get_experiment_flag("flow_view")`. **Primary metric:** "Diff understood" = occurrence of the `diff_understood` event (higher is better). Secondary: "Diff time to understand (ms)", mean value per exposure (lower is better; reviewers who never clicked "understood" count as 0, so this metric is only indicative).
- **Traffic:** 1,300 simulated reviewers with distinct personas, sent with the official Flagsmith Python SDK in three batches: `sim-persona-0001…0100`, `sim-persona-b-0001…0200`, `sim-persona-c-0001…1000`.

## Final: 1,300 reviewers

### Diff understood (primary)

| Variant | Reviewers (exposures) | Understood | Rate | Lift vs control | 95 % credible interval | Win probability |
|---|---:|---:|---:|---:|---|---:|
| side_by_side (control) | 432 | 220 | 50.9 % | | | |
| overlay | 447 | 273 | 61.1 % | +19.9 % | +5.7 % to +34.2 % | 99.7 % |
| overlay_summary | 421 | 280 | 66.5 % | +30.6 % | +15.6 % to +45.6 % | 100.0 % |

### Diff time to understand (secondary)

| Variant | Mean ms per exposure | Lift vs control | 95 % credible interval | Win probability |
|---|---:|---:|---|---:|
| side_by_side (control) | 52,466 | | | |
| overlay | 48,418 | −7.7 % | −26.6 % to +11.2 % | 78.8 % |
| overlay_summary | 41,596 | −20.7 % | −36.3 % to −5.1 % | 99.5 % |

## How the result built up

| Reviewers | Per variant (side_by_side / overlay / overlay_summary) | overlay_summary lift (understood) | Win probability |
|---:|---|---|---:|
| 100 | 24 / 41 / 35 | withheld by Flagsmith (< 50 per variant) | — |
| 300 | 94 / 111 / 95 | +37.7 % (+3.1 % to +72.2 %) | 98.4 % |
| 1,300 | 432 / 447 / 421 | +30.6 % (+15.6 % to +45.6 %) | 100.0 % |

## Reading it

- At 1,300 reviewers, `overlay_summary` beats the control on both metrics: +30.6 % more reviewers understand the change (credible interval well above zero, win probability 100.0 %) and they decide about 21 % faster (99.5 %). `overlay` also beats the control on understanding (+19.9 %, 99.7 %), but its time gain is not conclusive.
- More traffic narrowed the interval: at 300 reviewers the lift was +37.7 % with an interval from +3.1 % to +72.2 %; at 1,300 it is +30.6 % from +15.6 % to +45.6 %.
- With the first 100 reviewers only, Flagsmith withheld lift and win probability: it needs at least 50 identities and 5 conversions per variant (`RESULTS_MIN_IDENTITIES_PER_VARIANT`).
- These are simulated reviewers whose behaviour encodes the hypothesis (see the note at the top), so the run shows that the experiment, the events and Flagsmith's analysis work end to end; real reviewers are needed to test the hypothesis itself.
- **Rolled out:** on 26 Nov 2026 (16:35 UTC) the experiment was completed with `overlay_summary` as the winner; Flagsmith now serves `overlay_summary` to 100 % of identified reviewers in Production (`python3 scripts/flagsmith_experiment.py rollout --variant overlay_summary`).


# flow_direction experiment: results (simulated reviewers, long flows)

Run on 26 Nov 2026 in the same Flagsmith project and environment, after `flow_view` was rolled out to `overlay_summary` (so every reviewer saw the overlay + summary view, laid out horizontally or vertically).

**The reviewers are simulated** — the same fixed panel of 1,300 personas (`simulator/panels/default.csv`). Their behaviour for this experiment comes from the assumptions in [`simulator/experiments/flow_direction.yaml`](../simulator/experiments/flow_direction.yaml) (vertical assumed +5 points understood and −10 % median time at depth 4, slightly more per extra layer). The run demonstrates the pipeline and Flagsmith's analysis; it is not evidence about real users.

- **Hypothesis:** for long flows, a top-down layout is understood more often and faster than left-to-right.
- **Flag:** `flow_direction` (multivariate): `horizontal` (control) 50 %, `vertical` 50 %.
- **Long flow:** `flow_depth` ≥ 4 call layers in the changed neighbourhood (5 of the 14 flow-changing Flagsmith `api/` commits). Only reviewers shown a long flow are exposed (`getExperimentFlag('flow_direction')`); the simulator sampled only those 5 commits.
- **Metrics:** "Layout understood" = occurrence of `layout_understood` (primary); "Layout time to understand (ms)" = mean value per exposure (indicative only, non-converters count as 0).

## Layout understood (primary)

| Variant | Reviewers (exposures) | Understood | Rate | Lift vs control | 95 % credible interval | Win probability |
|---|---:|---:|---:|---:|---|---:|
| horizontal (control) | 648 | 394 | 60.8 % | | | |
| vertical | 652 | 437 | 67.0 % | +10.2 % | +1.2 % to +19.3 % | 98.7 % |

## Layout time to understand (secondary)

| Variant | Mean ms per exposure | Lift vs control | 95 % credible interval | Win probability |
|---|---:|---:|---|---:|
| horizontal (control) | 26,884 | | | |
| vertical | 25,431 | −5.4 % | −15.6 % to +4.8 % | 85.0 % |

## Reading it

- Vertical beats horizontal on understanding for long flows (+10.2 %, interval above zero, 98.7 % win probability). The time difference is not conclusive.
- The effect is what the simulator's assumptions put in; a real decision needs real reviewers.
- **Rolled out:** on 26 Nov 2026 (16:41 UTC) the experiment was completed with `vertical` as the winner (`python3 scripts/flagsmith_experiment.py --experiment flow_direction rollout --variant vertical`); Flagsmith now serves `vertical` to 100 % of identified reviewers. The viewer applies it to long flows only; short flows stay horizontal by design.

# Replay in the Development environment (26 Nov 2026)

After this point simulated runs belong in the **Development** environment; Production is for real reviewers. Both experiments above were replayed in Development of the same `code-flow` project with the same setup: original splits (`flow_view` 34/33/33, `flow_direction` 50/50), the same metrics, the same 1,300-reviewer panel (`simulator/panels/default.csv`, seed 7) and the same behaviour assumptions. `flow_view` was sent in the same steps (100 → 300 → 1,300). Both Development experiments are still running; nothing was rolled out there. Production was not touched.

Flagsmith assigns variants by hashing per environment, so the same reviewer can land in a different variant in Development; the splits and numbers are therefore close to Production but not identical.

## flow_view: Diff understood (primary)

| Reviewers | Environment | side_by_side (control) | overlay | overlay_summary | overlay lift (95 % CI), win prob. | overlay_summary lift (95 % CI), win prob. |
|---:|---|---:|---:|---:|---|---|
| 100 | Production | 24, 45.8 % | 41, 65.9 % | 35, 65.7 % | withheld (< 50 per variant) | withheld |
| 100 | Development | 39, 48.7 % | 28, 60.7 % | 33, 72.7 % | withheld (< 50 per variant) | withheld |
| 300 | Production | 94, 48.9 % | 111, 60.4 % | 95, 67.4 % | +23.3 % (−8.4 % to +55.0 %), 92.6 % | +37.7 % (+3.1 % to +72.2 %), 98.4 % |
| 300 | Development | 101, 52.5 % | 110, 62.7 % | 89, 68.5 % | +19.5 % (−8.7 % to +47.8 %), 91.3 % | +30.6 % (+0.0 % to +61.2 %), 97.5 % |
| 1,300 | Production | 432, 50.9 % | 447, 61.1 % | 421, 66.5 % | +19.9 % (+5.7 % to +34.2 %), 99.7 % | +30.6 % (+15.6 % to +45.6 %), 100.0 % |
| 1,300 | Development | 432, 48.4 % | 464, 62.1 % | 404, 69.8 % | +28.3 % (+12.8 % to +43.8 %), 100.0 % | +44.3 % (+27.4 % to +61.1 %), 100.0 % |

## flow_view: Diff time to understand (secondary, 1,300 reviewers)

| Environment | overlay | overlay_summary |
|---|---|---|
| Production | −7.7 % (−26.6 % to +11.2 %), 78.8 % | −20.7 % (−36.3 % to −5.1 %), 99.5 % |
| Development | −6.3 % (−26.0 % to +13.3 %), 73.6 % | −2.2 % (−22.4 % to +18.0 %), 58.4 % |

The time metric is the mean `diff_understood` value per exposure, with reviewers who never answered "understood" counted as 0. A variant with more "understood" answers therefore gets a higher mean even if each answer is faster, which is why this metric swings between runs. Treat it as indicative only.

## flow_direction (long flows, 1,300 reviewers)

| Environment | horizontal (control) | vertical | Layout understood: lift (95 % CI), win prob. | Layout time: lift (95 % CI), win prob. |
|---|---:|---:|---|---|
| Production | 648, 60.8 % | 652, 67.0 % | +10.2 % (+1.2 % to +19.3 %), 98.7 % | −5.4 % (−15.6 % to +4.8 %), 85.0 % |
| Development | 637, 60.1 % | 663, 68.6 % | +14.1 % (+4.8 % to +23.5 %), 99.9 % | −4.2 % (−14.5 % to +6.1 %), 78.8 % |

## Reading it

- Both replays reach the same conclusions as Production on the primary metrics: `overlay_summary` beats `side_by_side` on understanding, and `vertical` beats `horizontal` on long flows, with credible intervals above zero and win probabilities of 99.9–100 %.
- The exact percentages differ because Flagsmith's per-environment hashing put some reviewers in different variants, which changes their sampled outcomes. The secondary time metrics are inconclusive in Development.
- These are simulated reviewers whose behaviour encodes the hypotheses; agreement between the two runs shows that the pipeline and Flagsmith's analysis are consistent, not that real users behave this way.

On 2026-11-27, the `sync_mode` experiment ran in Development and compared a manual button, per-repo auto-sync, and global auto-sync. Auto-sync was dropped from scope to keep code-flow focused. The manual **Check for new commits** button stays.

# github_signin experiment: results (simulated visitors)

Run on 28 Nov 2026 in Paveen's self-hosted Flagsmith 2.295.2, project `code-flow`, environment **Development**, at commit `2e4fd71` (the Sign in with GitHub merge). Production was not touched. Numbers in the first table are Flagsmith's own analysis (`python3 scripts/flagsmith_experiment.py --experiment github_signin status`).

**The visitors are simulated.** Their journeys come from [`simulator/experiments/github_signin.yaml`](../simulator/experiments/github_signin.yaml): the share of each role who came for a private repository, and the chance of getting through each step. Those numbers are our guesses, so this run tests the setup and Flagsmith's analysis, not real users.

- **Hypothesis:** more visitors finish an import when they can sign in with GitHub and pick any repository they allow, including private ones, than when they can only paste a public URL.
- **Flag:** `github_signin` (multivariate): `url_import` (control) 50 %, `github_signin` 50 %.
- **Exposure:** `getExperimentFlag("github_signin")` on the landing page.
- **Metrics:**
  - Import completed: occurrence of `import_completed`. This is the goal, and higher is better.
  - Time to first flow (ms): mean `first_flow_viewed` value per exposure. Lower is better. This is the guardrail.
  - Import abandoned: occurrence of `import_abandoned`. Lower is better.
- **Traffic:** the same 1,300-persona panel as the other experiments (`simulator/panels/default.csv`), sent with `make simulate-signin`.

## Flagsmith's results (1,300 visitors)

| Metric | url_import (control), 635 | github_signin, 665 | Lift (95 % CI) | Win probability |
|---|---:|---:|---|---:|
| Import completed | 331, 52.1 % | 414, 62.3 % | +19.4 % (+8.1 % to +30.8 %) | 100.0 % |
| Time to first flow (ms), mean per exposure | 24,566 | 56,416 | +129.7 % (+105.5 % to +153.8 %) | 0.0 % |
| Import abandoned | 140, 22.0 % | 169, 25.4 % | +15.3 % (−7.3 % to +37.9 %) | 9.3 % |

Win probability is the chance that `github_signin` is better than the control. For time and abandonment, better means lower.

## The journey, step by step

These counts come from the simulator's own summary of the same run.

| Event | url_import | github_signin |
|---|---:|---:|
| import_started | 471 | 583 |
| signin_started | 0 | 518 |
| signin_completed | 0 | 478 |
| app_installed | 0 | 413 |
| repo_selected | 0 | 394 |
| import_completed | 331 | 414 |
| import_abandoned | 140 | 169 |
| Median time to first flow, visitors who saw one | 45,246 ms | 90,572 ms |

The offline rehearsal (`make simulate-signin-dry-run`) split the panel 676 / 624 and gave 47.6 % against 65.1 % completion. The live split differs because Flagsmith assigns variants with its own hashing.

## Reading it

- **Sign-in gets more visitors to a finished import:** +19.4 %, with the whole interval above zero. The gain comes from visitors who came for a private repository, which a public URL can't reach.
- **It takes about twice as long:** visitors who saw a flow waited about 91 s with sign-in and 47 s without (mean, derived from Flagsmith's per-exposure numbers). The extra time is the trip to GitHub to authorize and choose repositories. Flagsmith's +129.7 % is larger than that because visitors with no flow count as 0, and sign-in has more visitors with a flow. The guardrail fails, as expected when we planned it.
- **Abandonment is not conclusive:** the interval spans zero. Sign-in brings more visitors into the journey (583 against 471 started an import), and about the same share of those who start leave without finishing (29.0 % against 29.7 %). So the higher count reflects more starts, not a worse journey. The simulator's assumptions never made abandonment fall; the setup doc now says so.
- **Decision:** completed in Development on 28 Nov 2026 with `github_signin` rolled out at 100 % (the cached numbers above; a later refresh mixed in events from the app_flow round, whose visitors reused the same panel identities, and left the winner unchanged). Real visitors would also need the GitHub App to be set up on the hosted site first (see [GITHUB_SIGNIN.md](GITHUB_SIGNIN.md)). If the time cost matters, the obvious lever is to cut a GitHub trip, for example by letting visitors choose repositories while they authorize.

# app_flow experiment: which whole app helps reviewers finish? (simulated reviewers)

Run on 28 Nov 2026 in Paveen's self-hosted Flagsmith 2.295.2, project `code-flow`, environment **Development**. Production was not touched. Every number below is Flagsmith's own analysis (`python3 scripts/flagsmith_experiment.py --experiment <flag> --round <label> status`). How the rounds are run is in [APP_FLOW_BUILD.md](APP_FLOW_BUILD.md), "Running the rounds".

**The reviewers are simulated.** Each piece's effect on each step of the journey is one assumption in [`simulator/experiments/app_flow.yaml`](../simulator/experiments/app_flow.yaml), so these runs test the method and Flagsmith's analysis, not real users. That file also lets us check each result against the truth we assumed, which is how we spotted two early results below that needed a larger sample.

- **Hypothesis:** one of three complete designs, A Guided, B Workbench or C Canvas, gets more reviewers through the whole journey than the others.
- **Flags:** `app_flow` (multivariate): `a` (control) 34 %, `b` 33 %, `c` 33 %, plus 11 `ui_*` switches, one per piece (flow view layout, branch switch, repo details, repos, sign-in, landing, colours, font family, line spacing, font weight, buttons). Each switch follows `app_flow` by default, or is pinned to a, b or c, or split on its own.
- **Exposure:** `getExperimentFlag("app_flow")` on the landing page. In a per-piece round, the piece's own `getExperimentFlag("ui_<piece>")` exposes the visitor.
- **Main metric:** Journey completed: the reviewer answered "I understand it", then switched to a second branch and reached its flow view (`journey_completed`, higher is better). Supporting: Import completed, Diff understood, Journey clicks and Dead clicks (lower is better). Supporting metrics explain a result but never decide it.
- **Tie rule:** a round has a winner only when a flow has at least 95 % win probability against the control.

## Round 1: three whole apps (1,000 reviewers)

| Metric | a Guided (control), 342 | b Workbench, 351 | c Canvas, 305 |
|---|---:|---:|---:|
| Journey completed | 123, 36.0 % | 103, 29.3 %: −18.4 % (−36.0 % to −0.8 %), 2.0 % | 118, 38.7 %: +7.6 % (−14.0 % to +29.1 %), 75.5 % |
| Diff understood | 211, 61.7 % | 168, 47.9 %: −22.4 % (−33.1 % to −11.7 %), 0.0 % | 188, 61.6 %: −0.1 % (−12.3 % to +12.1 %), 49.4 % |
| Import completed | 266, 77.8 % | 262, 74.6 %: −4.0 % (−12.0 % to +4.0 %), 16.2 % | 237, 77.7 %: −0.1 % (−8.4 % to +8.2 %), 49.1 % |
| Journey clicks, mean per exposure | 3.8 | 3.0: −20.7 % (−38.0 % to −3.5 %), 99.1 % | 4.3: +12.5 % (−10.2 % to +35.2 %), 14.1 % |
| Dead clicks, mean per exposure | 1.2 | 1.6: +35.5 % (+18.6 % to +52.3 %), 0.0 % | 1.7: +47.7 % (+29.1 % to +66.3 %), 0.0 % |

Each cell after the control is: value, lift vs a (95 % credible interval), win probability vs a. For clicks, better means lower. At the first 500 reviewers c led on Journey completed with 92 %, short of the bar; the next 500 brought it to 75.5 %.

- **Workbench loses:** fewer reviewers finish and fewer understand the diff, both with intervals below zero. Its lower click count only reflects fewer reviewers reaching the end.
- **Guided and Canvas tie** by our rule. Canvas causes clearly more dead clicks (+47.7 %).
- So the ablation step had nothing to remove, and we moved straight to testing each piece on its own. The round was closed without a winner (`rollout --variant a` only closes it).

## Each piece on its own (11 rounds, 1,000 fresh reviewers each)

`app_flow` stayed split 34/33/33 while one `ui_*` switch at a time was split as its own experiment. Each round used new identities (`sim-stack-01` to `sim-stack-11`), and its winner was pinned before the next round.

| Round | Piece | Journey completed a / b / c | Win probability b, c vs a | Dead clicks a / b / c | Flagsmith's pick |
|---:|---|---|---|---|---|
| 1 | flow view layout | 30.2 / 30.4 / 38.8 % | 52.9 %, 98.1 % | 1.4 / 1.5 / 1.5 | c (early result, re-run with 30,000 below) |
| 2 | branch switch | 33.1 / 34.9 / 33.2 % | 68.6 %, 51.9 % | 1.5 / 1.5 / 1.4 | a |
| 3 | repo details | 32.5 / 30.3 / 35.6 % | 26.1 %, 79.2 % | 1.4 / 1.4 / 1.6 | a |
| 4 | repos | 32.2 / 35.4 / 33.4 % | 79.4 %, 63.3 % | 1.4 / 1.6 / 1.5 | a |
| 5 | sign-in | 35.2 / 35.6 / 32.2 % | 54.2 %, 20.1 % | 1.4 / 1.4 / 1.4 | a |
| 6 | landing | 35.1 / 32.5 / 31.8 % | 22.7 %, 16.6 % | 1.4 / 1.4 / 1.4 | a |
| 7 | colours | 29.1 / 38.9 / 35.0 % | 98.8 %, 93.3 % | 1.3 / 1.5 / 1.4 | b (early result, pinned back to a, see below) |
| 8 | font family | 31.9 / 34.0 / 36.4 % | 71.1 %, 87.1 % | 1.4 / 1.4 / 1.5 | a |
| 9 | line spacing | 37.3 / 29.8 / 34.6 % | 1.2 %, 23.1 % | 1.5 / 1.3 / 1.4 | a |
| 10 | font weight | 35.0 / 33.3 / 36.4 % | 32.0 %, 63.6 % | 1.4 / 1.4 / 1.5 | a |
| 11 | buttons | 38.0 / 33.3 / 31.4 % | 9.5 %, 2.5 % | 1.2 / 1.5 / 1.4 | a |

## Reading it

- **Two of the 22 comparisons crossed 95 %, and both differ from what we assumed.** In `app_flow.yaml`, the flow view layout helps a review most with a (×1.10), then c (×1.04), so c should not beat a. Colours b only makes the review about 1 % faster and changes nobody's chance of finishing, so it cannot truly win on completion. With 22 comparisons at a 95 % bar and only about 333 reviewers per variant, an early result can cross 95 % before the sample is large enough to settle it, so these two needed more data.
- **The rounds were too small for pieces this close.** The gaps we assumed between pieces are about 1 to 5 % relative. Telling those apart needs thousands of reviewers per variant, and each variant here had about 333.
- **What we did:** pinned both pieces back to the control, then re-ran the flow view layout once with enough reviewers and everything else fixed. The confirmation round is below.

## Confirmation: the flow view layout with 30,000 reviewers

Both pieces were pinned back to a until a larger sample could settle them. Then `app_flow` was set to a, so every other piece was fixed at Guided, and only `ui_flow_view_layout` was split as experiment "ui_flow_view_layout: a vs b vs c [confirm]". 30,000 fresh reviewers (`sim-confirm-1` to `sim-confirm-3`, 10,000 each, no dropped events) took 27 minutes to send.

Note: the three 10,000 sends used the same simulator seed (7), so reviewer *i* in each batch drew the same random numbers. The sample is less independent than 30,000 separate reviewers, and its intervals are likely narrower than they should be. Swap stacking later re-tested the flow view with 10,000 independent reviewers (lane A round 1: Guided 36.8 %, Canvas 35.5 %, Workbench 31.0 %), with the same order. Every run from swap stacking on gives each sender its own seed.

| Metric | a Guided (control), 10,175 | b Workbench, 9,898 | c Canvas, 9,927 |
|---|---:|---:|---:|
| Journey completed | 3,667, 36.0 % | 3,087, 31.2 %: −13.5 % (−16.8 % to −10.1 %), 0.0 % | 3,356, 33.8 %: −6.2 % (−9.7 % to −2.7 %), 0.0 % |
| Diff understood | 60.3 % | 52.9 %: −12.3 %, 0.0 % | 56.9 %: −5.6 %, 0.0 % |
| Import completed | 7,700, 75.7 % | 7,508, 75.9 %: +0.2 % (−1.3 % to +1.8 %), 61.6 % | 7,562, 76.2 %: +0.7 % (−0.9 % to +2.2 %), 79.6 % |
| Dead clicks, mean per exposure | 1.2 | 1.2: −0.7 % (−3.2 % to +1.7 %), 72.3 % | 1.2: +0.8 % (−1.7 % to +3.3 %), 25.9 % |

- **Guided's flow view is best**, 2.2 points ahead of Canvas and 4.8 ahead of Workbench, with both intervals well below zero. That matches the assumptions in `app_flow.yaml`, and it refines the 1,000-reviewer round, where the early result put Canvas first at 98.1 %. The larger sample gives the more accurate answer.
- **The sanity check passes:** Import completed happens before the flow view, so the layout can't change it, and it is level across the three versions.
- **Decision:** completed with a rolled out. `app_flow` is a and every `ui_*` piece is a in Development, so the app is Guided throughout. Production is unchanged.

## What we learned about the method

- When one round makes 22 comparisons at a 95 % bar, treat any single result from a small sample as early. Confirm a piece-level result with a round sized for the gap, for a more accurate answer, before rolling it out.
- Size each round for the smallest gap that matters. 1,000 reviewers separate whole apps that differ by 7 points (Workbench lost clearly in round 1) but not pieces that differ by 2.
- Give every round fresh identities. Flagsmith counts an identity's events in every experiment that identity is in, so reused reviewers mix rounds.

## Ablation: which pieces make the flows differ? (10,000 reviewers per round)

Paveen's method asks for an ablation before choosing a flow: keep `app_flow` split, switch one more piece off (back to the earlier UI) each round, and stop at the first round where the three flows tie. Round 1 had no clear winner between Guided and Canvas, but Workbench lost clearly, so the flows did not really tie. We ran the ablation with 10,000 fresh reviewers per round (`sim-abl-01` to `sim-abl-04`), big enough that a tie means the flows are equal and not just noise. Tie: neither b nor c has at least 95 % or at most 5 % win probability against a on Journey completed.

| Round | Pieces off (cumulative) | Journey completed a / b / c | Win probability b, c vs a | Import completed a / b / c | Dead clicks a / b / c | Result |
|---:|---|---|---|---|---|---|
| 1 | flow view | 34.0 / 30.6 / 29.8 % | 0.1 %, 0.0 % | 76.2 / 72.4 / 72.6 % | 1.2 / 1.6 / 1.5 | a ahead |
| 2 | + branch switch | 33.0 / 30.9 / 29.9 % | 2.6 %, 0.2 % | 74.7 / 73.3 / 72.8 % | 1.2 / 1.6 / 1.5 | a ahead |
| 3 | + repo details | 32.5 / 30.7 / 29.2 % | 4.4 %, 0.1 % | 75.4 / 72.9 / 69.7 % | 1.2 / 1.6 / 1.4 | a ahead |
| 4 | + repos | 31.2 / 30.7 / 30.3 % | 32.3 %, 20.7 % | 74.5 / 73.2 / 70.8 % | 1.2 / 1.6 / 1.5 | **tie** |

Round 4 in full: b −1.6 % (−8.7 % to +5.4 %), c −2.9 % (−9.9 % to +4.1 %). Each round was closed with `rollout --variant a`, which only closes it.

- **The baseline is four pieces off:** the flow view, the branch switch, repo details and the repos page. Guided's lead over Workbench and Canvas lives in those pieces, all of them after sign-in.
- **Guided still causes fewer dead clicks in every round** (1.2 against 1.4 to 1.6), so the pieces still on (landing, sign-in, buttons, fonts, colours) differ there, but not in how many reviewers finish.

## Stacking on the baseline (10,000 reviewers per round)

Starting from the baseline (those four pieces off, `app_flow` split, the other seven pieces following the flow), each removed piece was added back as its own a/b/c experiment, biggest gap first, and the winner was pinned before the next round (`sim-bstack-01` to `sim-bstack-04`).

| Round | Piece added back | Journey completed a / b / c | Win probability b, c vs a | Import completed a / b / c | Dead clicks a / b / c | Winner |
|---:|---|---|---|---|---|---|
| 1 | flow view | 33.3 / 30.3 / 31.8 % | 0.2 %, 8.0 % | 72.7 / 72.9 / 72.0 % | 1.5 / 1.4 / 1.5 | a |
| 2 | branch switch | 33.7 / 33.6 / 34.9 % | 45.1 %, 84.2 % | 72.0 / 73.1 / 73.4 % | 1.4 / 1.4 / 1.5 | a |
| 3 | repos | 33.7 / 33.2 / 34.8 % | 32.3 %, 82.2 % | 73.1 / 72.1 / 73.2 % | 1.4 / 1.5 / 1.4 | a |
| 4 | repo details | 34.8 / 33.0 / 34.9 % | 5.3 %, 53.2 % | 75.7 / 71.9 / 73.9 % | 1.4 / 1.4 / 1.5 | a |

Closest calls: round 2 c +3.5 % (−3.3 % to +10.4 %), round 3 c +3.2 % (−3.6 % to +10.1 %), round 4 b −5.2 % (−11.5 % to +1.1 %).

- **Guided's flow view wins for the third time** (round 1 of stacking, the 30,000-reviewer check, and its share of the ablation gap). Workbench's is clearly worse.
- **No Workbench or Canvas piece reached 95 %**, so Guided's version stays for the branch switch, the repos page and repo details. Our model does give Canvas's branch switch a very small edge (about 2 % at that step, under a point on completion), which fits round 2's +3.5 % but is too small for 10,000 reviewers to confirm.

## Swap stacking in three parallel lanes (29 Nov, 10,000 reviewers per round)

The stacking above kept `app_flow` split, so each piece's result was an average over all three flows. Swap stacking tests each piece inside one fixed flow. Take a whole flow as the baseline. For one piece at a time, give a third of the reviewers the baseline's own piece and a third each the other two flows' versions of that piece inside the baseline. A swap replaces the baseline's piece only when Flagsmith gives it at least a 95 % chance to beat the baseline's own on Journey completed. Then go on to the next piece. After all 11 pieces, the baseline has turned into the best mixed flow it can reach.

We ran it three times, with Guided, Workbench and Canvas each as the baseline, **at the same time**, each in its own Flagsmith environment:

| Lane | Flagsmith environment | Baseline | Control in every round |
|---|---|---|---|
| A | Development | Guided | a |
| B | Lane B, then Lane B2 (copies of Development) | Workbench | b |
| C | Lane C, then Lane C2 (copies of Development) | Canvas | c |

A Flagsmith environment has its own flag states, identities, experiments and analysis, so the lanes could not mix: lane B's experiments only ever saw lane B's reviewers. `ui_<piece>=split:b` plus `--control b` make Flagsmith's own analysis compare against the lane's baseline (PR #12). Every round used new identities and its own simulator seed. With three lanes sending at once a round took about 15 minutes instead of 10, but three rounds finished together, so the whole run took about half as long as one lane after another.

**What went wrong on the way, and how it was fixed.** Lanes B and C were copied from Development while lane A's sign-in round was running. The copy took that experiment's traffic rule with it, as a system segment that Flagsmith only lets its own experiment change. So in lanes B and C the sign-in screen stayed a random a/b/c mix: round 6 (sign-in) counted no reviewers there, and in rounds 1 to 5 every reviewer saw a random sign-in. That mix is independent of the piece being tested, so rounds 1 to 5 stay fair, only a little noisier. Rounds 6 to 11 for B and C moved to clean copies made once nothing was running (Lane B2 and Lane C2, carrying the round 1 to 5 pins). To save time, those six pieces ran as **one combined round per lane**: all six split at once, each as its own Flagsmith experiment, on one batch of 10,000 reviewers. Each piece is split independently of the others, so each comparison stays fair. Lesson: never copy an environment while an experiment is running in it.

### Lane A: Guided as the baseline (Development)

| Round | Piece | Journey completed: own / Workbench's / Canvas's | Win probability vs own | Pinned |
|---:|---|---|---|---|
| 1 | flow view | 36.8 / 31.0 / 35.5 % | 0.0 %, 13.0 % | Guided |
| 2 | branch switch | 35.7 / 36.4 / 36.5 % | 72.5 %, 75.7 % | Guided |
| 3 | repos | 35.8 / 35.3 / 36.3 % | 34.4 %, 65.6 % | Guided |
| 4 | repo details | 36.4 / 34.2 / 37.3 % | 2.3 %, 77.2 % | Guided |
| 5 | landing | 36.2 / 34.5 / 33.6 % | 6.3 %, 1.1 % | Guided |
| 6 | sign-in | 36.0 / **38.9** / 36.8 % | **99.0 %**, 73.8 % | **Workbench** |
| 7 | colours | 36.5 / 36.4 / 37.7 % | 47.9 %, 84.9 % | Guided |
| 8 | buttons | 36.2 / 37.7 / 36.8 % | 88.7 %, 70.0 % | Guided |
| 9 | font family | 36.4 / 36.7 / 37.8 % | 59.4 %, 86.7 % | Guided |
| 10 | font weight | 35.7 / 36.3 / 36.2 % | 69.6 %, 65.8 % | Guided |
| 11 | line spacing | 36.9 / 38.2 / 36.6 % | 86.3 %, 41.0 % | Guided |

Workbench's sign-in won with +8.0 % (+1.3 % to +14.8 %): it has the fewest clicks of the three.

### Lane B: Workbench as the baseline

| Round | Piece | Journey completed: own / Guided's / Canvas's | Win probability vs own | Pinned |
|---:|---|---|---|---|
| 1 | flow view | 28.8 / **35.1** / 31.1 % | **100.0 %**, 97.6 % | **Guided** |
| 2 | branch switch | 33.1 / 34.5 / 34.7 % | 89.2 %, 90.8 % | Workbench |
| 3 | repos | 34.2 / 35.0 / 32.8 % | 74.7 %, 10.6 % | Workbench |
| 4 | repo details | 34.3 / 35.8 / 35.2 % | 89.7 %, 77.5 % | Workbench |
| 5 | landing | 34.4 / 34.2 / 31.4 % | 40.8 %, 0.3 % | Workbench |
| 6–11 (B2, combined) | sign-in | 33.7 / 34.1 / 35.6 % | 62.7 %, 94.0 % | Workbench |
| | colours | 34.8 / 35.0 / 33.4 % | 54.3 %, 11.2 % | Workbench |
| | buttons | 34.8 / 34.7 / 33.8 % | 48.6 %, 18.6 % | Workbench |
| | font family | 35.0 / 34.5 / 33.7 % | 33.7 %, 12.0 % | Workbench |
| | font weight | 35.9 / 33.9 / 33.4 % | 4.2 %, 1.1 % | Workbench |
| | line spacing | 34.7 / 34.4 / 34.1 % | 39.1 %, 31.0 % | Workbench |

In round 1 both swaps beat Workbench's flow view; Guided's (+21.9 %, +13.3 % to +30.5 %) was the larger. After it was pinned, Workbench's completion rose from 28.8 % to about 34 %.

### Lane C: Canvas as the baseline

| Round | Piece | Journey completed: own / Guided's / Workbench's | Win probability vs own | Pinned |
|---:|---|---|---|---|
| 1 | flow view | 32.5 / **35.1** / 30.8 % | **98.6 %**, 6.7 % | **Guided** |
| 2 | branch switch | 34.7 / 32.7 / 33.7 % | 3.6 %, 18.1 % | Canvas |
| 3 | repos | 34.2 / 34.6 / 35.7 % | 62.6 %, 89.9 % | Canvas |
| 4 | repo details | 34.9 / 34.8 / 33.4 % | 46.8 %, 10.5 % | Canvas |
| 5 | landing | 33.2 / **36.8** / 35.9 % | **99.8 %**, 98.8 % | **Guided** |
| 6–11 (C2, combined) | sign-in | 36.1 / 36.4 / **38.4** % | 58.6 %, **96.6 %** | **Workbench** |
| | colours | 37.5 / 36.5 / 36.9 % | 20.0 %, 32.1 % | Canvas |
| | buttons | 36.8 / 37.5 / 36.7 % | 72.8 %, 47.2 % | Canvas |
| | font family | 36.4 / 37.4 / 37.1 % | 79.0 %, 72.1 % | Canvas |
| | font weight | 37.0 / 36.0 / 38.0 % | 19.3 %, 79.8 % | Canvas |
| | line spacing | 36.7 / 38.0 / 36.2 % | 87.5 %, 35.0 % | Canvas |

### The three mixed flows

- **Mix A:** Guided, with Workbench's sign-in.
- **Mix B:** Workbench, with Guided's flow view.
- **Mix C:** Canvas, with Guided's flow view, Guided's landing and Workbench's sign-in.

Two pieces won across lanes: Guided's flow view (lanes B and C, and it held in A) and Workbench's sign-in (lanes A and C; 94.0 % in B). No colour, font or button swap reached 95 % in any lane.

### Face-off: the three mixed flows head to head

`app_flow` split 34/33/33 in Development, with every `ui_*` piece set to `map:a=<lane A pin>,b=<lane B pin>,c=<lane C pin>`, so a, b and c each served one lane's mixed flow (PR #12).

**10,000 reviewers** (`sim-faceoff-01`), exposures 3,376 / 3,312 / 3,312:

| Metric | Mix A (control) | Mix B | Mix C |
|---|---:|---:|---:|
| Journey completed | 35.7 % | 35.1 %: −1.7 % (−8.1 % to +4.7 %), 30.0 % | 37.9 %: +6.1 % (−0.6 % to +12.7 %), 96.3 % |
| Import completed | 79.0 % | 74.7 %: −5.5 % (−8.0 % to −3.0 %), 0.0 % | 77.4 %: −2.1 % (−4.6 % to +0.4 %), 5.0 % |
| Diff understood | 60.8 % | 58.1 %, 1.0 % | 60.2 %, 31.4 % |
| Journey clicks | 3.4 | 3.6 (+5.4 %) | 3.8 (+10.1 %, +3.1 % to +17.1 %) |
| Dead clicks | 1.2 | 1.6 (+32.2 %) | 1.5 (+21.9 %, +17.1 % to +26.7 %) |

Mix C cleared 95 % only just, and its interval still touched zero, so following our own lesson we confirmed it with a larger sample.

**30,000 reviewers** (`sim-faceoff-c1` to `c3`, three senders with their own seeds, no dropped events), exposures 10,234 / 9,896 / 9,870:

| Metric | Mix A (control) | Mix B | Mix C |
|---|---:|---:|---:|
| Journey completed | 37.0 % | 32.5 %: −12.2 % (−15.6 % to −8.9 %), 0.0 % | 36.9 %: −0.2 % (−3.8 % to +3.4 %), 45.6 % |
| Import completed | 78.1 % | 73.2 %: −6.3 % (−7.7 % to −4.8 %), 0.0 % | 77.4 %: −1.0 % (−2.4 % to +0.5 %), 9.8 % |
| Diff understood | 61.8 % | 55.5 %: −10.2 % (−12.3 % to −8.1 %), 0.0 % | 60.3 %: −2.5 % (−4.6 % to −0.3 %), 1.2 % |
| Journey clicks | 3.6 | 3.4 (−5.7 %) | 3.7 (+3.7 %, −0.1 % to +7.5 %) |
| Dead clicks | 1.2 | 1.7 (+32.4 %) | 1.5 (+24.1 %, +21.3 % to +26.9 %) |

- **With three times the sample, Mix A and Mix C finish level** (37.0 % and 36.9 %). The larger sample gives the more accurate answer: Mix C's lead in the 10,000-reviewer round was an early result.
- **Mix A is ahead where they differ:** more reviewers understand the diff, fewer dead clicks, and slightly more finished imports. Mix B trails on everything except total clicks.
- **The swap that mattered is Workbench's sign-in.** It joined Guided in lane A and Canvas in lane C, and it is the one piece in the final pick that is not Guided's.

## Decision

Best of three, ablation and stacking landed on Guided. Swap stacking then asked whether Guided could be improved with the other flows' pieces, and whether a Workbench or Canvas base with the best pieces could catch up. Run three ways in parallel, it found one improvement, Workbench's sign-in, and the face-off confirmed with 30,000 reviewers that the mixed Guided is the strongest overall. **The pick is Mix A: Guided with Workbench's sign-in.** Development is pinned to it: `app_flow` a, `ui_signin_layout` b and every other `ui_*` piece a.
