import type { ReactNode } from "react";
import { AppLink } from "../AppLink";
import { SkillDownloadLink } from "../appFlow/ui/SkillDownloadLink";
import { repoPath } from "../router";
import { DemoServerStartup } from "./DemoServerStartup";

const PRODUCT_SHOT = "/four-sections-overview.webp";
// The demo commit must match the product shot.
const DEMO_COMMIT_PREFIX = "47c774b";

export function LandingHero({ starting, inlineImport }: { starting: boolean; inlineImport?: ReactNode }) {
  return (
    <section className="landing__hero" aria-labelledby="product-title">
      <div className="landing__lead">
        <h1 id="product-title">See how a commit changes your code’s flow</h1>
        <p>Map the calls that changed in a Python commit.</p>
        {starting && <DemoServerStartup />}
        <div className="landing__actions">
          <AppLink href={`${repoPath("Flagsmith__flagsmith")}?commit=${DEMO_COMMIT_PREFIX}`} className="btn btn--primary">
            Open the Flagsmith demo
          </AppLink>
          {!inlineImport && <a href="#import" className="btn">Analyze your own repo</a>}
          <SkillDownloadLink className="btn" />
        </div>
        {inlineImport}
      </div>
      <figure className="landing__shot">
        <figcaption className="landing__shot-caption">
          <span className="landing__shot-dots" aria-hidden="true"><span /><span /><span /></span>
          <span>Flagsmith/flagsmith <span aria-hidden="true">·</span> api/</span>
        </figcaption>
        <img
          src={PRODUCT_SHOT} width="1600" height="1000"
          alt="The Flagsmith API viewer with a commit timeline, a diagram of changed function calls, source diffs, and a Flagsmith settings panel."
        />
      </figure>
    </section>
  );
}
