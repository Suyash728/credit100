import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function expectNoSeriousA11yViolations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  const blocking = violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => `${v.impact}: ${v.id} (${v.nodes.length}) ${v.helpUrl}`);
  expect(blocking, blocking.join("\n")).toEqual([]);
}

test("demo path: main audit flow, axe clean at each step", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("main", { name: "Credit100 — Statutory Credit Dispute Auditor" }),
  ).toBeVisible();
  await expectNoSeriousA11yViolations(page);

  await page.getByRole("button", { name: "Load sample case" }).click();
  await expect(
    page.getByRole("textbox", { name: "Dispute summary and closure evidence" }),
  ).not.toHaveValue("");

  await page.getByRole("button", { name: "Run audit" }).click();
  const approve = page.getByRole("button", { name: "Approve" });
  await expect(approve).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("complementary", { name: "Agent trace" })).toContainText(
    "ingest_and_mask",
  );
  await expectNoSeriousA11yViolations(page);

  await approve.click();
  await expect(page.getByRole("status")).toContainText("rbios_dossier_ready", { timeout: 20_000 });
  await expectNoSeriousA11yViolations(page);
});
