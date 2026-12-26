"""Seed credit-dispute cases for immediate audit testing."""

SAMPLES = [
    {
        "id": "day47_auto_loan",
        "title": "Day-47 Closed Auto Loan Ghost Default",
        "input": (
            "Borrower closed HDFC Auto Loan (ending 4821) with NOC dated 12 Oct 2026 showing "
            "₹0 balance, yet CIBIL tradeline still reports 'Written-Off ₹42,800'. Prior dispute "
            "raised 47 days ago; CIC Internal Ombudsman rejected closure."
        ),
    },
    {
        "id": "day12_guarantor_error",
        "title": "Day-12 Fresh Guarantor Attribution Error",
        "input": (
            "Experian report lists borrower as guarantor on an active MSME term loan (ending 9104) "
            "with 60+ DPD despite bank release letter. Dispute submitted 12 days ago."
        ),
    },
    {
        "id": "day68_settled_card",
        "title": "Day-68 Post-Settlement Credit Card DPD Error",
        "input": (
            "Credit card (ending 7730) settled in full with bank closure certificate, yet CRIF "
            "and Equifax continue reporting 90+ DPD 68 days after formal dispute."
        ),
    },
]
