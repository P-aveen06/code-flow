export const flagsmithUses = [
  {
    title: "Experiment with review views",
    text: <>Flagsmith assigned reviewers to one of three views and measured understanding from their answers. Overlay + summary saw a <strong>30.6% relative lift</strong> over side by side with 1,300 simulated reviewers and rolled out in Production.</>,
  },
  {
    title: "Test layouts and journeys",
    text: "Flagsmith also assigns layout, GitHub import, and end-to-end journey variants. Individual UI pieces can be switched independently, and Development can preview variants without recording exposures.",
  },
  {
    title: "See which calls flags control",
    text: "code-flow finds Flagsmith and OpenFeature checks in Python. With a Flagsmith environment connected, the viewer can show which guarded calls are active and which checks have no matching flag.",
  },
];

export function LandingFlags() {
  return (
    <section className="landing__flags" aria-labelledby="flags-use-title">
      <h2 id="flags-use-title">How Flagsmith is used</h2>
      <div className="landing__flags-grid">
        {flagsmithUses.map(({ title, text }) => (
          <article className="card" key={title}>
            <h3>{title}</h3>
            <p>{text}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
