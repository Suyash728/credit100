"""Realistic Indian credit-dispute sample cases with synthetic report and NOC text fixtures."""

from __future__ import annotations

from datetime import date, timedelta


def get_samples(today: date | None = None) -> list[dict]:
    """Return the 3 canonical Indian credit-dispute sample cases anchored to `today`."""
    ref = today or date.today()
    return [
        {
            "id": "day47_auto_loan",
            "title": "Day-47 Closed Auto Loan Ghost Default",
            "subtitle": "HDFC Auto Loan XXXX4821 · CIBIL Written-Off ₹42,800 vs NOC Closed ₹0",
            "lender": "HDFC Bank",
            "account_mask": "XXXX4821",
            "dispute_opened_date": (ref - timedelta(days=47)).isoformat(),
            "ref_date": ref.isoformat(),
            "io_reviewed": True,
            "expected_stage": "stage_2_overdue",
            "input": (
                "HDFC Auto Loan XXXX4821 closed with NOC dated 12 Oct 2026 showing ₹0 balance, "
                "yet CIBIL tradeline reports Written-Off ₹42,800 (120+ DPD) 47 days after formal "
                "dispute. CIC Internal Ombudsman rejected correction."
            ),
            "report_text": (
                "BUREAU CREDIT INFORMATION REPORT\n"
                "Consumer PAN: ABCDE1234F | Bureau: TransUnion CIBIL\n"
                "Tradeline 1: Lender HDFC Bank | Account No: 451299004821 | Type: Auto Loan\n"
                "Account Status: Written-Off | Current Balance: ₹42,800 | DPD: 120+ DPD\n"
                "Bureau: Experian | Lender: HDFC Bank | Account No: 451299004821\n"
                "Account Status: Closed | Current Balance: ₹0 | DPD: 0 DPD\n"
                "Dispute Reference: CIBIL-DISP-2026-88412 | Internal Ombudsman: Rejected\n"
            ),
            "noc_text": (
                "HDFC BANK LIMITED — NO OBJECTION CERTIFICATE & CLOSURE STATEMENT\n"
                "Loan Account No: 451299004821 | Asset: Auto Loan\n"
                "Closure Date: 2026-10-12 | Account Status: Closed\n"
                "Outstanding Principal & Interest: ₹0 | Overdue / DPD: 0 DPD\n"
                "Certified full and final settlement with zero dues.\n"
            ),
        },
        {
            "id": "day12_guarantor_error",
            "title": "Day-12 Fresh Guarantor Attribution Error",
            "subtitle": "Axis Bank MSME Loan XXXX9104 · Experian 60 DPD vs Guarantor Release",
            "lender": "Axis Bank",
            "account_mask": "XXXX9104",
            "dispute_opened_date": (ref - timedelta(days=12)).isoformat(),
            "ref_date": ref.isoformat(),
            "io_reviewed": False,
            "expected_stage": "stage_1_day0",
            "input": (
                "Experian credit report still lists borrower as active guarantor on Axis Bank "
                "MSME Term Loan XXXX9104 with ₹3,15,000 balance and 60 DPD despite bank release "
                "letter. Dispute submitted 12 days ago."
            ),
            "report_text": (
                "EXPERIAN CREDIT REPORT\n"
                "Consumer PAN: PQRSX9876K | Bureau: Experian\n"
                "Tradeline 1: Lender Axis Bank | Loan Account No: 918822009104\n"
                "Type: MSME Term Loan (Guarantor) | Account Status: Active - Guarantor Default\n"
                "Current Balance: ₹3,15,000 | DPD: 60 DPD\n"
            ),
            "noc_text": (
                "AXIS BANK — GUARANTOR LIABILITY RELEASE CERTIFICATE\n"
                "Loan Account No: 918822009104 | Date: 2026-12-01\n"
                "Status: Guarantor Released | Guarantor Liability Balance: ₹0 | DPD: 0\n"
                "Borrower has been formally discharged from guarantor obligations.\n"
            ),
        },
        {
            "id": "day68_settled_card",
            "title": "Day-68 Post-Settlement Credit Card DPD Error",
            "subtitle": "ICICI Card XXXX7730 · CRIF & Equifax 90+ DPD vs Closure Certificate",
            "lender": "ICICI Bank",
            "account_mask": "XXXX7730",
            "dispute_opened_date": (ref - timedelta(days=68)).isoformat(),
            "ref_date": ref.isoformat(),
            "io_reviewed": True,
            "expected_stage": "stage_2_overdue",
            "input": (
                "ICICI Bank Credit Card XXXX7730 settled in full with closure certificate, yet "
                "CRIF High Mark and Equifax report 90+ DPD and ₹18,400 balance 68 days after "
                "dispute."
            ),
            "report_text": (
                "MULTI-BUREAU CREDIT SUMMARY\n"
                "Consumer PAN: LMNOP4321Z | Card Account No: 5401220088997730\n"
                "Bureau: CRIF High Mark | Lender: ICICI Bank | Status: 90+ DPD Overdue | "
                "Balance: ₹18,400 | DPD: 90\n"
                "Bureau: Equifax | Lender: ICICI Bank | Status: 90+ DPD Overdue | "
                "Balance: ₹18,400 | DPD: 90\n"
                "Bureau: CIBIL | Lender: ICICI Bank | Status: Closed | Balance: ₹0 | DPD: 0\n"
            ),
            "noc_text": (
                "ICICI BANK — CREDIT CARD CLOSURE & NO DUES CERTIFICATE\n"
                "Card Account No: 5401220088997730 | Closure Date: 2026-09-18\n"
                "Status: Closed | Balance: ₹0 | DPD: 0\n"
            ),
        },
    ]


SAMPLES = get_samples()
