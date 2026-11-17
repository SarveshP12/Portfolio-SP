import { readFileSync } from "node:fs";
import path from "node:path";
import { test as base, expect, type Page } from "@playwright/test";

export interface E2EState {
  cookie: string;
  repository_id: number;
  project_slug: string;
  case_study_slug: string;
}

export function state(): E2EState {
  return JSON.parse(readFileSync(path.join(__dirname, ".state", "state.json"), "utf8"));
}

export interface PageProblems {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
}

/** Collects JS errors, console errors and failed network requests for every test. */
export const test = base.extend<{ problems: PageProblems; signIn: () => Promise<void> }>({
  problems: async ({ page }, use) => {
    const p: PageProblems = { consoleErrors: [], pageErrors: [], failedRequests: [] };
    page.on("pageerror", (e) => p.pageErrors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") p.consoleErrors.push(m.text());
    });
    page.on("requestfailed", (r) => {
      const failure = r.failure()?.errorText ?? "";
      // Navigations and aborted prefetches are cancelled by the browser on purpose.
      if (!failure.includes("ERR_ABORTED")) p.failedRequests.push(`${r.method()} ${r.url()} ${failure}`);
    });
    page.on("response", (r) => {
      if (r.status() >= 500) p.failedRequests.push(`${r.status()} ${r.request().method()} ${r.url()}`);
    });
    await use(p);
  },
  signIn: async ({ context }, use) => {
    await use(async () => {
      await context.addCookies([{ name: "sos_session", value: state().cookie, url: "http://localhost:3100" }]);
    });
  },
});

export { expect };

/** No JS errors, no console errors, no failed or 5xx requests. */
export function expectClean(p: PageProblems, allowConsole: RegExp[] = []) {
  const consoleErrors = p.consoleErrors.filter((e) => !allowConsole.some((r) => r.test(e)));
  expect(p.pageErrors, "uncaught page errors").toEqual([]);
  expect(consoleErrors, "console errors").toEqual([]);
  expect(p.failedRequests, "failed network requests").toEqual([]);
}

export async function expectNoBrokenImages(page: Page) {
  const broken = await page.evaluate(async () => {
    const imgs = Array.from(document.images);
    await Promise.all(
      imgs.map((i) =>
        i.complete
          ? null
          : new Promise((r) => {
              i.addEventListener("load", r, { once: true });
              i.addEventListener("error", r, { once: true });
            }),
      ),
    );
    return imgs.filter((i) => i.currentSrc && i.naturalWidth === 0).map((i) => i.currentSrc);
  });
  expect(broken, "broken images").toEqual([]);
}

export async function expectNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, "horizontal page overflow (px)").toBeLessThanOrEqual(1);
}

export async function shot(page: Page, name: string, project: string) {
  await page.screenshot({ path: path.join(__dirname, "artifacts", "screenshots", `${project}-${name}.png`), fullPage: true });
}
