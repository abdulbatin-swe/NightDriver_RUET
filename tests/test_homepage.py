"""Automated tests for the NIGHT WATCH homepage and existing endpoint preservation."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_homepage_returns_html_with_expected_content() -> None:
    with TestClient(create_app()) as client:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]

        html = resp.text
        assert "NIGHT WATCH" in html
        assert "A Stateful, Real-Time Banking Fraud Decision Engine" in html
        assert "Intelligent event processing. Deterministic fraud decisions. Reliable banking state." in html
        assert "APPROVE" in html
        assert "HOLD" in html
        assert "DECLINE" in html

        # Navigation links
        assert 'href="/docs"' in html
        assert 'href="/health"' in html
        assert 'href="/openapi.json"' in html

        # Core capabilities
        for capability in (
            "15 Supported Event Types",
            "Natural-Language Rule Compiler",
            "Ordered Event Processing",
            "Idempotent Request Handling",
            "Independent Session Isolation",
            "Banking Ledger and Balance Management",
            "Hold and Freeze Management",
            "Analyst Verdict Processing",
        ):
            assert capability in html

        # Tech stack & footer
        for tech in ("Python", "FastAPI", "Pydantic", "Uvicorn", "Pytest"):
            assert tech in html
        assert "Built for BYTE CITY" in html
        assert "RUET CSE Fest 2K27" in html
        assert "An event-driven backend focused on correctness, reproducibility, and predictable behavior." in html

        # No external CDNs or script tags
        assert "<script" not in html.lower()
        assert "https://" not in html.lower()
        assert "http://" not in html.lower()


def test_existing_endpoints_preserved_alongside_homepage() -> None:
    with TestClient(create_app()) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json() == {"status": "ok"}

        docs = client.get("/docs")
        assert docs.status_code == 200

        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        paths = openapi.json()["paths"]
        assert set(paths.keys()) == {"/health", "/decide"}
