"use client";

import { motion } from "motion/react";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { ButtonLink } from "@/components/ui/Button";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { primaryNav, routeNavMap, sectionNavAliases } from "@/data/navigation";
import { useActiveSection } from "@/hooks/useActiveSection";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { cn } from "@/lib/utils";
import { Wordmark } from "./Wordmark";

const sectionIds = [...primaryNav.map((item) => item.id), ...Object.keys(sectionNavAliases)];
// Desktop shows Contact as the "Let's Connect" button instead of a link.
const desktopNav = primaryNav.filter((item) => item.id !== "contact");

/**
 * Sticky site navigation. The CV action is passed in as a slot so this
 * client component stays free of server-only concerns.
 */
export function Navbar({ cvActionMobile }: { cvActionMobile: ReactNode }) {
  const pathname = usePathname();
  const isHome = pathname === "/";
  const observed = useActiveSection(sectionIds, isHome);
  const activeSection = observed ? (sectionNavAliases[observed] ?? observed) : null;
  const routeActive = routeNavMap.find((r) => pathname.startsWith(r.prefix))?.id ?? null;
  const activeId = isHome ? (activeSection ?? "home") : routeActive;

  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const isDesktop = useMediaQuery("(min-width: 1024px)");

  const close = useCallback((restoreFocus = false) => {
    setOpen(false);
    if (restoreFocus) toggleRef.current?.focus();
  }, []);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Close the mobile panel when the layout switches to desktop.
  const menuOpen = open && !isDesktop;

  // Escape to close, focus the first link on open, lock page scroll.
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close(true);
    };
    document.addEventListener("keydown", onKey);
    panelRef.current?.querySelector<HTMLElement>("a, [tabindex]")?.focus();
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [menuOpen, close]);

  return (
    <header
      className={cn(
        "fixed inset-x-0 top-0 z-50 h-(--nav-height) transition-[background-color,border-color] duration-300",
        scrolled || menuOpen
          ? "border-b border-border/70 bg-background/75 backdrop-blur-md"
          : "border-b border-foreground/10 bg-transparent",
      )}
    >
      <nav
        aria-label="Primary"
        className="mx-auto flex h-full w-full max-w-7xl items-center justify-between gap-6 px-5 sm:px-8 lg:px-12"
      >
        <Wordmark onClick={() => close()} />

        <ul className="hidden items-center gap-1 lg:flex xl:gap-3">
          {desktopNav.map((item) => {
            const isActive = item.id === activeId;
            return (
              <li key={item.id} className="relative">
                <Link
                  href={item.href}
                  aria-current={isActive ? (isHome ? "location" : "page") : undefined}
                  className={cn(
                    "relative block px-3 py-2 text-[0.9375rem] transition-colors",
                    isActive ? "text-foreground" : "text-foreground/75 hover:text-foreground",
                  )}
                >
                  {item.label}
                  {isActive && (
                    <motion.span
                      layoutId="nav-active"
                      aria-hidden
                      className="absolute inset-x-3 -bottom-1 h-[3px] rounded-full bg-accent"
                      transition={{ type: "spring", stiffness: 380, damping: 34 }}
                    />
                  )}
                </Link>
              </li>
            );
          })}
        </ul>

        <div className="flex items-center gap-2">
          <ButtonLink href="/#contact" size="sm" className="hidden h-10 px-4 sm:inline-flex" onClick={() => close()}>
            Let&apos;s Connect
            <ArrowUpRight aria-hidden className="size-4" />
          </ButtonLink>
          <button
            ref={toggleRef}
            type="button"
            className="grid size-10 place-items-center rounded-full border border-border text-foreground lg:hidden"
            aria-expanded={menuOpen}
            aria-controls="mobile-menu"
            onClick={() => setOpen((v) => !v)}
          >
            {menuOpen ? <X aria-hidden className="size-4" /> : <Menu aria-hidden className="size-4" />}
            <span className="sr-only">{menuOpen ? "Close menu" : "Open menu"}</span>
          </button>
        </div>
      </nav>

      <div
        id="mobile-menu"
        ref={panelRef}
        hidden={!menuOpen}
        className="h-[calc(100dvh-var(--nav-height))] overflow-y-auto border-t border-border/70 bg-background lg:hidden"
      >
        <ul className="mx-auto flex max-w-7xl flex-col px-5 py-6 sm:px-8">
          {primaryNav.map((item, i) => {
            const isActive = item.id === activeId;
            return (
              <li key={item.id} className="border-b border-border/60">
                <Link
                  href={item.href}
                  onClick={() => close()}
                  aria-current={isActive ? (isHome ? "location" : "page") : undefined}
                  className={cn(
                    "flex items-baseline gap-4 py-4 font-display text-2xl transition-colors",
                    isActive ? "text-foreground" : "text-foreground-secondary hover:text-foreground",
                  )}
                >
                  <span className={cn("font-mono text-xs", isActive ? "text-accent-secondary" : "text-foreground-secondary")}>
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-5 pb-10 sm:px-8">
          <ButtonLink href="/#contact" className="w-full sm:hidden" onClick={() => close()}>
            Let&apos;s Connect
            <ArrowUpRight aria-hidden className="size-4" />
          </ButtonLink>
          {cvActionMobile}
        </div>
      </div>
    </header>
  );
}
