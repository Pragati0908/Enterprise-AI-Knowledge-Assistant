import pytest

from app.services.document_metadata_service import (
    DocumentMetadataService
)


def test_extract_invoice_metadata(tmp_path):
    file_path = tmp_path / "INV-1001.docx"
    file_path.touch()

    text = """
    Invoice Number: INV-1001
    Supplier: XYZ Supplies
    Buyer: ABC Manufacturing
    Invoice Date: 05 November 2026
    Version: 1.0
    Industrial components
    Quantity 100 units
    Unit price INR 1200
    Total amount INR 120000
    """

    result = DocumentMetadataService.extract_metadata(
        file_path,
        text
    )

    assert result["document_type"] == "invoice"
    assert result["document_date"] == "05 November 2026"
    assert result["version"] == "1.0"
    assert "XYZ Supplies" in result["organisations"]
    assert "ABC Manufacturing" in result["organisations"]
    assert "invoice" in result["keywords"]


def test_extract_purchase_order_type(tmp_path):
    file_path = tmp_path / "PO-1001.docx"
    file_path.touch()

    text = """
    Purchase Order
    PO Number: PO-1001
    Supplier: XYZ Supplies
    Buyer: ABC Manufacturing
    Order Date: 01 November 2026
    """

    result = DocumentMetadataService.extract_metadata(
        file_path,
        text
    )

    assert result["document_type"] == "purchase_order"
    assert "XYZ Supplies" in result["organisations"]
    assert "ABC Manufacturing" in result["organisations"]


def test_extract_contract_type(tmp_path):
    file_path = tmp_path / "CT-1001.docx"
    file_path.touch()

    text = """
    CONTRACT AGREEMENT

    Parties: ABC Manufacturing and XYZ Supplies
    Effective Date: 01 November 2026
    Payment Terms: 30 days
    Agreement renewal date: 31 December 2026
    Version: 2.0
    """

    result = DocumentMetadataService.extract_metadata(
        file_path,
        text
    )

    assert result["document_type"] == "contract"
    assert result["document_date"] == "01 November 2026"
    assert result["version"] == "2.0"


def test_extract_compliance_policy_type(tmp_path):
    file_path = tmp_path / "CP-1001.docx"
    file_path.touch()

    text = """
    COMPLIANCE POLICY

    Maximum approved price: INR 1000
    Every invoice must reference a purchase order.
    Quantity and invoice value must match.
    Exceptions require prior approval.
    """

    result = DocumentMetadataService.extract_metadata(
        file_path,
        text
    )

    assert result["document_type"] == "compliance_policy"


def test_extract_document_version(tmp_path):
    file_path = tmp_path / "Annual_Report.docx"
    file_path.touch()

    text = """
    Annual Report
    Document Version: 3.5
    This report contains the annual business performance.
    """

    result = DocumentMetadataService.extract_metadata(
        file_path,
        text
    )

    assert result["version"] == "3.5"


def test_extract_multiple_dates(tmp_path):
    file_path = tmp_path / "INV-1002.docx"
    file_path.touch()

    text = """
    Invoice
    Invoice Date: 05 November 2026
    Due Date: 05 December 2026
    Delivery Date: 20 November 2026
    """

    result = DocumentMetadataService.extract_metadata(
        file_path,
        text
    )

    assert "05 November 2026" in result["dates_found"]
    assert "05 December 2026" in result["dates_found"]
    assert "20 November 2026" in result["dates_found"]


def test_empty_text_raises_value_error(tmp_path):
    file_path = tmp_path / "empty_document.docx"
    file_path.touch()

    with pytest.raises(ValueError):
        DocumentMetadataService.extract_metadata(
            file_path,
            ""
        )


def test_missing_file_raises_file_not_found_error(tmp_path):
    file_path = tmp_path / "missing_document.docx"

    text = """
    Invoice
    Invoice Date: 05 November 2026
    """

    with pytest.raises(FileNotFoundError):
        DocumentMetadataService.extract_metadata(
            file_path,
            text
        )
