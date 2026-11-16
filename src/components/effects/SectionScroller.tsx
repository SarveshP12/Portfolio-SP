"use client";

import { useEffect } from "react";
import { useMediaQuery, usePrefersReducedMotion } from "@/hooks/useMediaQuery";

const QUIET_GAP = 260; // ms of wheel silence needed before the next glide (absorbs trackpad inertia)
const EDGE = 4; // px tolerance when deciding if a section's edge is in view
const MIN_OVERFLOW = 48; // px a section must overflow the viewport before it is paged through

/** Smooth, symmetric ease — gentle start, long soft landing. */
const ease = (t: number) => (t < 0.5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2);

/** Longer distances get a little more time so speed feels constant-ish. */
const durationFor = (distance: number) => Math.min(1200, Math.max(750, 600 + distance * 0.25));

const isTyping = (el: Element | null) =>
  !!el && (el.matches("input, textarea, select, [contenteditable=''], [contenteditable='true']") || el.closest("[role='tablist']") !== null);

/**
 * Section-wise smooth scrolling for the homepage.
 *
 * - Wheel (desktop, fine pointer): each gesture glides to the next/previous
 *   section. Sections taller than the viewport are paged through in large
 *   glides that stop exactly at the section's end, so nothing is skipped.
 * - Keyboard: ↓ / PageDown / Space and ↑ / PageUp / Shift+Space glide the same way.
 * - In-page links (nav, buttons, "/#section"): glide with the same easing on
 *   every device instead of the browser's default smooth scroll.
 * - Touch keeps native momentum with proximity snapping to section tops (CSS).
 * - Reduced motion: everything stays native.
 */
