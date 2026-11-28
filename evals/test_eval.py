import json
import os
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.rag.ingest import run_ingestion

client = TestClient(app)


@pytest.fixture(scope="session", autouse=True)
def seed_database():
    # make sure runbooks and service_status table are loaded before running evals
    run_ingestion()


def load_cases():
    with open("evals/golden_dataset.json", "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.skipif(
    not os.getenv("GEMINI_API_KEY") or "your_google" in os.getenv("GEMINI_API_KEY", ""),
    reason="GEMINI_API_KEY not configured",
)
@pytest.mark.parametrize("case", load_cases(), ids=lambda c: c["id"])
def test_agent_triage_eval(case):
    res = client.post("/api/triage", json={"query": case["query"]})
    assert res.status_code == 200
    data = res.json()

    # check structured severity is valid
    assert data["severity"] in {"P1", "P2", "P3"}

    if case["should_refuse"]:
        assert data["citations"] == []
        assert "could not find" in data["answer"].lower()
    else:
        assert case["expected_citation"] in data["citations"]
        if case["expected_service"]:
            assert (data["service_name"] or "").lower() == case["expected_service"]
            assert data["live_status"].get("found") is True