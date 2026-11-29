import { useState } from "react";
import { FlagsmithImage } from "../appFlow/ui/FlagsmithImage";
import { GITHUB_DOCS_URL } from "../links";
import "../appFlow/ui/flagsmith-doc.css";

const imageDir = "/flagsmith-setup";
const localFlagsmithUrl = "http://localhost:8000/";
const localAppUrl = "http://localhost:5173/";

function CreateApiKeyStep() {
  return (
    <li>
      <p>Go to <strong>Organisation Settings &gt; API Access</strong> and create an Organisation API key.</p>
      <FlagsmithImage src={`${imageDir}/create-api-key.png`} width={1600} height={556} alt="Organisation API Access screen with the New Management API Key form open" />
    </li>
  );
}

function CloudSteps() {
  return (
    <ol className="flagsmith-doc__steps" aria-label="Cloud setup steps">
      <li>
        <p><a href="https://app.flagsmith.com/signup">Sign up for a free Flagsmith account</a>.</p>
        <FlagsmithImage src={`${imageDir}/cloud-signup.png`} width={1600} height={833} alt="Cloud signup form with name, email and password fields" />
      </li>
      <li>
        <p>Create an organisation and a project named <code>code-flow</code>.</p>
        <FlagsmithImage src={`${imageDir}/create-project.png`} width={1600} height={556} alt="Create Project form with code-flow entered as the project name" />
      </li>
      <CreateApiKeyStep />
      <li>
        <p>Open <strong>Development &gt; SDK Keys</strong> and copy the <strong>Client-side Environment Key</strong>.</p>
        <FlagsmithImage src={`${imageDir}/sdk-keys.png`} width={1600} height={556} alt="Development SDK Keys screen showing the Client-side Environment Key field and its copy button" />
      </li>
    </ol>
  );
}

const dockerEnvCommands = String.raw`cp flagsmith/.env.example flagsmith/.env
printf 'FLAGSMITH_PORT=8000\nPOSTGRES_PASSWORD=%s\nDJANGO_SECRET_KEY=%s\nWAREHOUSE_CREDENTIALS_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" > flagsmith/.env`;

function DockerSteps() {
  return (
    <ol className="flagsmith-doc__steps" aria-label="Docker setup steps">
      <li>
        <p>Install Docker Compose and OpenSSL. For a fresh installation, run these commands from the repo root to create <code>flagsmith/.env</code> and fill its secrets. Keep the existing file if you've already set up Flagsmith.</p>
        <pre tabIndex={0}><code>{dockerEnvCommands}</code></pre>
      </li>
      <li>
        <p>Start Flagsmith.</p>
        <pre tabIndex={0}><code>docker compose -f flagsmith/compose.yaml up -d --wait</code></pre>
      </li>
      <li>
        <p>Open <a href={localFlagsmithUrl}>{localFlagsmithUrl}</a>. Create an account, an organisation and a project named <code>code-flow</code>.</p>
        <FlagsmithImage src={`${imageDir}/selfhost-welcome.png`} width={800} height={440} alt="Self-hosted Flagsmith welcome screen with the Get Started button" />
        <FlagsmithImage src={`${imageDir}/selfhost-admin-account.png`} width={1600} height={1136} alt="Self-hosted Flagsmith form for creating the first admin account" />
      </li>
      <CreateApiKeyStep />
    </ol>
  );
}