export function SectionScroller() {
  const finePointer = useMediaQuery("(pointer: fine) and (min-width: 1024px)");
  const reducedMotion = usePrefersReducedMotion();

  useEffect(() => {
    if (reducedMotion) return;

    const root = document.documentElement;
    let frame = 0;
    let animating = false;
    /** Set by a glide; cleared by the next fresh wheel gesture. */
    let awaitingFreshGesture = false;

    const navHeight = () => parseFloat(getComputedStyle(root).getPropertyValue("--nav-height")) * 16 || 64;

    const sections = () =>
      Array.from(document.querySelectorAll<HTMLElement>("main section[id]"))
        .filter((el) => !el.parentElement?.closest("section[id]"))
        .map((el) => {
          const rect = el.getBoundingClientRect();
          const bottom = rect.bottom + window.scrollY;
          // Where the content ends — bottom padding alone is never worth an extra glide.
          const padding = parseFloat(getComputedStyle(el).paddingBottom) || 0;
          return { top: rect.top + window.scrollY, bottom, contentBottom: bottom - Math.max(0, padding - 24) };
        });

    const stop = () => {
      cancelAnimationFrame(frame);
      animating = false;
      root.style.scrollBehavior = "";
      root.style.scrollSnapType = "";
    };

    const glideTo = (target: number) => {
      const start = window.scrollY;
      const max = root.scrollHeight - window.innerHeight;
      const end = Math.max(0, Math.min(target, max));
      if (Math.abs(end - start) < 2) return false;

      stopFree();
      cancelAnimationFrame(frame);
      animating = true;
      awaitingFreshGesture = true;
      root.style.scrollBehavior = "auto"; // CSS smooth scrolling would fight each frame
      root.style.scrollSnapType = "none"; // so would snapping on touch devices
      const duration = durationFor(Math.abs(end - start));
      const t0 = performance.now();
      const step = (now: number) => {
        const t = Math.min(1, (now - t0) / duration);
        window.scrollTo(0, start + (end - start) * ease(t));
        if (t < 1) frame = requestAnimationFrame(step);
        else stop();
      };
      frame = requestAnimationFrame(step);
      return true;
    };

    /** Where a one-step move in `dir` should land, or null at the ends. */
    const targetFor = (dir: 1 | -1): number | null => {
      const list = sections();
      if (list.length === 0) return null;

      const nav = navHeight();
      const y = window.scrollY;

      // Current = last section whose top has reached the area under the nav.
      let index = 0;
      list.forEach((s, i) => {
        if (s.top <= y + nav + EDGE) index = i;
      });
      const current = list[index];

      // A tall section is paged through in large steps that never cross its edges.
      const page = (window.innerHeight - nav) * 0.8;
      const sectionStart = Math.max(0, current.top - nav);
      const endOf = (s: (typeof list)[number]) => {
        const start = Math.max(0, s.top - nav);
        const overflowEnd = s.contentBottom - window.innerHeight;
        return overflowEnd - start < MIN_OVERFLOW ? start : overflowEnd;
      };
      // The footer is treated as part of the last section.
      const isLast = index === list.length - 1;
      const sectionEnd = isLast ? root.scrollHeight - window.innerHeight : endOf(current);

      if (dir > 0) {
        if (y < sectionEnd - EDGE) return Math.min(y + page, sectionEnd);
        const next = list[index + 1];
        return next ? next.top - nav : null;
      }
      if (y > sectionStart + EDGE) return Math.max(y - page, sectionStart);
      const prev = list[index - 1];
      // Land on the end of a tall section, or the start of a short one.
      return prev ? endOf(prev) : null;
    };

    /* ── Free scrolling inside sections taller than the viewport ── */
    let freeTarget: number | null = null;
    let freeFrame = 0;
    const freeStep = () => {
      if (freeTarget === null) return;
      const y = window.scrollY;
      const diff = freeTarget - y;
      // Snap the last couple of pixels — scroll positions are rounded, so tiny
      // easing steps would never land and the loop would spin forever.
      if (Math.abs(diff) < 2) {
        window.scrollTo(0, freeTarget);
        freeTarget = null;
        root.style.scrollBehavior = "";
        return;
      }
      window.scrollTo(0, y + diff * 0.2);
      freeFrame = requestAnimationFrame(freeStep);
    };
    const freeScrollTo = (target: number) => {
      root.style.scrollBehavior = "auto";
      const running = freeTarget !== null;
      freeTarget = target;
      if (!running) freeFrame = requestAnimationFrame(freeStep);
    };
    const stopFree = () => {
      cancelAnimationFrame(freeFrame);
      freeTarget = null;
    };

    /**
     * A notched mouse wheel sends large whole-number steps (≈100/120 px, or
     * line/page units); trackpads send many small, often fractional deltas.
     */
    const isWheelNotch = (e: WheelEvent) =>
      e.deltaMode !== 0 || (Math.abs(e.deltaY) >= 50 && Number.isInteger(e.deltaY));

    /** Normalise wheel delta to pixels (Firefox reports lines/pages). */
    const pixels = (e: WheelEvent) =>
      e.deltaMode === 1 ? e.deltaY * 16 : e.deltaMode === 2 ? e.deltaY * window.innerHeight : e.deltaY;

    /** Scroll bounds of the section under the nav, measured at scroll position `y`. */
    const boundsAt = (y: number) => {
      const list = sections();
      if (list.length === 0) return null;
      const nav = navHeight();
      let index = 0;
      list.forEach((s, i) => {
        if (s.top <= y + nav + EDGE) index = i;
      });
      const s = list[index];
      const start = Math.max(0, s.top - nav);
      const overflowEnd = s.contentBottom - window.innerHeight;
      const isLast = index === list.length - 1;
      const end = isLast
        ? root.scrollHeight - window.innerHeight
        : overflowEnd - start < MIN_OVERFLOW
          ? start
          : overflowEnd;
      return { list, index, start, end, nav };
    };

    let lastWheel = 0;

    /**
     * One gesture = one section. Inside a tall section the wheel scrolls it
     * smoothly but stops at its edge; a *new* gesture at the edge (after a
     * short pause, so trackpad momentum can't chain) glides to the next one.
     */
    const onWheel = (e: WheelEvent) => {
      if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY) || e.deltaY === 0) return;
      // Let scrollable inner regions (menus, code blocks) scroll themselves.
      if (e.target instanceof Element && e.target.closest("[data-native-scroll]")) return;
      e.preventDefault();

      // Event time, not handling time — a busy frame must not look like a pause.
      const now = e.timeStamp;
      const fresh = now - lastWheel > QUIET_GAP;
      lastWheel = now;
      if (animating) return; // a glide is running — swallow its momentum
      // Momentum left over from the gesture that triggered a glide is ignored too.
      if (awaitingFreshGesture && !fresh) return;
      awaitingFreshGesture = false;

      const dir = e.deltaY > 0 ? 1 : -1;
      const y = freeTarget ?? window.scrollY;
      const b = boundsAt(y);
      if (!b) return;

      // Room left inside this section → a mouse-wheel notch glides through the
      // rest of it in one step (a screen at most); a trackpad scrolls freely.
      // Either way it stops at the section's edge.
      const roomDown = dir > 0 && y < b.end - EDGE;
      const roomUp = dir < 0 && y > b.start + EDGE;
      if (roomDown || roomUp) {
        if (isWheelNotch(e)) {
          const pageSize = window.innerHeight - b.nav;
          glideTo(roomDown ? Math.min(y + pageSize, b.end) : Math.max(y - pageSize, b.start));
          return;
        }
        return freeScrollTo(roomDown ? Math.min(y + pixels(e), b.end) : Math.max(y + pixels(e), b.start));
      }

      // At the edge: only a fresh gesture moves on to the neighbouring section.
      if (!fresh) return;
      let target: number | null = null;
      if (dir > 0) {
        const next = b.list[b.index + 1];
        if (next) target = next.top - b.nav;
      } else {
        const prev = b.list[b.index - 1];
        if (prev) {
          const start = Math.max(0, prev.top - b.nav);
          const overflowEnd = prev.contentBottom - window.innerHeight;
          // Land on the end of a tall section, or the start of a short one.
          target = overflowEnd - start < MIN_OVERFLOW ? start : overflowEnd;
        }
      }
      if (target !== null) {
        stopFree();
        glideTo(target);
      }
    };

    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
      if (isTyping(document.activeElement)) return;
      if (document.body.style.overflow === "hidden") return; // mobile menu open

      const down = e.key === "ArrowDown" || e.key === "PageDown" || (e.key === " " && !e.shiftKey);
      const up = e.key === "ArrowUp" || e.key === "PageUp" || (e.key === " " && e.shiftKey);
      if (!down && !up) {
        if (animating) stop(); // any other key interrupts a glide
        return;
      }
      // Space on a focused button/link activates it — leave that alone.
      if (e.key === " " && document.activeElement?.matches("button, a, summary")) return;

      e.preventDefault();
      if (animating) return;
      const target = targetFor(down ? 1 : -1);
      if (target !== null) glideTo(target);
    };

    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const link = e.target instanceof Element ? e.target.closest<HTMLAnchorElement>("a[href]") : null;
      if (!link || link.target === "_blank") return;

      const url = new URL(link.href, window.location.href);
      if (url.pathname !== window.location.pathname || !url.hash) return;
      const el = document.getElementById(decodeURIComponent(url.hash.slice(1)));
      if (!el) return;

      // Stop Next's <Link> from doing its own (instant/CSS) scroll; its onClick still runs.
      e.preventDefault();
      const top = el.getBoundingClientRect().top + window.scrollY - navHeight();
      glideTo(el.id === "home" ? 0 : top);
      history.replaceState(history.state, "", url.hash);
    };

    // Direct user input cancels an in-flight glide.
    const interrupt = () => {
      stopFree();
      if (animating) stop();
    };

    if (finePointer) window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", interrupt);
    window.addEventListener("touchstart", interrupt, { passive: true });
    document.addEventListener("click", onClick, true); // capture: run before <Link>
    root.classList.add("section-snap");
    return () => {
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointerdown", interrupt);
      window.removeEventListener("touchstart", interrupt);
      document.removeEventListener("click", onClick, true);
      root.classList.remove("section-snap");
      stopFree();
      stop();
    };
  }, [finePointer, reducedMotion]);

  return null;
}
