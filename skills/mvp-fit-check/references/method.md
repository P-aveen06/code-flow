# Experiment method

## Assignment and decisions

The unit is one eligible visitor with one stable assignment and a fixed conversion window. The exposure denominator counts unique eligible identities. The numerator counts those who complete the agreed journey within that window. Steps and supporting metrics explain the outcome. They never decide the comparative winner. A 34/33/33 split assigns 34% to the specified control (A by default) and 33% to each treatment.

| Phase | Comparison | Default sample per round |
| --- | --- | ---: |
| Bundle | Pure A, B and C flows | 1,000 |
| Confirm | Same flows, fresh identities | 10,000, then 30,000 if still unresolved |
| Ablate | All arms revert the next piece to today's version | 10,000 |
| Swap | One lane's current mix versus the two alternate versions of one piece | 10,000 |
| Face-off | Each lane's frozen mix | 30,000 |

Bundle, confirmation and face-off select the point-estimate leader only when it has at least 95% probability of beating the runner-up and, if different, the designated control. Ablation checks the direction, probability and practical size of the original leader–runner-up gap. A reversal or loss of qualification ends ablation. In a swap, compare the point-estimate leader directly against that lane's own version. If both treatments qualify, the higher observed completion wins the exploratory pin. An inconclusive comparison retains control. A tie means the evidence did not separate the contenders. Establishing practical equivalence would require a separate margin and test.

Set `live` eligibility, completion, conversion window, minimum meaningful absolute lift and sample sizes in the config before the bundle. The table gives live minimums. Raise sizes for the gap that matters and keep both planned confirmation sizes strictly increasing. A live leader must clear the configured lift and the probability threshold against each required comparator. Choose an ablation and swap order before enrollment. Check exposure and telemetry health during collection. Read conversion and make decisions after finalization. Finalization checks total exposure, all three arms and significant allocation mismatch (chi-square, p < 0.001). Investigate mismatches before using that cohort. Fresh confirmation cohorts refine early estimates, and each remains visible in the report. Keep the app build, eligibility and outcome definition stable. Avoid pooling independent confirmation looks without a preplanned analysis.

## Ablation and swap-stacking

Start ablation from the most recent qualified bundle and fix its leader/runner-up pair as the gap to track. In a predeclared order, put one additional piece at `today` for all arms. Compare the signed percentage-point gap against the preceding round. Positive shrinkage identifies a candidate contributor in that preceding mix. It can depend on prior removals and cohort differences. A gap that loses qualification leaves remaining pieces untested by ablation. A bundle tie skips ablation entirely.

Restart swap-stacking from the original flows, one lane each. In each lane, use the current pinned choices, leave the piece under test at that lane's own version for control, and offer two versions for that piece only. Record a qualified treatment before running the next piece. A tie keeps the existing choice. A lane advances sequentially, and separate lane environments can run concurrently. Route distinct participants to the lanes when using live traffic.

A 95% threshold for each of many exploratory tests does not provide a family-wide 95% guarantee. Check the size and plausibility of individual changes, including whether an upstream metric could reasonably move. Use the independent face-off to assess the complete frozen mixes. Use a targeted confirmation when an individual pin matters independently or breaks a guardrail.

## Estimation and verdict

Local estimates use a `Beta(1 + completions, 1 + noncompletions)` posterior. Draw 20,000 seeded pairs for the probability of beating a comparator. The target is a fixed probability threshold evaluated with the same posterior. The local 95% lift interval approximates the interval on the absolute rate difference with a normal approximation and scales it by the observed control rate. Relative lift is undefined at a zero control rate. Flagsmith native estimates appear when available for comparisons to its control. Other pairwise and absolute target probabilities use the local method.

For each step, drop-off is `(entered - passed) / entered`. The first step's denominator is exposure. Each next step's denominator is the previous step's passed count. Capture ordered events and reconcile them before interpreting any guardrail.

- **Fit** requires a distinct, selected face-off winner, at least 30,000 exposures and the planned sample and allocation, at least 95% probability of meeting the completion target, and measured drop-off within limit at every step. A smaller rehearsal can exercise the workflow. Any simulated verdict is conditional on its inputs.
- **Close** means the evaluated mix meets the completion target on point estimate, and at least one remaining condition is unresolved or fails. Name any failing or unmeasured step and disclose an inconclusive comparison.
- **Not yet** means the selected mix, or retained control if the face-off is inconclusive, has a point estimate below the target. Consult the observed ablation changes for candidate pieces to investigate.
- **Pending** means the fit assessment is waiting for a finalized face-off with usable completion evidence. An older live record without the locked collection and window checks may need a fresh run.

Example with recorded **simulated** results. In code-flow's bundle, Canvas led Guided by 2.7 percentage points and had a 75.5% chance of beating it. The team retained Guided as control. A separate flow-view layout confirmation with fresh simulated reviewers later put Guided at 36.0% and Canvas at 33.8% in that controlled piece comparison. The confirmation evaluated the layout in a fixed mix. [Published experiment results](https://github.com/P-aveen06/code-flow/blob/main/docs/experiment-results.md#app_flow-experiment-which-whole-app-helps-reviewers-finish-simulated-reviewers)
