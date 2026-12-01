import datetime

import pytest

from src.services import parser_service as ps
from src.services.parser_service import parse_accounting_content, safe_calculate


def test_basic_line():
    r = parse_accounting_content("小明 100 午餐")
    assert len(r) == 1
    assert (r[0]["name"], r[0]["amount"], r[0]["item"]) == ("小明", 100, "午餐")


def test_formula_and_fullwidth():
    assert parse_accounting_content("小明 100+50×2")[0]["amount"] == 200


def test_negative_amount():
    assert parse_accounting_content("小明 -30 還款")[0]["amount"] == -30


def test_explicit_date():
    assert parse_accounting_content("2026/3/5 小明 100")[0]["date"] == "2026-03-05"


def test_multi_line():
    r = parse_accounting_content("小明 100\n小華 200 晚餐")
    assert [x["name"] for x in r] == ["小明", "小華"]


def test_default_date_is_taiwan_today(monkeypatch):
    monkeypatch.setattr(ps, "taiwan_today_str", lambda: "2030-01-02")
    assert parse_accounting_content("小明 100")[0]["date"] == "2030-01-02"


def test_plain_chat_not_parsed():
    assert parse_accounting_content("今天天氣真好") == []
    assert parse_accounting_content("你好 嗎") == []


@pytest.mark.parametrize("bad", ["__import__('os')", "1/0", "", "abc"])
def test_safe_calculate_rejects(bad):
    with pytest.raises(Exception):
        safe_calculate(bad)


def test_taiwan_date_rolls_over_before_utc(monkeypatch):
    """UTC 還是前一天 23:00 時，台灣已是隔天 07:00，日期必須以台灣為準"""
    from src.utils import timeutil

    class FakeDT(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            utc = datetime.datetime(2026, 1, 1, 23, 0, tzinfo=datetime.timezone.utc)
            return utc.astimezone(tz) if tz else utc

    monkeypatch.setattr(timeutil.datetime, "datetime", FakeDT)
    assert timeutil.taiwan_today_str() == "2026-01-02"
