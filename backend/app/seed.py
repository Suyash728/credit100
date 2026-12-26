"""Realistic Indian credit-dispute sample cases with authentic report and NOC text fixtures."""

from __future__ import annotations

from datetime import date, timedelta


def get_samples(today: date | None = None) -> list[dict]:
    """Return the 3 canonical Indian credit-dispute sample cases anchored to `today`."""
    ref = today or date.today()
    d47 = ref - timedelta(days=47)
    d12 = ref - timedelta(days=12)
    d68 = ref - timedelta(days=68)

    return [
        {
            "id": "day47_auto_loan",
            "title": "Day-47 Closed Auto Loan Ghost Default",
            "subtitle": "HDFC Auto Loan XXXX4821 · CIBIL Written-Off ₹42,800 vs NOC Closed ₹0",
            "lender": "HDFC Bank",
            "account_mask": "XXXX4821",
            "dispute_opened_date": d47.isoformat(),
            "ref_date": ref.isoformat(),
            "io_reviewed": True,
            "expected_stage": "stage_2_overdue",
            "input": (
                "Rohan Deshmukh closed HDFC Bank Auto Loan (XXXX4821) via NEFT full settlement "
                "with NOC dated 12 Oct 2026 showing ₹0 balance, yet TransUnion CIBIL still "
                "reports 'Written-Off ₹42,800' (120+ DPD) 47 days after formal dispute. CIC "
                "Internal Ombudsman upheld rejection."
            ),
            "report_text": (
                "TRANSUNION CIBIL — CONSUMER CREDIT INFORMATION REPORT\n"
                "Control Number: CN-2026-44910821 | Generated Date: "
                f"{ref.isoformat()}\n"
                "Consumer Name: Rohan Deshmukh | DOB: 1991-06-14 | PAN: BNZPD4819K | "
                "Aadhaar: 4829 7710 3392\n"
                "\n"
                "ACCOUNT SUMMARY — TRADELINE 1 (TRANSUNION CIBIL)\n"
                "Bureau: CIBIL | Reporting Institution: HDFC Bank Ltd\n"
                "Account Number: 451299004821 | Account Type: Auto Loan | Ownership: Individual\n"
                "Sanctioned Amount: ₹8,40,000 | Date Opened: 2021-10-05 | "
                "Last Payment Date: 2026-10-12\n"
                "Account Status: Written-Off | Current Balance: ₹42,800 | Amount Overdue: ₹42,800\n"
                "Days Past Due (DPD): 120+ DPD (Sep 2026: 090, Oct 2026: 120, Nov 2026: 120)\n"
                "Dispute Ticket ID: CIBIL-DISP-2026-88412 | Dispute Date: "
                f"{d47.isoformat()}\n"
                "CIC Internal Ombudsman Outcome: Rejected on 2026-12-04 (Ref: IO/CIBIL/2026/1194)\n"
                "\n"
                "EXPERIAN INDIA — BUREAU TRADELINE EXTRACT\n"
                "Bureau: Experian | Reporting Institution: HDFC Bank Ltd\n"
                "Account Number: 451299004821 | Account Type: Auto Loan\n"
                "Account Status: Closed | Current Balance: ₹0 | DPD: 0 DPD | "
                "Closed Date: 2026-10-12\n"
            ),
            "noc_text": (
                "HDFC BANK LIMITED — RETAIL ASSETS LOAN CLOSURE & NO OBJECTION CERTIFICATE\n"
                "Branch: Senapati Bapat Road, Pune (IFSC: HDFC0000104) | Issue Date: 2026-10-12\n"
                "Borrower: Rohan Deshmukh | PAN: BNZPD4819K\n"
                "Loan Account No: 451299004821 | Product: New Car Auto Loan\n"
                "Final Settlement UTR: HDFC628501994821 | Date of Closure: 2026-10-12\n"
                "Account Status: Closed | Outstanding Principal, Interest & Penal Charges: ₹0\n"
                "Overdue / DPD: 0 DPD\n"
                "We confirm full and final repayment of all dues and release of hypothecation "
                "on vehicle registration MH-12-TR-4821.\n"
            ),
        },
        {
            "id": "day12_guarantor_error",
            "title": "Day-12 Fresh Guarantor Attribution Error",
            "subtitle": "Axis Bank MSME Loan XXXX9104 · Experian 60 DPD vs Guarantor Release",
            "lender": "Axis Bank",
            "account_mask": "XXXX9104",
            "dispute_opened_date": d12.isoformat(),
            "ref_date": ref.isoformat(),
            "io_reviewed": False,
            "expected_stage": "stage_1_day0",
            "input": (
                "Ananya Iyer's Experian CIR still tags her as active guarantor on Axis Bank "
                "MSME Term Loan (XXXX9104) showing ₹3,15,000 balance and 60 DPD despite bank "
                "guarantor release letter. Dispute filed 12 days ago."
            ),
            "report_text": (
                "EXPERIAN CREDIT INFORMATION COMPANY OF INDIA — CONSUMER CIR\n"
                f"Report Reference: EXP-IN-2026-773120 | Report Date: {ref.isoformat()}\n"
                "Consumer Name: Ananya Iyer | PAN: AAFPI7329M | Aadhaar: 6190 4412 8805\n"
                "\n"
                "ACCOUNT DETAILS — TRADELINE 1\n"
                "Bureau: Experian | Lender: Axis Bank Ltd\n"
                "Loan Account No: 918822009104 | Account Type: MSME Term Loan | "
                "Ownership: Guarantor\n"
                "Sanctioned Amount: ₹12,00,000 | Account Status: Active - Guarantor Default\n"
                "Current Balance: ₹3,15,000 | Days Past Due (DPD): 60 DPD\n"
                f"Dispute Submitted Date: {d12.isoformat()} (Ticket: EXP-DISP-991042)\n"
                "Internal Ombudsman Status: Pending initial 30-day investigation window\n"
            ),
            "noc_text": (
                "AXIS BANK LIMITED — SME CREDIT OPERATIONS, BENGALURU (IFSC: UTIB0000009)\n"
                "CERTIFICATE OF DISCHARGE & GUARANTOR LIABILITY RELEASE\n"
                "Certificate Date: 2026-12-01 | Borrower Entity: Kaveri Precision Components\n"
                "Loan Account No: 918822009104 | Former Guarantor: Ananya Iyer (PAN: AAFPI7329M)\n"
                "Status: Guarantor Released | Guarantor Liability Balance: ₹0 | DPD: 0\n"
                "Pursuant to substitution of collateral and personal guarantee restructuring, "
                "Ananya Iyer stands irrevocably discharged from all guarantor obligations.\n"
            ),
        },
        {
            "id": "day68_settled_card",
            "title": "Day-68 Post-Settlement Credit Card DPD Error",
            "subtitle": "State Bank of India Card XXXX7730 · CRIF & Equifax 90+ DPD vs NOC",
            "lender": "State Bank of India",
            "account_mask": "XXXX7730",
            "dispute_opened_date": d68.isoformat(),
            "ref_date": ref.isoformat(),
            "io_reviewed": True,
            "expected_stage": "stage_2_overdue",
            "input": (
                "Vikramaditya Nair cleared his State Bank of India Credit Card (XXXX7730) with "
                "a full-and-final closure certificate, yet CRIF High Mark and Equifax still "
                "report 90+ DPD and ₹18,400 overdue 68 days after formal dispute."
            ),
            "report_text": (
                "MULTI-BUREAU CREDIT RECONCILIATION REPORT\n"
                f"Applicant: Vikramaditya Nair | PAN: ADMPN8412R | Audit Date: {ref.isoformat()}\n"
                "Card Account No: 5401220088997730\n"
                "\n"
                "1) Bureau: CRIF High Mark | Lender: State Bank of India | Type: Credit Card\n"
                "   Account Status: 90+ DPD Overdue | Current Balance: ₹18,400 | DPD: 90 DPD\n"
                "2) Bureau: Equifax | Lender: State Bank of India | Type: Credit Card\n"
                "   Account Status: 90+ DPD Overdue | Current Balance: ₹18,400 | DPD: 90 DPD\n"
                "3) Bureau: CIBIL | Lender: State Bank of India | Type: Credit Card\n"
                "   Account Status: Closed | Current Balance: ₹0 | DPD: 0 DPD\n"
                "\n"
                f"Formal Dispute Raised: {d68.isoformat()} (Ref: CRIF-GRV-2026-30118)\n"
                "CIC Internal Ombudsman Outcome: Complaint closed without bureau correction\n"
            ),
            "noc_text": (
                "STATE BANK OF INDIA (SBI) — CARD & RETAIL CLOSURE NO DUES CERTIFICATE\n"
                "Issuing Office: SBI Corporate Centre, Nariman Point, Mumbai (IFSC: SBIN0000300)\n"
                "Cardholder: Vikramaditya Nair | PAN: ADMPN8412R\n"
                "Card Account No: 5401220088997730 | Payment UTR: SBIN81920047730\n"
                "Closure Date: 2026-09-18 | Account Status: Closed\n"
                "Outstanding Balance: ₹0 | Overdue / DPD: 0 DPD\n"
                "Certified that the above credit card account stands closed with zero dues.\n"
            ),
        },
    ]


SAMPLES = get_samples()
