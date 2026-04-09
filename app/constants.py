DOC_TYPES = [
    "claim_forms",
    "cheque_or_bank_details",
    "identity_document",
    "itemized_bill",
    "discharge_summary",
    "prescription",
    "investigation_report",
    "cash_receipt",
    "other",
]

# These mappings determine which classified pages are sent to each extraction agent.
AGENT_PAGE_ROUTING = {
    "id_agent": [
        "identity_document",
        "claim_forms",
        "cheque_or_bank_details",
    ],
    "discharge_summary_agent": [
        "discharge_summary",
        "prescription",
        "investigation_report",
    ],
    "itemized_bill_agent": [
        "itemized_bill",
        "cash_receipt",
    ],
}

EMPTY_ID_RESULT = {
    "patient_name": None,
    "date_of_birth": None,
    "id_numbers": [],
    "policy_number": None,
    "member_id": None,
    "insurer_name": None,
    "bank_account_number": None,
    "ifsc_code": None,
    "source_pages": [],
}

EMPTY_DISCHARGE_RESULT = {
    "diagnoses": [],
    "admission_date": None,
    "discharge_date": None,
    "treating_physicians": [],
    "hospital_name": None,
    "source_pages": [],
}

EMPTY_ITEMIZED_RESULT = {
    "currency": "INR",
    "items": [],
    "computed_total_amount": 0.0,
    "reported_total_amount": None,
    "source_pages": [],
}
