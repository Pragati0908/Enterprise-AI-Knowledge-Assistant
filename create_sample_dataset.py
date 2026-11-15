from pathlib import Path
from docx import Document


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "sample_data"


documents = {
    "purchase_orders/PO-1001.docx": [
        "PURCHASE ORDER",
        "PO Number: PO-1001",
        "Organisation: ABC Manufacturing",
        "Supplier: XYZ Supplies",
        "Order Date: 01 November 2026",
        "Product: Industrial Components",
        "Quantity: 100 units",
        "Unit Price: INR 1000",
        "Total Amount: INR 100000",
        "Delivery Deadline: 20 November 2026",
    ],

    "invoices/INV-1001.docx": [
        "SUPPLIER INVOICE",
        "Invoice Number: INV-1001",
        "Purchase Order Reference: PO-1001",
        "Supplier: XYZ Supplies",
        "Invoice Date: 05 November 2026",
        "Product: Industrial Components",
        "Quantity: 100 units",
        "Unit Price: INR 1200",
        "Total Amount: INR 120000",
        "Payment Due: 05 December 2026",
    ],

    "contracts/CT-1001.docx": [
        "SUPPLY AGREEMENT",
        "Contract Number: CT-1001",
        "Organisation: ABC Manufacturing",
        "Supplier: XYZ Supplies",
        "Product: Industrial Components",
        "Contracted Unit Price: INR 1000",
        "Payment Terms: 30 days",
        "Contract Start Date: 01 November 2026",
        "Renewal Date: 31 December 2026",
    ],

    "compliance/CP-1001.docx": [
        "PROCUREMENT COMPLIANCE POLICY",
        "Policy Number: CP-1001",
        "Organisation: ABC Manufacturing",
        "Policy: Procurement and Invoice Verification",
        "Maximum Approved Unit Price: INR 1000",
        "Invoice must reference an approved purchase order.",
        "Invoice quantity must match the approved purchase order.",
        "Invoice value must match the approved purchase order.",
        "Any price or value exception requires prior approval.",
    ],
}


def create_document(relative_path, content):
    output_path = DATA_DIR / relative_path

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if output_path.exists():
        print(f"Skipped existing file: {relative_path}")
        return False

    document = Document()

    document.add_heading(content[0], level=1)

    for line in content[1:]:
        document.add_paragraph(line)

    document.save(output_path)

    print(f"Created: {relative_path}")
    return True


def main():
    print("=" * 65)
    print("PROJECT 2 - SAMPLE ENTERPRISE DOCUMENT GENERATOR")
    print("=" * 65)

    created_count = 0

    for relative_path, content in documents.items():
        if create_document(relative_path, content):
            created_count += 1

    print("-" * 65)
    print(f"Documents defined: {len(documents)}")
    print(f"New documents created: {created_count}")
    print("Sample dataset creation process completed.")


if __name__ == "__main__":
    main()
