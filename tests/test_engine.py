import httpx
import pytest
from fastapi.testclient import TestClient

from app import engine
from app.common import SourceError, make_client
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in ("MFDS_BLOCKED_INGREDIENT_API_URL", "DATA_GO_KR_SERVICE_KEY", "FOODSAFETYKOREA_KEY",
                 "API_KEY", "RAPIDAPI_PROXY_SECRET"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RETRY_SLEEP", "0")
    engine.cache._data.clear()


def mock(handler):
    return make_client(httpx.MockTransport(handler))


def test_health():
    assert client.get("/health").status_code == 200


def test_yohimbe_eu_prohibited():
    out = engine.screen(["Yohimbe bark extract"])
    assert any(f["jurisdiction"] == "EU" and f["severity"] == "prohibited" for f in out["findings"])


def test_dmaa_us_prohibited():
    assert engine.screen(["1,3-DMAA"])["verdict"] == "flagged"


def test_no_substring_false_positive():
    assert engine.check_rules("Kavaratti salt", engine.US_RULES, "US") == []


def test_aloe_emodin_not_double_counted():
    assert [f["matched_name"] for f in engine.check_rules("aloe-emodin", engine.EU_RULES, "EU")] == ["Aloe-emodin"]


def test_english_disease_claim():
    found = engine.check_claims("Our formula reverses diabetes.")
    assert {f["jurisdiction"] for f in found} == {"US", "EU"}


def test_korean_disease_claim():
    assert engine.check_claims("당뇨를 치료하는 영양제")[0]["jurisdiction"] == "KR"


def test_standard_disclaimer_is_ignored():
    text = "This product is not intended to diagnose, treat, cure, or prevent any disease."
    assert engine.check_claims(text) == []


def test_incomplete_without_korea():
    assert engine.screen(["Vitamin C"])["verdict"] == "incomplete"


def test_i2715_mock(monkeypatch):
    monkeypatch.setenv("FOODSAFETYKOREA_KEY", "SECRETKEY")
    body = {"I2715": {"total_count": "1", "row": [{"PRDT_NM": "X", "INGR_NM_LST": "Examplamine, Other"}]}}
    out = engine.screen(["Examplamine"], client=mock(lambda r: httpx.Response(200, json=body)))
    assert [f["jurisdiction"] for f in out["findings"]] == ["KR"]
    assert "SECRETKEY" not in str(out)


def test_key_not_leaked_on_error(monkeypatch):
    monkeypatch.setenv("FOODSAFETYKOREA_KEY", "SECRETKEY")
    out = engine.screen(["Vitamin C"], client=mock(lambda r: httpx.Response(500)))
    assert "SECRETKEY" not in str(out) and out["verdict"] == "incomplete"


def test_empty_dataset_is_error():
    with pytest.raises(SourceError):
        engine._paged(lambda n: {"body": {"totalCount": 0, "items": []}}, 100)


def test_api_validation_and_auth(monkeypatch):
    assert client.post("/v1/screen", json={}).status_code == 422
    monkeypatch.setenv("API_KEY", "k")
    assert client.post("/v1/screen", json={"claim_text": "hi"}).status_code == 401


def test_blank_input_and_expired_block_entries(monkeypatch):
    assert client.post("/v1/screen", json={"ingredients": [" "]}).status_code == 422
    monkeypatch.setenv("FOODSAFETYKOREA_KEY", "k")
    rows = [{"INGR_NM_LST": "Oldamine", "END_YMD": "20000101"}, {"INGR_NM_LST": "Newamine", "END_YMD": "99991231"}]
    body = {"I2715": {"total_count": "2", "row": rows}}
    got = engine.download_i2715(mock(lambda r: httpx.Response(200, json=body)))
    assert [r["INGR_NM_LST"] for r in got] == ["Newamine"]
