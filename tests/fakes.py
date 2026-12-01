"""測試用的記憶體版 SheetsClient，介面與 src.database.sheets_client.SheetsClient 相同。"""


class FakeSheets:
    def __init__(self, rows=None):
        self.rows = list(rows or [])

    def load(self, force=False, allow_stale=True):
        return self.rows

    def records(self):
        return [r for r in self.rows if r]

    def append(self, line_user_id, target_name, item_name, amount, user_name, expense_date):
        new_id = max([r["id"] for r in self.rows] or [0]) + 1
        self.rows.append({
            "id": new_id, "line_user_id": line_user_id, "expense_date": str(expense_date),
            "target_name": target_name, "item_name": item_name,
            "amount": float(amount), "user_name": user_name, "created_at": "",
        })
        return new_id

    def update(self, expense_id, line_user_id, amount, item_name, expense_date):
        for r in self.rows:
            if r["id"] == expense_id and r["line_user_id"] == line_user_id:
                r.update(amount=float(amount), item_name=item_name, expense_date=str(expense_date))
                return True
        return False

    def update_field_where(self, line_user_id, old_target, new_target):
        for r in self.rows:
            if r["line_user_id"] == line_user_id and r["target_name"] == old_target:
                r["target_name"] = new_target
        return True

    def delete_where(self, predicate):
        keep = [r for r in self.rows if not predicate(r)]
        n = len(self.rows) - len(keep)
        self.rows[:] = keep
        return n


def row(id, book, date, target, amount, item="午餐"):
    return {"id": id, "line_user_id": book, "expense_date": date, "target_name": target,
            "item_name": item, "amount": float(amount), "user_name": "t", "created_at": ""}
