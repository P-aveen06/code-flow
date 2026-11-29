# Wire the app to the fit check

Preserve existing routes, authorization, and telemetry. Use the app's existing Flagsmith SDK. For native Experimentation use an SDK that supports experiment exposures, and enable its event pipeline. [Flagsmith SDK requirements and wiring](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent)

## Shared flag and event contract

| Key | Meaning |
| --- | --- |
| `<prefix>_plan` | Enabled while accepting new eligible exposures. String JSON with `round` (unique cohort ID), `experiment` (boolean), and `arms` (A/B/C mapped to the complete version map for every piece). |
| `<prefix>_flow` | Sticky assignment to `a`, `b`, or `c` using the eligible visitor's stable ID. In a swap, these arm keys represent versions of the single piece under test. |
| `ui_<prefix>_<piece>` | Enabled value `flow` follows `arms[arm][piece]`. Explicit `today`, `a`, `b` or `c` selects that implementation. A disabled piece resolves to `today`. |
| `<prefix>_step_<step>` | Record unique passage of a configured step, from the same enrolled identity, within the conversion window. |
| `journey_completed` or `success_event` | Record unique completion after the configured final step and completion condition. |

A disabled plan means new visitors see today's experience. Render today's existing app if evaluation is unavailable, the assignment is invalid, the plan is malformed, or the visitor is excluded. Record no experiment events for these paths or manual previews. The full plan describes every arm's expected mix. If an evaluated override disagrees with it, skip enrollment and investigate targeting, stale cached flags, or a mismatched environment.

In an app-owned durable store, reserve one eligible enrollment per identity for this fit check. Persist the cohort ID, assigned arm, resolved mix, exposure time and expiry. Keep the assignment across navigation, repeat visits and sign-in redirects. Keep a stable pseudonymous identifier across the full window and account transitions, and avoid personal identifiers in Flagsmith. A returning participant already enrolled in a previous cohort stays out of new rounds. If the same user can reach several swap lanes, choose a lane before exposing them and persist that choice. The base environment receives the face-off. Enrollment closes before draining conversion events, so already enrolled users keep their assigned versions while their window is open.

Emit one exposure at the moment the validated variant enters the journey. With native Experimentation this is the SDK exposure event. If using app telemetry, save the enrollment as the authoritative exposure. Count each step and completion at most once per enrolled visitor. Record passage after the action succeeds. The logging site should handle replays and retries idempotently. Decide how to join events across an auth redirect or a later return before starting enrollment. Pause the run if the telemetry contract breaks.

## JavaScript or TypeScript

The following uses the browser SDK and names from the template. Replace the prefix, entry point and piece list from your config. Call the SDK after verifying eligibility and checking the app's existing enrollment store. Persist the return value before rendering it, with a guard against duplicate enrollment.

```ts
import flagsmith from "@flagsmith/flagsmith";

const prefix = "activation_fit";
const pieces = ["onboarding", "sign_in_placement"];
const arms = ["a", "b", "c"] as const;
type Arm = (typeof arms)[number];
const versions = ["today", ...arms] as const;
type Version = (typeof versions)[number];

export async function startFlagsmith(environmentID: string, identity: string) {
  await flagsmith.init({ environmentID, identity, enableEvents: true });
  // For self-hosting, supply the API and events URLs using app configuration.
}

export function resolveEnrollment() {
  const flags = flagsmith.getAllFlags();
  const gate = flags[`${prefix}_plan`];
  const flow = flags[`${prefix}_flow`];
  const arm = arms.find((value) => flow?.enabled && flow.value === value);
  if (!gate?.enabled || typeof gate.value !== "string" || !arm) return null;

  let decoded: unknown;
  try {
    decoded = JSON.parse(gate.value);
  } catch {
    return null;
  }
  if (!decoded || typeof decoded !== "object") return null;
  const plan = decoded as {
    round?: unknown;
    experiment?: boolean;
    arms?: Partial<Record<Arm, Record<string, unknown>>>;
  };
  if (typeof plan.round !== "string" || typeof plan.experiment !== "boolean") return null;

  const mix: Record<string, Version> = {};
  for (const piece of pieces) {
    const flag = flags[`ui_${prefix}_${piece}`];
    const expected = plan.arms?.[arm]?.[piece];
    const raw = !flag ? undefined : !flag.enabled ? "today" :
      flag.value === "flow" ? expected : flag.value;
    const version = versions.find((value) => value === raw && value === expected);
    if (version === undefined) return null;
    mix[piece] = version;
  }

  if (plan.experiment) {
    if (!flow.experiment?.inExperiment) return null;
    flagsmith.getExperimentFlag(`${prefix}_flow`); // Records one exposure.
  }
  return { cohort: plan.round, arm, mix, native: plan.experiment };
}
```

