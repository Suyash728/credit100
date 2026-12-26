import fs from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const SCREENSHOT_DIR = path.resolve(process.cwd(), "../.notes/design/screenshots");

async function expectNoSeriousA11yViolations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  const blocking = violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => `${v.impact}: ${v.id} (${v.nodes.length}) ${v.helpUrl}`);
  expect(blocking, blocking.join("\n")).toEqual([]);
}

test("full Day-47 RB-IOS enforcement and Day-12 initial notice flows, axe clean", async ({
  page,
}) => {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto("/");
  await expect(
    page.getByRole("main", { name: "Credit100 — Statutory Credit Dispute Auditor" }),
  ).toBeVisible();
  await expect(page.getByText("Backend Online")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("switch")).toContainText("Privacy Mode");
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "onboarding.png") });
  await expectNoSeriousA11yViolations(page);

  // Beat 1–3: Day-47 Auto Loan -> DiffCanvas, BureauMatrix, PenaltyTicker, HITL Modal
  await page.getByRole("button", { name: /Day-47 Closed Auto Loan/ }).click();

  const dialog = page.getByRole("dialog", {
    name: /Confirm Statutory Claim & Consequential Loss/,
  });
  await expect(dialog).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("penalty-amount")).toHaveText("₹1,700");
  await expect(page.getByText("4-Bureau Divergence Matrix")).toBeVisible();
  await expect(page.getByRole("cell", { name: "Written-Off" })).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Agent trace" })).toContainText(
    "ingest_and_mask",
  );
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "enforcement.png") });
  await expectNoSeriousA11yViolations(page);

  // Validate RB-IOS ₹30,00,000 cap inline warning
  const lossInput = page.getByLabel(/Documented Consequential Loss/);
  await lossInput.fill("3500000");
  await page.getByRole("button", { name: /Confirm & Generate RB-IOS Dossier/ }).click();
  await expect(dialog.getByRole("alert")).toContainText("30,00,000");

  // Confirm valid ₹1,25,000 loss -> RB-IOS 2026 CMS pack
  await lossInput.fill("125000");
  await page.getByRole("button", { name: /Confirm & Generate RB-IOS Dossier/ }).click();

  await expect(page.getByRole("heading", { name: "RB-IOS 2026 CMS Filing Pack" })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByRole("link", { name: /RBI PR1042/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /RBI MD 13276/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /Download Markdown/ })).toBeVisible();
  await expect(page.getByText("Lender Nodal Officer · HDFC Bank")).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, "dossier.png") });
  await expectNoSeriousA11yViolations(page);

  // Open CMS Filing Guide drawer and verify 1-click copy + axe clean
  await page.getByRole("button", { name: "CMS Filing Guide" }).click();
  const cmsDrawer = page.getByRole("dialog", { name: "RB-IOS 2026 CMS Filing Guide" });
  await expect(cmsDrawer).toBeVisible();
  await page.getByRole("button", { name: "Copy Statutory Claim ₹" }).click();
  await expect(cmsDrawer).toContainText("Copied");
  await expectNoSeriousA11yViolations(page);
  await page.getByRole("button", { name: "Done" }).click();
  await expect(cmsDrawer).toBeHidden();

  // Beat 5: Switch to Day-12 Guarantor Error -> skips modal, emits Initial Parallel Notice
  await page.getByRole("button", { name: "New Audit" }).click();
  await page.getByRole("button", { name: /Day-12 Fresh Guarantor/ }).click();
  await expect(page.getByRole("heading", { name: /Initial Parallel Notice/ })).toBeVisible({
    timeout: 20_000,
  });
  await expect(dialog).toBeHidden();
  await expect(page.getByTestId("penalty-amount")).toHaveText("₹0");
  await expectNoSeriousA11yViolations(page);
});
