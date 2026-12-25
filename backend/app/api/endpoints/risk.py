"""Authenticated Week 7 risk assessment endpoint."""

from collections.abc import Callable

from fastapi import (
    APIRouter,
    Depends,
)

from app.services.risk_detection import (
    AssessmentRequest,
    AssessmentResult,
    RiskEngine,
)


def build_risk_router(
    auth_dependency: Callable,
    engine: RiskEngine | None = None,
) -> APIRouter:

    if not callable(auth_dependency):

        raise ValueError(
            "A real existing authentication "
            "dependency is mandatory"
        )

    risk_engine = engine or RiskEngine()

    router = APIRouter(

        prefix="/risk",

        tags=["Risk Assessment"],

        dependencies=[
            Depends(auth_dependency)
        ],
    )

    @router.post(

        "/assess",

        response_model=AssessmentResult,
    )
    def assess(
        payload: AssessmentRequest,
    ):

        return risk_engine.assess(
            payload
        )

    return router