
import json
from pathlib import Path

from app.services.structured_extraction.extraction_service import (
    StructuredExtractionService,
)


# ---------------------------------------------------------
# 1. Mock LLM callable
# ---------------------------------------------------------

def fake_llm(prompt: str) -> str:
    """
    Simulates an LLM response.
    No live LLM/API call is made.
    """

    mock_response = {
        "fields": {
            "schema_version": "1.0",
            "invoice_number": "INV-1001",
            "invoice_date": "2026-11-05",
            "due_date": "2026-12-05",
            "vendor_name": "XYZ Supplies",
            "buyer_name": "ABC Manufacturing",
            "purchase_order_number": "PO-1001",
            "currency": "INR",
            "subtotal": "120000",
            "tax_amount": None,
            "total_amount": "120000",
            "quantity": "100",
            "unit_price": "1200",
            "payment_terms": "Due 5 December 2026",
        }
    }

    return json.dumps(mock_response)


# ---------------------------------------------------------
# 2. Initialize the extraction service
# ---------------------------------------------------------

service = StructuredExtractionService(
    llm_callable=fake_llm
)


# ---------------------------------------------------------
# 3. Execute extraction
# ---------------------------------------------------------

result = service.extract(
    document_text=(
        "Invoice Number INV-1001. "
        "Invoice Date 05 November 2026. "
        "Due Date 05 December 2026. "
        "Vendor XYZ Supplies. "
        "Buyer ABC Manufacturing. "
        "PO Reference PO-1001. "
        "Currency INR. "
        "Subtotal INR 120000. "
        "Quantity 100 units. "
        "Unit Price INR 1200. "
        "Total INR 120000. "
        "Payment Terms Due 5 December 2026."
    ),
    document_type="invoice",
    source_document="INV-1001.docx",
)


# ---------------------------------------------------------
# 4. Display the result in PowerShell
# ---------------------------------------------------------

print("\n========== WEEK 5 DAY 2 EXTRACTION RESULT ==========\n")

print(
    json.dumps(
        result,
        indent=4,
        ensure_ascii=False,
    )
)


# ---------------------------------------------------------
# 5. Save the result as a JSON file
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week5"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

OUTPUT_FILE = (
    OUTPUT_DIR
    / "day2_mock_extraction.json"
)

with OUTPUT_FILE.open(
    "w",
    encoding="utf-8",
) as file:
    json.dump(
        result,
        file,
        indent=4,
        ensure_ascii=False,
    )

print("\n===================================================")
print("Extraction status:", result["extraction_status"])
print("Output JSON saved to:")
print(OUTPUT_FILE)
print("===================================================")
