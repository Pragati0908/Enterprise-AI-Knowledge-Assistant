from __future__ import annotations


FIELD_ALIASES = {

    "invoice": {
        "invoice_total": "total_amount",
        "invoice_amount": "total_amount",
        "total_invoice_amount": "total_amount",
        "unit_cost": "unit_price",
        "item_quantity": "quantity",
        "currency_code": "currency",
        "vendor_name": "supplier_name",
    },

    "purchase_order": {
        "po_total": "total_amount",
        "order_total": "total_amount",
        "total_order_amount": "total_amount",
        "unit_cost": "unit_price",
        "ordered_quantity": "quantity",
        "currency_code": "currency",
        "vendor_name": "supplier_name",
    },

    "contract": {
        "contract_end_date": "end_date",
        "contract_start_date": "start_date",
        "currency_code": "currency",
        "max_unit_price": "maximum_unit_price",
    },

    "compliance": {
        "max_unit_price": "maximum_unit_price",
        "maximum_price": "maximum_unit_price",
        "currency_code": "currency",
    },
}


CROSS_DOCUMENT_FIELDS = {

    frozenset({
        "invoice",
        "purchase_order",
    }): {
        "purchase_order_number",
        "supplier_name",
        "quantity",
        "unit_price",
        "total_amount",
        "currency",
    },
}


DECIMAL_FIELDS = {
    "unit_price",
    "total_amount",
    "quantity",
    "tax_amount",
    "maximum_unit_price",
    "contract_value",
    "discount_amount",
}


DATE_FIELDS = {
    "invoice_date",
    "purchase_order_date",
    "start_date",
    "end_date",
    "renewal_date",
    "delivery_date",
    "effective_date",
    "expiry_date",
}


MONETARY_FIELDS = DECIMAL_FIELDS - {
    "quantity",
}


def canonical_field_name(
    document_type: str,
    field_name: str,
) -> str:

    normalized = (
        field_name.strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
    )

    return FIELD_ALIASES.get(
        document_type,
        {},
    ).get(
        normalized,
        normalized,
    )