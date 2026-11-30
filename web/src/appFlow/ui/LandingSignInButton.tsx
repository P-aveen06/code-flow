import type { ReactNode } from "react";
import { signInUrl } from "../../api";
import { startSignIn } from "../../pages/SignInImport";
import { useSignIn } from "../SignInContext";
import { Button } from "./Button";

export function LandingSignInButton({ children, configured }: { children: ReactNode; configured?: boolean }) {
  const { piece, start } = useSignIn();
  const inline = piece === "today" || piece === "b";
  if (inline && configured === false) {
    return <span id="landing-github-action" tabIndex={-1} className="muted">GitHub sign-in is unavailable.</span>;
  }
  return (
    <Button
      id="landing-github-action"
      variant="primary"
      href={inline ? signInUrl() : undefined}
      onClick={inline ? startSignIn : start}
    >
      {children} Sign in with GitHub
    </Button>
  );
}
