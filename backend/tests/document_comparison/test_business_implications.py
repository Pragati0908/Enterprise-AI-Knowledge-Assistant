from decimal import Decimal

from app.services.document_comparison.schemas import (
    ComparisonDocument,
    ComparisonRequest,
    DocumentIdentity,
    ComparableField,
    FieldState,
)

from app.services.document_comparison.comparison_service import (
    ComparisonService,
)

from app.services.document_comparison.business_implications import (
    BusinessImplicationService,
)


def make_document(
    document_id,
    document_type,
    values,
):

    return ComparisonDocument(
        identity=DocumentIdentity(
            document_id=document_id,
            logical_document_id=document_id,
            document_type=document_type,
            source_document=f"{document_id}.docx",
        ),
        fields={
            name: ComparableField(
                value=value,
                state=FieldState.PRESENT,
            )
            for name, value in values.items()
        },
    )


def make_invoice():

    return make_document(
        "INV-1001",
        "invoice",
        {
            "currency": "INR",
            "quantity": 100,
            "unit_price": 1200,
            "total_amount": 120000,
        },
    )


def test_invoice_po_discrepancy():

    po = make_document(
        "PO-1001",
        "purchase_order",
        {
            "currency": "INR",
            "quantity": 100,
            "unit_price": 1000,
            "total_amount": 100000,
        },
    )

    result = ComparisonService.compare(
        ComparisonRequest(
            mode="cross_document",
            baseline=po,
            targets=[make_invoice()],
        )
    )

    implications = {
        item.code: item
        for item in result.comparisons[0].implications
    }

    assert (
        implications[
            "UNIT_PRICE_DISCREPANCY"
        ].amount
        == Decimal("200")
    )

    assert (
        implications[
            "TOTAL_AMOUNT_DISCREPANCY"
        ].amount
        == Decimal("20000")
    )

    assert (
        result.comparison_status
        == "review_required"
    )


def test_policy_limit_exceeded():

    policy = make_document(
        "CP-1001",
        "compliance",
        {
            "currency": "INR",
            "maximum_unit_price": 1000,
        },
    )

    result = (
        BusinessImplicationService
        .check_price_constraint(
            make_invoice(),
            policy,
            applicability_confirmed=True,
        )
    )

    assert result.code == "PRICE_LIMIT_EXCEEDED"

    assert result.amount == Decimal("200")


def test_policy_applicability_uncertain():

    policy = make_document(
        "CP-1001",
        "compliance",
        {
            "currency": "INR",
            "maximum_unit_price": 1000,
        },
    )

    result = (
        BusinessImplicationService
        .check_price_constraint(
            make_invoice(),
            policy,
        )
    )

    assert (
        result.code
        == "CONSTRAINT_APPLICABILITY_UNCERTAIN"
    )