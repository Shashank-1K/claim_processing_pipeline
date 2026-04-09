from app.agents.discharge_summary_agent import _merge_discharge_results
from app.agents.id_agent import _merge_identity_results
from app.agents.itemized_bill_agent import _merge_itemized_results


def test_merge_identity_results():
    result = _merge_identity_results(
        [
            {
                "patient_name": "John Doe",
                "date_of_birth": None,
                "id_numbers": [{"type": "aadhaar", "value": "1234"}],
                "policy_number": "",
                "member_id": "M001",
            },
            {
                "patient_name": "",
                "date_of_birth": "1990-01-01",
                "id_numbers": [{"type": "aadhaar", "value": "1234"}],
                "policy_number": "P-100",
                "insurer_name": "SuperClaims",
            },
        ]
    )
    assert result["patient_name"] == "John Doe"
    assert result["date_of_birth"] == "1990-01-01"
    assert result["policy_number"] == "P-100"
    assert len(result["id_numbers"]) == 1


def test_merge_discharge_results():
    result = _merge_discharge_results(
        [
            {
                "diagnoses": ["Fever", "Hypertension"],
                "admission_date": "2025-01-01",
                "treating_physicians": ["Dr A"],
            },
            {
                "diagnoses": ["Hypertension"],
                "discharge_date": "2025-01-03",
                "treating_physicians": ["Dr B"],
            },
        ]
    )
    assert result["admission_date"] == "2025-01-01"
    assert result["discharge_date"] == "2025-01-03"
    assert set(result["diagnoses"]) == {"Fever", "Hypertension"}
    assert set(result["treating_physicians"]) == {"Dr A", "Dr B"}


def test_merge_itemized_results():
    result = _merge_itemized_results(
        [
            {
                "currency": "INR",
                "reported_total_amount": 1000,
                "items": [
                    {
                        "description": "Room charges",
                        "quantity": 2,
                        "unit_price": 300,
                        "line_total": 600,
                    }
                ],
            },
            {
                "items": [
                    {
                        "description": "Medicines",
                        "quantity": 1,
                        "unit_price": 400,
                        "line_total": 400,
                    }
                ]
            },
        ]
    )
    assert result["reported_total_amount"] == 1000
    assert result["computed_total_amount"] == 1000
    assert len(result["items"]) == 2
