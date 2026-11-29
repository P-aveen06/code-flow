import { AppLink } from "../../AppLink";
import { EXPERIMENT_RESULTS_URL, GITHUB_DOCS_URL } from "../../links";
import { flagsmithSetupPath } from "../../router";
import { FlagsmithImage } from "./FlagsmithImage";
import { earlierExperiments, experimentLadder, experimentSteps, flags } from "./flagsmithStoryContent";
import "./flagsmith-doc.css";

export function FlagsmithStory() {
  return (
    <div className="flagsmith-doc flagsmith-story">
      <section>
        <h3 id="flagsmith-story-flags">What the flags do</h3>
        <div className="flagsmith-doc__table" role="region" aria-label="Flag table" tabIndex={0}>
          <table aria-labelledby="flagsmith-story-flags">
            <thead>
              <tr><th scope="col">Flag</th><th scope="col">What it does</th><th scope="col">Example</th></tr>
            </thead>
            <tbody>
              {flags.map(({ name, purpose, example }) => (
                <tr key={name}>
                  <th scope="row"><code>{name}</code></th><td>{purpose}</td><td>{example}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h3 id="flagsmith-story-experiment">Our experiment, step by step</h3>
        <p>A simulated reviewer completed the journey by opening a repo, understanding the change and reaching another branch's flow view.</p>
        <ol className="flagsmith-doc__steps" aria-labelledby="flagsmith-story-experiment">
          {experimentSteps.map(({ text, charts, screenshots }) => (
            <li key={text}>
              <p>{text}</p>
              {charts?.map((image) => <FlagsmithImage key={image.src} {...image} />)}
              {screenshots && (
                <div className="flagsmith-story__screenshots">
                  {screenshots.map(({ label, ...image }) => (
                    <figure key={label}>
                      <figcaption>{label}</figcaption>
                      <FlagsmithImage {...image} />
                    </figure>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ol>
        <figure>
          <figcaption>The whole experiment on one page</figcaption>
          <FlagsmithImage {...experimentLadder} />
        </figure>
        <p><a href={`${GITHUB_DOCS_URL}/APP_FLOW_BUILD.md`}>How the rounds run</a></p>
      </section>

      <section>
        <h3>Earlier experiments</h3>
        <ul>
          {earlierExperiments.map(({ flag, result, anchor }) => (
            <li key={flag}><a href={`${EXPERIMENT_RESULTS_URL}#${anchor}`}><code>{flag}</code></a> {result}</li>
          ))}
        </ul>
      </section>

      <section>
        <h3>Why Flagsmith runs in Docker</h3>
        <p>Our tests with simulated reviewers made over 1.2 million flag requests, more than 24 times the 50,000 monthly requests on Flagsmith Cloud Free. Cloud is fine for trying the app.</p>
      </section>

      <section>
        <h3>Flagsmith mode</h3>
        <p>code-flow finds Flagsmith flag checks in the code it analyzes. Turn on <code>flagsmith_mode</code> and <code>live_flag_panel</code> to see which flags are live, off, or checked in code without a matching flag in Flagsmith.</p>
      </section>

      <div className="flagsmith-doc__actions">
        <AppLink href={flagsmithSetupPath} className="btn btn--secondary">Set up Flagsmith (Cloud or Docker)</AppLink>
        <a href={EXPERIMENT_RESULTS_URL}>Full results on GitHub</a>
      </div>
    </div>
  );
}
