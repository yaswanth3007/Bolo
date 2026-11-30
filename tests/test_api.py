import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_main_screen_loads_without_any_keys(client):
    assert client.get("/").status_code == 200
    assert "Bolo" in client.get("/").text
    assert client.get("/api/config").json()["ai_parsing"] == "key not set"


def test_parse_uses_the_price_list(client):
    actions = client.post("/api/parse", json={"text": "2 kilo sugar", "lang": "te-IN"}).json()["actions"]
    assert actions[0]["name"] == "Sugar"
    assert actions[0]["local_name"] == "చక్కెర"
    assert actions[0]["price"] == 46


def test_bill_flow(client):
    bill = client.post("/api/bills", json={
        "lines": [{"item_id": 1, "name": "Sugar", "qty": 2, "unit": "kg", "price": 46},
                  {"item_id": 6, "name": "Sunflower oil", "qty": 1, "unit": "litre", "price": 155}],
        "agreed_final": 240, "language": "te-IN"}).json()
    assert bill["bill_no"] == "B0001"
    assert (bill["subtotal"], bill["discount"], bill["final_amount"]) == (247, 7, 240)

    paid = client.patch(f"/api/bills/{bill['id']}", json={"payment": "upi"}).json()
    assert paid["payment"] == "upi"
    assert client.get(f"/api/bills/{bill['id']}").json()["final_amount"] == 240


def test_reopened_bill_replaces_the_old_version(client):
    line = {"item_id": 1, "name": "Sugar", "qty": 2, "unit": "kg", "price": 46}
    first = client.post("/api/bills", json={"lines": [line]}).json()
    salt = {"item_id": 8, "name": "Salt", "qty": 1, "unit": "kg", "price": 28}
    again = client.put(f"/api/bills/{first['id']}", json={"lines": [line, salt], "payment": "cash"}).json()
    assert (again["bill_no"], again["final_amount"], again["payment"]) == ("B0001", 120, "cash")
    assert client.put("/api/bills/999", json={"lines": [line]}).status_code == 404


def test_suggest_returns_top_three(client):
    res = client.post("/api/suggest", json={"text": "shuger", "lang": "en-IN"}).json()
    assert res["suggestions"][0]["name"] == "Sugar"
    assert len(res["suggestions"]) <= 3


def test_new_item_can_be_billed_by_voice(client):
    item = client.post("/api/catalog", json={"name": "Jeera", "unit": "kg", "price": 400,
                                             "aliases": ["जीरा", "జీలకర్ర"]}).json()
    actions = client.post("/api/parse", json={"text": "100 gram जीरा"}).json()["actions"]
    assert (actions[0]["item_id"], actions[0]["qty"]) == (item["id"], 0.1)


def test_bad_input_is_rejected(client):
    assert client.post("/api/bills", json={"lines": []}).status_code == 422
    too_high = {"lines": [{"name": "Salt", "qty": 1, "unit": "kg", "price": 28}], "agreed_final": 50}
    assert client.post("/api/bills", json=too_high).status_code == 422
    assert client.patch("/api/bills/999", json={"payment": "upi"}).status_code == 404
    assert client.post("/api/catalog", json={"name": "X", "unit": "tonne", "price": 1}).status_code == 422
