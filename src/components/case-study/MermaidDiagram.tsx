"use client";

import { useEffect, useId, useState } from "react";
import { cn } from "@/lib/utils";

/** Reads a CSS custom property as a concrete colour Mermaid can use. */
function token(name: string, fallback: string) {
  if (typeof window === "undefined") return fallback;
  const probe = document.createElement("span");
  probe.style.color = `var(${name})`;
  document.body.appendChild(probe);
  const value = getComputedStyle(probe).color || fallback;
  probe.remove();
  return value;
}

let initialised = false;

/**
 * Renders Mermaid source to SVG on the client (Mermaid is loaded lazily, so it
 * never ships in pages without diagrams). Themed from the site's tokens.
 * `securityLevel: "strict"` — diagram text is data, not HTML.
 */
export function MermaidDiagram({ code, label, className }: { code: string; label: string; className?: string }) {
  const rawId = useId();
  const id = `mmd-${rawId.replace(/[^a-zA-Z0-9]/g, "")}`;
  const [svg, setSvg] = useState<string | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const mermaid = (await import("mermaid")).default;
        if (!initialised) {
          mermaid.initialize({
            startOnLoad: false,
            securityLevel: "strict",
            theme: "base",
            fontFamily: "var(--font-inter), ui-sans-serif, system-ui, sans-serif",
            themeVariables: {
              darkMode: true,
              background: "transparent",
              primaryColor: token("--surface", "#22232e"),
              primaryBorderColor: token("--accent", "#8b5cf6"),
              primaryTextColor: token("--foreground", "#f5f4f8"),
              secondaryColor: token("--background-secondary", "#191a23"),
              tertiaryColor: token("--background", "#101116"),
              lineColor: token("--accent-secondary", "#b69cff"),
              textColor: token("--foreground", "#f5f4f8"),
              mainBkg: token("--surface", "#22232e"),
              nodeBorder: token("--accent", "#8b5cf6"),
              clusterBkg: token("--background-secondary", "#191a23"),
              actorBkg: token("--surface", "#22232e"),
              actorBorder: token("--accent", "#8b5cf6"),
              actorTextColor: token("--foreground", "#f5f4f8"),
              actorLineColor: token("--border", "#30313d"),
              signalColor: token("--accent-secondary", "#b69cff"),
              signalTextColor: token("--foreground", "#f5f4f8"),
              noteBkgColor: token("--background-secondary", "#191a23"),
              noteTextColor: token("--foreground", "#f5f4f8"),
              attributeBackgroundColorOdd: token("--surface", "#22232e"),
              attributeBackgroundColorEven: token("--background-secondary", "#191a23"),
              fontSize: "14px",
            },
          });
          initialised = true;
        }
        const { svg } = await mermaid.render(id, code);
        if (!cancelled) setSvg(svg);
      } catch {
        if (!cancelled) setError(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [code, id]);

  if (error) {
    return <p className="rounded-xl border border-dashed border-danger/50 p-4 text-sm text-foreground-secondary">This diagram could not be rendered.</p>;
  }

  return (
    <div
      role="img"
      aria-label={label}
      className={cn(
        "grid min-h-40 place-items-center overflow-x-auto rounded-2xl border border-border bg-background/50 p-5 [&_svg]:h-auto [&_svg]:max-w-full",
        className,
      )}
    >
      {svg ? (
        <div className="w-full [&>svg]:mx-auto" dangerouslySetInnerHTML={{ __html: svg }} />
      ) : (
        <span className="font-mono text-xs text-foreground-secondary">Rendering diagram…</span>
      )}
    </div>
  );
}
