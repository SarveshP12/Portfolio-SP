import type { SVGProps } from "react";
import { techIconPaths, type TechIconId } from "@/lib/tech-icons";

export function TechIcon({ id, ...props }: { id: TechIconId } & SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden focusable="false" {...props}>
      <path d={techIconPaths[id]} />
    </svg>
  );
}
