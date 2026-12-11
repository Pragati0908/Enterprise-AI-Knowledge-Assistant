
from typing import Any

from pydantic import ValidationError

from app.schemas.document_extraction.schema_registry import (
    get_schema,
    normalize_document_type,
)


REQUIRED_FIELDS = {
    "invoice": [
        "invoice_number",
        "invoice_date",
        "vendor_name",
        "total_amount",
    ],
    "purchase_order": [
        "po_number",
        "po_date",
        "supplier_name",
        "total_amount",
    ],
    "contract": [
        "contract_number",
        "party_a",
        "party_b",
        "effective_date",
    ],
    "compliance": [
        "policy_number",
        "policy_name",
        "maximum_unit_price",
    ],
}


class FieldValidationService:
    """
    Validates structured extraction fields against the
    corresponding Pydantic document schema.

    Identifies:
    - Missing required fields
    - Missing optional fields
    - Invalid field values
    - Schema validation errors

    This service does not call an LLM.
    """

    def validate(
        self,
        document_type: str,
        extracted_fields: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate extracted fields.

        Parameters
        ----------
        document_type:
            Document type or supported alias.

        extracted_fields:
            Extracted field-value dictionary.

        Returns
        -------
        dict:
            Validation result with normalized fields,
            field statuses, and validation errors.
        """

        # --------------------------------------------------
        # 1. Normalize document type
        # --------------------------------------------------

        normalized_document_type = normalize_document_type(
            document_type
        )

        # --------------------------------------------------
        # 2. Select the Pydantic schema
        # --------------------------------------------------

        schema_model = get_schema(
            normalized_document_type
        )

        # --------------------------------------------------
        # 3. Validate input type
        # --------------------------------------------------

        if not isinstance(extracted_fields, dict):
            raise TypeError(
                "extracted_fields must be a dictionary."
            )

        # --------------------------------------------------
        # 4. Identify required fields
        # --------------------------------------------------

        required_fields = REQUIRED_FIELDS[
            normalized_document_type
        ]

        missing_required_fields = [
            field_name
            for field_name in required_fields
            if extracted_fields.get(field_name) is None
        ]

        # --------------------------------------------------
        # 5. Validate fields using Pydantic
        # --------------------------------------------------

        validation_errors = []
        field_status = {}

        try:
            validated_data = schema_model.model_validate(
                extracted_fields
            )

            validated_fields = validated_data.model_dump(
                mode="json"
            )

            # Remove schema_version from field data.
            validated_fields.pop(
                "schema_version",
                None,
            )

        except ValidationError as exc:
            # Preserve the supplied values for reporting.
            validated_fields = dict(extracted_fields)

            for error in exc.errors():
                field_path = ".".join(
                    str(item)
                    for item in error["loc"]
                )

                validation_errors.append(
                    {
                        "field": field_path,
                        "error_type": error["type"],
                        "message": error["msg"],
                    }
                )

        # --------------------------------------------------
        # 6. Assign field statuses
        # --------------------------------------------------

        # Include schema fields even if the model response
        # omitted them entirely.

        schema_field_names = [
            field_name
            for field_name in schema_model.model_fields
            if field_name != "schema_version"
        ]

        for field_name in schema_field_names:

            field_value = validated_fields.get(
                field_name
            )

            if field_value is None:
                field_status[field_name] = "missing"

            else:
                field_status[field_name] = "extracted"

        # --------------------------------------------------
        # 7. Assign invalid status to fields with errors
        # --------------------------------------------------

        invalid_fields = {
            error["field"]
            for error in validation_errors
        }

        for field_name in invalid_fields:
            if field_name in field_status:
                field_status[field_name] = "invalid"

        # --------------------------------------------------
        # 8. Determine overall validation status
        # --------------------------------------------------

        if validation_errors:
            validation_status = "invalid"

        elif missing_required_fields:
            validation_status = "partial"

        else:
            validation_status = "success"

        # --------------------------------------------------
        # 9. Return validation result
        # --------------------------------------------------

        return {
            "document_type": normalized_document_type,
            "validation_status": validation_status,
            "fields": validated_fields,
            "field_status": field_status,
            "missing_required_fields": (
                missing_required_fields
            ),
            "validation_errors": validation_errors,
        }
