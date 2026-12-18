from pathlib import Path

from docx import Document


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

VERSION_ROOT = (
    PROJECT_ROOT
    / "sample_data"
    / "versions"
)


def save_document(
    folder: str,
    filename: str,
    title: str,
    fields: dict,
):

    output_dir = VERSION_ROOT / folder

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    document = Document()

    document.add_heading(title, level=1)

    for name, value in fields.items():

        document.add_paragraph(
            f"{name}: {value}"
        )

    output_path = output_dir / filename

    document.save(output_path)

    print(f"Created: {output_path}")


def create_purchase_orders():

    versions = [
        (1, 1000),
        (2, 1100),
        (3, 1150),
    ]

    for version, unit_price in versions:

        quantity = 100

        save_document(
            folder="purchase_orders",
            filename=f"PO-1001-V{version}.docx",
            title="Purchase Order",
            fields={
                "Purchase Order Number": "PO-1001",
                "Version": version,
                "Supplier Name": "ABC Technologies",
                "Currency": "INR",
                "Quantity": quantity,
                "Unit Price": f"INR {unit_price}",
                "Total Amount": (
                    f"INR {quantity * unit_price}"
                ),
                "Payment Terms": "30 days",
            },
        )


def create_contracts():

    common_fields = {
        "Contract Number": "CT-1001",
        "Currency": "INR",
        "Confidentiality": (
            "Both parties shall maintain "
            "confidentiality."
        ),
    }

    save_document(
        folder="contracts",
        filename="CT-1001-V1.docx",
        title="Contract",
        fields={
            **common_fields,
            "Version": 1,
            "Renewal Date": "2027-01-01",
            "Payment Terms": "30 days",
            "Maximum Unit Price": "INR 1000",
        },
    )

    save_document(
        folder="contracts",
        filename="CT-1001-V2.docx",
        title="Contract",
        fields={
            **common_fields,
            "Version": 2,
            "Renewal Date": "2027-04-01",
            "Payment Terms": "45 days",
            "Maximum Unit Price": "INR 1100",
            "Audit Clause": (
                "Annual compliance audit required."
            ),
        },
    )


if __name__ == "__main__":

    create_purchase_orders()

    create_contracts()

    print("\nWeek 6 fixtures created.")