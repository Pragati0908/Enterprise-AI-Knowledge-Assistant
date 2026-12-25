"""Automated Week 7 risk API tests."""

import json
import unittest

from pathlib import Path

from fastapi import (
    FastAPI,
    Header,
    HTTPException,
)

from fastapi.testclient import TestClient

from app.api.endpoints.risk import (
    build_risk_router,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEMO_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week7"
    / "demo_assessment.json"
)


def fake_auth(
    authorization: str | None = Header(
        default=None
    ),
):

    """
    Test-only authentication.

    Never use this function in the deployed
    application.
    """

    if authorization != "Bearer test-token":

        raise HTTPException(

            status_code=401,

            detail="Unauthorized",
        )


class TestRiskApi(unittest.TestCase):

    def setUp(self):

        app = FastAPI()

        app.include_router(
            build_risk_router(fake_auth)
        )

        self.client = TestClient(app)

        self.payload = json.loads(

            DEMO_PATH.read_text(
                encoding="utf-8"
            )
        )

        self.headers = {

            "Authorization":
                "Bearer test-token"
        }

    # -------------------------------------------
    # 1. Successful risk assessment
    # -------------------------------------------

    def test_success(self):

        response = self.client.post(

            "/risk/assess",

            headers=self.headers,

            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(

            response.json()["severity_counts"]["high"],

            2,
        )

    # -------------------------------------------
    # 2. Missing authorization
    # -------------------------------------------

    def test_unauthorized(self):

        response = self.client.post(

            "/risk/assess",

            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            401,
        )

    # -------------------------------------------
    # 3. Invalid authentication token
    # -------------------------------------------

    def test_invalid_token(self):

        response = self.client.post(

            "/risk/assess",

            json=self.payload,

            headers={
                "Authorization": "Bearer invalid"
            },
        )

        self.assertEqual(
            response.status_code,
            401,
        )

    # -------------------------------------------
    # 4. Invalid request data
    # -------------------------------------------

    def test_invalid_input(self):

        self.payload["as_of_date"] = "invalid"

        response = self.client.post(

            "/risk/assess",

            headers=self.headers,

            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            422,
        )

    # -------------------------------------------
    # 5. Missing documents
    # -------------------------------------------

    def test_missing_document(self):

        self.payload["documents"] = []

        response = self.client.post(

            "/risk/assess",

            headers=self.headers,

            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            422,
        )

    # -------------------------------------------
    # 6. Valid request without findings
    # -------------------------------------------

    def test_empty_findings(self):

        self.payload["documents"][0][
            "fields"
        ].update({

            "unit_price": "1000",

            "total_amount": "100000",
        })

        response = self.client.post(

            "/risk/assess",

            headers=self.headers,

            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(

            response.json()["assessment_status"],

            "no_findings",
        )


if __name__ == "__main__":

    unittest.main()