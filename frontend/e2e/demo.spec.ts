import fs from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const SCREENSHOT_DIR = process.env.AUDIT_SCREENSHOT_DIR;
test.use({ viewport: { width: 1440, height: 900 } });
test.describe.configure({ mode: "default" });

async function capture(page: Page, filename: string) {
  if (!SCREENSHOT_DIR) return;
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, filename), animations: "disabled" });
}

async function expectPersistentHeader(page: Page) {
  const header = await page.locator("header").boundingBox();
  expect(header).toMatchObject({ y: 0, height: 56 });
}

async function expectNoSeriousA11yViolations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  const blocking = violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => `${v.impact}: ${v.id} (${v.nodes.length}) ${v.helpUrl}`);
  expect(blocking, blocking.join("\n")).toEqual([]);
}

test("full Day-47 RB-IOS enforcement and Day-12 initial notice flows, axe clean", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);

  await page.goto("/");
  await expect(
    page.getByRole("main", { name: "Credit100 — Statutory Credit Dispute Auditor" }),
  ).toBeVisible();
  await expect(page.getByText("Backend Online")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("switch")).toContainText("Privacy Mode");
  await expectPersistentHeader(page);
  await capture(page, "onboarding.png");
  await expectNoSeriousA11yViolations(page);

  // Beat 1–3: Day-47 Auto Loan -> DiffCanvas, BureauMatrix, PenaltyTicker, HITL Modal
  await page.getByRole("button", { name: /Day-47 Closed Auto Loan/ }).click();

  const dialog = page.getByRole("dialog", {
    name: /Confirm Statutory Claim & Consequential Loss/,
  });
  await expect(dialog).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("penalty-amount")).toHaveText("₹1,700");
  await expect(page.getByText("4-Bureau Divergence Matrix")).toBeVisible();
  await expect(page.getByText("Written-Off", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("complementary", { name: "Agent trace", includeHidden: true }),
  ).toContainText("ingest_and_mask");
  await expectPersistentHeader(page);
  await capture(page, "enforcement.png");
  await expectNoSeriousA11yViolations(page);

  const initialFocus = dialog.getByLabel(/Documented Consequential Loss/);
  await expect(initialFocus).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(dialog.getByRole("button", { name: "Close confirmation dialog" })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(dialog.getByRole("button", { name: /Confirm & Generate/ })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(dialog.getByRole("button", { name: "Close confirmation dialog" })).toBeFocused();
  await page.keyboard.press("Escape");
  const trigger = page.getByRole("button", { name: "Confirm Loss & Generate Dossier" });
  await expect(trigger).toBeFocused();
  await trigger.click();
  await expect(initialFocus).toBeFocused();
  const deadline = await page.getByTestId("deadline-tick").boundingBox();
  const label = await page.getByTestId("deadline-label").boundingBox();
  expect(Math.abs(deadline!.x + deadline!.width / 2 - label!.x - label!.width / 2)).toBeLessThan(2);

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
  await expect(page.getByRole("link", { name: /RBI CRIF High Mark Release/ })).toHaveAttribute(
    "href",
    /prid=63521$/,
  );
  await expect(page.getByRole("link", { name: /RBI Equifax Release/ })).toHaveAttribute(
    "href",
    /prid=63523$/,
  );
  await expect(page.getByRole("link", { name: /RBI MD 13276/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /Download Markdown/ })).toBeVisible();
  await expect(page.getByText("Lender Nodal Officer · HDFC Bank")).toBeVisible();
  await expectPersistentHeader(page);
  await capture(page, "dossier.png");
  await expectNoSeriousA11yViolations(page);

  // Open CMS Filing Guide drawer and verify 1-click copy + axe clean
  await page.getByRole("button", { name: "CMS Filing Guide" }).click();
  const cmsDrawer = page.getByRole("dialog", { name: "RB-IOS 2026 CMS Filing Guide" });
  await expect(cmsDrawer).toBeVisible();
  await page.getByRole("button", { name: "Copy Statutory Claim ₹" }).click();
  await expect(cmsDrawer).toContainText("Copied");
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("₹1,26,700");
  await expectPersistentHeader(page);
  await capture(page, "cms-guide.png");
  await expectNoSeriousA11yViolations(page);
  await page.getByRole("button", { name: "Done" }).click();
  await expect(cmsDrawer).toBeHidden();
  await expect(page.getByRole("button", { name: "CMS Filing Guide" })).toBeFocused();

  // Beat 5: Switch to Day-12 Guarantor Error -> skips modal, emits Initial Parallel Notice
  await page.getByRole("button", { name: "New Audit" }).click();
  await page.getByRole("button", { name: /Day-12 Fresh Guarantor/ }).click();
  await expect(page.getByRole("heading", { name: /Initial Parallel Notice/ })).toBeVisible({
    timeout: 20_000,
  });
  await expect(dialog).toBeHidden();
  await expect(page.getByTestId("penalty-amount")).toHaveText("₹0");
  await expectPersistentHeader(page);
  await capture(page, "initial-notice.png");
  await expectNoSeriousA11yViolations(page);
});

test("SBI three-bureau audit resumes over SSE and exports both documents", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/");
  const badge = page.getByRole("switch", { name: "Privacy Mode" });
  await expect(page.getByText("Backend Online")).toBeVisible();
  await badge.click();
  await expect(badge).toBeChecked();

  const submitted = page.waitForRequest(
    (request) => request.method() === "POST" && request.url().endsWith("/api/runs"),
  );
  await page.getByRole("button", { name: /Day-68 Post-Settlement/ }).click();
  expect((await submitted).postDataJSON().privacy_mode).toBe(true);
  const modal = page.getByRole("dialog", { name: /Confirm Statutory Claim/ });
  await expect(modal).toBeVisible();
  await expect(page.getByTestId("penalty-amount")).toHaveText("₹3,800");
  await expectNoSeriousA11yViolations(page);
  const tail = page.waitForResponse((response) => /\/events\?cursor=[1-9]/.test(response.url()));
  await modal.getByRole("button", { name: /Confirm & Generate/ }).click();
  expect((await tail).headers()["content-type"]).toContain("text/event-stream");

  const matrix = page.getByRole("region", { name: "4-Bureau Divergence Matrix" });
  await expect(matrix).toContainText("3 of 4 bureaus ingested");
  await expect(matrix.getByText("Mismatch · 90+ DPD Overdue ₹18,400")).toHaveCount(2);
  await expect(matrix.getByText("Matched · Closed ₹0")).toBeVisible();
  await expect(matrix.getByText("Not uploaded")).toHaveCount(1);

  const panel = page.getByRole("region", { name: "RB-IOS 2026 CMS Filing Pack" });
  const statutory = panel.getByRole("tab", { name: "Statutory Dossier" });
  const annexure = panel.getByRole("tab", { name: "PSU Bank RTI Annexure" });
  await expect(statutory).toHaveAttribute("aria-selected", "true");
  await expect(panel.getByRole("tabpanel")).toContainText("₹3,800");
  await expectNoSeriousA11yViolations(page);

  async function verifyExport(copy: string, filename: string, evidence: string) {
    await panel.getByRole("button", { name: copy }).click();
    expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(evidence);
    const pending = page.waitForEvent("download");
    await panel.getByRole("button", { name: /Download Markdown/ }).click();
    const download = await pending;
    expect(download.suggestedFilename()).toBe(filename);
    expect(fs.readFileSync((await download.path())!, "utf-8")).toContain(evidence);
  }
  await verifyExport("Copy CMS Summary", "credit100-day68_settled_card.md", "₹3,800");
  await statutory.focus();
  await page.keyboard.press("ArrowRight");
  await expect(annexure).toBeFocused();
  await expect(panel.getByRole("tabpanel")).toContainText("State Bank of India");
  await verifyExport(
    "Copy RTI Annexure",
    "credit100-day68_settled_card-rti-annexure.md",
    "Section 6(1)",
  );
  await expectPersistentHeader(page);
  await capture(page, "sbi-rti-annexure.png");
  await expectNoSeriousA11yViolations(page);
});

