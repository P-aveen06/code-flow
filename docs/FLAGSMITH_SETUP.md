# Set up Flagsmith for code-flow

## Quick start

Pick one. **Cloud** is fastest and uses a free account. **Docker** is what we used.

### Cloud

1. [Sign up for a free Flagsmith account](https://app.flagsmith.com/signup).
2. Create an organisation and a project named `code-flow`.
3. Go to **Organisation Settings > API Access** and create an Organisation API key.
4. Open **Development > SDK Keys** and copy the **Client-side Environment Key**.

### Docker

1. Install Docker Compose and OpenSSL. For a fresh installation, run these commands from the repo root to create `flagsmith/.env` and fill its secrets. Keep the existing file if you've already set up Flagsmith.

   ```sh
   cp flagsmith/.env.example flagsmith/.env
   printf 'FLAGSMITH_PORT=8000\nPOSTGRES_PASSWORD=%s\nDJANGO_SECRET_KEY=%s\nWAREHOUSE_CREDENTIALS_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" > flagsmith/.env
   ```

2. Start Flagsmith.

   ```sh
   docker compose -f flagsmith/compose.yaml up -d --wait
   ```

3. Open <http://localhost:8000/> and create an account, an organisation and a project named `code-flow`.
4. Go to **Organisation Settings > API Access** and create an Organisation API key.

### Fill these in `.env`

Follow the [local prerequisites and installation steps](DEVELOPING.md#run-locally) if you're setting up code-flow for the first time. If the repo-root `.env` is missing, copy `.env.example` to `.env`.

| Variable | Cloud value | Docker value | Where to get it |
| --- | --- | --- | --- |
| `FLAGSMITH_API_URL` | `https://api.flagsmith.com/api/v1/` | `http://localhost:8000/api/v1/` | Use the URL shown here. |
| `FLAGSMITH_ADMIN_API_KEY` | Your Organisation API key | Same | **Organisation Settings > API Access** |
| `VITE_FLAGSMITH_API_URL` | `https://edge.api.flagsmith.com/api/v1/` | `http://localhost:8000/api/v1/` | Use the URL shown here. |
| `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` | Development client-side key | Same | **Development > SDK Keys** |

The setup commands write `CODEFLOW_FLAGSMITH_ENV_KEY`, `CODEFLOW_FLAGSMITH_SERVER_KEY`, `CODEFLOW_SIM_FLAGSMITH_ENV_KEY` and `CODEFLOW_SIM_ENVIRONMENT` for you.

### Load the flags and run the app

From the repo root, run:

```sh
make flagsmith-setup
make flagsmith-setup-sim
make flagsmith-setup-app-flow
```

Production setup replaces `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` with the Production key. In the repo-root `.env`, copy the value of `CODEFLOW_SIM_FLAGSMITH_ENV_KEY` to `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` to switch the browser back to Development.

```sh
make dev
```

Open <http://localhost:5173/?reviewer=test-1>. Try `test-2`, `test-3` and more IDs to see the designs. Different IDs can land in the same design.

Want the hosted site to use Flagsmith too? Set `VITE_FLAGSMITH_API_URL` and `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` in the Cloudflare Pages build, and `CODEFLOW_FLAGSMITH_SERVER_KEY` and `FLAGSMITH_API_URL` on Render. Hosted deployments need Flagsmith Cloud or a public Flagsmith URL. [Deploy guide](DEPLOY.md)

## Details

This guide creates the flags and connects code-flow so you can try its three reviewer flows.
Allow about 10-15 minutes.

### Choose Cloud or Docker

| | Flagsmith Cloud | Self-hosted with Docker |
| --- | --- | --- |
| Setup effort | Create an account and a project | Start the supplied Compose file and create an account |
| Limits | Free: one project, 50,000 requests a month, up to 100,000 users in experiments | Free open-source edition: one project; you provide the compute and storage |
| Experiments | Fine for trying the app; replaying our simulations needs a paid plan | Replay the simulations with Experimentation enabled |

Choose Cloud to try the app quickly. Choose Docker to replay the experiments.

The Docker setup and app checks were verified on 29 Nov 2026 against a fresh
Flagsmith 2.295.2 instance on port 8001. Commands below use port 8000 by default.

### Why we run Flagsmith ourselves

The experiments sent about 400,000 simulated reviewers (about 4 lakh)
through Flagsmith and made over 1.2 million flag requests, about 25 times
the 50,000 requests a month of Flagsmith Cloud's Free plan (which also allows
up to 100,000 users in experiments). So we run Flagsmith 2.295.2 ourselves in
Docker, with Experimentation turned on. Cloud is fine for trying the app;
replaying the simulations needs self-hosting or a paid plan.
[Scale and details](experiment-results.md#scale-why-flagsmith-is-self-hosted).

Free organisations (Cloud Free and the open-source self-hosted edition) are
limited to one project. If you try a second one, the dashboard shows
**Create additional projects** with an **Enterprise** badge.

### The flags

There are 20 flags and no segments. Splits use multivariate weights set per
environment. These are the experiment starting points that the setup script
creates, not the rolled-out winners.

| Flag | What it controls | Development | Production |
| --- | --- | --- | --- |
| `app_flow` | Whole reviewer journey: A Guided, B Workbench, C Canvas | On; control `a` 34%, `b` 33%, `c` 33% | Off; earlier UI |
| `ui_font_family` | Font family | On; `flow` | Off |
| `ui_font_weight` | Font weight | On; `flow` | Off |
| `ui_line_spacing` | Line spacing | On; `flow` | Off |
| `ui_buttons` | Button style | On; `flow` | Off |
| `ui_colours` | Colours | On; `flow` | Off |
| `ui_landing_layout` | Landing page layout | On; `flow` | Off |
| `ui_signin_layout` | Sign-in layout | On; `flow` | Off |
| `ui_repos_layout` | Repository list layout | On; `flow` | Off |
| `ui_repo_details_layout` | Repository details layout | On; `flow` | Off |
| `ui_flow_view_layout` | Flow viewer layout | On; `flow` | Off |
| `ui_branch_switch` | Branch switch style | On; `flow` | Off |
| `flow_view` | Diff view | On; `side_by_side` 34%, `overlay` 33%, `overlay_summary` 33% | On; same split |
| `flow_direction` | Diagram direction | On; `horizontal` 50%, `vertical` 50% | On; same split |
| `github_signin` | Public URL import or GitHub sign-in | On; `url_import` 50%, `github_signin` 50% | On; same split |
| `branch_commit_count` | Recent branch commits to list and analyze | On; `20` | On; `20` |
| `flagsmith_mode` | Flag checks and live diagram colouring | Off | On |
| `ai_summary` | LLM summaries | Off | Off |
| `live_flag_panel` | Live flag findings panel | Off | Off |
| `variant_preview` | View and direction preview controls | On | Off |

All 11 `ui_*` switches use `flow` to follow `app_flow` in Development.
Their `a`, `b`, and `c` variants each have 0% weight. In Production, `app_flow`
and the `ui_*` switches are off, with null values and 0% variant weights.

[flags-development.json](../flagsmith/flags-development.json) and
[flags-production.json](../flagsmith/flags-production.json) use Flagsmith's own
feature export format from **Project Settings > Export**. They were exported
from a fresh Flagsmith 2.295.2 after running `scripts/flagsmith_setup.py`, then
pretty-printed.

### Path A: Flagsmith Cloud

The Cloud details below still need confirmation against a real Cloud account.
They are kept together here so they are easy to correct.

| Item | Cloud setting |
| --- | --- |
| Signup and project | Sign up at <https://app.flagsmith.com/signup> on the Free plan, with no card. Create an organisation and the `code-flow` project. |
| Web app SDK URL | `VITE_FLAGSMITH_API_URL=https://edge.api.flagsmith.com/api/v1/` |
| Setup script Admin API URL | `FLAGSMITH_API_URL=https://api.flagsmith.com/api/v1/` |

1. Open the signup page in the table. Enter **First Name**, **Last Name**,
   **Email Address**, and **Password**. Follow the password rules on screen.

   ![Cloud signup form with name, email address, password fields and password rules](screenshots/flagsmith-setup/cloud-signup.png)

   The signup form shows the account fields and password requirements.

2. Create your organisation. Choose **Create Project**, enter `code-flow` in
   **Project Name**, then choose **Create Project**.

   ![Create Project panel with code-flow entered as the project name](screenshots/flagsmith-setup/create-project.png)

   The project name is `code-flow`. Creating it also creates **Development**
   and **Production** environments. The setup script expects this project name.

3. Continue to [Load the flags](#load-the-flags).

### Path B: Self-hosted with Docker

1. Install Docker with Docker Compose and OpenSSL. Run all commands from the
   repository root. Copy the supplied secrets template:

   ```sh
   cp flagsmith/.env.example flagsmith/.env
   ```

   Fill its three secrets. On a fresh setup, this one-liner writes random
   values on both macOS and Linux:

   ```sh
   printf 'FLAGSMITH_PORT=8000\nPOSTGRES_PASSWORD=%s\nDJANGO_SECRET_KEY=%s\nWAREHOUSE_CREDENTIALS_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" > flagsmith/.env
   ```

   If port 8000 is taken, change `FLAGSMITH_PORT` in `flagsmith/.env`.
   Use that port in every Flagsmith URL below. Keep `flagsmith/.env` and the
   same secrets on restart. Do not rerun the one-liner for an existing database.
   Do not commit either `.env` file.

2. Start Flagsmith:

   ```sh
   docker compose -f flagsmith/compose.yaml up -d --wait --wait-timeout 300
   curl -s http://localhost:8000/version/
   ```

   Compose reads `flagsmith/.env` automatically because it sits next to
   `compose.yaml`. The file pins Flagsmith 2.295.2 and enables Experimentation
   on the API and task processor. The version response must show
   `"experimentation_enabled": true`. The `migrate-db` service showing
   `Exited (0)` is expected: its migration job has finished.

3. Open <http://localhost:8000/>. On **Welcome to Flagsmith**, choose
   **Get Started**.

   ![Welcome to Flagsmith screen confirming version 2.295.2 with a Get Started button](screenshots/flagsmith-setup/selfhost-welcome.png)

   This is the first-run welcome screen for Flagsmith 2.295.2.

4. In step 1, **Your account**, enter **First Name**, **Last Name**, **Email**,
   and **Password**. Use at least eight characters, a number, a special
   character, an uppercase letter, and a lowercase letter. Choose **Next**.

   ![Your account form filled with Code Reviewer and a test email, with all five password rules satisfied](screenshots/flagsmith-setup/selfhost-admin-account.png)

   This form creates the first admin account. Use your own account details.

5. In step 2, **Your organisation**, enter an **Organisation Name** and choose
   **Next**. You can choose **Skip** for the integrations question.

6. Choose **Create Project**. Enter `code-flow` in **Project Name**, then choose
   **Create Project**. This also creates **Development** and **Production**.

   ![Create Project panel with code-flow as the project name and a Create Project button](screenshots/flagsmith-setup/create-project.png)

   Use `code-flow` so the setup script can find the project.

7. Only for experiments, select each environment and open
   **Environment Settings > Warehouse > Flagsmith database > Enable**.
   Enable it separately in each environment that will receive events.
   Option 2 below does this for you.

   ![Development Warehouse settings with Flagsmith database selected and an Enable button](screenshots/flagsmith-setup/warehouse.png)

   The built-in warehouse stores events in this installation's PostgreSQL database.

To stop Flagsmith and keep its data, run:

```sh
docker compose -f flagsmith/compose.yaml down
```

Adding `-v` to that command deletes all Flagsmith data.

### Load the flags

Choose Option 1 to try the app. Choose Option 2 to replay experiments.
Use Option 2 from the start if you plan to run the experiment scripts.

#### Option 1: Import the files (no code)

1. Open **Project Settings > Import > Flagsmith**.
   Set **Environment** to **Development**. Under **Merge Strategy**, choose
   **Skip**. Under **Import File**, choose **Select File** and select
   `flagsmith/flags-development.json` from this repository.
   Choose **Import Features**.

   ![Flagsmith import page with Development, Skip and flags-development.json selected, followed by a feature preview](screenshots/flagsmith-setup/import-development.png)

   Import Development first. This creates all 20 flags.

   The page notes that the selected environment inherits the imported values.
   All other environments get the default values, which are off. **Skip**
   ignores existing features. After you click, the page says the import is
   processing. Wait for it to finish before the next step. It took a few
   seconds in our test and runs on the task processor.

2. On the same import page, set **Environment** to **Production** and
   **Merge Strategy** to **Overwrite Destructive**. Under **Import File**,
   choose **Select File** and select `flagsmith/flags-production.json`.
   Choose **Import Features** and wait for processing to finish.

   ![Production import with Overwrite Destructive and flags-production.json selected, and a warning about replacing the target environment state](screenshots/flagsmith-setup/import-production.png)

   **Overwrite Destructive** overwrites existing features' state in the selected
   environment. It is needed here because the flags already exist: **Skip**
   would leave Production off. Development and the flag definitions stay as
   they are.

3. Select **Development**, open **Features**, open `app_flow`, then open the
   **Value** tab. Check that it is **Enabled**, with **Control Value** `a` at
   34% and variants `b` and `c` at 33% each.

   ![Development app_flow Value tab enabled with control a at 34 percent and Variant_1 b and Variant_2 c at 33 percent each](screenshots/flagsmith-setup/app-flow-variants.png)

   The imported variants appear as **Variant_1** and **Variant_2**.

Flagsmith's feature export format leaves out tags (`code-flow`, `app-flow`)
and variant keys. The web app does not need them. The experiment script
`scripts/flagsmith_experiment.py` does: it stops with
"must have these string variants with keys". To replay experiments, load the
flags with Option 2 instead. Running setup after an import does not repair
the imported variant keys.

#### Option 2: Run the setup script

1. Open **Organisation Settings > API Access > Create API Key**. Set **Name**
   to `code-flow setup`, then choose **Create**.

   ![New Management API Key panel with name code-flow setup, an expiry field and a Create button](screenshots/flagsmith-setup/create-api-key.png)

   This creates an organisation API key for the setup script. The key is
   shown once under **Save your new API key**. Save it locally.

2. If you have not set up code-flow locally, follow the
   [Run locally](DEVELOPING.md#run-locally) prerequisites and installation steps.
   If the repo-root `.env` does not exist, copy `.env.example` to `.env`.
   In that repo-root `.env`, set the Admin API URL and key:

   ```dotenv
   FLAGSMITH_API_URL=http://localhost:8000/api/v1/
   FLAGSMITH_ADMIN_API_KEY=<Organisation API key>
   ```

   For Cloud, use the Admin API URL in the Cloud table. For Docker, use your
   chosen port. The repo-root `.env` configures code-flow;
   `flagsmith/.env` holds the Docker installation's secrets.

3. From the repository root, preview and then run Production setup:

   ```sh
   make flagsmith-setup-dry-run
   make flagsmith-setup
   ```

   This creates the Production app flags tagged `code-flow`, a server-side
   key, and the warehouse. It writes `CODEFLOW_FLAGSMITH_ENV_KEY`,
   `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` (both Production client-side keys), and
   `CODEFLOW_FLAGSMITH_SERVER_KEY` to `.env`. It also writes
   `data/flagsmith_scopes.json` from the project tags.

4. Set up Development for simulations, then create its app-flow flags:

   ```sh
   make flagsmith-setup-sim
   make flagsmith-setup-app-flow
   ```

   The first command sets the Development states for `flow_view`,
   `flow_direction`, `github_signin`, and `variant_preview`, and enables its
   warehouse. It writes `CODEFLOW_SIM_FLAGSMITH_ENV_KEY` and
   `CODEFLOW_SIM_ENVIRONMENT` to `.env`.

   The second creates `app_flow` and the 11 `ui_*` flags in Development,
   tagged `app-flow`. It writes no keys or scope file. Existing app-flow
   flags keep their values, so create these in Development first.

5. To see `app_flow` in the app, change `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` to
   the Development key: copy the value of `CODEFLOW_SIM_FLAGSMITH_ENV_KEY`.
   The Production setup command wrote a Production key there.

### Connect code-flow and check it works

1. In the dashboard, select **Development** in the left menu, then open
   **SDK Keys**. Copy the **Client-side Environment Key**.

   ![Development SDK Keys page showing the Client-side Environment Key and a separate server-side keys section](screenshots/flagsmith-setup/sdk-keys.png)

   Copy your own Development client-side key from this page.

2. Complete the [Run locally](DEVELOPING.md#run-locally) prerequisites
   and installation steps if needed. In the repo-root `.env`, set:

   ```dotenv
   VITE_FLAGSMITH_API_URL=http://localhost:8000/api/v1/
   VITE_CODEFLOW_FLAGSMITH_ENV_KEY=<Development client-side key>
   ```

   Use your Docker port, or the web app SDK URL in the Cloud table.
   Keep the trailing `/api/v1/`. Start the app from the repository root:

   ```sh
   make dev
   ```

   Restart it if it was already running. Vite reads these values at startup.

3. Open <http://localhost:5173/?reviewer=guide-check-0001>.
   The `?reviewer=<id>` URL parameter sets the Flagsmith identity. The same
   ID keeps the same flow while the flag configuration stays the same.
   Try a few different IDs to see the three flows.

4. Check the flag values from the command line. Replace both placeholders
   below with your Development key and web app SDK URL. This works for Cloud
   and Docker:

   ```sh
   curl -s -H "X-Environment-Key: <Development client-side key>" \
     "<VITE_FLAGSMITH_API_URL>identities/?identifier=guide-check-0001" \
     | python3 -c "import json,sys; print({f['feature']['name']: f['feature_state_value'] for f in json.load(sys.stdin)['flags'] if f['feature']['name'] in ('app_flow','ui_colours','flow_view')})"
   ```

   Expect `app_flow` to be `a`, `b`, or `c`; `ui_colours` to be `flow`; and
   `flow_view` to be `side_by_side`, `overlay`, or `overlay_summary`.

5. Compare the browser with the returned `app_flow` value.

   ![Three code-flow landing pages: A Guided with a centred purple layout, B Workbench with a repository table and sign-in panel, and C Canvas with a dotted diagram background and commit cards](screenshots/flagsmith-setup/app-flow-three-reviewers.png)

   On our fresh instance, `guide-check-0001` received `a` and showed Flow A
   Guided; `guide-check-0003` received `b` and showed Flow B Workbench;
   `guide-check-0000` received `c` and showed Flow C Canvas.
   The same IDs can land in different flows on another Flagsmith instance,
   because Flagsmith assigns variants per instance. Try a few IDs.

   Across 600 IDs for simulated reviewers on our fresh instance, `app_flow` split into
   `a` 35%, `b` 34%, and `c` 31%, against targets of 34/33/33.
   Every `ui_*` flag returned `flow`. A sample does not need to match the
   target percentages exactly.

With the Production key, the app shows the earlier UI because `app_flow` is
off in Production.

### What does not carry over

Our past experiment results, identities, and events stay in our own Flagsmith.
A new project starts with the flags only. To run experiments, use Option 2,
then follow
[Replay the experiments in Development](DEVELOPING.md#replay-the-experiments-in-development)
and [APP_FLOW_BUILD.md](APP_FLOW_BUILD.md).

### Troubleshooting

| Problem | What to do |
| --- | --- |
| Port 8000 is in use | Change `FLAGSMITH_PORT` in `flagsmith/.env` and use that port in every Flagsmith URL. |
| **Create additional projects** shows an **Enterprise** badge | Free organisations allow one project. Use the organisation's existing project slot for `code-flow`. |
| The app shows the earlier UI | Check that `VITE_CODEFLOW_FLAGSMITH_ENV_KEY` is the Development key. Restart `make dev` so Vite reads it. Production has `app_flow` off. |
| An import seems stuck | On Docker, run the command below and check that `flagsmith-task-processor` is running. Imports run on that service. `migrate-db` showing `Exited (0)` is expected. |
| The experiment script reports "must have these string variants with keys" | Use Option 2 to load flags with variant keys. Import files omit those keys, and setup does not repair keys on existing imported flags. |

```sh
docker compose -f flagsmith/compose.yaml ps
```
