import datetime

import pytest

from src.repositories.expense_repository import ExpenseRepository
from tests.fakes import FakeSheets, row


@pytest.fixture
def repo(monkeypatch):
    r = ExpenseRepository()
    r.db = FakeSheets([
        row(1, "B1", "2026-03-01", "小明", 100),
        row(2, "B1", "2026-03-15", "小明", 50),
        row(3, "B1", "2026-02-10", "小華", 70),
        row(4, "B2", "2026-03-01", "別人", 999),
        row(5, "B1", "2026-03-20", "小華", 0, "初始化成員"),
    ])
    monkeypatch.setattr(r, "_get_taiwan_today", lambda: datetime.date(2026, 3, 25))
    return r


def test_normalize_month(repo):
    assert repo._normalize_month("3") == "2026-03"
    assert repo._normalize_month("2025-3") == "2025-03"
    assert repo._normalize_month("null") is None


def test_books_are_isolated(repo):
    assert repo.get_all_sums("B1") == {"小明": 150, "小華": 70}


def test_monthly_sums_exclude_zero_and_other_months(repo):
    assert repo.get_monthly_sums("B1") == {"小明": 150}
    assert repo.get_monthly_total_all("B1") == 150


def test_records_by_month_and_target(repo):
    rows = repo.get_records_by_month("B1", "2026-03", target_name="小明")
    assert [r["id"] for r in rows] == [2, 1]  # 新到舊


def test_recent_targets_order(repo):
    assert repo.get_recent_targets("B1") == ["小華", "小明"]


def test_cannot_touch_other_book(repo):
    assert repo.update_expense_by_id(4, "B1", 1, "x", "2026-03-01") is False
    assert repo.delete_expense_by_id(4, "B1") is False
    assert repo.delete_target_records("B1", "別人") is False


def test_add_rename_delete(repo):
    assert repo.add_expense("B1", "新人", 10, "測試", "u", "2026-03-25")
    assert repo.rename_target("B1", "新人", "新人2")
    assert "新人2" in repo.get_all_sums("B1")
    assert repo.delete_target_records("B1", "新人2") is True
