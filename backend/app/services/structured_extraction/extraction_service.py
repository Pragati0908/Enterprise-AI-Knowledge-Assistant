import json
import re

from decimal import Decimal, InvalidOperation
from typing import Any, Callable, get_args

from pydantic import ValidationError

from app.schemas.document_extraction.schema_registry import (
    get_schema,
    normalize_document_type,
)


# --------------------------------------------------
# Known generic LLM placeholder values
# --------------------------------------------------

PLACEHOLDER_VALUES = {
    "not provided",
    "not available",
    "unknown",
    "n/a",
    "na",
    "null",
    "none",
    "policy description or relevant rule text",
    "insert description here",
    "description not available",
}


class StructuredExtractionService:
    """
    Reusable schema-based extraction service.

    Responsibilities:

    1. Accept document text, document type, target schema,
       and source name.
    2. Build a schema-guided extraction prompt.
    3. Apply document-specific extraction instructions.
    4. Call an injected LLM callable.
    5. Extract and parse a JSON object from the LLM response.
    6. Normalize currency-formatted Decimal values safely.
    7. Remove generic placeholder values.
    8. Validate extracted values using Pydantic.
    9. Return a predictable output envelope.
    """

    def __init__(
        self,
        llm_callable: Callable[[str], str],
    ) -> None:

        if not callable(llm_callable):
            raise TypeError(
                "llm_callable must be callable."
            )

        self.llm_callable = llm_callable

    # --------------------------------------------------
    # 1. Build schema-guided extraction prompt
    # --------------------------------------------------

    def build_prompt(
        self,
        document_text: str,
        document_type: str,
        schema_model: Any,
    ) -> str:
        """
        Build a schema-guided extraction prompt.

        Compliance-specific instructions are included
        only for compliance documents.
        """

        schema_json = json.dumps(
            schema_model.model_json_schema(),
            indent=2,
        )

        normalized_document_type = normalize_document_type(
            document_type
        )

        # --------------------------------------------------
        # 1.1 Initialize document-specific instructions
        # --------------------------------------------------

        compliance_instructions = ""

        # --------------------------------------------------
        # 1.2 Compliance-specific extraction instructions
        # --------------------------------------------------

        if normalized_document_type == "compliance":

            compliance_instructions = """
DOCUMENT-SPECIFIC COMPLIANCE RULES:

Apply the following rules to the compliance document.

1. POLICY NUMBER

   Field: policy_number

   Extract the explicitly stated policy identifier.

   Recognize labels such as:

   - Policy Number
   - Policy ID
   - Compliance Policy Number
   - Policy Reference

   Preserve the original identifier.

   Do not invent a policy number.

2. POLICY NAME

   Field: policy_name

   Extract the explicitly stated policy title or name.

   Recognize labels such as:

   - Policy
   - Policy Name
   - Policy Title
   - Compliance Policy Name

   Document preprocessing may remove punctuation
   such as colons from field labels.

   Therefore, recognize both of these formats:

   Source:
   Policy: Procurement and Invoice Verification

   Source:
   Policy Procurement and Invoice Verification

   Correct extracted value:

   "Procurement and Invoice Verification"

   Do not include the field label "Policy" in the
   extracted value.

   Do not confuse the policy number with the policy name.

   Do not substitute a generic document heading for
   an explicitly stated policy name.

   Return null if no policy name is explicitly available.

3. ORGANISATION

   Field: organisation

   Extract the organisation explicitly associated
   with the compliance policy.

   Recognize labels such as:

   - Organisation
   - Organization
   - Company
   - Entity

   Return only the organisation name.

   Do not include the field label in the extracted value.

   Return null if the organisation cannot be established.

4. MAXIMUM APPROVED UNIT PRICE

   Field: maximum_unit_price

   Extract maximum_unit_price as a numeric value.

   Recognize labels such as:

   - Maximum Unit Price
   - Maximum Approved Unit Price
   - Approved Maximum Unit Price
   - Permitted Unit Price
   - Maximum Permitted Unit Price

   Examples:

   Source:
   Maximum Approved Unit Price: INR 1000

   Correct:
   1000

   Source:
   Maximum Approved Unit Price INR 1000

   Correct:
   1000

   Source:
   Maximum Unit Price: INR 1,500.50

   Correct:
   1500.50

   Incorrect:
   "INR 1000"

   Incorrect:
   "INR 1,500.50"

   Return only the numeric monetary value.

   Do not include currency codes, currency symbols,
   thousands separators, or explanatory text.

   Do not copy maximum_unit_price into another field.

   Do not confuse a permitted unit price with an
   actual transaction price.

   Preserve the exact source value without changing
   its meaning.

   Return null if maximum_unit_price is not explicitly
   stated.

5. APPROVED PURCHASE ORDER REQUIREMENT

   Field: requires_approved_purchase_order

   Return true when the document explicitly requires
   an approved purchase order.

   Examples of supporting source statements:

   - Invoice must reference an approved purchase order.
   - An approved purchase order is mandatory.
   - Every invoice requires an approved purchase order.

   Example:

   Source:
   Invoice must reference an approved purchase order.

   Correct:
   true

   Return false only when the document explicitly states
   that an approved purchase order is not required.

   Return null when the requirement cannot be established.

6. QUANTITY MATCHING REQUIREMENT

   Field: quantity_must_match

   Return true when the document explicitly requires
   the invoice quantity to match the approved purchase
   order quantity.

   Examples of supporting source statements:

   - Invoice quantity must match the approved purchase order.
   - Invoiced quantity must equal the approved PO quantity.
   - Quantity matching is mandatory.

   Example:

   Source:
   Invoice quantity must match the approved purchase order.

   Correct:
   true

   Return false only when the document explicitly states
   that quantity matching is not required.

   Return null when the requirement cannot be established.

7. VALUE MATCHING REQUIREMENT

   Field: value_must_match

   Return true when the document explicitly requires
   the invoice value to match the approved purchase
   order value.

   Examples of supporting source statements:

   - Invoice value must match the approved purchase order.
   - Invoice amount must equal the approved PO amount.
   - Invoice value matching is mandatory.

   Example:

   Source:
   Invoice value must match the approved purchase order.

   Correct:
   true

   Return false only when the document explicitly states
   that value matching is not required.

   Return null when the requirement cannot be established.

8. PRIOR APPROVAL FOR EXCEPTIONS

   Field: requires_prior_approval_for_exception

   Return true when the document explicitly requires
   prior approval for price or value exceptions.

   Examples of supporting source statements:

   - Any price or value exception requires prior approval.
   - Price exceptions must receive prior approval.
   - Deviations from approved values require prior approval.
   - Exceptions require approval before processing.

   Example:

   Source:
   Any price or value exception requires prior approval.

   Correct:
   true

   The phrase "requires prior approval" explicitly
   establishes an approval requirement.

   Do not return null when this requirement is
   explicitly stated in the source document.

   Return false only when the document explicitly states
   that prior approval for exceptions is not required.

   Return null when the requirement cannot be established.

9. BOOLEAN FIELD REPRESENTATION

   The following fields are Boolean fields:

   - requires_approved_purchase_order
   - quantity_must_match
   - value_must_match
   - requires_prior_approval_for_exception

   For each Boolean field:

   - Return true when the corresponding requirement
     is explicitly stated.

   - Return false only when the corresponding requirement
     is explicitly negated or stated as unnecessary.

   - Return null when the corresponding requirement
     cannot be established from the source.

   Use valid JSON Boolean values.

   Correct:
   true

   Correct:
   false

   Correct:
   null

   Incorrect:
   "true"

   Incorrect:
   "false"

   Incorrect:
   "yes"

   Incorrect:
   "no"

   Do not infer false merely because a requirement
   is absent from the document.

   Do not assume true based on general procurement
   practices or business knowledge.

   Evaluate every Boolean field independently.

   If the source contains conflicting statements
   and the requirement cannot be established,
   return null.

10. POLICY DESCRIPTION

    Field: policy_description

    Extract an explicitly stated policy description
    only when one is available in the source document.

    Do not manufacture a policy description.

    Do not generate a summary of the document as
    a substitute for an explicitly stated description.

    Do not return generic placeholders.

    Incorrect placeholder examples:

    - "Policy description or relevant rule text"
    - "Insert description here"
    - "Description not available"
    - "Not provided"
    - "Unknown"

    Return null if no explicit policy description
    is available.

11. SOURCE GROUNDING

    Extract only information explicitly supported
    by the supplied compliance document.

    Document preprocessing may remove punctuation
    and normalize whitespace.

    Interpret field labels and policy statements
    even when colons or sentence-ending punctuation
    are absent.

    Do not invent missing values.

    Do not manufacture policy rules.

    Do not copy values from the examples unless
    those values are supported by the actual
    source document.

    The examples above illustrate extraction behaviour
    and are not additional source evidence.

    Return null whenever a field cannot be established
    from the supplied source document.

12. COMPLIANCE FIELD COMPLETENESS

    Carefully inspect the entire source document
    for each schema field.

    Pay particular attention to:

    - policy_name
    - maximum_unit_price
    - requires_approved_purchase_order
    - quantity_must_match
    - value_must_match
    - requires_prior_approval_for_exception

    Do not leave a field null when its value is
    explicitly stated in the document.

    Include every field defined by the supplied
    schema in the output.

    Do not introduce fields that are not defined
    by the supplied schema.
""".strip()

        # --------------------------------------------------
        # 1.3 Build final schema-guided prompt
        # --------------------------------------------------

        prompt = f"""
You are a precise structured business document extraction system.

Extract information only from the supplied source document.

DOCUMENT TYPE:

{normalized_document_type}

PYDANTIC JSON SCHEMA:

{schema_json}

SOURCE DOCUMENT TEXT:

<<<DOCUMENT_START>>>

{document_text}

<<<DOCUMENT_END>>>

EXTRACTION RULES:

1. Return exactly one JSON object.
2. The JSON object must contain a top-level "fields" object.
3. Use only the exact field names defined by the supplied schema.
4. Include every field defined by the schema inside "fields".
5. If a value is not explicitly supported by the document, return null.
6. Never invent, assume, or infer missing information.
7. Do not create values from general business knowledge.
8. Do not calculate missing amounts unless explicitly required
   and supported by the document.
9. Respect the data types defined by the schema.
10. Dates must use ISO format YYYY-MM-DD.
11. Decimal monetary values must contain only the numeric amount.
12. Do not include currency codes or symbols in Decimal fields.
13. Do not include commas used as thousands separators in Decimal fields.
14. Return JSON numbers for numeric fields whenever possible.
15. Do not include schema definitions in the output.
16. Do not include explanations, comments, or reasoning.
17. Do not include Markdown code fences.
18. Do not return multiple JSON objects.
19. Do not write any text before or after the JSON object.

NUMERIC AND CURRENCY RULES:

For fields defined as Decimal, number, or integer:

- Return only the numeric value.
- Do not include INR, USD, EUR, GBP, or other currency codes.
- Do not include currency symbols such as ₹, $, or €.
- Do not include units or explanatory text.
- Preserve the exact numeric amount stated in the source.
- Never calculate or estimate a missing amount.
- Return null if the numeric value is not explicitly available.

Examples:

Source: Maximum unit price: INR 1000

Correct: 1000

Incorrect: "INR 1000"

Source: Unit price: ₹1,200.50

Correct: 1200.50

Incorrect: "₹1,200.50"

Source: Total amount: INR 120,000

Correct: 120000

Incorrect: "INR 120,000"

CURRENCY REPRESENTATION:

- Currency codes must be returned separately only when the schema
  defines a currency field.
- Never place a currency code inside a Decimal field.
- Do not assume a currency when it is not supported by the document.

{compliance_instructions}

REQUIRED OUTPUT STRUCTURE:

{{
    "fields": {{
        "field_name": "extracted value"
    }}
}}

Return null for fields that cannot be found.

Return exactly one valid JSON object and nothing else.

""".strip()

        return prompt

    # --------------------------------------------------
    # 2. Parse JSON response and report warnings
    # --------------------------------------------------

    @staticmethod
    def _parse_json_response_with_warnings(
        raw_response: str,
    ) -> tuple[dict[str, Any], list[str]]:
        """
        Extract the first valid JSON object from an LLM response.

        Handles:
        - Ordinary JSON.
        - JSON enclosed in Markdown code fences.
        - Explanatory text before the JSON object.
        - Explanatory text after the JSON object.

        Any ignored surrounding text is reported as a warning.
        Invalid or empty responses are not treated as successful.
        """

        if not isinstance(raw_response, str):
            raise TypeError(
                "LLM response must be a string."
            )

        response = raw_response.strip().lstrip("\ufeff")

        if not response:
            raise ValueError(
                "LLM returned an empty response."
            )

        # Remove an outer Markdown code fence when present.
        if response.startswith("```"):

            lines = response.splitlines()

            if lines and lines[0].strip().startswith("```"):
                lines = lines[1:]

            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]

            response = "\n".join(lines).strip()

        decoder = json.JSONDecoder()

        search_position = 0

        while True:

            json_start = response.find(
                "{",
                search_position,
            )

            if json_start == -1:
                break

            try:

                parsed, json_end = decoder.raw_decode(
                    response,
                    json_start,
                )

            except json.JSONDecodeError:

                search_position = json_start + 1

                continue

            if isinstance(parsed, dict):

                warnings = []

                prefix = response[:json_start].strip()

                trailing = response[json_end:].strip()

                if trailing.startswith("```"):

                    trailing_lines = trailing.splitlines()

                    if (
                        trailing_lines
                        and trailing_lines[0]
                        .strip()
                        .startswith("```")
                    ):
                        trailing_lines = trailing_lines[1:]

                    if (
                        trailing_lines
                        and trailing_lines[-1].strip() == "```"
                    ):
                        trailing_lines = trailing_lines[:-1]

                    trailing = "\n".join(
                        trailing_lines
                    ).strip()

                if prefix:

                    warnings.append(
                        "Text before the JSON object was ignored."
                    )

                if trailing:

                    warnings.append(
                        "Text after the JSON object was ignored."
                    )

                return parsed, warnings

            search_position = json_start + 1

        preview = response[:200].replace("\n", " ")

        raise ValueError(
            "LLM response did not contain a valid JSON object. "
            f"Response length: {len(response)} characters. "
            f"Response preview: {preview!r}"
        )

    # --------------------------------------------------
    # 3. Backward-compatible JSON parser
    # --------------------------------------------------

    @staticmethod
    def _parse_json_response(
        raw_response: str,
    ) -> dict[str, Any]:
        """
        Backward-compatible parser interface.
        """

        parsed, _warnings = (
            StructuredExtractionService
            ._parse_json_response_with_warnings(
                raw_response
            )
        )

        return parsed

    # --------------------------------------------------
    # 4. Identify Decimal schema fields
    # --------------------------------------------------

    @staticmethod
    def _is_decimal_field(field: Any) -> bool:
        """
        Check whether a Pydantic field uses Decimal,
        including Optional[Decimal] and Decimal | None.
        """

        annotation = field.annotation

        if annotation is Decimal:
            return True

        return Decimal in get_args(annotation)

    # --------------------------------------------------
    # 5. Normalize currency-formatted Decimal values
    # --------------------------------------------------

    @staticmethod
    def _normalize_decimal_value(
        value: Any,
    ) -> tuple[Any, bool]:
        """
        Normalize clearly formatted currency strings.

        Examples:
            "INR 1000"     -> "1000"
            "₹1,200.50"    -> "1200.50"
            "1,000 INR"    -> "1000"

        Only clearly recognizable currency formatting is removed.

        Ambiguous or malformed values are left unchanged so that
        Pydantic can reject them rather than silently altering data.
        """

        if not isinstance(value, str):
            return value, False

        original_value = value

        cleaned = value.strip()

        if not cleaned:
            return value, False

        # Recognized currency codes.
        currency_pattern = (
            r"(?:INR|USD|EUR|GBP|JPY|AUD|CAD|CHF|CNY|SGD)"
        )

        # Recognized currency symbols.
        symbol_pattern = r"[₹$€£¥]"

        # Remove a currency code or symbol at the beginning.
        cleaned = re.sub(
            rf"^\s*(?:{currency_pattern}|{symbol_pattern})\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )

        # Remove a currency code at the end.
        cleaned = re.sub(
            rf"\s*{currency_pattern}\s*$",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )

        # Remove grouping commas only when they follow a valid
        # thousands-grouping pattern.
        numeric_pattern = (
            r"[+-]?"
            r"(?:\d{1,3}(?:,\d{3})+|\d+)"
            r"(?:\.\d+)?"
        )

        if not re.fullmatch(
            numeric_pattern,
            cleaned.strip(),
        ):
            return value, False

        normalized = cleaned.replace(",", "").strip()

        try:

            Decimal(normalized)

        except InvalidOperation:

            return value, False

        return normalized, normalized != original_value

    @classmethod
    def _normalize_decimal_fields(
        cls,
        extracted_fields: dict[str, Any],
        schema_model: Any,
    ) -> tuple[dict[str, Any], list[str]]:
        """
        Normalize only fields explicitly defined as Decimal
        in the target Pydantic schema.
        """

        normalized_fields = dict(extracted_fields)

        warnings = []

        schema_fields = getattr(
            schema_model,
            "model_fields",
            {},
        )

        for field_name, field in schema_fields.items():

            if field_name not in normalized_fields:
                continue

            if not cls._is_decimal_field(field):
                continue

            original_value = normalized_fields[field_name]

            normalized_value, changed = (
                cls._normalize_decimal_value(
                    original_value
                )
            )

            if changed:

                normalized_fields[field_name] = (
                    normalized_value
                )

                warnings.append(
                    f"Currency formatting was removed from "
                    f"Decimal field '{field_name}' before validation."
                )

        return normalized_fields, warnings

    # --------------------------------------------------
    # 6. Remove generic LLM placeholder values
    # --------------------------------------------------

    @staticmethod
    def _remove_placeholder_values(
        extracted_fields: dict,
        warnings: list,
    ) -> dict:
        """
        Convert known LLM placeholder strings to None.

        This prevents generic prompt placeholders from being
        accepted as genuine document facts.
        """

        for field_name, value in list(
            extracted_fields.items()
        ):

            if not isinstance(value, str):
                continue

            normalized_value = value.strip().casefold()

            if normalized_value in PLACEHOLDER_VALUES:

                extracted_fields[field_name] = None

                warnings.append(
                    f"Placeholder value for '{field_name}' "
                    "was converted to None."
                )

        return extracted_fields

    # --------------------------------------------------
    # 7. Build failure result
    # --------------------------------------------------

    @staticmethod
    def _build_failure_result(
        document_type: str,
        schema_version: str,
        source_document: str,
        error_message: str,
    ) -> dict[str, Any]:
        """
        Return a predictable failure envelope.
        """

        return {
            "document_type": document_type,
            "schema_version": schema_version,
            "source_document": source_document,
            "extraction_status": "failed",
            "fields": {},
            "field_status": {},
            "field_evidence": {},
            "validation_errors": [error_message],
        }

    # --------------------------------------------------
    # 8. Main extraction method
    # --------------------------------------------------

    def extract(
        self,
        document_text: str,
        document_type: str,
        source_document: str,
        schema_model: Any = None,
    ) -> dict[str, Any]:
        """
        Extract structured information from a document.
        """

        # --------------------------------------------------
        # 8.1 Normalize document type
        # --------------------------------------------------

        try:

            normalized_document_type = normalize_document_type(
                document_type
            )

        except (TypeError, ValueError) as exc:

            return self._build_failure_result(
                document_type=str(document_type),
                schema_version="1.0",
                source_document=source_document,
                error_message=str(exc),
            )

        # --------------------------------------------------
        # 8.2 Select target schema
        # --------------------------------------------------

        if schema_model is None:

            try:

                schema_model = get_schema(
                    normalized_document_type
                )

            except (TypeError, ValueError) as exc:

                return self._build_failure_result(
                    document_type=normalized_document_type,
                    schema_version="1.0",
                    source_document=source_document,
                    error_message=str(exc),
                )

        if not hasattr(schema_model, "model_validate"):

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message=(
                    "Target schema must be a Pydantic "
                    "model class supporting model_validate()."
                ),
            )

        # --------------------------------------------------
        # 8.3 Handle empty document text
        # --------------------------------------------------

        if not isinstance(document_text, str):

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message="document_text must be a string.",
            )

        if not document_text.strip():

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message=(
                    "Document text is empty. "
                    "Extraction was not performed."
                ),
            )

        # --------------------------------------------------
        # 8.4 Build extraction prompt
        # --------------------------------------------------

        prompt = self.build_prompt(
            document_text=document_text,
            document_type=normalized_document_type,
            schema_model=schema_model,
        )

        # --------------------------------------------------
        # 8.5 Invoke existing LLM callable
        # --------------------------------------------------

        try:

            raw_response = self.llm_callable(prompt)

        except Exception as exc:

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message=(
                    "LLM invocation failed: "
                    f"{type(exc).__name__}: {exc}"
                ),
            )

        # --------------------------------------------------
        # 8.6 Parse JSON response
        # --------------------------------------------------

        try:

            parsed_response, extraction_warnings = (
                self._parse_json_response_with_warnings(
                    raw_response
                )
            )

        except (
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ) as exc:

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message=(
                    "Invalid JSON response: "
                    f"{type(exc).__name__}: {exc}"
                ),
            )

        # --------------------------------------------------
        # 8.7 Get fields object
        # --------------------------------------------------

        extracted_fields = parsed_response.get("fields")

        if not isinstance(extracted_fields, dict):

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message=(
                    "LLM JSON response must contain "
                    "a dictionary under the 'fields' key."
                ),
            )

        # --------------------------------------------------
        # 8.8 Normalize Decimal fields
        # --------------------------------------------------

        try:

            extracted_fields, normalization_warnings = (
                self._normalize_decimal_fields(
                    extracted_fields=extracted_fields,
                    schema_model=schema_model,
                )
            )

            extraction_warnings.extend(
                normalization_warnings
            )

            # --------------------------------------------------
            # 8.8.1 Remove generic LLM placeholder values
            # --------------------------------------------------

            extracted_fields = self._remove_placeholder_values(
                extracted_fields,
                extraction_warnings,
            )

        except Exception as exc:

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message=(
                    "Decimal normalization or placeholder "
                    "removal failed: "
                    f"{type(exc).__name__}: {exc}"
                ),
            )

        # --------------------------------------------------
        # 8.9 Validate using Pydantic schema
        # --------------------------------------------------

        try:

            validated_data = schema_model.model_validate(
                extracted_fields
            )

        except ValidationError as exc:

            return self._build_failure_result(
                document_type=normalized_document_type,
                schema_version="1.0",
                source_document=source_document,
                error_message=(
                    "Pydantic schema validation failed: "
                    f"{exc}"
                ),
            )

        # --------------------------------------------------
        # 8.10 Convert validated data to JSON-compatible data
        # --------------------------------------------------

        validated_dict = validated_data.model_dump(
            mode="json",
        )

        schema_version = str(
            validated_dict.get("schema_version", "1.0")
        )

        fields = {
            key: value
            for key, value in validated_dict.items()
            if key != "schema_version"
        }

        # --------------------------------------------------
        # 8.11 Build field statuses
        # --------------------------------------------------

        field_status = {}

        for field_name, field_value in fields.items():

            if field_value is None:

                field_status[field_name] = "missing"

            else:

                field_status[field_name] = "extracted"

        # --------------------------------------------------
        # 8.12 Determine extraction status
        # --------------------------------------------------

        has_missing_fields = any(
            status == "missing"
            for status in field_status.values()
        )

        extraction_status = (
            "partial"
            if has_missing_fields
            else "success"
        )

        # --------------------------------------------------
        # 8.13 Build result envelope
        # --------------------------------------------------

        return {
            "document_type": normalized_document_type,
            "schema_version": schema_version,
            "source_document": source_document,
            "extraction_status": extraction_status,
            "fields": fields,
            "field_status": field_status,
            "field_evidence": {},
            "validation_errors": [],
            "extraction_warnings": extraction_warnings,
        }