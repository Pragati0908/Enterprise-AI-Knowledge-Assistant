import pytest

from pydantic import ValidationError

from app.services.document_comparison.schemas import (
    ComparableField,
    ComparisonDocument,
    ComparisonRequest,
    DocumentIdentity,
    FieldState,
)


def make_document(version):

    return ComparisonDocument(
        identity=DocumentIdentity(
            document_id=f"PO-1001-V{version}",
            logical_document_id="PO-1001",
            document_type="purchase_order",
            source_document=(
                f"PO-1001-V{version}.docx"
            ),
            version=version,
        ),
        fields={
            "unit_price": ComparableField(
                value=1000,
                state=FieldState.PRESENT,
            )
        },
    )


def test_valid_version_comparison():

    request = ComparisonRequest(
        mode="version",
        baseline=make_document(1),
        targets=[make_document(2)],
    )

    assert len(request.targets) == 1


def test_invalid_version_order():

    with pytest.raises(ValidationError):

        ComparisonRequest(
            mode="version",
            baseline=make_document(2),
            targets=[make_document(1)],
        )


def test_duplicate_document():

    with pytest.raises(ValidationError):

        ComparisonRequest(
            mode="version",
            baseline=make_document(1),
            targets=[make_document(1)],
        )


def test_present_field_requires_value():

    with pytest.raises(ValidationError):

        ComparableField(
            state=FieldState.PRESENT,
            value=None,
        )


def test_missing_field_allowed():

    field = ComparableField(
        state=FieldState.MISSING
    )

    assert field.value is None