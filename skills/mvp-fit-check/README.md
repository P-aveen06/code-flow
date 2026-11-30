# MVP Fit Check

A downloadable skill for Codex and Claude Code. Compare three versions of your app's main journey, confirm close results, reset pieces to see what moves the gap, and test swaps in isolated Flagsmith environments. A fresh face-off produces a report with the best-supported mix and its status against your MVP bar.

## Install

Run from the app repository. Replace `AGENT_SKILLS` with `.claude/skills` for Claude Code. Codex uses `.agents/skills`. The per-user equivalents are `~/.agents/skills` and `~/.claude/skills`. This command installs the skill from the published main branch. [Codex skill paths](https://developers.openai.com/api/reference/cli) · [Claude Code skill paths](https://code.claude.com/docs/en/skills)

```sh
AGENT_SKILLS=.agents/skills
mkdir -p "$AGENT_SKILLS"
curl -fsSL https://github.com/P-aveen06/code-flow/archive/refs/heads/main.tar.gz |
  tar -xz -C "$AGENT_SKILLS" --strip-components=2 code-flow-main/skills/mvp-fit-check
```

From a local code-flow checkout, copy this entire `mvp-fit-check` directory into the chosen skills directory. If you have the standalone zip, extract it into that directory. It already contains the top-level `mvp-fit-check/` folder.

Start a new session and ask:

> Use mvp-fit-check to map our activation journey and rehearse the experiment offline. Show me the proposed exposure, success event and MVP bar before running it.

## Rehearse without credentials

Set `SKILL` to the installed folder. Run from the app repository with Python 3.10 or newer.

```sh
SKILL="$PWD/.agents/skills/mvp-fit-check"
python3 -m venv .venv-fitcheck
. .venv-fitcheck/bin/activate
python -m pip install -r "$SKILL/scripts/requirements.txt"

FITCHECK="$SKILL/scripts/fitcheck.py"
CONFIG="$SKILL/examples/code-flow.yaml"
RUN_DIR=".runs/code-flow-rehearsal"

python "$FITCHECK" budget --dry-run --config "$CONFIG" --n 2000
python "$FITCHECK" run --phase all --n 2000 --dry-run --config "$CONFIG" --run-dir "$RUN_DIR"
python "$FITCHECK" report --dry-run --config "$CONFIG" --run-dir "$RUN_DIR"
```

Open `mvp-fit-report.md` in the app repository. The rehearsal uses 2,000 visitors per round to verify the workflow. Fit requires an adequately sampled face-off (at least 30,000 visitors). The example combines recorded code-flow context with a new simulated rehearsal. Its verdict describes the assumptions in that run. Use a fresh run directory to repeat it or compare different assumptions. Add your venv, run directory and credential file to your local ignore rules.

For your own app, start with `python "$FITCHECK" init --dry-run`, edit `fitcheck.yaml`, and follow [the skill](SKILL.md). For live experiments see [Flagsmith setup](references/flagsmith-setup.md) and [app wiring](references/wiring.md). [Method and evidence rules](references/method.md)
