// Serves the archive built by `make skill-zip` from skills/mvp-fit-check.
export function SkillDownloadLink({ className }: { className?: string }) {
  return (
    <a href="/downloads/mvp-fit-check.zip" download className={className}>
      Download the MVP Fit Check skill
    </a>
  );
}
