
import pytest

from app.schemas.document_extraction.schema_registry import (
    get_schema,
    normalize_document_type,
    get_supported_document_types,
)


def test_invoice_schema_selection():

    schema = get_schema("invoice")

    assert schema.__name__ == "InvoiceSchemaV1"


def test_purchase_order_alias():

    schema = get_schema("PO")

    assert schema.__name__ == "PurchaseOrderSchemaV1"


def test_contract_alias():

    normalized = normalize_document_type(
        "agreement"
    )

    assert normalized == "contract"


def test_compliance_alias():

    normalized = normalize_document_type(
        "policy"
    )

    assert normalized == "compliance"


def test_tax_invoice_alias():

    normalized = normalize_document_type(
        "tax invoice"
    )

    assert normalized == "invoice"


def test_document_type_case_normalization():

    normalized = normalize_document_type(
        "PURCHASE ORDER"
    )

    assert normalized == "purchase_order"


def test_unsupported_document_type():

    with pytest.raises(ValueError):
        get_schema("unknown_document")


def test_empty_document_type():

    with pytest.raises(ValueError):
        get_schema("")


def test_non_string_document_type():

    with pytest.raises(TypeError):
        get_schema(None)


def test_supported_document_types():

    supported = get_supported_document_types()

    assert supported == [
        "invoice",
        "purchase_order",
        "contract",
        "compliance",
    ]
