import importlib.util
import json
from pathlib import Path


def load_module():
    path = Path(__file__).resolve().parents[1] / "intake_server.py"
    spec = importlib.util.spec_from_file_location("intake_server", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_empty_store_lists_no_records(tmp_path):
    service = load_module()
    store = service.IntakeStore(tmp_path)
    assert store.list_records() == []


def test_upload_creates_traceable_pending_ai_record(tmp_path):
    service = load_module()
    store = service.IntakeStore(tmp_path)
    record = store.create_upload("worksheet.jpg", b"fake-image", "image/jpeg", "化学练习")
    assert record["ai_status"] == "待 AI 处理"
    assert record["source_name"] == "worksheet.jpg"
    assert (tmp_path / "uploads" / record["stored_name"]).exists()


def test_confirmation_creates_review_candidate_and_pending_new_tag(tmp_path):
    service = load_module()
    store = service.IntakeStore(tmp_path)
    record = store.create_upload("worksheet.jpg", b"fake-image", "image/jpeg", "化学练习")
    confirmed = store.confirm(record["id"], {
        "subject": "化学", "location": "第3题", "summary": "碳酸盐与酸反应方程式",
        "student_state": "我做错了", "judgement": "核对错误", "understanding": "我知道，但写错/算错",
        "module": "质量守恒与化学方程式", "point": "新知识点：方程式符号检查",
        "add_to_learning": True,
    })
    assert confirmed["confirmation_status"] == "已确认"
    assert confirmed["learning_candidate"] is True
    payload = json.loads((tmp_path / "records.json").read_text(encoding="utf-8"))
    assert payload["pending_tags"][0]["name"] == "方程式符号检查"
    assert payload["learning_queue"][0]["record_id"] == record["id"]


def test_confirmation_rejects_missing_required_fields_for_learning(tmp_path):
    service = load_module()
    store = service.IntakeStore(tmp_path)
    record = store.create_upload("worksheet.jpg", b"fake-image", "image/jpeg", "化学练习")
    try:
        store.confirm(record["id"], {"student_state": "我做错了", "add_to_learning": True})
    except ValueError as exc:
        assert "知识点" in str(exc)
    else:
        raise AssertionError("expected validation error")
