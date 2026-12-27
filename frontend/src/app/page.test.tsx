import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import Home from "./page";

afterEach(() => vi.unstubAllGlobals());

const SAMPLES = [
  {
    id: "day47_auto_loan",
    title: "Day-47 Closed Auto Loan Ghost Default",
    subtitle: "HDFC Auto Loan XXXX4821 · CIBIL Written-Off ₹42,800 vs NOC Closed ₹0",
    lender: "HDFC Bank",
    account_mask: "XXXX4821",
    dispute_opened_date: "2026-11-09",
    ref_date: "2026-12-26",
    io_reviewed: true,
    expected_stage: "stage_2_overdue" as const,
    input: "Day 47 sample",
  },
];

function mockHealthAndSamples(privacy = false) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (input: string) => {
      if (input.endsWith("/health")) {
        return {
          status: 200,
          ok: true,
          json: async () => ({
            success: true,
            data: { status: "up", privacy_mode: privacy, mock_mode: true },
            error: null,
          }),
        };
      }
      if (input.endsWith("/api/samples")) {
        return {
          status: 200,
          ok: true,
          json: async () => ({ success: true, data: SAMPLES, error: null }),
        };
      }
      return {
        status: 404,
        ok: false,
        json: async () => ({ success: false, data: null, error: "not found" }),
      };
    }),
  );
}

describe("Credit100 Studio Page", () => {
  it("renders persistent header, upload form, sample case cards, and ready trace rail", async () => {
    mockHealthAndSamples();
    render(<Home />);

    expect(
      screen.getByRole("main", { name: "Credit100 — Statutory Credit Dispute Auditor" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New Audit" })).toBeDisabled();
    expect(await screen.findByText("Backend Online")).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: /Day-47 Closed Auto Loan/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Agent trace" })).toHaveTextContent(
      "ingest_and_mask",
    );
  });

  it("distinguishes server-enforced privacy from the user preference", async () => {
    mockHealthAndSamples(true);
    render(<Home />);
    await screen.findByText("Backend Online");
    const badge = screen.getByRole("switch", { name: "Privacy Mode" });
    expect(badge).toBeChecked();
    expect(badge).toBeDisabled();
    expect(badge).toHaveTextContent("Local GPU (Server)");
  });

  it("validates missing PDFs inline without crashing", async () => {
    mockHealthAndSamples();
    render(<Home />);
    await screen.findByText("Backend Online");

    await userEvent.click(screen.getByRole("button", { name: "Run Statutory Audit" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Upload both the Credit Bureau Report PDF and Bank NOC PDF.",
    );
  });

  it("shows readable retry banner when backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Connection refused")));
    render(<Home />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Backend API unreachable");
    expect(screen.getByRole("button", { name: "Retry Connection" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("Backend Offline")).toBeInTheDocument());
  });
});
