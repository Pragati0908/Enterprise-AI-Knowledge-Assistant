
"""
Explicit comparison rules for invoice and purchase order
reconciliation.
"""

INVOICE_PO_COMPARISON_RULES = [
    {
        "field_a": "purchase_order_number",
        "field_b": "po_number",
        "comparison_type": "string",
    },
    {
        "field_a": "quantity",
        "field_b": "quantity",
        "comparison_type": "numeric",
    },
    {
        "field_a": "unit_price",
        "field_b": "unit_price",
        "comparison_type": "numeric",
    },
    {
        "field_a": "total_amount",
        "field_b": "total_amount",
        "comparison_type": "numeric",
    },
]
