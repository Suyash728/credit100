"""GET /api/samples returns Credit100 sample cases inside the response envelope."""


def test_samples_returns_credit100_cases(client):
    r = client.get("/api/samples")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["error"] is None
    assert len(body["data"]) == 3
    ids = [item["id"] for item in body["data"]]
    assert ids == ["day47_auto_loan", "day12_guarantor_error", "day68_settled_card"]
