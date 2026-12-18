from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from pydantic import (
    BaseModel,
    Field,
    ValidationError,
)

from app.auth.dependencies import (
    get_current_user,
)

from app.services.document_processing_service import (
    extract_and_clean_text,
)

from app.services.document_comparison.schemas import (
    ComparisonMode,
    ComparisonRequest,
    ComparisonResult,
)

from app.services.document_comparison.document_catalog import (
    DocumentCatalog,
)

from app.services.document_comparison.comparison_service import (
    ComparisonService,
)


router = APIRouter(
    prefix="/comparison",
    tags=["Document Comparison"],
    dependencies=[
        Depends(get_current_user)
    ],
)


class ComparisonSelectionRequest(BaseModel):

    mode: ComparisonMode

    baseline_id: str = Field(
        min_length=1
    )

    target_ids: list[str] = Field(
        min_length=1,
        max_length=20,
    )


@router.get("/documents")
def list_comparison_documents():

    catalog = DocumentCatalog.load_catalog()

    return {
        "documents": [
            {
                "document_id": document_id,
                "version": record["version"],
                "logical_document_id": record[
                    "logical_document_id"
                ],
            }
            for document_id, record
            in catalog.items()
        ]
    }


@router.post(
    "",
    response_model=ComparisonResult,
)
def compare_documents(
    selection: ComparisonSelectionRequest,
):

    try:

        baseline, baseline_path = (
            DocumentCatalog.load_document(
                selection.baseline_id
            )
        )

        targets = []

        source_paths = {
            baseline.identity.source_document:
                baseline_path
        }

        for target_id in selection.target_ids:

            target, target_path = (
                DocumentCatalog.load_document(
                    target_id
                )
            )

            targets.append(target)

            source_name = (
                target.identity.source_document
            )

            if (
                source_name in source_paths
                and source_paths[source_name]
                != target_path
            ):
                raise ValueError(
                    "Ambiguous source document identity."
                )

            source_paths[source_name] = target_path

        request = ComparisonRequest(
            mode=selection.mode,
            baseline=baseline,
            targets=targets,
        )

        source_texts = {
            source_name: extract_and_clean_text(
                file_path=source_path
            )
            for source_name, source_path
            in source_paths.items()
        }

        return ComparisonService.compare(
            request=request,
            source_texts=source_texts,
        )

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Requested document is unavailable.",
        )

    except ValidationError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )