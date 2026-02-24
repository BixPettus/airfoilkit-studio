from fastapi.testclient import TestClient

from app.main import app


def test_resolve_endpoint_naca():
    client = TestClient(app)
    response = client.get("/api/airfoil/resolve", params={"q": "4412"})

    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "generated:naca4"
    assert "dat_text" in data
    assert data["dat_text"].startswith("NACA 4412")
