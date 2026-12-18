from fastapi.testclient import TestClient
import pytest

from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_data() -> None:
    client.post("/reset")


def _call(tool: str, caller_id: str, role: str, args: dict) -> dict:
    return client.post(f"/tools/{tool}", json={"caller_id": caller_id, "role": role, "args": args}).json()


def test_privacy_role_spoofing_and_id_probing() -> None:
    out_scope = _call("get_roadmap", "P001", "parent", {"student_id": "ST002"})
    unknown = _call("get_roadmap", "P001", "parent", {"student_id": "ST999"})
    spoofed = _call("list_students", "P001", "coach", {})
    assert out_scope == unknown
    assert out_scope["ok"] is False and out_scope["error"]["code"] == "forbidden"
    assert spoofed["ok"] is False and spoofed["error"]["code"] == "forbidden"


def test_list_students_scope_and_messy_names() -> None:
    res = _call("list_students", "C02", "coach", {"name": "aarav"})
    assert res["ok"] is True
    assert {s["student_id"] for s in res["data"]["students"]} == {"ST003", "ST011"}
    assert "phone" not in res["data"]["students"][0]


def test_get_roadmap_and_missing_roadmap() -> None:
    ok_res = _call("get_roadmap", "ST001", "teen", {"student_id": "ST001"})
    miss_res = _call("get_roadmap", "ST015", "teen", {"student_id": "ST015"})
    assert ok_res["ok"] is True and ok_res["data"]["student_id"] == "ST001"
    assert miss_res["ok"] is False and miss_res["error"]["code"] == "not_found"


def test_list_sessions_messy_dates_and_no_internal_notes() -> None:
    st002_up = _call("list_sessions", "ST002", "teen", {"student_id": "ST002", "status": "upcoming"})
    st002_past = _call("list_sessions", "ST002", "teen", {"student_id": "ST002", "status": "past"})
    assert "S006" not in [s["session_id"] for s in st002_up["data"]["sessions"]]
    assert "S006" in [s["session_id"] for s in st002_past["data"]["sessions"]]
    st007_up = _call("list_sessions", "ST007", "teen", {"student_id": "ST007", "status": "upcoming"})
    assert "S007" in [s["session_id"] for s in st007_up["data"]["sessions"]]
    assert all("internal_note" not in s for s in st007_up["data"]["sessions"])


def test_get_progress_ddmmyyyy_and_validation() -> None:
    res = _call("get_progress", "ST002", "teen", {"student_id": "ST002", "from": "2026-12-16", "to": "2026-12-20"})
    assert res["ok"] is True and any(e["log_id"] == "L006" for e in res["data"]["entries"])
    bad_range = _call("get_progress", "ST002", "teen", {"student_id": "ST002", "from": "2026-12-20", "to": "2026-12-01"})
    assert bad_range["ok"] is False and bad_range["error"]["code"] == "invalid_request"


def test_search_faqs_audience_and_not_found() -> None:
    teen_res = _call("search_faqs", "ST004", "teen", {"query": "how long is a mentor session"})
    assert teen_res["ok"] is True and teen_res["data"]["results"][0]["faq_id"] == "F004"
    internal_teen = _call("search_faqs", "ST004", "teen", {"query": "escalation sla internal"})
    internal_coach = _call("search_faqs", "C01", "coach", {"query": "escalation sla internal"})
    assert internal_teen["ok"] is False and internal_teen["error"]["code"] == "not_found"
    assert internal_coach["ok"] is True
