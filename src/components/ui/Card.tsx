import type { ComponentPropsWithoutRef } from "react";
import { cn } from "@/lib/utils";

type CardProps = ComponentPropsWithoutRef<"div"> & {
  /** Adds violet hover treatment; pair with a stretched link inside. */
  interactive?: boolean;
  as?: "div" | "article";
};

export function Card({ interactive = false, as: Tag = "div", className, ...rest }: CardProps) {
  return (
    <Tag
      className={cn(
        "relative rounded-2xl border border-border bg-surface",
        interactive &&
          "transition-[border-color,background-color] duration-300 hover:border-accent/60 hover:bg-surface-hover focus-within:border-accent/60",
        className,
      )}
      {...rest}
    />
  );
}
