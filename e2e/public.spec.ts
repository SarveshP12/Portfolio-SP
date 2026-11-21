import { expect, expectClean, expectNoBrokenImages, expectNoHorizontalOverflow, shot, state, test } from "./fixtures";

test.describe("public site", () => {
  test("homepage renders, navigates and labels sample data", async ({ page, problems }, info) => {
    await page.goto("/");
    await expect(page.locator("h1").first()).toBeVisible();
    await expect(page.getByRole("navigation").first()).toBeVisible();
    // Engineering activity: real GitHub data (seeded public repo) or explicitly labelled sample data.
    const activity = page.locator("#activity, section:has-text('Engineering activity')").first();
    await activity.scrollIntoViewIfNeeded();
    await expect(activity).toBeVisible();
    const sample = await activity.getByText(/sample data/i).count();
    const real = await activity.getByText(/github/i).count();
    expect(sample + real, "activity source is labelled").toBeGreaterThan(0);
    await expectNoBrokenImages(page);
    await expectNoHorizontalOverflow(page);
    await shot(page, "home", info.project.name);
    expectClean(problems);
  });

  test("writing archive shows posts added in the admin, never hidden ones", async ({ page, problems }, info) => {
    await page.goto("/articles");
    const seeded = page.getByRole("link", { name: /E2E seeded LinkedIn post/ }).first();
    await expect(seeded).toBeVisible();
    await expect(seeded).toHaveAttribute("href", "https://www.linkedin.com/posts/e2e-visible-activity-1");
    await expect(page.getByText("E2E hidden LinkedIn post")).toHaveCount(0);
    // A real post exists, so the draft placeholders are gone.
    await expect(page.getByText(/draft placeholder/i)).toHaveCount(0);
    await expectNoHorizontalOverflow(page);
    await shot(page, "articles", info.project.name);
    expectClean(problems);
  });

  test("projects index links to detail pages", async ({ page, problems }, info) => {
    await page.goto("/projects");
    await expect(page.locator("h1").first()).toBeVisible();
    const link = page.locator(`a[href="/projects/${state().case_study_slug}"]`).first();
    await expect(link).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await shot(page, "projects", info.project.name);
    await link.click();
    await expect(page).toHaveURL(new RegExp(`/projects/${state().case_study_slug}$`));
    await expect(page.locator("h1").first()).toBeVisible();
    expectClean(problems);
  });

  test("case study shows only approved progress", async ({ page, problems }, info) => {
    await page.goto(`/projects/${state().case_study_slug}`);
    await expect(page.getByText("Item catalogue API").first()).toBeVisible();
    await expect(page.getByText("Payments").first()).toBeVisible();
    // Suggested-but-unapproved features and internal notes never appear publicly.
    await expect(page.getByText("Internal experiment")).toHaveCount(0);
    await expect(page.getByText("Not started.")).toHaveCount(0);
    await expect(page.getByText("Verified in review.")).toHaveCount(0);
    await expectNoBrokenImages(page);
    await expectNoHorizontalOverflow(page);
    await shot(page, "case-study", info.project.name);
    expectClean(problems);
  });

  test("repository project page: published documentation, diagrams and cited assistant", async ({ page, problems }, info) => {
    await page.goto(`/projects/repository/${state().repository_id}`);
    await expect(page.locator("h1").first()).toBeVisible();
    // Mermaid diagrams render to SVG.
    const diagram = page.locator("svg[id^='mermaid'], .mermaid svg, [data-diagram] svg").first();
    await diagram.scrollIntoViewIfNeeded();
    await expect(diagram).toBeVisible({ timeout: 20_000 });
    await expectNoHorizontalOverflow(page);
    await shot(page, "repository-project", info.project.name);

    // Assistant: loading → cited answer with links to the exact commit on GitHub.
    const input = page.locator("#assistant-input");
    await input.scrollIntoViewIfNeeded();
    await input.fill("Which API endpoints does it expose?");
    await page.getByRole("button", { name: "Send" }).click();
    const reply = page.getByTestId("assistant-reply").last();
    await expect(reply).toBeVisible({ timeout: 20_000 });
    await expect(reply).toHaveAttribute("data-mode", /extractive|llm/);
    const sources = reply.getByRole("list", { name: "Sources" }).getByRole("link");
    expect(await sources.count()).toBeGreaterThan(0);
    for (const href of await sources.evaluateAll((as) => as.map((a) => (a as HTMLAnchorElement).href))) {
      expect(href).toMatch(/^https:\/\/github\.com\/octo-admin\/demo\/blob\/[0-9a-f]{40}\//);
    }
    // Off-topic question: says it is not covered instead of inventing an answer.
    await input.fill("zebra quantum lasagna");
    await page.getByRole("button", { name: "Send" }).click();
    await expect(page.getByTestId("assistant-reply").last()).toHaveAttribute("data-mode", "none");
    await reply.scrollIntoViewIfNeeded();
    await shot(page, "assistant", info.project.name);
    expectClean(problems);
  });

  test("unknown project returns the not-found page", async ({ page }) => {
    const res = await page.goto("/projects/does-not-exist");
    expect(res?.status()).toBe(404);
  });
});
