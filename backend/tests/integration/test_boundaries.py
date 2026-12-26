from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import api


def test_secret_not_in_repr():
    assert "sensitive-example" not in repr(Settings(deepseek_api_key="sensitive-example"))


def test_static_and_legacy():
    with TestClient(api, base_url="http://localhost") as client:
        assert client.get("/v3").status_code == 200
        assert client.get("/.env").status_code == 404
        assert client.get("/health").json()["version"] == "4.0.0"
        assert client.get("/api/unknown").status_code == 404
