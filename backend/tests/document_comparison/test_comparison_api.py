def test_list_documents(
    client,
    auth_headers,
):

    response = client.get(
        "/comparison/documents",
        headers=auth_headers,
    )

    assert response.status_code == 200

    assert "documents" in response.json()


def test_missing_document(
    client,
    auth_headers,
):

    response = client.post(
        "/comparison",
        headers=auth_headers,
        json={
            "mode": "version",
            "baseline_id": "UNKNOWN-DOCUMENT",
            "target_ids": ["PO-1001-V2"],
        },
    )

    assert response.status_code == 404


def test_empty_targets(
    client,
    auth_headers,
):

    response = client.post(
        "/comparison",
        headers=auth_headers,
        json={
            "mode": "version",
            "baseline_id": "PO-1001",
            "target_ids": [],
        },
    )

    assert response.status_code == 422


def test_invalid_mode(
    client,
    auth_headers,
):

    response = client.post(
        "/comparison",
        headers=auth_headers,
        json={
            "mode": "invalid",
            "baseline_id": "PO-1001",
            "target_ids": ["INV-1001"],
        },
    )

    assert response.status_code == 422


def test_unauthenticated_request(client):

    response = client.get(
        "/comparison/documents"
    )

    assert response.status_code in {
        401,
        403,
    }


def test_invoice_po_comparison(
    client,
    auth_headers,
):

    response = client.post(
        "/comparison",
        headers=auth_headers,
        json={
            "mode": "cross_document",
            "baseline_id": "PO-1001",
            "target_ids": ["INV-1001"],
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert len(result["comparisons"]) == 1