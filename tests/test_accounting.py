import datetime
from urllib.parse import urlencode

import pytest
from linebot.models import FlexSendMessage, TextSendMessage

from src.repositories.expense_repository import ExpenseRepository
from src.services import accounting_service as acc
from tests.fakes import FakeSheets, row


@pytest.fixture
def db(monkeypatch):
    repo = ExpenseRepository()
    repo.db = FakeSheets([row(1, "B1", "2026-03-01", "小明", 100)])
    monkeypatch.setattr(acc, "get_db", lambda: repo)
    monkeypatch.setattr(acc, "get_ai_response", lambda m: f"AI:{m}")
    return repo


def run(msg, ctx="B1", is_group=False):
    return acc._handle_logic_sync(msg, ctx, "測試員", is_group)


def test_group_chatter_gets_no_reply(db):
    assert run("今天吃什麼好", is_group=True) is None


def test_group_ai_requires_prefix(db):
    r = run("管家 講個笑話", is_group=True)
    assert isinstance(r, TextSendMessage) and r.text == "AI:講個笑話"


def test_private_chat_still_gets_ai(db):
    assert run("你好嗎").text == "AI:你好嗎"


def test_non_accounting_text_is_not_recorded(db):
    before = len(db.db.rows)
    run("hello world")
    assert len(db.db.rows) == before


def test_running_sums_same_target_multiple_lines(db):
    r = run("小明 10\n小明 20")
    assert isinstance(r, FlexSendMessage)
    flat = str(r.contents.as_json_dict())
    # 100 + 10 = 110，再 + 20 = 130
    assert "110" in flat and "130" in flat


def test_postback_with_special_chars_roundtrip(db):
    db.add_expense("B1", "A&B=C", 5, "x", "u", expense_date=datetime.date.today())
    r = run("action=query_target_month&" + urlencode({"target": "A&B=C"}))
    assert isinstance(r, FlexSendMessage)


def test_delete_command(db):
    assert "已成功刪除" in run("刪除 小明").text
    assert "找不到" in run("刪除 小明").text