Render components from a reviewed registry of implementations keyed by `mix[piece]`. At the point of an actual transition send, for example, `flagsmith.trackEvent("activation_fit_step_sign_in")`. Send `flagsmith.trackEvent("journey_completed")` at the verified success boundary, for a native enrollment. Keep the SDK identity consistent with the exposure and use the SDK's event flush mechanism for short-lived pages or CLIs.

## Python

The Python SDK can evaluate one snapshot and emit the exposure from its metadata. This avoids a second flag fetch after validating the plan. The app should parse the plan and resolve each piece with the shared contract above before sending exposure. Store the enrollment and deduplicate successful transitions within your app.

```python
from flagsmith import Flagsmith
from flagsmith.analytics import EventProcessorConfig

sdk = Flagsmith(
    environment_key=env_key,
    api_url=api_url,
    enable_events=True,
    event_processor_config=EventProcessorConfig(events_api_url=events_url),
)

# Run once at entry for an eligible visitor. Read the plan and piece flags from
# this same snapshot, then apply the checks in the shared contract.
flags = sdk.get_identity_flags(identity)
flow = flags.get_flag(f"{prefix}_flow")
if validated_active_native_plan and flow.enabled and flow.value in ("a", "b", "c"):
    experiment = getattr(flow, "experiment", None)
    variant = getattr(flow, "variant", None)
    if experiment and experiment.in_experiment and variant:
        sdk.track_exposure_event(
            f"{prefix}_flow",
            identity,
            variant,
            metadata={"experiment_id": experiment.id},
        )

# At the real success boundary for that enrollment, after deduplication:
sdk.track_event(success_event, identifier=identity)

# In the application shutdown hook:
sdk.close()
```

Verify all three arms in staging, including that an overridden piece changes only the intended code or screen. Verify that the live conversion arrives with an exposure, that previews produce neither experiment event, and that disabling the plan prevents new exposures while existing enrollments retain their mix. Test retry, auth handoff and SDK failure paths in the app.

## App telemetry export

Export an aggregate JSON file from your cohort-scoped instrumentation. Use the printed cohort ID (the plan's `round`, which differs from the CLI round name). Count unique enrolled identities per arm. Count each step and completion only for those identities, in order, inside the agreed window. Supply the same ordered step IDs as in `fitcheck.yaml`. Omit all step counts with `{}` when unavailable and report the guardrail as unknown.

```json
{
  "round": "activation_fit-0123456789ab",
  "arms": {
    "a": {"n": 34, "success": 12, "steps": {"landing": 29, "sign_in": 20, "first_value": 12}},
    "b": {"n": 33, "success": 14, "steps": {"landing": 30, "sign_in": 22, "first_value": 14}},
    "c": {"n": 33, "success": 11, "steps": {"landing": 28, "sign_in": 19, "first_value": 11}}
  }
}
```

The counts above illustrate the format. Aggregate before export so it contains no identities. Load the completed snapshot with `results --round bundle --live --snapshot cohort.json --finalize` after stopping enrollment and draining outcomes.
