"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

export type ExpertiseView = "specialisations" | "graph" | "index";
export const VIEW_ORDER: ExpertiseView[] = ["specialisations", "graph", "index"];

interface ExpertiseState {
  view: ExpertiseView;
  /** +1 when moving to a later tab, -1 when moving back (drives the slide). */
  direction: number;
  setView: (view: ExpertiseView) => void;
  selected: string | null;
  select: (id: string | null) => void;
  /** Select a graph node and switch to the graph view (used by the cards). */
  trace: (id: string) => void;
}

const Ctx = createContext<ExpertiseState | null>(null);

export function GraphSelectionProvider({ children }: { children: ReactNode }) {
  const [[view, direction], setViewState] = useState<[ExpertiseView, number]>(["specialisations", 1]);
  const setView = useCallback(
    (next: ExpertiseView) =>
      setViewState(([cur]) => [next, VIEW_ORDER.indexOf(next) >= VIEW_ORDER.indexOf(cur) ? 1 : -1]),
    [],
  );
  const [selected, setSelected] = useState<string | null>(null);

  const trace = useCallback((id: string) => {
    setSelected(id);
    setView("graph");
  }, [setView]);

  const value = useMemo(
    () => ({ view, direction, setView, selected, select: setSelected, trace }),
    [view, direction, setView, selected, trace],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useGraphSelection() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useGraphSelection must be used inside GraphSelectionProvider");
  return ctx;
}
