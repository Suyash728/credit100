import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import ApprovalModal from "./ApprovalModal";
import BureauMatrix from "./BureauMatrix";
import DiffCanvas from "./DiffCanvas";
import DossierPanel from "./DossierPanel";
import PenaltyTicker from "./PenaltyTicker";

afterEach(() => vi.restoreAllMocks());

describe("Studio Workspace Components", () => {
  it("renders PenaltyTicker metrics and overdue breach status", () => {
    render(
      <PenaltyTicker
        daysElapsed={47}
        overdueDays={17}
        penaltyInr={1700}
        disputeDate="2026-11-09"
        refDate="2026-12-26"
        isAdmissible
        ioGateStatus="CIC IO satisfied"
        ioReviewed
      />,
    );
    expect(screen.getByTestId("penalty-amount")).toHaveTextContent("₹1,700");
    expect(screen.getByText("Breach · +17 Days Overdue")).toBeInTheDocument();
    expect(screen.getByText("RB-IOS 2026 Admissible")).toBeInTheDocument();
  });

  it("shows the Day 30 deadline before delay compensation starts", () => {
    render(<PenaltyTicker daysElapsed={30} overdueDays={0} penaltyInr={0} isAdmissible />);
    expect(screen.getByText("Day 30 Deadline Reached")).toBeInTheDocument();
    expect(screen.getByTestId("penalty-amount")).toHaveTextContent("₹0");
    expect(screen.queryByText(/Breach/)).not.toBeInTheDocument();
  });

  it("renders BureauMatrix distinguishing Mismatch, Matched, and Not uploaded", () => {
    render(
      <BureauMatrix
        bureaus={[
          {
            bureau: "CIBIL",
            status: "Mismatch",
            detail: "Written-Off ₹42,800",
            account_mask: "XXXX4821",
          },
          { bureau: "Experian", status: "Matched", detail: "Closed ₹0", account_mask: "XXXX4821" },
          {
            bureau: "CRIF High Mark",
            status: "Not uploaded",
            detail: "Not uploaded",
            account_mask: null,
          },
          { bureau: "Equifax", status: "Not uploaded", detail: "Not uploaded", account_mask: null },
        ]}
      />,
    );
    expect(screen.getByText("2 of 4 bureaus ingested")).toBeInTheDocument();
    expect(screen.getByText("Mismatch · Written-Off ₹42,800")).toBeInTheDocument();
    expect(screen.getAllByText("Not uploaded")).toHaveLength(2);
  });

  it("renders the discrepant account in the forensic row", () => {
    render(
      <DiffCanvas
        discrepancies={[
          {
            field: "Account Status",
            bureau: "CIBIL",
            account_mask: "XXXX4821",
            report_value: "Written-Off",
            noc_value: "Closed",
            severity: "high",
            summary: "Mismatch",
          },
        ]}
        tradelines={[
          {
            bureau: "CIBIL",
            lender: "HDFC Bank",
            account_mask: "XXXX4821",
            account_type: "Auto Loan",
            status: "Written-Off",
            balance_inr: 42800,
            dpd: 120,
            guarantor: false,
          },
        ]}
      />,
    );
    expect(screen.getByText("1 Mismatch Found")).toBeInTheDocument();
    expect(screen.getByText("Written-Off")).toBeInTheDocument();
    expect(screen.getByText("(CIBIL · XXXX4821)")).toBeInTheDocument();
  });

  it("validates RB-IOS ₹30,00,000 cap in ApprovalModal and submits valid loss", async () => {
    const onConfirm = vi.fn();
    render(
      <ApprovalModal
        open
        penaltyInr={1700}
        overdueDays={17}
        ioGateStatus="Rejected"
        ioReviewed
        submitting={false}
        onClose={vi.fn()}
        onConfirm={onConfirm}
      />,
    );

    const input = screen.getByLabelText(/Documented Consequential Loss/);
    await userEvent.clear(input);
    await userEvent.type(input, "3500000");
    await userEvent.click(
      screen.getByRole("button", { name: /Confirm & Generate RB-IOS Dossier/ }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("30,00,000");
    expect(onConfirm).not.toHaveBeenCalled();

    await userEvent.clear(input);
    await userEvent.type(input, "125000");
    await userEvent.click(
      screen.getByRole("button", { name: /Confirm & Generate RB-IOS Dossier/ }),
    );
    expect(onConfirm).toHaveBeenCalledWith({
      consequentialLossInr: 125000,
      lossNote: "",
    });
  });

  it("renders DossierPanel with RBI citations and claim summary", () => {
    render(
      <DossierPanel
        caseId="day47_auto_loan"
        stage="stage_2_overdue"
        dossierMd="# RB-IOS 2026 Pack"
        citations={[
          {
            id: "rbi_pr_1042",
            code: "RBI PR1042",
            title: "RBI Press Release 1042",
            url: "https://rbidocs.rbi.org.in/example.pdf",
          },
        ]}
        penaltyInr={1700}
        consequentialLossInr={125000}
        totalClaimInr={126700}
      />,
    );
    expect(screen.getByText("₹1,26,700")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /RBI PR1042/ })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "PSU Bank RTI Annexure" })).not.toBeInTheDocument();
  });

  it("shows PSU Bank RTI Annexure tab when rtiAnnexureMd is provided", async () => {
    render(
      <DossierPanel
        caseId="sbi_case"
        stage="stage_2_overdue"
        dossierMd="# RB-IOS 2026 Pack"
        rtiAnnexureMd="# Annexure — RTI Act, 2005 Section 6(1) Application (State Bank of India)"
        citations={[]}
        penaltyInr={1700}
        consequentialLossInr={0}
        totalClaimInr={1700}
      />,
    );
    const rtiTab = screen.getByRole("tab", { name: "PSU Bank RTI Annexure" });
    await userEvent.tab();
    screen.getByRole("tab", { name: "Statutory Dossier" }).focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(rtiTab).toHaveFocus();
    expect(rtiTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Section 6(1)");
  });

  it("opens CMS Filing Guide drawer and copies mapped field values", async () => {
    render(
      <DossierPanel
        caseId="day47_auto_loan"
        stage="stage_2_overdue"
        dossierMd="# RB-IOS 2026 Pack"
        citations={[]}
        penaltyInr={1700}
        consequentialLossInr={125000}
        totalClaimInr={126700}
        disputeDate="2026-11-09"
        daysElapsed={47}
        overdueDays={17}
      />,
    );
    const user = userEvent.setup();
    const button = screen.getByRole("button", { name: "CMS Filing Guide" });
    await user.click(button);
    const dialog = screen.getByRole("dialog", { name: "RB-IOS 2026 CMS Filing Guide" });
    expect(dialog).toHaveTextContent("₹1,26,700");
    await user.click(screen.getByRole("button", { name: "Copy Statutory Claim ₹" }));
    expect(await navigator.clipboard.readText()).toContain("₹1,26,700");
    expect(dialog).toHaveTextContent("Copied");
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByRole("dialog", { name: "RB-IOS 2026 CMS Filing Guide" })).toBeNull();
    expect(button).toHaveFocus();
  });
});
