import { DEMO_VIDEO_URL } from "../../links";

export function DemoVideoLink({ className }: { className: string }) {
  return (
    <a href={DEMO_VIDEO_URL} target="_blank" rel="noreferrer" className={className}>
      Watch the demo video
    </a>
  );
}
