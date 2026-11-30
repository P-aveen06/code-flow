// Where an inline sign-in panel goes on a landing. Today's card for "today", Flow B's panel for "b".
// Flow A signs in on its own page (/signin) and C in a modal at the app root, so for "a" and "c" the
// slot shows `elsewhere`: a card whose button opens that page or modal.
import type { ReactNode } from "react";
import { usePiece } from "./AppFlowProvider";
import { SignInPanelB } from "./flows/b/SignIn";

export function SignInSlot({ today, placement, elsewhere = null, starting = false }: {
  today: ReactNode;
  placement?: "hero" | "section";
  elsewhere?: ReactNode;
  starting?: boolean;
}) {
  const piece = usePiece("signin_layout");
  if (piece === "today") return <>{today}</>;
  if (piece === "b") return <SignInPanelB placement={placement ?? "section"} starting={starting} />;
  return <>{elsewhere}</>;
}
