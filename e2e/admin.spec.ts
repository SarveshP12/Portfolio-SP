import { expect, expectClean, expectNoHorizontalOverflow, shot, state, test } from "./fixtures";

// The signed-out console calls /auth/me and gets 401 by design.
const EXPECTED_401 = [/401 \(Unauthorized\)/];

test.describe("admin console", () => {
  test("signed out: only the sign-in prompt, no private data", async ({ page, problems }, info) => {
    await page.goto("/admin");
    await expect(page.getByText(/sign in with github/i).first()).toBeVisible();
    await expect(page.getByText("octo-admin/demo")).toHaveCount(0);
    await expectNoHorizontalOverflow(page);
    await shot(page, "admin-signed-out", info.project.name);
    expectClean(problems, EXPECTED_401);
  });

  test("dashboard lists repositories and opens repository detail", async ({ page, problems, signIn }, info) => {
    await signIn();
    await page.goto("/admin");
    const nav = page.getByRole("navigation", { name: "Admin sections" });
    await expect(nav.getByRole("link", { name: "Repositories" })).toHaveAttribute("aria-current", "page");
    const repo = page.getByText("octo-admin/demo").first();
    await expect(repo).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await shot(page, "admin-dashboard", info.project.name);

    await page.goto(`/admin/repositories/${state().repository_id}`);
    await expect(page.getByText("Technical documentation").first()).toBeVisible();
    await expect(page.getByRole("list", { name: "Documentation versions" }).first()).toBeVisible();
    await expect(page.getByText(/files/i).first()).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await shot(page, "admin-repository", info.project.name);
    expectClean(problems);
  });

  test("documentation approval queue: approve the draft version", async ({ page, problems, signIn }, info) => {
    test.skip(info.project.name !== "desktop", "state-changing flow runs once");
    await signIn();
    await page.goto(`/admin/repositories/${state().repository_id}`);
    const approve = page.getByRole("button", { name: "Approve", exact: true }).first();
    await expect(approve).toBeVisible();
    await approve.click();
    await expect(page.getByRole("button", { name: "Publish", exact: true }).first()).toBeVisible();
    await shot(page, "admin-doc-approved", info.project.name);
    expectClean(problems);
  });

  test("activity dashboard: heatmap and filters", async ({ page, problems, signIn }, info) => {
    await signIn();
    await page.goto("/admin/activity");
    await expect(page.getByText("Contribution heatmap").first()).toBeVisible();
    await expect(page.getByText("Recent events").first()).toBeVisible();
    await expect(page.getByText(/Add item catalogue endpoints/).first()).toBeVisible();
    const selects = page.locator("select");
    expect(await selects.count()).toBeGreaterThan(0);
    await selects.first().selectOption({ index: 1 });
    await expect(page.getByText("Contribution heatmap").first()).toBeVisible();
    // Webhook deliveries panel (T-102): the seeded ping delivery is listed as processed.
    await expect(page.getByRole("heading", { name: "Recent deliveries" })).toBeVisible();
    const deliveries = page.getByRole("list", { name: "Webhook deliveries" });
    await expect(deliveries.getByText("ping").first()).toBeVisible();
    await expect(deliveries.getByText("ok").first()).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await shot(page, "admin-activity", info.project.name);
    expectClean(problems);
  });

  test("progress console: review queue and accepting a suggestion", async ({ page, problems, signIn }, info) => {
    await signIn();
    await page.goto("/admin/progress");
    await expect(page.getByText("Telemetry ingestion").first()).toBeVisible();
    await expect(page.getByText("Item catalogue API").first()).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await shot(page, "admin-progress", info.project.name);
    if (info.project.name === "desktop") {
      const pub = async () =>
        (await (await page.request.get(`/api/backend/public/projects/${state().case_study_slug}/progress`)).json()) as {
          features: { title: string }[];
        };
      const before = (await pub()).features.length;
      const accept = page.getByRole("button", { name: /^Accept “/ }).first();
      await expect(accept).toBeVisible();
      await accept.click();
      await expect(page.getByText(/approved|verified/i).first()).toBeVisible();
      // Approved content becomes public; unapproved content stays private.
      const after = await pub();
      expect(after.features.length).toBe(before + 1);
      expect(after.features.map((f) => f.title)).not.toContain("Internal experiment");
    }
    expectClean(problems);
  });

  test("writing: list posts and add a LinkedIn post", async ({ page, problems, signIn }, info) => {
    await signIn();
    await page.goto("/admin/writing");
    const nav = page.getByRole("navigation", { name: "Admin sections" });
    await expect(nav.getByRole("link", { name: "Writing" })).toHaveAttribute("aria-current", "page");
    const list = page.getByRole("list", { name: "Writing entries" });
    await expect(list.getByText("E2E seeded LinkedIn post", { exact: true })).toBeVisible();
    await expect(list.getByText("Hidden", { exact: true })).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await shot(page, "admin-writing", info.project.name);

    if (info.project.name === "desktop") {
      const form = page.getByRole("form", { name: "Add a post" });
      // Wrong host: the backend refuses it and the reason is shown.
      await form.getByLabel(/Post link/).fill("https://example.com/posts/not-linkedin");
      await form.getByLabel(/^Title/).fill("Browser-test post");
      await form.getByRole("button", { name: "Add post" }).click();
      await expect(page.getByRole("alert").filter({ hasText: "Not saved" })).toContainText("Not a LinkedIn link");

      await form.getByLabel(/Post link/).fill("https://www.linkedin.com/posts/e2e-browser-activity-2?utm_source=share");
      await form.getByLabel(/Opening lines/).fill("Added through the admin form.");
      await form.getByLabel("Topic").selectOption("software");
      await form.getByRole("button", { name: "Add post" }).click();
      await expect(page.getByRole("status").filter({ hasText: "Added “Browser-test post”" })).toBeVisible();
      await expect(list.getByText("Browser-test post", { exact: true })).toBeVisible();

      const pub = (await (await page.request.get("/api/backend/public/writing")).json()) as {
        entries: { title: string; url: string }[];
      };
      const added = pub.entries.find((e) => e.title === "Browser-test post");
      expect(added?.url, "tracking query is dropped").toBe("https://www.linkedin.com/posts/e2e-browser-activity-2");
      expect(pub.entries.map((e) => e.title)).not.toContain("E2E hidden LinkedIn post");
    }
    expectClean(problems, [/422 \(Unprocessable/]);
  });
});