test("multipart PDF errors preserve the upload form and SSE disconnect polls to completion", async ({
  page,
}) => {
  await page.route("**/health", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.data.privacy_mode = true;
    await route.fulfill({ response, json: body });
  });
  await page.route("**/api/runs/*/events?*", (route) => route.abort());
  await page.goto("/");
  await expect(page.getByRole("switch", { name: "Privacy Mode" })).toBeDisabled();
  await expect(page.getByText("Local GPU (Server)", { exact: false })).toBeVisible();

  const report = page.locator("#report-pdf-input");
  const noc = page.locator("#noc-pdf-input");
  const date = page.getByLabel(/Prior Dispute Date/);
  const submit = page.getByRole("button", { name: "Run Statutory Audit" });
  await report.setInputFiles({
    name: "damaged.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.7\ncorrupt"),
  });
  await noc.setInputFiles(path.join(process.cwd(), "e2e/fixtures/noc.pdf"));
  await date.fill(new Date().toISOString().slice(0, 10));
  await submit.click();
  const auditAlert = page.getByRole("main").getByRole("alert");
  await expect(auditAlert).toContainText("Corrupt or unreadable PDF");
  await expect(date).not.toHaveValue("");
  await expect(page.getByText("noc.pdf")).toBeVisible();
  await capture(page, "upload-error.png");
  await expectNoSeriousA11yViolations(page);

  await report.setInputFiles(path.join(process.cwd(), "e2e/fixtures/report.pdf"));
  const fallback = page.waitForRequest((request) => /\/api\/runs\/[^/?]+$/.test(request.url()));
  await submit.click();
  await fallback;
  await expect(page.getByRole("heading", { name: /Initial Parallel Notice/ })).toBeVisible();
  await expect(auditAlert).toHaveCount(0);
  await expect(page.getByText("1 of 4 bureaus ingested")).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Agent trace" })).toContainText(
    "extract_structured",
  );
  await expectPersistentHeader(page);
  await capture(page, "uploaded-audit.png");
  await expectNoSeriousA11yViolations(page);
});
