import { FlagsmithStory } from "../appFlow/ui/FlagsmithStory";

export function LandingFlags() {
  return (
    <section className="landing__flags" aria-labelledby="flags-use-title">
      <h2 id="flags-use-title">How Flagsmith is used</h2>
      <FlagsmithStory />
    </section>
  );
}
