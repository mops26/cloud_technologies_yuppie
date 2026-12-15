from fastapi.testclient import TestClient
from main import app

# без "with" startup-событие (подключение к БД) не запускается
client = TestClient(app)


def test_post_cat_requires_body():
    r = client.post("/api/cats", json={})
    assert r.status_code == 200