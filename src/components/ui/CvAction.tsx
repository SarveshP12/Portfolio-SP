import { FileDown } from "lucide-react";
import { profile } from "@/data/profile";
import { ButtonLink, DisabledAction } from "./Button";

/**
 * CV download. Uses `profile.cvPath`; while unset, renders a disabled state
 * rather than a broken link.
 */
export function CvAction({
  size = "md",
  variant = "secondary",
  label = "Download CV",
  className,
}: {
  size?: "sm" | "md" | "lg";
  variant?: "primary" | "secondary" | "ghost";
  label?: string;
  className?: string;
}) {
  if (!profile.cvPath) {
    return (
      <DisabledAction size={size} className={className}>
        <FileDown aria-hidden className="size-4" />
        {label}
      </DisabledAction>
    );
  }

  return (
    <ButtonLink href={profile.cvPath} download size={size} variant={variant} className={className}>
      <FileDown aria-hidden className="size-4" />
      {label}
    </ButtonLink>
  );
}
