# Simulation assumptions

Use simulation to exercise cohort assignment, instrumentation, report generation, and the sensitivity of a design hypothesis. Simulated outcomes follow the input assumptions. An app's MVP readiness requires observed eligible traffic.

In `fitcheck.yaml`, each journey step supplies a conditional probability of passing. Optional `median_ms` and `sigma` describe a lognormal time, while `clicks` and `dead_clicks` describe interactions in that step. The simulator stops after the first failure, emits a step event on each pass, and emits the configured completion event after all steps pass. URLs and route names can be mapped to these step IDs in the app. Model a returning visit as a step within the agreed follow-up window.

Each piece has `today`, `a`, `b` and `c`. Use `{}` for unchanged assumptions. An effect can multiply `probability`, `duration` and `dead_click_rate`. Multiply effects from all active pieces, including applicable `all` and step-specific effects, then cap pass probability at 1. Keep labels, metrics, and ranges tied to the proposed implementation.

Start with today's observed data when available and record its source locally. Otherwise agree on plausible ranges. For a sensitivity check, set treatment effects to 1 in a separate config and run directory. Test whether conclusions depend on one optimistic multiplier, whether the final mixed design has plausible interactions, and whether step-level changes move only downstream outcomes.

Dry runs hash identities into a sticky arm using the planned weights. For each identity the seed makes the simulated journey repeatable. Remote simulation reads the arm from Flagsmith. Each round uses new identities so its events stay scoped to a single experiment. The local JSONL record keeps unique exposure, step, and completion counts and diagnostic totals, which suffice to reproduce the local estimates. Review the cohort metadata before attributing any differences to a treatment.
