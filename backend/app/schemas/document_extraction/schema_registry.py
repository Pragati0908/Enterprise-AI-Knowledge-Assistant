
from .invoice_schema import InvoiceSchemaV1
from .purchase_order_schema import PurchaseOrderSchemaV1
from .contract_schema import ContractSchemaV1
from .compliance_schema import ComplianceSchemaV1


SCHEMA_REGISTRY = {
    "invoice": InvoiceSchemaV1,
    "purchase_order": PurchaseOrderSchemaV1,
    "contract": ContractSchemaV1,
    "compliance": ComplianceSchemaV1,
}


DOCUMENT_TYPE_ALIASES = {
    # Invoice aliases
    "invoice": "invoice",
    "tax invoice": "invoice",
    "supplier invoice": "invoice",
    "bill": "invoice",

    # Purchase Order aliases
    "po": "purchase_order",
    "purchase order": "purchase_order",
    "purchase_order": "purchase_order",
    "purchase order document": "purchase_order",

    # Contract aliases
    "contract": "contract",
    "agreement": "contract",
    "service agreement": "contract",

    # Compliance aliases
    "compliance": "compliance",
    "compliance document": "compliance",
    "policy": "compliance",
}


def normalize_document_type(document_type: str) -> str:
    """
    Normalize a document type using the configured aliases.

    Example:
        PO -> purchase_order
        agreement -> contract
    """

    if not isinstance(document_type, str):
        raise TypeError(
            "document_type must be a string."
        )

    normalized = document_type.strip().lower()

    if not normalized:
        raise ValueError(
            "document_type cannot be empty."
        )

    if normalized not in DOCUMENT_TYPE_ALIASES:
        raise ValueError(
            f"Unsupported document type: {document_type}"
        )

    return DOCUMENT_TYPE_ALIASES[normalized]


def get_schema(document_type: str):
    """
    Return the Pydantic schema model for the given document type.
    """

    normalized = normalize_document_type(
        document_type
    )

    return SCHEMA_REGISTRY[normalized]


def get_supported_document_types() -> list[str]:
    """
    Return the canonical supported document types.
    """

    return list(SCHEMA_REGISTRY.keys())
