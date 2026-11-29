# MVP Fit Check evaluations

MVP Fit Check encodes the team's experiment process. The task evals check intake, phase decisions, evidence boundaries and recovery. Trigger prompts check discovery separately. This folder and evaluation results stay outside the downloadable skill. No model benchmark has been recorded here.

## Compare task outputs

1. Use `evals.json`. Run each `prompt` in a fresh session and scratch directory with the same model, tool permissions and raw task inputs across all conditions. Keep the cases offline and use only dummy credentials. Give the runner the prompt and its `files`, and keep `expected_output` and `expectations` with the grader.
2. Run three conditions. Install only the updated skill for `with_skill`. For `old_skill`, install the previous revision from a saved copy or export it from version control. For `without_skill`, remove the skill from discovery and from the runner's accessible files. Use identical prompts in all three conditions, without adding reminders or hints to one condition.
3. Save the final answer, artifacts and tool trace. Replace version and condition labels with randomized labels and shuffle each batch before grading. Keep the mapping separately. Have a reviewer score each expectation pass or fail with evidence from the answer or trace. Compare updated vs. baseline and updated vs. previous revision before revealing the mapping.
4. Repeat after a model, agent harness or skill change. Record date, exact model and harness versions, skill revisions, repeat count, per-case outcomes, assertions passed over total and fully passing cases over total. Keep timing and token counts if available. Preserve previous measurements to show regressions.

## Run with Anthropic skill-creator

In Claude Code, Claude.ai or Cowork with Anthropic's skill-creator enabled, ask it to benchmark the skill using the absolute path to this `evals.json`. Give it the two versioned skill paths, request the no-skill baseline as a third condition, and ask it to use the blind comparator. Point its workspace at a separate scratch directory. Use the file's `expectations` as grading assertions and retain grading and benchmark outputs there. [Anthropic evaluation workflow](https://github.com/anthropics/skills/tree/main/skills/skill-creator)

## Measure triggering separately

Install the candidate skill normally and submit each `query` in `triggers.json` verbatim in a fresh session. Avoid explicit invocation. Record skill activation or a `SKILL.md` load from the trace, compare against `should_trigger`, and tally missed positives and false positives separately. Repeat each query three times and record both raw activations and the majority result. Use a test workspace without credentials or remote write access.

Anthropic's Claude Code helper can run the trigger prompts from a disposable project without a second installed copy of the target skill. Set `CREATOR` to Anthropic's skill-creator directory and `REPO` to this checkout. Run from the disposable project root with Claude CLI configured for the model being tested.

```sh
python "$CREATOR/scripts/run_eval.py" \
  --eval-set "$REPO/skills/mvp-fit-check-evals/triggers.json" \
  --skill-path "$REPO/skills/mvp-fit-check" \
  --runs-per-query 3 > triggers-results.json
```

Keep trigger rates separate from task pass rates. Use fresh prompts to confirm any description tuned on this set. [Anthropic article](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)
