# Flagsmith setup and operation

## Choose a project and budget

Use a dedicated test environment. A Flagsmith project owns the flag definitions, and each environment has its own states. [Flagsmith Management API](https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/management-api)

Run `budget --phase all --dry-run` for rehearsal and `budget --phase all --live` for the locked live plan before provisioning or sending traffic. It includes both confirmation rounds, every ablation, three swap lanes, and the face-off. The estimate uses three requests per simulated visitor for planning. Actual usage depends on SDK evaluation, batching, ingestion and the app's other requests. The 50,000-request Cloud Free allowance budgets about 16,600 visitors at that estimate. Enter your remaining allowance via `--request-limit`. Check the current plan and actual usage. A larger run can use the self-hosted Compose file. [Flagsmith pricing](https://www.flagsmith.com/pricing) · [API usage](https://docs.flagsmith.com/administration-and-security/billing-api-usage)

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

1. Run `setup --lanes --dry-run` and review the target. After the user confirms the operation, target, traffic source and budget, run `setup --lanes --environment Development --confirm-remote` with the agreed environment name. It creates project-wide managed definitions with disabled defaults. It reuses compatible definitions from the same prefix and rejects flag name collisions. Use a distinct project or prefix for an unrelated experiment.
2. Lane A uses the base environment (Development by default). Lanes B and C use clones named `<base> - <prefix> lane B` and `<base> - <prefix> lane C`. Verify cloned flags and targeting, connect each lane's warehouse, and copy its own server-side SDK key. A clone can include unrelated flags, so use a dedicated staging base. Use the base environment again for the face-off.
3. The CLI writes one source per run. Use the same config, `--environment` and `--run-dir` throughout, and one operator per environment. Separate lanes can use the same local run directory concurrently. The local lock does not coordinate separate computers or dashboards.
4. An offline smoke test requires no credentials. Before a full SDK simulation, validate a small authorized integration run in an isolated prefix and run directory. SDK simulation sends only synthetic identities. Keep stages with real visitors in distinct environments from SDK simulation.

Development setup leaves Production's existing states alone. Flagsmith exposes newly created project definitions in every environment with the disabled default. Lane cloning uses a test base. All remote writes require an explicit `--environment` and `--confirm-remote`, including refresh, stop, finalize and abort. Production requires explicit user approval naming Production. App deployments and winner rollouts require separate approval.

## Collect and close a round

Reuse the config and run directory. Set `BASE` to the approved environment. The following native operations need authorization before execution.

```sh
python "$FITCHECK" run --phase bundle --live --environment "$BASE" --confirm-remote
python "$FITCHECK" results --round bundle --live --refresh --environment "$BASE" --confirm-remote
python "$FITCHECK" results --round bundle --live --stop-enrollment --environment "$BASE" --confirm-remote
# After the agreed conversion window has closed and counts have refreshed:
python "$FITCHECK" results --round bundle --live --finalize --environment "$BASE" --confirm-remote
```

`--live` configures the round and waits for the app to supply traffic. When a warehouse is available, the CLI starts a native experiment, attaches completion and step metrics, and reads the cached results. Refresh is explicit because ingestion and aggregation can lag, and Flagsmith rate-limits refresh requests. Inspect pending counts and follow [Flagsmith's results guidance](https://docs.flagsmith.com/experimentation).

For app telemetry, start with `--live --local-results`. This locks that round to the app export even if a warehouse is available. Use `results --round ID --live --snapshot cohort.json` to read exposure totals and supply that option again at finalization with a fresh, fully ingested export. See [the export contract](wiring.md#app-telemetry-export). For native rounds, refresh after the drain and wait for a post-window aggregation with complete ingestion. Cross-check telemetry health without using provisional conversion for decisions. The CLI records total exposure during collection and shows conversion after finalization. Native SDK simulation evidence replaces local totals only when all arm and funnel counts match.

Closing locks the recorded evidence and leaves no round admitting traffic. The native experiment completes with its configured control, preserving the separation between collecting evidence and making a product rollout. A qualified `pin` updates a lane's piece flag and a record used when planning its next swap and the final face-off.

If setup, sending SDK traffic, or telemetry fails, inspect the recorded target and get authorization to run `results --round ID --abort --environment "$BASE" --confirm-remote` with the original source. The command closes that cohort without a decision and preserves its history. Reconcile unrelated active cohorts in the dashboard with the operator. A failed final close can be retried with `results --finalize` and the same scope, without a new snapshot or refresh. Use a fresh run directory and fresh identities after an abort. Clear a local lane lock only after confirming its process has exited.
