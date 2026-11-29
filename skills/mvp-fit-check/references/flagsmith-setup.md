# Flagsmith setup and operation

## Choose a project and budget

Use a dedicated test environment. A Flagsmith project owns the flag definitions, and each environment has its own states. [Flagsmith Management API](https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/management-api)

Run `budget --phase all --dry-run` before provisioning or sending traffic. It includes both confirmation rounds, every ablation, three swap lanes, and the face-off. The estimate uses three requests per simulated visitor for planning. Actual usage depends on SDK evaluation, batching, ingestion and the app's other requests. The 50,000-request Cloud Free allowance budgets about 16,600 visitors at that estimate. Enter your remaining allowance via `--request-limit`. Check the current plan and actual usage. A larger run can use the self-hosted Compose file. [Flagsmith pricing](https://www.flagsmith.com/pricing) · [API usage](https://docs.flagsmith.com/administration-and-security/billing-api-usage)

### Flagsmith Cloud

Use an existing project and an authorized management token with the required project/environment permissions. Connect the experiment warehouse in each environment used for native results. The supplied credentials template defaults to Cloud. [Connect a warehouse](https://docs.flagsmith.com/experimentation/connect-a-warehouse)

### Self-hosted Docker

Copy [docker/.env.example](../docker/.env.example) to `docker/.env` inside the skill, set independent local credentials, and start the stack from the skill folder:

```sh
docker compose --env-file docker/.env -f docker/compose.yaml up -d
```

The dashboard listens on loopback at `FLAGSMITH_PORT` (default 8000). Create an admin account, project and Development environment in the dashboard, then create a management token. Set the app-side `FLAGSMITH_API_URL` to the instance's `/api/v1/` URL and enable the Flagsmith database warehouse for each experiment environment. For the database warehouse the event base is the instance's `/api/`. Set `FLAGSMITH_EVENTS_URL` when using a separate ingestion service. [Self-hosted Experimentation](https://docs.flagsmith.com/experimentation/self-hosting)

## Provision the run

Use [the environment template](../templates/.env.example) for shell variables or an ignored app-local `.env` (optional `--env-file`). Environment variables override file values. Keep the management token and all server-side keys outside code, telemetry, config, and reports. The admin token is used for provisioning, starting, reading and closing experiments and applying pins. Each SDK simulation lane uses its corresponding server-side SDK key.

1. Run `setup --lanes --dry-run` and review the target. After authorization, run `setup --lanes`. It creates project-wide managed definitions with disabled defaults. It reuses compatible definitions from the same prefix and rejects flag name collisions. Use a distinct project or prefix for an unrelated experiment.
2. Lane A uses the base environment (Development by default). Lanes B and C use clones named `<base> - <prefix> lane B` and `<base> - <prefix> lane C`. Verify cloned flags and targeting, connect each lane's warehouse, and copy its own server-side SDK key. A clone can include unrelated flags, so use a dedicated staging base. Use the base environment again for the face-off.
3. The CLI writes one source per run. Use the same config, `--environment` and `--run-dir` throughout, and one operator per environment. Separate lanes can use the same local run directory concurrently. The local lock does not coordinate separate computers or dashboards.
4. An offline smoke test requires no credentials. Before a full SDK simulation, validate a small authorized integration run in an isolated prefix and run directory. SDK simulation sends only synthetic identities. Keep stages with real visitors in distinct environments from SDK simulation.

Development setup leaves Production's existing states alone. Flagsmith exposes newly created project definitions in every environment with the disabled default. Lane cloning uses a test base. Production writes explicitly require `--environment Production` and the user's approval.

## Collect and close a round

With the same config, run directory, and environment arguments throughout:

```sh
python "$FITCHECK" run --phase bundle --live
python "$FITCHECK" results --round bundle --live --refresh
python "$FITCHECK" results --round bundle --live --stop-enrollment
# After the agreed conversion window has closed and counts have refreshed:
python "$FITCHECK" results --round bundle --live --finalize
```

`--live` configures the round and waits for the app to supply traffic. When a warehouse is available, the CLI starts a native experiment, attaches completion and step metrics, and reads the cached results. Refresh is explicit because ingestion and aggregation can lag, and Flagsmith rate-limits refresh requests. Inspect pending counts and follow [Flagsmith's results guidance](https://docs.flagsmith.com/experimentation).

When using your own telemetry, start with `--live --local-results` and read `results --round ID --live --snapshot cohort.json` using [the export contract](wiring.md#app-telemetry-export). Supply the finalized export after stopping new enrollment and draining the conversion window. When both sources exist, verify exposure, completion and steps agree before finalizing. An explicit snapshot selects the app export for that invocation. SDK simulations fall back to local emitted counts if native results are unavailable or have only partially arrived. Run their `results --finalize` after verifying ingest if the Flagsmith delivery matters.

Closing locks the recorded evidence and leaves no round admitting traffic. The native experiment completes with its configured control, preserving the separation between collecting evidence and making a product rollout. A qualified `pin` updates a lane's piece flag and a record used when planning its next swap and the final face-off.

If network or SDK setup fails halfway through, inspect the plan flag, experiment status, and existing cohort in that environment. Disable enrollment and reconcile or close any active native experiment before using a new run directory for a fresh cohort. Never reuse a partial cohort's identities or clear a lane lock while its process is active. Keep interrupted histories for auditing.
