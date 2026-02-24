import sqlite3

from fastapi.testclient import TestClient

from app.main import app


def test_uiuc_lookup_with_temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "airfoils.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE airfoils (key TEXT PRIMARY KEY, name TEXT, dat_text TEXT, source TEXT)"
        )
        conn.execute(
            "INSERT INTO airfoils (key, name, dat_text, source) VALUES (?, ?, ?, ?)",
            ("clarky", "Clark Y", "Clark Y\n1.0 0.0\n0.0 0.0\n", "uiuc"),
        )
        conn.commit()

    monkeypatch.setenv("AIRFOIL_DB_PATH", str(db_path))
    client = TestClient(app)
    response = client.get("/api/airfoil/resolve", params={"q": "clarky"})

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Clark Y"
    assert data["source"] == "uiuc"
    assert "dat_text" in data