function EnvironmentVariables() {
  const dockerApiUrl = `${localFlagsmithUrl}api/v1/`;
  return (
    <section>
      <h2 id="flagsmith-setup-env">Fill these in <code>.env</code></h2>
      <p>
        Follow the <a href={`${GITHUB_DOCS_URL}/DEVELOPING.md#run-locally`}>local prerequisites and installation steps</a> if you're setting up code-flow for the first time.
        If the repo-root <code>.env</code> is missing, copy <code>.env.example</code> to <code>.env</code>.
      </p>
      <div className="flagsmith-doc__table" role="region" aria-label="Environment variables" tabIndex={0}>
        <table aria-labelledby="flagsmith-setup-env">
          <thead>
            <tr><th scope="col">Variable</th><th scope="col">Cloud value</th><th scope="col">Docker value</th><th scope="col">Where to get it</th></tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row"><code>FLAGSMITH_API_URL</code></th>
              <td><code>https://api.flagsmith.com/api/v1/</code></td>
              <td><code>{dockerApiUrl}</code></td>
              <td>Use the URL shown here.</td>
            </tr>
            <tr>
              <th scope="row"><code>FLAGSMITH_ADMIN_API_KEY</code></th>
              <td>Your Organisation API key</td>
              <td>Your Organisation API key</td>
              <td>Organisation Settings &gt; API Access</td>
            </tr>
            <tr>
              <th scope="row"><code>VITE_FLAGSMITH_API_URL</code></th>
              <td><code>https://edge.api.flagsmith.com/api/v1/</code></td>
              <td><code>{dockerApiUrl}</code></td>
              <td>Use the URL shown here.</td>
            </tr>
            <tr>
              <th scope="row"><code>VITE_CODEFLOW_FLAGSMITH_ENV_KEY</code></th>
              <td>Development client-side key</td>
              <td>Development client-side key</td>
              <td>Development &gt; SDK Keys</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>
        The setup commands write <code>CODEFLOW_FLAGSMITH_ENV_KEY</code>, <code>CODEFLOW_FLAGSMITH_SERVER_KEY</code>,{" "}
        <code>CODEFLOW_SIM_FLAGSMITH_ENV_KEY</code> and <code>CODEFLOW_SIM_ENVIRONMENT</code> for you.
      </p>
    </section>
  );
}

export function FlagsmithSetup() {
  const [method, setMethod] = useState<"Cloud" | "Docker">("Cloud");
  return (
    <main className="flagsmith-doc flagsmith-setup">
      <h1>Set up Flagsmith</h1>
      <section>
        <h2>Quick start</h2>
        <p>Cloud is fastest and uses a free account. We used Docker for the experiments.</p>
        <div className="flagsmith-doc__actions" role="group" aria-label="Flagsmith setup method">
          {(["Cloud", "Docker"] as const).map((option) => (
            <button
              key={option} type="button" className={`btn ${method === option ? "btn--primary" : "btn--secondary"}`}
              aria-pressed={method === option} onClick={() => setMethod(option)}
            >
              {option}
            </button>
          ))}
        </div>
        {method === "Cloud" ? <CloudSteps /> : <DockerSteps />}
      </section>

      <EnvironmentVariables />

      <section>
        <h2>Load the flags and run the app</h2>
        <p>Run these commands from the repo root.</p>
        <pre tabIndex={0}><code>{`make flagsmith-setup
make flagsmith-setup-sim
make flagsmith-setup-app-flow`}</code></pre>
        <p>
          Production setup replaces <code>VITE_CODEFLOW_FLAGSMITH_ENV_KEY</code> with the Production key.
          In the repo-root <code>.env</code>, copy the value of <code>CODEFLOW_SIM_FLAGSMITH_ENV_KEY</code> to{" "}
          <code>VITE_CODEFLOW_FLAGSMITH_ENV_KEY</code> to switch the browser back to Development.
        </p>
        <pre><code>make dev</code></pre>
        <p>
          Open <a href={`${localAppUrl}?reviewer=test-1`}>{localAppUrl}?reviewer=test-1</a>. Try <code>test-2</code>,{" "}
          <code>test-3</code> and more IDs to see the designs. Different IDs can land in the same design.
        </p>
        <p>
          For the hosted site, set <code>VITE_FLAGSMITH_API_URL</code> and <code>VITE_CODEFLOW_FLAGSMITH_ENV_KEY</code> in the
          Cloudflare Pages build. Set <code>CODEFLOW_FLAGSMITH_SERVER_KEY</code> and <code>FLAGSMITH_API_URL</code> on Render.
          Hosted deployments need Flagsmith Cloud or a public Flagsmith URL. <a href={`${GITHUB_DOCS_URL}/DEPLOY.md`}>Deploy guide</a>
        </p>
      </section>

      <p><a href={`${GITHUB_DOCS_URL}/FLAGSMITH_SETUP.md`}>Full Flagsmith setup guide on GitHub</a></p>
    </main>
  );
}
